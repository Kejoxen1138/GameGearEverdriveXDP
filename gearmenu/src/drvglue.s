;; Gear Menu - cópia do driver para a RAM e chamada das suas entradas.
        .module drvglue
        .globl  _drv_install
        .globl  _drv_call
        .globl  _cart_id

        .area   _CODE
_drv_install::
        ld      hl, #drv_blob
        ld      de, #0xc100
        ld      bc, #drv_end - drv_blob
        ldir
        ld      a, (0xc029)             ; IO_BASE
        add     a, #2
        ld      (0xc016), a             ; IO_BANK: página do slot 2
        ret

_drv_call::                             ; A = nº da entrada
        ld      l, a
        add     a, a
        add     a, l
        ld      l, a
        ld      h, #0xc1
        di
        call    jphl
        ei
        ret
jphl:   jp      (hl)

;; reads the cartridge's status and CPLD version. With the registers on, 0x7F00-0x7FFF stops being ROM, so this runs
;; from RAM (the sector buffer), then the driver's probe locks the cartridge again and puts the pages back.
_cart_id::
        di
        ld      hl, #cid
        ld      de, #0xc800
        ld      bc, #cid_end - cid
        ldir
        call    0xc800
        push    hl
        call    0xc100                  ; d_probe
        pop     hl
        ld      (0xc01e), hl
        ei
        ret
cid:    ld      hl, #0xfff9
        ld      (hl), #0
        ld      (hl), #0x52             ; 'R'
        ld      (hl), #0x45             ; 'E'
        ld      (hl), #0x4e             ; 'N'
        dec     hl
        ld      (hl), #0x01
        ld      a, (0x7f01)
        ld      l, a
        ld      a, (0x7f03)
        ld      h, a
        ret
cid_end:

drv_blob:
        .incbin "build/drv.bin"
drv_end:
