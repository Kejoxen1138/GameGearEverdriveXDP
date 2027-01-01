;; Runs from RAM: shows one 16 KB page of the game area in slot 0, then in slot 1, and compares it with slot 2. Reads only.
;; In: E = page, D = value for FFF8, C = 1 to lock the registers first. Out: A = bit 0: 0000-03FF equal, 1: 0400-3FFF, 2: slot 1.
        .module slots
        .globl  _slots_code
        .globl  _slots_end
        .area   _CODE
_slots_code::
        ld      hl, #0xfff9
        ld      (hl), #0
        ld      (hl), #0x52
        ld      (hl), #0x45
        ld      (hl), #0x4e
        ld      a, #2
        ld      (0xfffa), a
        ld      (0xfffb), a
        ld      (0xfffc), a
        ld      a, d
        ld      (0xfff8), a
        ld      a, c
        or      a, a
        jr      z, 1$
        xor     a
        ld      (0xfff9), a
1$:     ld      a, e
        ld      (0xffff), a
        ld      (0xfffd), a
        ld      c, #0                   ; result
        ld      hl, #0x0000
        ld      de, #0x8000
2$:     ld      a, (de)
        cp      a, (hl)
        jr      nz, 3$
        inc     hl
        inc     de
        ld      a, h
        cp      a, #0x04
        jr      nz, 2$
        set     0, c
3$:     ld      hl, #0x0400
        ld      de, #0x8400
4$:     ld      a, (de)
        cp      a, (hl)
        jr      nz, 5$
        inc     hl
        inc     de
        ld      a, h
        cp      a, #0x40
        jr      nz, 4$
        set     1, c
5$:     xor     a
        ld      (0xfffd), a
        ld      a, (0xffff)
        ld      (0xfffe), a
        ld      hl, #0x4000
        ld      de, #0x8000
6$:     ld      a, (de)
        cp      a, (hl)
        jr      nz, 7$
        inc     hl
        inc     de
        ld      a, h
        cp      a, #0x7f
        jr      nz, 6$
        set     2, c
7$:     ld      a, #1
        ld      (0xfffe), a
        ld      hl, #0xfff9             ; back to the state of a started game
        ld      (hl), #0
        ld      (hl), #0x52
        ld      (hl), #0x45
        ld      (hl), #0x4e
        ld      a, #0x20
        ld      (0xfff8), a
        ld      a, #2
        ld      (0xfffc), a
        ld      (0xffff), a
        xor     a
        ld      (0xfff9), a
        ld      a, c
        ret
_slots_end::
