/* Memory test: can this cartridge run a program from another place in the game's memory? It shows pages 3 and 60 of the game area in
   the first two slots, in three states of the cartridge's registers, and compares them with slot 2. It only reads. */
#include "vdp.h"
#include "ui.h"
#include "fs.h"

void fs_look(u8 save);

extern const u8 slots_code[], slots_end[];

static volatile u16 ticks;                              /* frames; the interrupt calls this */
void music_tick(void) { ticks++; }

static void number(u8 y, const char *s, u16 v) {        /* right-aligned */
    static char b[6];
    u8 n = 5;
    txt(0, y, s, A_DIM);
    do { b[--n] = '0' + v % 10; v /= 10; } while (v);
    txt(15 + n, y, b + n, 0);
}

u8 slen(const char *s) { u8 n = 0; while (s[n]) n++; return n; }

static u8 slots(u8 page, u8 cfg, u8 lock) __naked {
    (void)page; (void)cfg; (void)lock;
    __asm
        ld      e, a                    ; page; cfg is in L, lock on the stack
        ld      d, l
        pop     hl
        dec     sp
        pop     bc
        ld      c, b
        push    hl
        di
        call    0xc800
        ei
        ret
    __endasm;
}

static const u8 cfgs[3] = {0x20, 0x20, 0x01}, locks[3] = {1, 0, 0};
static const char *const names[3] = {"Locked", "Open", "Menu"};
static const u8 pages[2] = {3, 60};

void main(void) {
    u8 i, j, r, b;
    u16 n;
    static char t[2];
    drv_install();
    drv_call(DRV_PROBE);
    vdp_init();
    pal_set(themes[0]);
    vdp_on();
    cls();
    fill(0, 0, 20, A_BAR); txt(4, 0, "MEMORY TEST", A_BAR);
    if (IO_PROBE0 == PROBE0 && IO_PROBE1 == PROBE1) { txt(0, 6, "No EverDrive here.", A_ACC); for (;;) wait(); }
    for (n = 0; n < (u16)(slots_end - slots_code); n++) SECBUF[n] = slots_code[n];
    txt(10, 3, "P3", A_DIM); txt(15, 3, "P60", A_DIM);
    for (i = 0; i < 3; i++) {
        txt(0, 5 + 2 * i, names[i], A_DIM);
        for (j = 0; j < 2; j++) {
            r = slots(pages[j], cfgs[i], locks[i]);
            for (b = 0; b < 3; b++) { t[0] = r & (1 << b) ? 'Y' : 'N'; txt(10 + 5 * j + b, 5 + 2 * i, t, t[0] == 'Y' ? 0 : A_ACC); }
        }
    }
    number(11, "Card start", 0);                /* frames and, after it, tries until the card was ready */
    ticks = 0; r = fs_mount(); n = ticks;
    if (r) txt(0, 11, "Cannot read the card", A_ACC);
    else {
        number(11, "Card start", n);
        number(12, "Card tries", 0x0FA0 - *(u16 *)0xC033);
        ticks = 0; fs_look(0); number(13, "Find menu", ticks);
        txt(0, 14, "Find save...", A_DIM);
        ticks = 0; fs_look(1); n = ticks; txt(0, 14, "            ", 0); number(14, "Find save", n);
    }
    txt(0, 15, "Nothing was changed.", 0);
    fill(0, 17, 20, A_BAR); txt(1, 17, "You can switch off", A_BAR);
    for (;;) wait();
}
