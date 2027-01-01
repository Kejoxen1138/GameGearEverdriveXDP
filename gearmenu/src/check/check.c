/* Cartridge check: a small program opened like a game. It looks at the cartridge's own menu and at the spare copy that holding
   Right and 2 at power-on should start, and saves both to /ggcheck.bin. It only reads the cartridge's flash and does not touch the
   save memory. Needed before anybody replaces the cartridge's menu: without the spare copy there is no way back. */
#include "vdp.h"
#include "fs.h"
#include "ui.h"

u8 fs_dump_open(void);
u8 fs_sys_read(u8 page, u8 sec);
u8 fs_dump_write(u16 n);

void music_tick(void) {}
u8 slen(const char *s) { u8 n = 0; while (s[n]) n++; return n; }

static const u8 rule[4] = {0xE6, 0x28, 0xFE, 0x28};     /* and #Right+2 / cp #Right+2, in the cartridge's start program */
static u8 head[8][4], ver[8], m, keys_ok, own, bad_read, bad_write;
static u16 sum[8];

static void line(u8 y, const char *s, u8 attr) { fill(0, y, 20, 0); txt(0, y, s, attr); }

static void number(u8 x, u8 y, u8 v) {
    char b[4];
    b[0] = '0' + v / 100; b[1] = '0' + v / 10 % 10; b[2] = '0' + v % 10; b[3] = 0;
    txt(x, y, b, 0);
}

static u8 is_os(u8 p) { return head[p][0] == 'E' && head[p][1] == 'D' && head[p][2] == 'O' && head[p][3] == 'S'; }

static void stop(const char *a, const char *b) {
    line(6, a, A_ACC); line(8, b, 0);
    for (;;) wait();
}

void main(void) {
    u8 p, s, same;
    u16 i;
    drv_install();
    drv_call(DRV_PROBE);
    vdp_init();
    pal_set(themes[0]);
    vdp_on();
    cls();
    fill(0, 0, 20, A_BAR); txt(2, 0, "CARTRIDGE CHECK", A_BAR);
    if (IO_PROBE0 == PROBE0 && IO_PROBE1 == PROBE1) stop("No EverDrive here.", "");
    if (fs_mount()) stop("Cannot read the card", "");
    if (!fs_dump_open()) stop("ggcheck.bin is not", "on the card.");
    line(3, "Reading. Nothing in", 0); line(4, "the cartridge is", 0); line(5, "changed.", 0);
    for (p = own = 0; p < 8; p++) {
        tile(6 + p, 8, T_FULL, 0);
        for (s = 0; s < 32; s++) {
            if (!fs_sys_read(p, s)) bad_read = 1;
            if (!s) {
                for (i = 0; i < 4; i++) head[p][i] = SECBUF[0x80 + i];
                if (!p) for (own = 1, i = 0; i < 0x80; i++) if (SECBUF[i] != *(const u8 *)i) own = 0;
            }
            if (s == 1) ver[p] = SECBUF[0];
            for (i = 0; i < 512; i++) {
                sum[p] = (sum[p] << 1 | sum[p] >> 15) + SECBUF[i];
                if (p < 2 && !keys_ok) {
                    m = SECBUF[i] == rule[m] ? m + 1 : SECBUF[i] == rule[0];
                    if (m == 4) { keys_ok = 1; m = 0; }
                }
            }
            if (!fs_dump_write(((u16)p << 5) + s)) bad_write = 1;
        }
    }
    for (p = 3; p < 9; p++) fill(0, p, 20, 0);
    if (own || bad_read) stop("This cartridge can't", "be read this way.");
    same = sum[2] == sum[4] && sum[3] == sum[5];
    txt(0, 3, "Own menu", A_DIM);
    if (is_os(4)) { txt(13, 3, "YES", 0); number(17, 3, ver[4]); } else txt(13, 3, "?", A_ACC);
    txt(0, 5, "Spare menu", A_DIM);
    if (is_os(2)) { txt(13, 5, "YES", 0); number(17, 5, ver[2]); } else txt(13, 5, "NO", A_ACC);
    txt(0, 7, "Same as own", A_DIM); txt(13, 7, same ? "YES" : "NO", 0);
    txt(0, 9, "Right+2", A_DIM); txt(13, 9, keys_ok ? "YES" : "?", keys_ok ? 0 : A_ACC);
    txt(0, 11, "Saved to card", A_DIM); txt(14, 11, bad_write ? "FAILED" : "YES", bad_write ? A_ACC : 0);
    fill(0, 17, 20, A_BAR); txt(1, 17, "You can switch off", A_BAR);
    for (;;) wait();
}
