        .area _A (ABS)
        .org 0
        di
        im 1
        ld sp, #0xdff0
        jp start
        .org 0x38
        push af
        push hl
        in a, (0xbf)
        ld hl, #0xc101
        inc (hl)
        ld hl, #0xc100
        dec (hl)
        pop hl
        pop af
        ei
        ret
        .org 0x66
        push af
        ld a, (0xc105)
        inc a
        ld (0xc105), a
        pop af
        retn
start:  ld a, #0x03
        ld (0xc100), a
        xor a
        ld (0xc101), a
        ld (0xc105), a
        ld a, #0x08             ; save memory
        ld (0xfffc), a
        ld hl, #0x8000
        inc (hl)
        ld a, (hl)
        ld (0xc102), a
        xor a
        ld (0xfffc), a
        ; banks: first byte of page n is n
        ld b, #PAGES-2
        ld c, #2
        ld d, #0
1$:     ld a, c
        ld (BANKREG), a
        ld a, (0x8000)
        cp c
        jr z, 2$
        inc d
2$:     inc c
        djnz 1$
        ld a, d
        ld (0xc103), a          ; wrong pages
        ; screen
        ld hl, #regs
        ld b, #RN
        ld c, #0xbf
        otir
        xor a                   ; tiles: 0 empty, 1.. solid patterns
        out (0xbf), a
        ld a, #0x40
        out (0xbf), a
        ld bc, #0x0004
        ld hl, #0x4000
3$:     ld a, (hl)              ; page 1 = pattern data
        out (0xbe), a
        inc hl
        djnz 3$
        dec c
        jr nz, 3$
.if TMS
        xor a                   ; colours at 2000: white on blue ..
        out (0xbf), a
        ld a, #0x60
        out (0xbf), a
        ld b, #32
        ld a, #0x1f
4$:     out (0xbe), a
        add a, #0x10
        djnz 4$
.else
        xor a
        out (0xbf), a
        ld a, #0xc0
        out (0xbf), a
        ld hl, #pal
        ld b, #32
        ld c, #0xbe
        otir
.endif
        xor a                   ; map at 3800
        out (0xbf), a
        ld a, #0x78
        out (0xbf), a
        ld bc, #0x0004
        ld e, #0
5$:     ld a, e
.if TMS
        out (0xbe), a
.else
        rrca
        rrca
        and #0x07
        out (0xbe), a
        push af
        pop af
        xor a
        out (0xbe), a
.endif
        inc e
        djnz 5$
        dec c
        jr nz, 5$
        ld a, #R1
        out (0xbf), a
        ld a, #0x81
        out (0xbf), a
        ei
6$:     in a, (0xdc)
        ld (0xc104), a
        ld a, #0x05
        ld (0xc106), a
        jr 6$
.if TMS
regs:   .db 0x00,0x80, 0x80,0x81, 0x0e,0x82, 0x80,0x83, 0x00,0x84, 0x76,0x85, 0x03,0x86, 0x04,0x87
        RN = 16
.else
regs:   .db 0x04,0x80, 0x80,0x81, 0xff,0x82, 0xff,0x83, 0xff,0x84, 0xff,0x85, 0xfb,0x86, 0x00,0x87, 0x00,0x88, 0x00,0x89, 0xff,0x8a
        RN = 22
.endif
pal:    .db PAL0,PAL1,0x03,0x0c,0x30,0x3f,0x0f,0x3c, 0x33,0x15,0x2a,0x10,0x01,0x04,0x22,0x11
        .db 0x00,0x3f,0x03,0x0c,0x30,0x3f,0x0f,0x3c, 0x33,0x15,0x2a,0x10,0x01,0x04,0x22,0x11
