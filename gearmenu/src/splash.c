/* Start screen: a blue blur crosses twice and leaves the logo, then the menu music starts, a light runs over the letters and the
   version appears. It stays for 30 seconds. Any button ends it, also during the blur. The frames are in page 3 (tools/splash.py). */
#include "ui.h"
#include "menu.h"
#ifdef FULL
#include "splash.h"

__sfr __at 0x06 PSG_STEREO;
#define SLOT2 (*(volatile u8 *)0xFFFF)
#define PUT_BACK 50                             /* steps of sp_restore: 200 tiles, 4 at a time */
#define HOLD 1800

static const u8 *sp_p;                          /* next frame's record in page 3 */

/* One frame: the cells that change, within the vertical blank, then the tiles that later frames need. Every write leaves the video
   chip at least 28 cycles, so the rest may run while the picture is drawn. */
static void sp_frame(void) __naked {
    __asm
        ld      hl, (_sp_p)
        ld      a, (hl)
        inc     hl
        or      a, a
        jr      z, 5$
1$:     push    af
        ld      b, (hl)
        inc     hl
        ld      e, (hl)
        inc     hl
        ld      d, (hl)
        inc     hl
        ld      c, (hl)
        inc     hl
        di
        ld      a, e
        out     (0xbf), a
        ld      a, d
        out     (0xbf), a
        ei
        ld      a, c
        or      a, a
        jr      z, 3$
2$:     ld      a, (hl)
        inc     hl
        out     (0xbe), a
        push    af
        pop     af
        ld      a, c
        out     (0xbe), a
        djnz    2$
        jr      4$
3$:     out     (0xbe), a
        push    af
        pop     af
        out     (0xbe), a
        nop
        nop
        djnz    3$
4$:     pop     af
        dec     a
        jr      nz, 1$
5$:     ld      de, #0x5800             ; slots from 192
        call    6$
        ld      de, #0x4c00             ; slots from 96
        call    6$
        ld      (_sp_p), hl
        ret
6$:     ld      a, (hl)
        inc     hl
        or      a, a
        ret     z
7$:     push    af
        push    de
        ld      a, (hl)
        inc     hl
        push    hl
        ld      l, a
        ld      h, #0
        add     hl, hl
        add     hl, hl
        add     hl, hl
        add     hl, hl
        add     hl, hl
        add     hl, de
        di
        ld      a, l
        out     (0xbf), a
        ld      a, h
        out     (0xbf), a
        ei
        pop     de
        ld      b, #8
8$:     ld      a, (de)
        inc     de
        inc     a
        jr      z, 10$
        dec     a
        ld      l, a
        ld      h, #0x80
        ld      a, (hl)
        out     (0xbe), a
        inc     h
        nop
        nop
        ld      a, (hl)
        out     (0xbe), a
        inc     h
        nop
        nop
        ld      a, (hl)
        out     (0xbe), a
        inc     h
        nop
        nop
        ld      a, (hl)
        out     (0xbe), a
9$:     djnz    8$
        ex      de, hl
        pop     de
        pop     af
        dec     a
        jr      nz, 7$
        ret
10$:    ld      c, #4
11$:    ld      a, (de)
        inc     de
        out     (0xbe), a
        dec     c
        jr      nz, 11$
        jr      9$
    __endasm;
}

static void pal1(const u16 *p, u8 level) {      /* the logo's palette, level/4 bright */
    u8 i;
    vdp_seek(0xC020);
    for (i = 0; i < 16; i++) vdp_w2(level == 4 ? p[i] : dim(p[i], level));
}

static void text_col(u8 i) { vdp_seek(0xC004); vdp_w2(sp_text[i][0]); vdp_w2(sp_text[i][1]); }

static void shine(u8 t) {                       /* t = 0-33: a light crosses the ten bands of the letters */
    u8 i; int d;
    vdp_seek(0xC022);
    for (i = 0; i < 10; i++) {
        d = (int)i * 8 - (int)t * 3 + 12;
        if (d < 0) d = -d;
        vdp_w2(sp_shine[d > 15 ? 15 : d]);
    }
}

static void whoosh(u8 t, u8 back) {             /* noise that rises and falls, from one side to the other */
    const u8 *p = sp_whoosh + t * 2;
    if (!music_on || t >= SP_WHOOSH) return;
    if (!t) { PSG_PORT = 0xDF; PSG_PORT = 0xE7; }
    PSG_STEREO = t < 8 ? (back ? 0x0F : 0xF0) : t < 16 ? 0xFF : (back ? 0xF0 : 0x0F);
    PSG_PORT = 0xC0 | (*p & 15); PSG_PORT = *p >> 4;                /* voice 3 is silent and only sets the noise's pitch */
    PSG_PORT = 0xF0 | p[1];
}

static u8 back_n;                               /* letters and icons put back so far, in steps */
static void put_back(void) { if (back_n < PUT_BACK) vdp_font(back_n++); }

static void song(void) { PSG_PORT = 0xFF; PSG_STEREO = 0xFF; SLOT2 = IO_BANK; music_start(); }       /* page 2 holds the song and the letters */

static u8 show(void) {                          /* 1 = a button ended it */
    u8 f; u16 t;
    sp_p = (const u8 *)0x8400;
    SLOT2 = IO_BANK + 1;
    for (f = 0; f < SP_FRAMES; f++) {
        wait(); sp_frame();
        if (f >= SP_DASH2 - 1) whoosh(f - (SP_DASH2 - 1), 1); else if (f >= SP_DASH1 - 1) whoosh(f - (SP_DASH1 - 1), 0);
        if (keys()) return 1;
    }
    song();
    for (f = 0; f < 34; f++) { wait(); shine(f); put_back(); put_back(); if (keys()) return 1; }
    pal1(sp_pal, 4);
    center(14, "v" VERSION, A_DIM);
    center(16, "Press any button", A_ACC);
    for (t = 0; t < HOLD; t++) {
        wait();
        if (t < 16) text_col(t >> 1);
        f = (t + 34) % 240;
        if (f < 34) shine(f); else if (f == 34) pal1(sp_pal, 4);
        if (keys()) return 1;
    }
    return 0;
}

void splash(void) {
    u8 f;
    vdp_seek(0xC004); vdp_w2(sp_pal[0]); vdp_w2(sp_pal[0]);         /* the text fades in from white */
    pal1(sp_pal, 4);
    back_n = 0;
    show();
    if (SLOT2 != IO_BANK) song();                     /* a button during the blur */
    for (f = 3; f != 0xFF; f--) { pal_level(f); pal1(sp_pal, f); }
    faded = 1; cls();
    while (back_n < PUT_BACK) put_back();
}
#endif
