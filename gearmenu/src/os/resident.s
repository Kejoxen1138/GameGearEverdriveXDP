;; Starter only: writes the 32-byte mark of the kept menu (SECBUF + 0x100) to the end of page 63 of the game area.
;; The system area may be in the same flash chip, which can't be read while it programs, so this runs from RAM (SECBUF).
        .module resident
        .globl  _mark_write
        .area   _CODE
_mark_write::
        ld      hl, #code
        ld      de, #0xc800
        ld      bc, #code_end - code
        ldir
        di
        call    0xc800
        ei
        ret
code:   ld      a, #0x05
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
code_end:
