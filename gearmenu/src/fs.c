/* Gear Menu - sistema de arquivos: FAT32 só-leitura (mais regravação de setores de .srm já existentes)
   e, sem a fita, uma árvore de demonstração com a mesma interface. */
#include "fs.h"
#include "vdp.h"

u16 fs_n;
u8 fs_depth;
#ifndef OSMODE
u8 demo;
#endif

static u16 ent[FS_MAX];                 /* bits 0-12: posição da entrada no diretório; 13-15: tipo */
static u8 key[FS_MAX * 4];              /* 3 primeiras letras (maiúsculas) para ordenar; 4 bytes por entrada evita multiplicar */

static u32 part_lba, fat_lba, data_lba, root_clus;
static u8 spc, spc_shift;
static u32 cur_lba;                     /* setor que está em SECBUF */
static u32 dstack[FS_DEPTH];
static char titles[FS_DEPTH][17];
static u32 d_start, d_clus;             /* diretório em leitura e o cluster em cache */
static u16 d_idx;

static u8 frag_tab[FS_FRAGS * 6];
static u8 save_tab[FS_SAVEFRAGS * 6];
static char rec_name[128];

/* ------------------------------------------------------------------ demonstração */
#ifndef OSMODE
static const char *const demo_root[] = {"Game Gear", "Master System", "SG 1000"};
static const char *const demo_gg[] = {
    "Aladdin (USA, Europe).gg", "Columns (USA, Europe).gg", "Ecco the Dolphin (USA, Europe).gg",
    "Gunstar Heroes (Japan).gg", "Hook (USA).gg", "Mortal Kombat II (World).gg",
    "Out Run (Europe).gg", "Power Strike II (Japan, Europe).gg", "Ristar - The Shooting Star (World).gg",
    "Shinobi (USA, Europe).gg", "Shinobi II - The Silent Fury (World).gg", "Sonic Chaos (USA, Europe).gg",
    "Sonic The Hedgehog (World) (Rev 1).gg", "Sonic The Hedgehog - Triple Trouble (USA, Europe).gg",
    "Streets of Rage 2 (World).gg", "Tails Adventures (World).gg", "Wonder Boy III - The Dragon's Trap (Europe).gg"};
static const char *const demo_sms[] = {
    "Alex Kidd in Miracle World (USA, Europe).sms", "Castle of Illusion Starring Mickey Mouse (Europe).sms",
    "Phantasy Star (USA, Europe).sms", "Sonic The Hedgehog (USA, Europe).sms", "Wonder Boy in Monster Land (USA, Europe).sms"};
static const char *const demo_sg[] = {"Choplifter (Japan).sg", "Girl's Garden (Japan).sg", "Sega Galaga (Japan).sg"};
static u8 demo_dir;
#ifdef FULL                                             /* real cheat names (src/democheats.c), made by tools/democheats.py */
extern const char *const demo_cheats_gg[], *const demo_cheats_sms[], *const demo_cheats_sg[];
static u8 demo_game;                                    /* the chosen game: 0-16 Game Gear, 17-21 Master System, 22-24 SG-1000 */

static const char *demo_cheat(u8 n) {                   /* cheat n of the chosen game, or "" */
    const char *s = demo_game < 17 ? demo_cheats_gg[demo_game] : demo_game < 22 ? demo_cheats_sms[demo_game - 17] : demo_cheats_sg[demo_game - 22];
    for (; n && *s; n--) while (*s++) ;
    return s;
}
#endif

static const char *demo_item(u16 i) {
    if (!fs_depth) return demo_root[i];
    if (demo_dir == 0) return demo_gg[i];
    return demo_dir == 1 ? demo_sms[i] : demo_sg[i];
}
#else
static u8 demo_dir;
#define demo_item(i) ""
#endif

/* ------------------------------------------------------------------ acesso ao cartão */
static void fram(u8 page, u16 src, u16 dst, u16 len) {
    IO_PAGE = page; IO_SRC = src; IO_DST = dst; IO_LEN = len;
    drv_call(DRV_FRAM);
}

void fs_fram(u8 page, u16 src, u16 dst, u16 len) { if (!demo) fram(page, src, dst, len); }

/* The menu keeps its data in save page 1 and the game's save is in page 0. On a cartridge with a single page the two would be
   the same memory, so test the last byte of page 1 (unused, docs/hardware.md) and put it back. */
u8 fs_ram_ok(void) {
    static u8 a, b, t, r;
    if (demo) return 1;
    fram(FRAM_P0, 0xBFFF, (u16)&a, 1);
    fram(FRAM_P1, 0xBFFF, (u16)&b, 1);
    t = ~b;
    fram(FRAM_P1, (u16)&t, 0xBFFF, 1);
    fram(FRAM_P1, 0xBFFF, (u16)&r, 1);
    t = r == t;
    fram(FRAM_P0, 0xBFFF, (u16)&r, 1);
    if (r != a) t = 0;
    fram(FRAM_P1, (u16)&b, 0xBFFF, 1);
    return t;
}

static u16 d_si = 0xFFFF;               /* setor do diretório que está em SECBUF (0xFFFF = nenhum) */

static u8 rd(u32 lba) {
    u8 t;
    if (lba == cur_lba) return 0;
    cur_lba = 0xFFFFFFFF; d_si = 0xFFFF;
    for (t = 3; t; t--) {
        IO_LBA = lba;
        drv_call(DRV_SDREAD);
        if (!IO_STAT) { cur_lba = lba; return 0; }
    }
    return 1;
}

static u32 clus_lba(u32 c) { return data_lba + ((c - 2) << spc_shift); }

static u32 next_clus(u32 c) {
    if (rd(fat_lba + (c >> 7))) return 0;
    return *(u32 *)(SECBUF + (((u16)c & 127) << 2)) & 0x0FFFFFFF;
}

static u8 bad_clus(u32 c) { return c < 2 || c >= 0x0FFFFFF0; }

/* entrada de diretório na posição ord do diretório d_start (NULL = fim ou erro) */
static u8 *dent(u16 ord) {
    u16 si = ord >> 4, ci;
    if (si == d_si) return SECBUF + ((ord & 15) << 5);      /* mesmo setor: sem contas de 32 bits */
    ci = si >> spc_shift;
    if (ci < d_idx) { d_idx = 0; d_clus = d_start; }
    while (d_idx < ci) {
        d_clus = next_clus(d_clus);
        if (bad_clus(d_clus)) { d_idx = 0; d_clus = d_start; return 0; }
        d_idx++;
    }
    if (rd(clus_lba(d_clus) + (si & (spc - 1)))) return 0;
    d_si = si;
    return SECBUF + ((ord & 15) << 5);
}

static void dir_open(u32 clus) { d_start = d_clus = clus; d_idx = 0; d_si = 0xFFFF; }

static u32 ent_clus(const u8 *e) {
    return ((u32)e[21] << 24) | ((u32)e[20] << 16) | ((u16)e[27] << 8) | e[26];
}

static u8 up(u8 c) { return (c >= 'a' && c <= 'z') ? c - 32 : c; }

static const u8 lfn_off[13] = {1, 3, 5, 7, 9, 14, 16, 18, 20, 22, 24, 28, 30};

/* nome longo da entrada ord (ou o 8.3, se não houver) */
static void long_name(u16 ord, char *out, u8 max) {
    u8 k, j, n = 0, c, last = 0;
    u8 *e;
    for (k = 1; k <= 7 && !last; k++) {
        if (ord < k) break;
        e = dent(ord - k);
        if (!e || e[11] != 0x0F || (e[0] & 0x1F) != k) break;
        last = e[0] & 0x40;
        for (j = 0; j < 13; j++) {
            c = e[lfn_off[j]];
            if (!c && !e[lfn_off[j] + 1]) { last = 1; break; }
            if (e[lfn_off[j] + 1] || c > 126 || c < 32) c = '?';
            if (n < max) out[n++] = c;
        }
    }
    if (!n) {
        e = dent(ord);
        if (e) {
            for (j = 0; j < 8 && e[j] != ' '; j++) out[n++] = e[j];
            if (e[8] != ' ') { out[n++] = '.'; for (j = 8; j < 11 && e[j] != ' '; j++) out[n++] = e[j]; }
        }
    }
    out[n] = 0;
}

static u8 eq8(const u8 *e, const char *s) {
    u8 i;
    for (i = 0; i < 11; i++) if (e[i] != (u8)s[i]) return 0;
    return 1;
}

static u8 ext_type(const u8 *e) {
    if (e[8] == 'G' && e[9] == 'G' && e[10] == ' ') return FT_GG;
    if (e[8] == 'S' && e[9] == 'M' && e[10] == 'S') return FT_SMS;
    if (e[8] == 'S' && e[9] == 'G' && e[10] == ' ') return FT_SG;
    return FT_NONE;
}

/* ------------------------------------------------------------------ montagem e listagem */
u8 fs_mount(void) {
    u8 *b = SECBUF;
    if (demo) return 0;
    cur_lba = 0xFFFFFFFF;
    drv_call(DRV_SDINIT);
    if (IO_STAT) return FE_NOCARD;
    if (rd(0)) return FE_READ;
    part_lba = 0;
    if (b[510] != 0x55 || b[511] != 0xAA) return FE_FORMAT;
    if (b[0] != 0xEB && b[0] != 0xE9) {                 /* MBR: 1ª partição */
        part_lba = *(u32 *)(b + 0x1C6);
        if (rd(part_lba)) return FE_READ;
        if (b[510] != 0x55 || b[511] != 0xAA) return FE_FORMAT;
    }
    if (*(u16 *)(b + 11) != 512 || *(u16 *)(b + 17) != 0 || *(u16 *)(b + 22) != 0) return FE_FORMAT;   /* só FAT32 */
    spc = b[13];
    for (spc_shift = 0; (1 << spc_shift) < spc; spc_shift++) ;
    if ((1 << spc_shift) != spc) return FE_FORMAT;
    fat_lba = part_lba + *(u16 *)(b + 14);
    data_lba = fat_lba + (u32)b[16] * *(u32 *)(b + 36);
    root_clus = *(u32 *)(b + 44);
    fs_depth = 0;
    dstack[0] = root_clus;
    titles[0][0] = 0;
    return 0;
}

/* insere já em ordem: pastas primeiro, depois as 3 letras; empate mantém a ordem do cartão.
   Inserção é linear quando o diretório vem quase ordenado, que é o caso de quem copia pelo computador. */
static void add(u16 ord, u8 type, const u8 *k) {
    u16 j = fs_n, pe;
    u8 dir = type == FT_DIR, pd, *q;
    if (fs_n >= FS_MAX) return;
    q = key + (j << 2);
    while (j) {
        pe = ent[j - 1]; pd = (pe >> 13) == FT_DIR;
        if (dir == pd) {
            if (k[0] > q[-4]) break;
            if (k[0] == q[-4]) {
                if (k[1] > q[-3]) break;
                if (k[1] == q[-3] && k[2] >= q[-2]) break;
            }
        } else if (!dir) break;
        ent[j] = pe; q[0] = q[-4]; q[1] = q[-3]; q[2] = q[-2];
        q -= 4; j--;
    }
    ent[j] = ord | ((u16)type << 13);
    q[0] = k[0]; q[1] = k[1]; q[2] = k[2];
    fs_n++;
}

void fs_list(void) {
    u16 ord;
    u8 *e, k[3], have = 0, type, i, j;
    fs_n = 0;
#ifndef OSMODE
    if (demo) {
        if (!fs_depth) fs_n = 3;
        else fs_n = demo_dir == 0 ? sizeof demo_gg / sizeof demo_gg[0] : demo_dir == 1 ? sizeof demo_sms / sizeof demo_sms[0] : sizeof demo_sg / sizeof demo_sg[0];
        return;
    }
#endif
    dir_open(dstack[fs_depth]);
    for (ord = 0; ord < 0x2000; ord += 16) {            /* um setor (16 entradas) por vez */
        e = dent(ord);
        if (!e) break;
        for (j = 0; j < 16; j++, e += 32) {
            if (!e[0]) return;
            if (e[0] == 0xE5) { have = 0; continue; }
            if (e[11] == 0x0F) {
                if ((e[0] & 0x1F) == 1) { k[0] = e[1]; k[1] = e[3]; k[2] = e[5]; have = 1; }
                continue;
            }
            if (!(e[11] & 0x0E) && e[0] != '.') {
                type = (e[11] & 0x10) ? FT_DIR : ext_type(e);
                if (!fs_depth && (eq8(e, "SAVE       ") || eq8(e, "GGEDXDP GG ") || eq8(e, "GEARMENUGG ") || eq8(e, "GEARMENU   ") ||
                                  eq8(e, "SYSTEM~1   "))) type = FT_NONE;
                if (type != FT_NONE) {
                    if (!have) { k[0] = e[0]; k[1] = e[1]; k[2] = e[2]; }
                    for (i = 0; i < 3; i++) k[i] = up(k[i]);
                    add(ord + j, type, k);
                }
            }
            have = 0;
        }
    }
}

u8 fs_initial(u16 i) {                                  /* 1ª letra (maiúscula) do item, como foi ordenado */
    if (demo) return up(demo_item(i)[0]);
    return key[i << 2];
}

u8 fs_type(u16 i) {
    const char *s;
    u8 n;
    if (!demo) return ent[i] >> 13;
    if (!fs_depth) return FT_DIR;
    s = demo_item(i);
    for (n = 0; s[n]; n++) ;
    return s[n - 1] == 's' ? FT_SMS : s[n - 2] == 's' ? FT_SG : FT_GG;
}

void fs_name(u16 i, char *out, u8 max) {
    const char *s;
    u8 n = 0;
    if (demo) {
        s = demo_item(i);
        while (*s && n < max) out[n++] = *s++;
        out[n] = 0;
        return;
    }
    long_name(ent[i] & 0x1FFF, out, max);
}

u32 fs_size(u16 i) {
    u8 *e;
    if (demo) return fs_depth ? ((u32)(32 << ((i * 7 + demo_dir) & 3)) << 10) : 0;
    e = dent(ent[i] & 0x1FFF);
    return e ? *(u32 *)(e + 28) : 0;
}

const char *fs_title(void) { return titles[fs_depth]; }

void fs_enter(u16 i) {
    u8 *e;
    if (fs_depth >= FS_DEPTH - 1) return;
    fs_name(i, titles[fs_depth + 1], 16);
    if (demo) demo_dir = (u8)i;
    else {
        e = dent(ent[i] & 0x1FFF);
        if (!e) return;
        dstack[fs_depth + 1] = ent_clus(e);
    }
    fs_depth++;
    fs_list();
}

void fs_up(void) {
    if (!fs_depth) return;
    fs_depth--;
    fs_list();
}

/* ------------------------------------------------------------------ extensões de um arquivo */
static u8 extents(u32 clus, u16 nsect, u8 *tab, u8 maxfrag) {
    u8 n = 0;
    u16 run;
    u32 lba, *plba = 0;
    u16 *pcnt = 0;
    while (nsect) {
        if (bad_clus(clus)) return 0;
        lba = clus_lba(clus);
        run = nsect < spc ? nsect : spc;
        if (n && *plba + *pcnt == lba) *pcnt += run;
        else {
            if (n == maxfrag) return 0;
            plba = (u32 *)(tab + n * 6); pcnt = (u16 *)(tab + n * 6 + 4);
            *plba = lba; *pcnt = run;
            n++;
        }
        nsect -= run;
        if (nsect) clus = next_clus(clus);
    }
    return n;
}

u8 slen(const char *s);                              /* main.c */
#ifdef FULL
/* One directory entry against `name` (n letters). st: 0 no long name so far, 1 equal so far, 2 another name. Each piece of a long
   name is compared where it lies and the first difference skips the rest of that file. */
static u8 cmp_long(const u8 *e, const char *name, u8 n, u8 st) {
    u8 k = e[0] & 0x1F, j, c, i;
    if (e[0] & 0x40) st = k == (u8)((n + 12) / 13) ? 1 : 2;     /* the last piece comes first */
    if (st != 1) return st;
    i = (u8)(k - 1) * 13;
    for (j = 0; j < 13; j++, i++) {
        c = e[lfn_off[j]]; if (e[lfn_off[j] + 1] || (c && (c > 126 || c < 32))) c = '?';   /* as long_name() writes it */
        if (i >= n) return c ? 2 : 1;
        if (up(name[i]) != up(c)) return 2;
    }
    return 1;
}

static u8 cmp_short(const u8 *e, const char *name, u8 n) {      /* só nome 8.3 */
    u8 j, i = 0;
    for (j = 0; j < 11; j++) {
        if (j == 8 && e[8] != ' ' && name[i++] != '.') return 2;
        if (e[j] != ' ' && up(name[i++]) != up(e[j])) return 2;
    }
    return i == n ? 1 : 2;
}

static u8 cmp_entry(const u8 *e, const char *name, u8 n, u8 st) {      /* the new st; 3: this is the file */
    if (e[0] == 0xE5) return 0;
    if (e[11] == 0x0F) return cmp_long(e, name, n, st);
    if (!st) st = cmp_short(e, name, n);
    return st == 1 ? 3 : 0;
}

/* A second name to look for in the same pass: starting a game needs the last game's save and the new game's, and a SAVE folder
   can hold over 1,000 files. also_r: 0 not looked for, or a read failed; 1 found; 2 not in the folder. */
static const char *also;
static u32 also_clus, also_size;
static u8 also_r;

/* Looks in the folder `clus` for a file whose long name is `name` (upper and lower case count as equal). */
static u8 find_in(u32 clus, const char *name, u32 *fclus, u32 *fsize) {
    u16 ord;
    u8 *e, st = 0, j, r = 0, n = slen(name);
    u8 st2 = 0, n2 = also ? slen(also) : 0;
    if (n2) also_r = 0;
    dir_open(clus);
    for (ord = 0; ord < 0x2000; ord += 16) {            /* um setor (16 entradas) por vez */
        e = dent(ord);
        if (!e) return r;
        for (j = 0; j < 16; j++, e += 32) {
            if (!e[0]) goto end;
            if (n2 && also_r != 1) {
                st2 = cmp_entry(e, also, n2, st2);
                if (st2 == 3) { also_clus = ent_clus(e); also_size = *(u32 *)(e + 28); also_r = 1; if (r) return 1; }
            }
            if (r) continue;
            st = cmp_entry(e, name, n, st);
            if (st == 3) {
                *fclus = ent_clus(e); *fsize = *(u32 *)(e + 28); r = 1;
                if (n2 && also_r != 1) continue;
                return 1;
            }
        }
    }
end:
    if (n2 && !also_r) also_r = 2;
    return r;
}
#else                                                   /* the starter: as tested on a cartridge */
/* Looks in the folder `clus` for a file whose long name is `name` (upper and lower case count as equal). Each piece of a long name
   is compared where it lies and the first difference skips the rest of that file: a SAVE folder can hold over 1,000 files. */
static u8 *found_e;                                     /* the entry found, in SECBUF until the next read */
static u8 find_in(u32 clus, const char *name, u32 *fclus, u32 *fsize) {
    u16 ord;
    u8 *e, st = 0, k, j, c, i, n = slen(name);          /* st: 0 no long name so far, 1 equal so far, 2 another name */
    dir_open(clus);
    for (ord = 0; ord < 0x2000; ord++) {
        e = dent(ord);
        if (!e || !e[0]) break;
        if (e[0] == 0xE5) { st = 0; continue; }
        if (e[11] == 0x0F) {
            k = e[0] & 0x1F;
            if (e[0] & 0x40) st = k == (u8)((n + 12) / 13) ? 1 : 2;     /* the last piece comes first */
            if (st != 1) continue;
            i = (u8)(k - 1) * 13;
            for (j = 0; j < 13; j++, i++) {
                c = e[lfn_off[j]]; if (e[lfn_off[j] + 1]) c = '?';
                if (i >= n) { if (c) st = 2; break; }
                if (up(name[i]) != up(c)) { st = 2; break; }
            }
            continue;
        }
        if (!st) {                                      /* só nome 8.3 */
            i = 0; st = 1;
            for (j = 0; j < 11; j++) {
                if (j == 8 && e[8] != ' ' && name[i++] != '.') { st = 2; break; }
                if (e[j] != ' ' && up(name[i++]) != up(e[j])) { st = 2; break; }
            }
            if (i != n) st = 2;
        }
        if (st == 1) {
            *fclus = ent_clus(e); *fsize = *(u32 *)(e + 28); found_e = e;
            return 1;
        }
        st = 0;
    }
    return 0;
}
#endif

/* find() e save_dir() leem outro diretório com o mesmo leitor da lista: na volta, a lista precisa voltar a ler a pasta
   aberta (senão os itens passam a sair da pasta GEARMENU, depois de abrir um pacote). */
static u8 find(u32 clus, const char *name, u32 *fclus, u32 *fsize) {
    u8 r = find_in(clus, name, fclus, fsize);
    dir_open(dstack[fs_depth]);
    return r;
}

static u8 save_dir(u32 *clus) {
    u16 ord;
    u8 *e, r = 0;
    dir_open(root_clus);
    for (ord = 0; ord < 0x2000; ord++) {
        e = dent(ord);
        if (!e || !e[0]) break;
        if (e[11] != 0x0F && (e[11] & 0x10) && eq8(e, "SAVE       ")) { *clus = ent_clus(e); r = 1; break; }
    }
    dir_open(dstack[fs_depth]);
    return r;
}

/* "Jogo (USA).gg" -> "Jogo (USA).srm" em `to` (128 bytes) */
#ifdef FULL
static void srm_name(char *to, const char *game) {
#else
#define to rec_name
static void srm_name(const char *game) {
#endif
    u8 n = 0, dot = 0;
    while (game[n] && n < 120) { to[n] = game[n]; if (game[n] == '.') dot = n; n++; }
    if (!dot) dot = n;
    to[dot] = '.'; to[dot + 1] = 's'; to[dot + 2] = 'r'; to[dot + 3] = 'm'; to[dot + 4] = 0;
}
#undef to

static const char menu_name[] = "ggedxdp.gg";
static u8 is_menu(const char *s) {
    u8 i;
    for (i = 0; i < sizeof menu_name; i++) if (up(s[i]) != up(menu_name[i])) return 0;
    return 1;
}

static char game_name[128];             /* jogo escolhido */
#ifdef FULL
static const char *other;               /* game_hash() takes this name instead, unless it is 0 */
u8 fs_info_load(void);

/* The card tool marks the games that surely have no saves. For those there is nothing to look for in SAVE, a slow search. */
static u8 cant_save(const char *name) {
    u8 r;
    other = name;
    r = fs_info_load() && INFO_NOSAVE;
    other = 0;
    return r;
}
#endif

#ifdef FULL
static u8 save_tabs(u32 c, u32 size) {
    u8 n;
    if (size < 512) return 0;
    n = size >= 16384 ? 32 : (u8)(size >> 9);
    return extents(c, n, save_tab, FS_SAVEFRAGS) ? n : 0;
}

/* nº de setores do .srm do jogo (0 = não há). next: look for the chosen game's save too; its name takes the place of `game` */
static u8 save_ext2(char *game, u8 next) {
    u32 sdir, c, size;
    if (is_menu(game)) return 0;                        /* the menu has no save: skip the search, slow in a large SAVE folder */
    if (!save_dir(&sdir)) return 0;
    srm_name(rec_name, game);
    if (next) { srm_name(game, game_name); also = game; }
    next = find(sdir, rec_name, &c, &size);
    also = 0;
    return next ? save_tabs(c, size) : 0;
}
static u8 save_extents(char *game) { return save_ext2(game, 0); }
#else
static u8 save_extents(const char *game) {              /* nº de setores do .srm do jogo (0 = não há) */
    u32 sdir, c, size;
    u8 n;
    if (is_menu(game)) return 0;                        /* the menu has no save: skip the search, slow in a large SAVE folder */
    if (!save_dir(&sdir)) return 0;
    srm_name(game);
    if (!find(sdir, rec_name, &c, &size) || size < 512) return 0;
    n = size >= 16384 ? 32 : (u8)(size >> 9);
    if (!extents(c, n, save_tab, FS_SAVEFRAGS)) return 0;
    return n;
}
#endif

/* ------------------------------------------------------------------ jogo escolhido e preparo da carga */
static u32 g_dir, g_clus, g_size;       /* pasta, 1º cluster e tamanho do jogo escolhido */
static u8 g_type;

static u8 name_type(const char *n) {    /* tipo pela extensão do nome */
    u8 l = 0;
    while (n[l]) l++;
    if (l > 3 && n[l - 3] == '.' && up(n[l - 2]) == 'G' && up(n[l - 1]) == 'G') return FT_GG;
    if (l > 3 && n[l - 3] == '.' && up(n[l - 2]) == 'S' && up(n[l - 1]) == 'G') return FT_SG;
    if (l > 4 && n[l - 4] == '.' && up(n[l - 3]) == 'S' && up(n[l - 2]) == 'M' && up(n[l - 1]) == 'S') return FT_SMS;
    return FT_NONE;
}

u8 fs_pick(u16 i) {                     /* escolhe o item i da pasta atual */
    u8 *e;
    fs_cheat_mask = 0;
    g_type = fs_type(i);
    fs_name(i, game_name, 126);
    g_size = fs_size(i);
#ifdef FULL
    if (demo) demo_game = (u8)i + (demo_dir == 0 ? 0 : demo_dir == 1 ? 17 : 22);
#endif
    if (demo) return 0;
    e = dent(ent[i] & 0x1FFF);
    if (!e) return FE_READ;
    g_clus = ent_clus(e); g_dir = dstack[fs_depth];
    return 0;
}

u8 fs_game_type(void) { return g_type; }
u32 fs_game_size(void) { return g_size; }

/* Changes to make while loading, 7 bytes each. They reuse the folder's sort keys: once they are built the load goes ahead
   and does not come back to the list. */
#define CH_MAX 250
#define cht_tab key
#define ram_tab (key + CH_MAX * 7)       /* RAM codes that are on: address, value */
#define RAM_MAX 40
static u8 cheats_build(void);

/* A Game Gear has no fixed colours for the graphics modes of the SG-1000, and those games never set any, so the driver
   does it at the start (%00BBGGRR). In RAM, because the driver replaces this ROM. */
static u8 colours[16];
static void set_colours(u8 sg) {
    static const u8 tab[2][16] = {
        /* .sms: what a Master System shows in these modes (smspower.org/Development/Palette) */
        {0x00, 0x00, 0x08, 0x0C, 0x10, 0x30, 0x01, 0x3C, 0x02, 0x03, 0x05, 0x0F, 0x04, 0x33, 0x15, 0x3F},
        /* .sg: close to the SG-1000's own colours, and all of them different */
        {0x00, 0x00, 0x18, 0x1D, 0x34, 0x35, 0x16, 0x3D, 0x17, 0x2B, 0x1A, 0x2F, 0x08, 0x26, 0x2A, 0x3F}};
    u8 i;
    for (i = 0; i < 16; i++) colours[i] = tab[sg][i];
    IO_PAL = (u16)colours;
}

u8 fs_prepare(void) {
    u8 nfrag, skip, nblk;
    u16 nsect, lo, hi;
    IO_FLAGS = g_type == FT_GG ? 0 : 0x40; set_colours(g_type == FT_SG);
    if (demo) return 0;
    if (!g_size || g_size > 0x100200) return FE_BIG;
    nsect = (u16)((g_size + 511) >> 9);
    skip = nsect & 1;                                   /* cabeçalho de copiadora de 512 bytes */
    nfrag = extents(g_clus, nsect, frag_tab, FS_FRAGS);
    if (!nfrag) return FE_FRAG;
    nsect -= skip;
    if (!nsect) return FE_BIG;
    /* mapper Codemasters: soma em 0x7FE6, complemento em 0x7FE8 e 0x7FEA-EF zerados (como o sistema original confere) */
    if (nsect >= 64 && *(u16 *)(frag_tab + 4) >= 64 + skip) {
        if (rd(*(u32 *)frag_tab + 63 + skip)) return FE_READ;
        lo = *(u16 *)(SECBUF + 0x1E6); hi = *(u16 *)(SECBUF + 0x1E8);
        if (lo && (u16)(lo + hi) == 0 && !(SECBUF[0x1EA] | SECBUF[0x1EB] | SECBUF[0x1EC] | SECBUF[0x1ED] | SECBUF[0x1EE] | SECBUF[0x1EF]))
            IO_FLAGS |= 0x08;
    }
    IO_SKIP = skip;
    IO_NCHT = cheats_build();                           /* antes do resto: usa SECBUF */
    IO_CHT = (u16)cht_tab;
    IO_NFRAG = nfrag; IO_NSECT = nsect; IO_SKIP = skip;
    IO_FRAGS = (u16)frag_tab;
#ifdef FULL
    IO_SVN = also_r == 1 ? save_tabs(also_clus, also_size) : also_r == 2 ? 0 : save_extents(game_name);
    also_r = 0;
#else
    IO_SVN = save_extents(game_name);
#endif
    IO_SVFR = (u16)save_tab;
    IO_NAME = (u16)game_name;
    nblk = (u8)((nsect + 127) >> 7);
    IO_STEP = (u16)(18 * 256) / (nblk + (nsect >> 5) + 1);
    return 0;
}

const char *fs_game_name(void) { return game_name; }

/* devolve a FRAM (save do jogo que estava na flash) ao seu SAVE/<nome>.srm. 0 = gravado */
#ifdef FULL
static u8 save_back(u8 next) {                          /* next: the chosen game is about to start, so look for its save too */
#else
#define save_ext2(g, n) save_extents(g)
u8 fs_save_backup(void) {
#endif
    static u8 sig[3];
    static char prev[128];
    u8 n, s, f = 0, q, i;
    const u8 *p;
    u32 lba;
    u16 left = 0;
#ifdef FULL
    also_r = 0;
#endif
    if (demo) return 1;
    fram(FRAM_P1, 0x8200, (u16)sig, 3);
    if (sig[1] != 0x55 || sig[2] != 0xAA) return 1;
    fram(FRAM_P1, 0x8000, (u16)prev, 127);
    prev[127] = 0;
    if (!prev[0]) return 1;
#ifdef FULL
    if (cant_save(prev)) return 2;
#endif
    n = save_ext2(prev, next);                          /* daqui em diante `prev` serve de rascunho */
    if (!n) return 2;
    lba = 0;
    for (s = 0; s < n; s++) {
        if (!left) { lba = *(u32 *)(save_tab + f * 6); left = *(u16 *)(save_tab + f * 6 + 4); f++; }
        if (rd(lba)) return 3;
        for (q = 0; q < 4; q++) {                       /* compara com o que já está no cartão, 128 bytes por vez */
            fram(FRAM_P0, 0x8000 + ((u16)s << 9) + ((u16)q << 7), (u16)prev, 128);
            p = SECBUF + ((u16)q << 7);
            for (i = 0; i < 128 && p[i] == (u8)prev[i]; i++) ;
            if (i < 128) break;
        }
        if (q < 4) {                                    /* mudou: só então grava (a maioria das cargas não grava nada) */
            cur_lba = 0xFFFFFFFF; d_si = 0xFFFF;
            fram(FRAM_P0, 0x8000 + ((u16)s << 9), (u16)SECBUF, 512);
            IO_LBA = lba;
            drv_call(DRV_SDWRITE);
            if (IO_STAT) return 3;
        }
        lba++; left--;
    }
    return 0;
}

#ifdef FULL
u8 fs_save_backup(void) { return save_back(0); }
u8 fs_save_next(void) {                                 /* the same, just before fs_prepare() */
    u8 no = cant_save(game_name), r = save_back(!no);
    if (no) also_r = 2;
    return r;
}
#endif

/* registro do "jogo na flash" (FRAM pág. 1): cria vazio se a fita ainda não tiver um */
void fs_record_init(void) {
    static u8 r[3];
    if (demo) return;
    fram(FRAM_P1, 0x8200, (u16)r, 3);
    if (r[1] == 0x55 && r[2] == 0xAA) return;
    r[0] = 0;
    fram(FRAM_P1, (u16)r, 0x8000, 1);
    r[1] = 0x55; r[2] = 0xAA;
    fram(FRAM_P1, (u16)r, 0x8200, 3);
}

/* dispara o jogo que já está gravado na flash (só faz sentido quando o menu roda como sistema). Volta só se não houver. */
#if !defined FULL && !defined CHECK
static u8 front_is_menu(void);
#endif
u8 fs_resume(void) {
    static u8 r[3], n[1];
    if (demo) return 1;
    fram(FRAM_P1, 0x8200, (u16)r, 3);
    fram(FRAM_P1, 0x8000, (u16)n, 1);
    if (r[1] != 0x55 || r[2] != 0xAA || !n[0]) return 1;
#if !defined FULL && !defined CHECK
    if (front_is_menu()) return 1;
#endif
    IO_FLAGS = r[0] & 0x48; set_colours(0);
    drv_call(DRV_GO);
    return 1;
}

u8 fs_info(u8 what) { return what ? spc : (IO_CARD & 0x40) != 0; }

/* ------------------------------------------------------------------ recentes e favoritos
   FRAM pág. 1: "GML2" em 0xB000 + atalhos de 126 bytes (cluster da pasta + nome). 0-7 recentes, 8-29 favoritos.
   Os 16 primeiros ficam em 0xB008 (como na versão "GML1"); os outros 14 em 0xB900, depois dos ajustes. */
#define SL_BASE 0xB008
#define SL_BASE2 0xB900
#define SL_SIZE 126
static u8 slot[128];                                   /* atalho (126 bytes) + nº de partidas nos mais jogados */

static void slot_io(u8 i, u8 wr) {
    u16 a = i < 16 ? SL_BASE + (u16)i * SL_SIZE : SL_BASE2 + (u16)(i - 16) * SL_SIZE;
    if (wr) fram(FRAM_P1, (u16)slot, a, SL_SIZE);
    else fram(FRAM_P1, a, (u16)slot, SL_SIZE);
}

void fs_lists_init(void) {
    static u8 m[4];
    u8 i, n;
    if (demo) return;
    fram(FRAM_P1, 0xB000, (u16)m, 4);
    if (m[0] == 'G' && m[1] == 'M' && m[2] == 'L' && m[3] == '2') return;
    i = (m[0] == 'G' && m[1] == 'M' && m[2] == 'L' && m[3] == '1') ? 16 : 0;       /* vindo da "GML1": mantém os 16 antigos */
    for (n = 0; n < SL_SIZE; n++) slot[n] = 0;
    for (; i < FS_SLOTS; i++) slot_io(i, 1);
    m[0] = 'G'; m[1] = 'M'; m[2] = 'L'; m[3] = '2';
    fram(FRAM_P1, (u16)m, 0xB000, 4);
}

static u8 slot_is_game(void) {                          /* o atalho carregado é o jogo escolhido? */
    u8 i;
    if (*(u32 *)slot != g_dir || !slot[4]) return 0;
    for (i = 0; game_name[i] && game_name[i] == (char)slot[4 + i]; i++) ;
    return !game_name[i] && !slot[4 + i];
}

static void slot_from_game(void) {
    u8 i;
    *(u32 *)slot = g_dir;
    for (i = 0; i < SL_SIZE - 5 && game_name[i]; i++) slot[4 + i] = game_name[i];
    slot[4 + i] = 0;
}

u8 fs_slot_name(u8 i, char *out, u8 max) {              /* nome do atalho i; 0 = vazio */
    u8 n;
    if (demo) return 0;
    slot_io(i, 0);
    if (!slot[4] || *(u32 *)slot < 2) return 0;
    for (n = 0; n < max && slot[4 + n]; n++) out[n] = slot[4 + n];
    out[n] = 0;
    return 1;
}

static u8 pick_slot(void) {                             /* escolhe o jogo do atalho em slot[]; 0 = achou no cartão */
    u8 n;
    fs_cheat_mask = 0;
    if (!slot[4] || *(u32 *)slot < 2) return 1;
    g_dir = *(u32 *)slot;
    for (n = 0; n < 126 && slot[4 + n]; n++) game_name[n] = slot[4 + n];
    game_name[n] = 0;
    g_type = name_type(game_name);
    if (g_type == FT_NONE || !find(g_dir, game_name, &g_clus, &g_size)) return 1;
    return 0;
}

#ifndef FULL
static u8 mark[20];
u8 fs_pick_menu(void) {                                 /* chooses /ggedxdp.gg, the full menu; 0 = it is on the card */
    u8 n;
    fs_cheat_mask = 0;
    for (n = 0; n < sizeof menu_name; n++) game_name[n] = menu_name[n];
    g_dir = root_clus; g_type = FT_GG;
    if (!find(root_clus, game_name, &g_clus, &g_size)) return 1;
    for (n = 0; n < 12; n++) mark[4 + n] = found_e[20 + n];     /* first cluster, date and time of the change, size */
    return 0;
}

#ifndef CHECK
/* The full menu is kept in the last 64 KB of the game area, so that it doesn't have to be loaded at every start. The last 32 bytes
   there, free in the file, get a mark: "GGR1", the file's directory entry, its checksum, and a sum of samples of the copy, which
   finds a copy that a large game or a power cut erased in part. */
#define SLOT2 (*(volatile u8 *)0xFFFF)
#define MARK_AT ((const u8 *)0xBFE0)
void mark_write(void);                                  /* os/resident.s */
u8 front_write(void);

static void mark_put(u8 on) {
    u8 i;
    u8 *d = SECBUF + 256;
    cur_lba = 0xFFFFFFFF; d_si = 0xFFFF;
    for (i = 0; i < 32; i++) d[i] = !on ? 0 : i < sizeof mark ? mark[i] : 0xFF;
    mark_write();
}

static void samples(void) {
    const u8 *p;
    u16 s = 0;
    u8 pg;
    for (pg = MENU_PAGE; pg < MENU_PAGE + 4; pg++) {
        SLOT2 = pg;
        for (p = (const u8 *)0x8000; p != MARK_AT; p += 32) s = (s << 1 | s >> 15) + *p;
    }
    *(u16 *)(mark + 18) = s;
}

u8 fs_kept_menu(void) {                                 /* 0 = the kept copy is this file, 1 = it must be written, 2 = a menu that can't be kept */
    u8 i;
    if (g_size != 0x10000 || !extents(g_clus, 128, frag_tab, FS_FRAGS) || *(u16 *)(frag_tab + 4) < 64 || rd(*(u32 *)frag_tab + 63)) return 2;
    for (i = 0; i < 4; i++) if ((mark[i] = SECBUF[0x1D0 + i]) != (u8)"GGR1"[i]) return 2;
    *(u16 *)(mark + 16) = *(u16 *)(SECBUF + 0x1FA);
    samples();                                          /* leaves page 63 in slot 2 */
    for (i = 0; i < sizeof mark; i++) if (MARK_AT[i] != mark[i]) return 1;
    return 0;
}

u8 fs_front(void) {                                     /* slot 0 can only show page 0, so the menu's first 16 KB go there. 0 = they are there */
    cur_lba = 0xFFFFFFFF; d_si = 0xFFFF;
    return front_write();
}

static u8 front_is_menu(void) {                         /* 1 = page 0 holds the menu's first part, not a game's */
    const u8 *p;
    u8 v;
    SLOT2 = MENU_PAGE + 3;
    for (v = 0; v < 4; v++) if (MARK_AT[v] != (u8)"GGR1"[v]) return 0;      /* no kept menu */
    for (p = (const u8 *)0x8001; p < (const u8 *)0xC000; p += 61) { SLOT2 = 0; v = *p; SLOT2 = MENU_PAGE; if (v != *p) return 0; }
    return 1;
}

void fs_keep_menu(void) {                               /* after fs_prepare(). The save memory is not touched. */
    mark_put(0);                                        /* first of all the old mark goes, so that a power cut can't leave a bad copy */
    IO_TGT = MENU_PAGE;
    drv_call(DRV_LOAD);                                 /* comes back only if the copy is right */
    samples();
    mark_put(1);
}
#endif

u8 fs_save_waiting(void) {                              /* 1 = the save memory is not empty */
    u16 a;
    u8 i;
    for (a = 0x8000; a != 0xC000; a += 128) {
        fram(FRAM_P0, a, (u16)slot, 128);
        for (i = 0; i < 128; i++) if (slot[i]) return 1;
    }
    return 0;
}
#endif

u8 fs_pick_slot(u8 i) {                                 /* escolhe o jogo do atalho i; 0 = achou no cartão */
    if (demo) return 1;
    slot_io(i, 0);
    return pick_slot();
}

void fs_recent_push(void) {                             /* o jogo escolhido vai para o topo dos recentes */
    u8 d, i;
    if (demo) return;
    for (d = 0; d < 7; d++) { slot_io(d, 0); if (slot_is_game()) break; }
    for (i = d; i; i--) { slot_io(i - 1, 0); slot_io(i, 1); }
    slot_from_game();
    slot_io(0, 1);
}

static u8 fav_find(void) {                              /* atalho de favorito do jogo escolhido, ou 0xFF */
    u8 i;
    for (i = 8; i < FS_SLOTS; i++) { slot_io(i, 0); if (slot_is_game()) return i; }
    return 0xFF;
}

u8 fs_fav_is(void) { return !demo && fav_find() != 0xFF; }

u8 fs_fav_toggle(void) {                                /* devolve 1 se passou a ser favorito, 2 se a lista está cheia */
    u8 i = demo ? 0 : fav_find();
    if (demo) return 0;
    if (i != 0xFF) { slot[4] = 0; slot_io(i, 1); return 0; }
    for (i = 8; i < FS_SLOTS; i++) { slot_io(i, 0); if (!slot[4]) break; }
    if (i == FS_SLOTS) return 2;
    slot_from_game();
    slot_io(i, 1);
    return 1;
}

#ifdef FULL
/* ------------------------------------------------------------------ mais jogados
   FRAM pág. 1: "GMP1" em 0x8FFC e 24 registros de 128 bytes a partir de 0x9000: atalho (126 bytes) + nº de partidas.
   O sistema original só grava 0x8000-0x8202 desta página (conferido no simulador). */
#define MP_BASE 0x9000
#define MP_N 24
#define MP_COUNT (*(u16 *)(slot + 126))

static void mp_io(u8 i, u8 wr) {
    u16 a = MP_BASE + ((u16)i << 7);
    if (wr) fram(FRAM_P1, (u16)slot, a, 128);
    else fram(FRAM_P1, a, (u16)slot, 128);
}

void fs_play_init(void) {
    static u8 m[4];
    u8 i;
    if (demo) return;
    fram(FRAM_P1, 0x8FFC, (u16)m, 4);
    if (m[0] == 'G' && m[1] == 'M' && m[2] == 'P' && m[3] == '1') return;
    for (i = 0; i < 128; i++) slot[i] = 0;
    for (i = 0; i < MP_N; i++) mp_io(i, 1);
    m[0] = 'G'; m[1] = 'M'; m[2] = 'P'; m[3] = '1';
    fram(FRAM_P1, (u16)m, 0x8FFC, 4);
}

void fs_play_count(void) {                              /* mais uma partida do jogo escolhido */
    u8 i, low = 0;
    u16 lc = 0xFFFF, c;
    if (demo) return;
    for (i = 0; i < MP_N; i++) {
        mp_io(i, 0);
        if (slot_is_game()) { MP_COUNT++; mp_io(i, 1); return; }
        c = slot[4] ? MP_COUNT : 0;
        if (c < lc) { lc = c; low = i; }
    }
    slot_from_game(); MP_COUNT = 1;                     /* tabela cheia: sai o menos jogado */
    mp_io(low, 1);
}

u8 fs_top(u8 *idx) {                                    /* registros com partidas, do mais jogado ao menos; devolve quantos */
    static __at(0xC0D0) u16 cnt[MP_N];            /* 48 bytes, até 0xC0FF */
    u8 i, j, n = 0;
    if (demo) return 0;
    for (i = 0; i < MP_N; i++) {
        mp_io(i, 0);
        if (!slot[4] || !MP_COUNT) continue;
        for (j = n; j && cnt[j - 1] < MP_COUNT; j--) { cnt[j] = cnt[j - 1]; idx[j] = idx[j - 1]; }
        cnt[j] = MP_COUNT; idx[j] = i; n++;
    }
    return n;
}

u16 fs_top_name(u8 rec, char *out, u8 max) {            /* nome do registro e nº de partidas */
    u8 n;
    mp_io(rec, 0);
    for (n = 0; n < max && slot[4 + n]; n++) out[n] = slot[4 + n];
    out[n] = 0;
    return MP_COUNT;
}

u8 fs_pick_top(u8 rec) { if (demo) return 1; mp_io(rec, 0); return pick_slot(); }

u16 fs_play_get(void) {                                 /* partidas do jogo escolhido */
    u8 i;
    if (demo) return 0;
    for (i = 0; i < MP_N; i++) { mp_io(i, 0); if (slot_is_game()) return MP_COUNT; }
    return 0;
}
#endif

/* ------------------------------------------------------------------ pacotes (capas e cheats)
   Arquivos em GEARMENU/ feitos por tools/cartao.py. Setor 0: marca de 4 letras, versão 1, nº de itens (offset 8).
   Depois os hashes dos jogos em ordem (djb2 do nome sem extensão, em minúsculas) e, por fim, um registro por jogo. */
#define COVER_TILE 320
#define PK_COVERS 0
#define PK_CHEATS 1
#define PK_INFO 2
#define PK_THEMES 3
#define PK_SHOTS 4
#define PK_COLLS 5
#define PK_SAVES 6
#define PK_DESC 7
#define PK_N 8
#define PK_FRAGS 6                                      /* extensões por pacote (o cartao.py os grava inteiros de uma vez) */
static u8 pack_tab[PK_N][PK_FRAGS * 6];
static u8 pack_state[PK_N];                             /* 0 = ainda não procurou, 1 = há pacote, 2 = não há */
static u16 pack_count[PK_N];
static const char *const pack_file[PK_N] = {"covers.gmc", "cheats.gmc", "info.gmc", "themes.gmc", "shots.gmc", "colls.gmc", "saves.gmc", "desc.gmc"};
static const u8 pack_sig[PK_N][2] = {{'V', 2}, {'H', 3}, {'I', 1}, {'T', 1}, {'P', 1}, {'L', 1}, {'S', 1}, {'D', 1}};      /* 4ª letra e versão */

static u32 pack_lba(u8 k, u16 sec) {
    u8 *p = pack_tab[k];
    while (sec >= *(u16 *)(p + 4)) { sec -= *(u16 *)(p + 4); p += 6; }
    return *(u32 *)p + sec;
}

static void pack_open(u8 k) {
    u32 d, c, size;
    pack_state[k] = 2;
    if (!find(root_clus, "GEARMENU", &d, &size)) return;
    if (!find(d, pack_file[k], &c, &size) || size < 1024 || size > 0x1000000) return;
    if (!extents(c, (u16)(size >> 9), pack_tab[k], PK_FRAGS)) return;
    if (rd(pack_lba(k, 0))) return;
    if (SECBUF[0] != 'G' || SECBUF[1] != 'M' || SECBUF[2] != 'C' || SECBUF[3] != pack_sig[k][0] || SECBUF[4] != pack_sig[k][1]) return;
    pack_count[k] = *(u16 *)(SECBUF + 8);
    if (pack_count[k] || k == PK_COLLS) pack_state[k] = 1;     /* coleções: pode ter só a lista de todos os jogos */
}

u8 fs_has_covers(void) {
    if (demo) return 0;
    if (!pack_state[PK_COVERS]) pack_open(PK_COVERS);
    return pack_state[PK_COVERS] == 1;
}

/* temas feitos pelo usuário (GEARMENU/themes.gmc, compilado de themes.txt pelo tools/cartao.py):
   setor 1 = até 8 registros de 44 bytes: nome (12) + as 16 cores, no formato de themes[] */
u8 fs_themes(void) {
    if (demo) return 0;
    if (!pack_state[PK_THEMES]) pack_open(PK_THEMES);
    if (pack_state[PK_THEMES] != 1) return 0;
    return pack_count[PK_THEMES] > 8 ? 8 : (u8)pack_count[PK_THEMES];
}

u8 fs_theme_load(u8 i, u8 *out) {                       /* copia o registro (44 bytes) do tema i; 1 = ok */
    const u8 *p;
    u8 n;
    if (i >= fs_themes() || rd(pack_lba(PK_THEMES, 1))) return 0;
    p = SECBUF + (u16)i * 44;
    for (n = 0; n < 44; n++) out[n] = p[n];
    return 1;
}

static u32 game_hash(void) {                            /* djb2 of the file name in lower case, with its extension: a .gg and a .sms may share a name */
    u32 h = 5381;
    u8 c, l = 0, s;
    const char *g = game_name;
#ifdef FULL
    if (other) g = other;
#endif
    while (g[l]) l++;
    for (c = 0; c < l; c++) { s = g[c]; if (s >= 'A' && s <= 'Z') s += 32; h = ((h << 5) + h) + s; }
    return h;
}

/* setor do registro do jogo escolhido no pacote k (registros de `per` setores); 0 = não há */
static u16 pack_find(u8 k, u8 per) {
    u32 h;
    u16 i, j, n, nidx;
    const u8 *p;
    if (demo) return 0;
    if (!pack_state[k]) pack_open(k);
    if (pack_state[k] != 1) return 0;
    h = game_hash();
    nidx = (pack_count[k] + 127) >> 7;
    for (i = 0; i < nidx; i++) {
        if (rd(pack_lba(k, 1 + i))) return 0;
        n = pack_count[k] - (i << 7); if (n > 128) n = 128;
        p = SECBUF;
        for (j = 0; j < n; j++, p += 4)
            if (*(u32 *)p == h) return 1 + nidx + ((i << 7) + j) * per;
    }
    return 0;
}

/* capa do jogo escolhido para a VRAM: 63 tiles (7x9) a partir do 320 e 12 cores nas posições 4-15 da paleta 1
   (as 4 primeiras continuam sendo as das barras, então capa e barras convivem na mesma tela). 1 = há capa */
u8 fs_cover(void) {
    u16 i, n = pack_find(PK_COVERS, 4);
    u8 c, s;
    const u8 *p;
    if (!n) return 0;
    for (s = 0; s < 4; s++) {
        if (rd(pack_lba(PK_COVERS, n + s))) return 0;
        p = SECBUF; i = 512;
        if (!s) {
            vdp_seek(0xC028);
            for (c = 0; c < 12; c++) { vdp_w2(*(u16 *)p); p += 2; }
            p += 8;
            vdp_seek(0x4000 + COVER_TILE * 32);
            i -= 32;
        }
        while (i--) VDP_DATA = *p++;
    }
    return 1;
}

#ifdef FULL
/* fotos (GEARMENU/shots.gmc): 16 setores por jogo, 2 imagens de 8 setores (0 = tela de título, 1 = em jogo).
   Cada imagem: 12 cores, byte 24 = há imagem, e a partir do byte 32 os 120 tiles (12x10, 96x80 pixels). Vão para os
   tiles 320 em diante (os da capa; acabam em 0x37E0, antes do mapa da tela) e para as cores 4-15 da paleta 1. */
u8 fs_has_shots(void) { return pack_find(PK_SHOTS, 16) != 0; }

u8 fs_shot(u8 i) {
    u16 k, n = pack_find(PK_SHOTS, 16);
    u8 c, s;
    const u8 *p;
    if (!n) return 0;
    n += (u16)i << 3;
    for (s = 0; s < 8; s++) {
        if (rd(pack_lba(PK_SHOTS, n + s))) return 0;
        p = SECBUF; k = 512;
        if (!s) {
            if (!SECBUF[24]) return 0;
            vdp_seek(0xC028);
            for (c = 0; c < 12; c++) { vdp_w2(*(u16 *)p); p += 2; }
            p += 8;
            vdp_seek(0x4000 + COVER_TILE * 32);
            k -= 32;
        }
        while (k--) VDP_DATA = *p++;
    }
    return 1;
}

/* ------------------------------------------------------------------ coleções (GEARMENU/colls.gmc)
   Setor 0: marca, nº de coleções (8), nº de jogos (10). Setores 1 em diante: coleções de 32 bytes, 16 por setor
   (nome 22, tipo, -, nº de jogos, 1º registro). Depois, registros de 128 bytes (caminho "Pasta/Jogo.gg"), 4 por setor:
   primeiro todos os jogos do cartão (para o aleatório), depois os de cada coleção. */
static u16 cl_games, seed;

u16 fs_colls(void) {
    if (demo) return 0;
    if (!pack_state[PK_COLLS]) { pack_open(PK_COLLS); if (pack_state[PK_COLLS] == 1) cl_games = *(u16 *)(SECBUF + 10); }
    return pack_state[PK_COLLS] == 1 ? pack_count[PK_COLLS] : 0;
}

const u8 *fs_coll(u16 i) {                              /* registro da coleção i (fica em SECBUF) */
    if (rd(pack_lba(PK_COLLS, 1 + (i >> 4)))) return 0;
    return SECBUF + ((i & 15) << 5);
}

static const char *entry(u16 e) {
    if (rd(pack_lba(PK_COLLS, 1 + ((pack_count[PK_COLLS] + 15) >> 4) + (e >> 2)))) return 0;
    return (const char *)SECBUF + ((e & 3) << 7);
}

void fs_entry_name(u16 e, char *out, u8 max) {          /* nome do arquivo do registro e, sem a pasta */
    const char *p = entry(e), *s;
    u8 n = 0;
    if (p) {
        for (s = p; *p; p++) if (*p == '/') s = p + 1;
        while (*s && n < max) out[n++] = *s++;
    }
    out[n] = 0;
}

u8 fs_pick_entry(u16 e) {                               /* escolhe o jogo do registro e; 0 = achou no cartão */
    const char *p = entry(e);
    char *q = rec_name;
    u32 d = root_clus, c, size;
    u8 i;
    fs_cheat_mask = 0;
    if (!p) return 1;
    for (i = 0; i < 127 && p[i]; i++) rec_name[i] = p[i];     /* cópia: find() usa o mesmo buffer de setor */
    rec_name[i] = 0;
    for (;;) {                                          /* uma pasta por vez, a partir da raiz */
        for (i = 0; q[i] && q[i] != '/'; i++) ;
        if (!q[i]) break;
        q[i] = 0;
        if (!find(d, q, &c, &size)) return 1;
        d = c; q += i + 1;
    }
    for (i = 0; q[i] && i < 126; i++) game_name[i] = q[i];
    game_name[i] = 0;
    g_dir = d;
    g_type = name_type(game_name);
    if (g_type == FT_NONE || !find(d, game_name, &g_clus, &g_size)) return 1;
    return 0;
}

u16 fs_all_games(void) { return fs_colls() ? cl_games : 0; }

/* descrição (GEARMENU/desc.gmc): 4 setores por jogo, 25 linhas de 20 letras por setor (já quebradas no computador);
   o nº de linhas fica nos bytes 500-501 do 1º setor */
static u16 ds_rec;
u16 fs_desc(void) {
    ds_rec = pack_find(PK_DESC, 4);
    if (!ds_rec || rd(pack_lba(PK_DESC, ds_rec))) return 0;
    return *(u16 *)(SECBUF + 500);
}

const char *fs_desc_line(u16 i) {
    if (rd(pack_lba(PK_DESC, ds_rec + i / 25))) return "";
    return (const char *)SECBUF + (i % 25) * 20;
}

u8 fs_random(void) {                                    /* um jogo qualquer do cartão; 0 = achou */
    u8 t;
    if (!fs_colls() || !cl_games) return 1;
    for (t = 0; t < 4; t++) {                           /* registro de um arquivo que saiu do cartão: tenta outro */
        seed = seed * 25173 + 13849 + frame;
        if (!fs_pick_entry(seed % cl_games)) return 0;
    }
    return 1;
}

/* ------------------------------------------------------------------ cópias de save (GEARMENU/saves.gmc)
   Setor 0: marca e nº de vagas (8). Cada vaga ocupa 33 setores a partir do 1: cabeçalho (usada, hash do jogo, nº da
   cópia, nº de setores, nome a partir do byte 8) e os 32 setores do .srm. O console só regrava setores de arquivos que
   já existem: quem cria o saves.gmc é o tools/cartao.py. */
#define SV_SPAN 33
static u8 cp_free;

static u8 sd_put(u32 lba) { IO_LBA = lba; drv_call(DRV_SDWRITE); return IO_STAT; }
static u32 sv_lba(u8 v, u8 s) { return pack_lba(PK_SAVES, 1 + (u16)v * SV_SPAN + s); }

u8 fs_copies_ok(void) {
    if (demo) return 0;
    if (!pack_state[PK_SAVES]) pack_open(PK_SAVES);
    return pack_state[PK_SAVES] == 1;
}

u8 fs_copies(u8 *vg, u16 *seq) {                        /* cópias do jogo escolhido, da mais nova para a mais velha (até 8) */
    u32 h;
    u8 v, n = 0, j;
    u16 sq;
    cp_free = 0xFF;
    if (!fs_copies_ok()) return 0;
    h = game_hash();
    for (v = 0; v < pack_count[PK_SAVES] && v < 250; v++) {
        if (rd(sv_lba(v, 0))) break;
        if (!SECBUF[0]) { if (cp_free == 0xFF) cp_free = v; continue; }
        if (*(u32 *)(SECBUF + 1) != h || n == 8) continue;
        sq = *(u16 *)(SECBUF + 5);
        for (j = n; j && seq[j - 1] < sq; j--) { seq[j] = seq[j - 1]; vg[j] = vg[j - 1]; }
        seq[j] = sq; vg[j] = v; n++;
    }
    return n;
}

static u8 rec_is_game(void) {                           /* o jogo escolhido é o que está na flash (save dele na FRAM)? */
    u8 i;
    fram(FRAM_P1, 0x8000, (u16)rec_name, 127);
    rec_name[127] = 0;
    for (i = 0; game_name[i] && game_name[i] == rec_name[i]; i++) ;
    return !game_name[i] && !rec_name[i];
}

/* 0 = cópia feita, 1 = sem vaga, 2 = jogo sem .srm, 3 = erro no cartão */
u8 fs_copy_store(u16 seq) {
    u8 n, s, f = 0, i;
    u32 lba = 0;
    u16 left = 0;
    if (cp_free == 0xFF) return 1;
    if (fs_save_backup() == 3) return 3;                /* o que está na FRAM vai antes para o .srm */
    n = save_extents(game_name);
    if (!n) return 2;
    for (s = 0; s < n; s++) {
        if (!left) { lba = *(u32 *)(save_tab + f * 6); left = *(u16 *)(save_tab + f * 6 + 4); f++; }
        if (rd(lba) || sd_put(sv_lba(cp_free, 1 + s))) return 3;
        lba++; left--;
    }
    cur_lba = 0xFFFFFFFF; d_si = 0xFFFF;
    for (s = 0; s < 128; s++) ((u32 *)SECBUF)[s] = 0;
    SECBUF[0] = 1; *(u32 *)(SECBUF + 1) = game_hash(); *(u16 *)(SECBUF + 5) = seq; SECBUF[7] = n;
    for (i = 0; i < 127 && game_name[i]; i++) SECBUF[8 + i] = game_name[i];
    return sd_put(sv_lba(cp_free, 0)) ? 3 : 0;
}

/* a cópia da vaga v volta para o .srm e, se o jogo é o que está na flash, também para a FRAM. 0 = ok */
u8 fs_copy_restore(u8 v) {
    u8 n, s, f = 0, inflash = rec_is_game();
    u32 lba = 0;
    u16 left = 0;
    n = save_extents(game_name);
    if (!n) return 2;
    for (s = 0; s < n; s++) {
        if (!left) { lba = *(u32 *)(save_tab + f * 6); left = *(u16 *)(save_tab + f * 6 + 4); f++; }
        if (rd(sv_lba(v, 1 + s)) || sd_put(lba)) return 3;
        if (inflash) fram(FRAM_P0, (u16)SECBUF, 0x8000 + ((u16)s << 9), 512);
        lba++; left--;
    }
    return 0;
}

u8 fs_copy_delete(u8 v) {
    u16 i;
    cur_lba = 0xFFFFFFFF; d_si = 0xFFFF;
    for (i = 0; i < 128; i++) ((u32 *)SECBUF)[i] = 0;
    return sd_put(sv_lba(v, 0));
}
#endif

/* informações do jogo escolhido (ano, jogadores, gênero, desenvolvedora, publicadora, região): o registro fica em SECBUF */
u8 fs_info_load(void) {
    u16 n = pack_find(PK_INFO, 1);
    return n && !rd(pack_lba(PK_INFO, n));
}

/* ------------------------------------------------------------------ cheats
   Registro de 4 setores por jogo, até 8 cheats por setor: [nº de cheats (no 1º setor)] e cheats de 62 bytes: nome (21),
   nº de códigos, 8 códigos de 5 bytes (endereço, valor, comparar, usa comparar). Cada código vira correções de ROM. */
u32 fs_cheat_mask;                                      /* cheats that are on (bit i = cheat i) */
u8 fs_cheat_lost;
static u16 ch_rec;                                      /* 1º setor do registro do jogo escolhido no pacote */

u8 fs_cheats(void) {                                    /* nº de cheats do jogo escolhido */
#ifdef FULL
    if (demo) {
        for (ch_rec = 0; *demo_cheat((u8)ch_rec); ch_rec++) ;
        return (u8)ch_rec;
    }
#endif
    ch_rec = pack_find(PK_CHEATS, 4);
    if (!ch_rec || rd(pack_lba(PK_CHEATS, ch_rec))) return 0;
    return SECBUF[0] > MAX_CHEATS ? MAX_CHEATS : SECBUF[0];
}

const char *fs_cheat_name(u8 i) {                       /* cheat i (nome, nº de códigos, códigos), no buffer de setor */
#ifdef FULL
    if (demo) return demo_cheat(i);
#endif
    if (rd(pack_lba(PK_CHEATS, ch_rec + (i >> 3)))) return "";
    return (const char *)(SECBUF + 1 + (u16)(i & 7) * 62);
}

/* Cheats ligados ficam lembrados por jogo na FRAM pág. 1: "GMK3" em 0xB808 e, de 0xB810 a 0xB8FF, 30 registros de
   8 bytes (hash do nome, máscara). Tabela cheia: o jogo novo ocupa a posição hash % 30. */
#define CK_BASE 0xB810
#define CK_N 30
static u8 ck_free;                                      /* 1ª posição vazia vista por ck_find */

static u8 ck_find(u32 h) {                              /* posição do jogo na tabela (registro fica em slot), ou 0xFF */
    u8 i;
    ck_free = 0xFF;
    for (i = 0; i < CK_N; i++) {
        fram(FRAM_P1, CK_BASE + ((u16)i << 3), (u16)slot, 8);
        if (*(u32 *)(slot + 4) && *(u32 *)slot == h) return i;
        if (!*(u32 *)(slot + 4) && ck_free == 0xFF) ck_free = i;
    }
    return 0xFF;
}

void fs_cheat_init(void) {
    static u8 m[4];
    u8 i;
    if (demo) return;
    fram(FRAM_P1, 0xB808, (u16)m, 4);
    if (m[0] == 'G' && m[1] == 'M' && m[2] == 'K' && m[3] == '3') return;
    for (i = 0; i < 120; i++) slot[i] = 0;
    fram(FRAM_P1, (u16)slot, CK_BASE, 120); fram(FRAM_P1, (u16)slot, CK_BASE + 120, 120);
    m[0] = 'G'; m[1] = 'M'; m[2] = 'K'; m[3] = '3';
    fram(FRAM_P1, (u16)m, 0xB808, 4);
}

void fs_cheat_recall(void) {                            /* máscara guardada para o jogo escolhido */
    fs_cheat_mask = 0;
#ifdef FULL
    if (demo) { fs_cheat_mask = slot[demo_game]; return; }                         /* demo: kept until the console is turned off */
#endif
    if (!demo && ck_find(game_hash()) != 0xFF) fs_cheat_mask = *(u32 *)(slot + 4);
}

void fs_cheat_store(void) {                             /* guarda (ou apaga, se zerou) a máscara do jogo escolhido */
    u32 h;
    u8 i;
#ifdef FULL
    if (demo) slot[demo_game] = (u8)fs_cheat_mask;
#endif
    if (demo) return;
    h = game_hash();
    i = ck_find(h);
    if (i == 0xFF) {
        if (!fs_cheat_mask) return;
        i = ck_free != 0xFF ? ck_free : (u8)(h % CK_N);
    }
    *(u32 *)slot = h; *(u32 *)(slot + 4) = fs_cheat_mask;
    fram(FRAM_P1, (u16)slot, CK_BASE + ((u16)i << 3), 8);
}

/* ---- RAM codes. The PC tool found room in the game's first bank for a routine that the interrupt at 0x38 runs every frame
   (gamegear/tools/ramhook.py); its 15 bytes sit after the cheats in the record's first sector. */
#define HOOK_AT 497
static u8 hook[15];                                     /* offset (2), room, nº of replaced bytes, address to go on at, replaced bytes (8), check (2) */
static u8 ck;                                           /* rows in cht_tab */

static u8 *game_byte(u16 off) {                         /* byte of the game's file, in SECBUF; 0 = read error */
    u16 s = (off >> 9) + IO_SKIP;
    const u8 *p = frag_tab;
    while (s >= *(u16 *)(p + 4)) { s -= *(u16 *)(p + 4); p += 6; }
    if (rd(*(u32 *)p + s)) return 0;
    return SECBUF + (off & 0x1FF);
}

static void hook_row(u16 off, u8 v) {
    u8 *t = cht_tab + (u16)ck * 7;
    *(u16 *)t = off >> 9; *(u16 *)(t + 2) = off & 0x1FF; t[4] = v; t[5] = t[6] = 0;
    ck++;
}

static u8 hook_build(u8 n) {                            /* adds the routine for the n codes in ram_tab; 0 = cannot */
    u16 at = *(u16 *)hook, need = 2 + (u16)n * 5 + hook[3] + (hook[4] ? 3 : 0), i;
    const u8 *q;
    u8 fill, j;
    if (!at || need > hook[2] || (u16)ck + need + 3 > CH_MAX) return 0;
    q = game_byte(0x38);                                /* the file may have been swapped for another version */
    if (!q || q[0] != hook[13] || (u8)(q[1] + q[2]) != hook[14]) return 0;
    q = game_byte(at);
    if (!q) return 0;
    fill = *q;
    if (fill && fill != 0xFF) return 0;
    for (i = 1; i < need; i++) { q = game_byte(at + i); if (!q || *q != fill) return 0; }
    hook_row(0x38, 0xC3); hook_row(0x39, (u8)at); hook_row(0x3A, at >> 8);
    hook_row(at++, 0xF5);                               /* push af */
    for (j = 0, q = ram_tab; j < n; j++, q += 3) {
        hook_row(at++, 0x3E); hook_row(at++, q[2]);     /* ld a,value */
        hook_row(at++, 0x32); hook_row(at++, q[0]); hook_row(at++, q[1]);      /* ld (address),a */
    }
    hook_row(at++, 0xF1);                               /* pop af */
    for (j = 0; j < hook[3]; j++) hook_row(at++, hook[5 + j]);
    if (hook[4]) { hook_row(at++, 0xC3); hook_row(at++, hook[4]); hook_row(at, 0); }
    return 1;
}

static u8 cheats_build(void) {                          /* table of changes for the cheats that are on; returns how many */
    u8 n = fs_cheat_mask ? fs_cheats() : 0, i, j, m, nr = 0, *t;
    const u8 *c, *q;
    u16 addr;
    ck = 0; fs_cheat_lost = 0;
    if (!n) return 0;
    for (i = 0; i < 15; i++) hook[i] = SECBUF[HOOK_AT + i];
    for (i = 0; i < n; i++) {
        if (!(fs_cheat_mask & ((u32)1 << i))) continue;
        c = (const u8 *)fs_cheat_name(i) + 21;
        for (j = 0, m = 0, q = c + 1; j < *c; j++, q += 5) if (*(u16 *)q >= 0xC000) m++;
        /* never apply part of a cheat */
        if (nr + m > RAM_MAX || (u16)ck + *c - m > CH_MAX || (m && 2 + (u16)(u8)(nr + m) * 5 + hook[3] + (hook[4] ? 3 : 0) > hook[2])) { fs_cheat_lost = 1; continue; }
        for (j = *c++; j; j--, c += 5) {
            addr = *(u16 *)c;
            if (addr >= 0xC000) { t = ram_tab + (u16)nr * 3; t[0] = c[0]; t[1] = c[1]; t[2] = c[2]; nr++; continue; }
            t = cht_tab + (u16)ck * 7;
            /* below 0x4000 it is always page 0; above, with a byte to compare, any page; without one, the default page */
            *(u16 *)t = (addr >= 0x4000 && c[4]) ? (0x8000 | ((addr & 0x3FFF) >> 9)) : (addr >> 9);
            *(u16 *)(t + 2) = addr & 0x1FF;
            t[4] = c[2]; t[5] = c[3]; t[6] = c[4];
            ck++;
        }
    }
    if (nr && !hook_build(nr)) fs_cheat_lost = 1;
    return ck;
}

#ifdef CHECK
/* ------------------------------------------------------------------ cartridge check (src/check.c)
   Reads the system area of the flash and copies it to /ggcheck.bin, which must already be on the card with 128 KB. It sends no flash
   command. FFFC = 0 shows the system area in slot 2; the driver's memory copy does that from RAM and then locks the cartridge. */
u8 fs_dump_open(void) {
    u32 c, size;
    if (!find(root_clus, "ggcheck.bin", &c, &size) || size < 0x20000) return 0;
    return extents(c, 256, frag_tab, FS_FRAGS);
}

static u16 sec_sum(void) {
    u16 i, t = 0;
    for (i = 0; i < 512; i++) t = (t << 1 | t >> 15) + SECBUF[i];
    return t;
}

u8 fs_sys_read(u8 page, u8 sec) {                       /* 512 bytes of the system area to SECBUF; 1 = two reads agree */
    u16 a;
    cur_lba = 0xFFFFFFFF; d_si = 0xFFFF;
    *(volatile u8 *)0xFFFF = page;
    fram(0, 0x8000 + ((u16)sec << 9), (u16)SECBUF, 512);
    a = sec_sum();
    *(volatile u8 *)0xFFFF = page;
    fram(0, 0x8000 + ((u16)sec << 9), (u16)SECBUF, 512);
    return a == sec_sum();
}

u8 fs_dump_write(u16 n) {                               /* SECBUF to sector n of the file; 1 = written and read back */
    u8 *t = frag_tab;
    u16 a = sec_sum();
    u32 lba;
    while (n >= *(u16 *)(t + 4)) { n -= *(u16 *)(t + 4); t += 6; }
    lba = *(u32 *)t + n;
    IO_LBA = lba;
    drv_call(DRV_SDWRITE);
    if (IO_STAT) return 0;
    cur_lba = 0xFFFFFFFF;
    return !rd(lba) && a == sec_sum();
}

void fs_look(u8 save) {                                 /* the searches that the starter does, for the memory test's clock */
    u32 c, size;
    if (save) save_extents("No such game.gg"); else find(root_clus, menu_name, &c, &size);
}
#endif
