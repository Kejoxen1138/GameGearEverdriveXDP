;; Starter only. Both routines run from RAM (SECBUF): the system area may be in the same flash chip, which can't be read while it programs.
        .module resident
        .globl  _mark_write
        .globl  _front_write
        .area   _CODE

;; writes the 32-byte mark of the kept menu (SECBUF + 0x100) to the end of page 63 of the game area
_mark_write::
        ld      hl, #mark
        ld      bc, #mark_end - mark
        jr      run

;; u8 front_write(void): makes page 0 of the game area the same as page 60, the first 16 KB of the kept menu. 0 = it is, 1 = failed.
;; Writes nothing when it is already so. On this cartridge 0x0400-0x3FFF always shows page 0 of the game area (docs/start-at-power-on.md),
;; so this part of the menu can't run from where it is kept.
_front_write::
        ld      hl, #front
        ld      bc, #front_end - front
run:    ld      de, #0xc800
        ldir
        di
        call    0xc800
        ei
        ret

mark:   ld      a, #0x05
        ld      (0xfff8), a
        ld      a, #63
        ld      (0xffff), a
        ld      hl, #0xc900
        ld      de, #0xbfe0
        ld      b, #32
1$:     ld      a, #0xaa
        ld      (0x8aaa), a
        ld      a, #0x55
        ld      (0x8555), a
        ld      a, #0xa0
        ld      (0x8aaa), a
        ld      a, (hl)
        ld      (de), a
        ld      c, #0                   ; waits at most about 4 ms; a byte needs microseconds
2$:     ld      a, (de)
        cp      a, (hl)
        jr      z, 3$
        dec     c
        jr      nz, 2$
        ld      a, #0xf0                ; gave up: back to reading. The mark is then wrong, and the next start writes again
        ld      (0x8000), a
3$:     inc     hl
        inc     de
        djnz    1$
        ld      a, #0x01
        ld      (0xfff8), a
        ret
mark_end:

front:  ld      a, #0x05
        ld      (0xfff8), a
        ld      a, #0x02                ; slot 1: page 60 of the game area, slot 2: its page 0
        ld      (0xfffb), a
        ld      (0xfffc), a
        ld      a, #60
        ld      (0xfffe), a
        xor     a
        ld      (0xffff), a
        ld      b, #0                   ; 0 = not written yet
again:  ld      hl, #0x4000
        ld      de, #0x8000
1$:     ld      a, (de)
        cp      a, (hl)
        jr      nz, 2$
        inc     hl
        inc     de
        ld      a, h
        cp      a, #0x7f                ; the last 256 bytes go through slot 2: at 0x7F00 the cartridge's registers are in the way
        jr      nz, 1$
        ld      hl, #0xbf00
9$:     call    0xc800 + (source - front)
        cp      a, (hl)
        jr      nz, 2$
        inc     l
        jr      nz, 9$
        ld      c, #0
        jr      out
2$:     ld      c, #1
        bit     0, b
        jr      nz, out                 ; written and still different
        ;; erase the two 8 KB parts of page 0
        call    0xc800 + (prefix - front)
        ld      a, #0x80
        ld      (0x8aaa), a
        call    0xc800 + (prefix - front)
        ld      a, #0x30
        ld      (0x8000), a
        ld      (0xa000), a
        ld      e, #0x20                ; the same wait as the driver's
        ld      hl, #0
3$:     ld      a, (0x8000)
        ld      d, a
        ld      a, (0x8000)
        cp      a, d
        jr      nz, 4$
        inc     a
        jr      z, 5$
4$:     dec     hl
        ld      a, h
        or      a, l
        jr      nz, 3$
        dec     e
        jr      nz, 3$
        ld      a, #0xf0
        ld      (0x8000), a
        ld      c, #1
        jr      out
5$:     ;; copy
        ld      hl, #0x8000
6$:     call    0xc800 + (source - front)
        cp      a, #0xff
        jr      z, 8$
        ld      c, a
        call    0xc800 + (prefix - front)
        ld      a, #0xa0
        ld      (0x8aaa), a
        ld      (hl), c
        ld      b, #0                   ; the chip shows other data until the byte is in
7$:     ld      a, (hl)
        cp      a, c
        jr      z, 8$
        djnz    7$
        ld      a, #0xf0
        ld      (0x8000), a
8$:     inc     hl
        ld      a, h
        cp      a, #0xc0
        jr      nz, 6$
        ld      b, #1
        jp      0xc800 + (again - front)
out:    xor     a                       ; slot 1 back to the starter's own second page
        ld      (0xfffb), a
        ld      a, #5
        ld      (0xfffe), a
        ld      a, #0x01
        ld      (0xfff8), a
        ld      a, c
        ret
source: ld      a, #60                  ; A = the byte of page 60 that belongs at HL; page 0 is in slot 2 again afterwards
        ld      (0xffff), a
        ld      a, (hl)
        push    af
        xor     a
        ld      (0xffff), a
        pop     af
        ret
prefix: ld      a, #0xaa
        ld      (0x8aaa), a
        ld      a, #0x55
        ld      (0x8555), a
        ret
front_end:
