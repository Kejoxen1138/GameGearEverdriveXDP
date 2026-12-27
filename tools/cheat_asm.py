"""Experimental ROM-cheat menu + checked flash-stream substitution for TED v1.

Bank 4, mapped in MPR3 only while browsing/preparing. The normal RAM loader
is unchanged; a selected, preflighted group substitutes four read sites in a
separate RAM copy.  No SD writes. Hardware timing remains to be validated.
"""
ORG = 0x6100
BANK = 4
MENU = ORG
PREPARE = ORG + 3
HELPER = 0x2040
TABLE = 0x2080
LEFT = 0x20d0
INDEX = 0x20d1
ARM = 0x7400
MAX_PATCHES = 16

# Text belongs with the UI, not the external per-game cheat catalog. Both
# languages use the same original PC Engine font and menu palettes.
CHEAT_STRINGS = [
    ('Escolher trapaça', 'Select cheat'),
    ('RUN/II: jogar   I: voltar', 'RUN/II: load   I: back'),
    ('Sem trapaças para esta ROM', 'No cheats for this ROM'),
    ('Trapaça rejeitada (ROM)', 'Patch rejected (ROM mismatch)'),
    ('SEL: marcar +', 'SEL: toggle +   None: cursor'),
    ('Conflito ou mais de 16 bytes', 'Overlap or over 16 bytes'),
    ('TRAPACAS', 'CHEATS'),
    ('Qualquer botão: voltar', 'Any button: back'),
]


def strings(enc):
    src = '\n'
    for lang in (0, 1):
        names = [f'ctext{lang}_{i}' for i in range(len(CHEAT_STRINGS))]
        src += f'cwords{lang}: .dw ' + ','.join(names) + '\n'
        for name, pair in zip(names, CHEAT_STRINGS):
            src += name + ': .db ' + ','.join(map(str, enc(pair[lang]))) + '\n'
    return src


RAM = r'''
cheat_read:
    lda LEFT
    beq cr_raw
    phx
    ldx INDEX
    lda <$20
    cmp TABLE+1,x
    bne cr_pass
    lda <$21
    cmp TABLE+2,x
    bne cr_pass
    tma #$08
    cmp TABLE,x
    bne cr_pass
    lda $e000
    cmp TABLE+3,x
    bne cr_keep
    lda TABLE+4,x
cr_keep:
    pha
    txa
    clc
    adc #5
    sta INDEX
    dec LEFT
    pla
    plx
    rts
cr_pass:
    plx
cr_raw:
    lda $e000
    rts
'''

# menu state in list/search scratch, not active theme/selection state.
SRC = r'''
    jmp cheat_menu
    jmp cheat_prepare
    jmp browser_check
    jmp badge_init
CMASK = $207b
CLEN = $207c
CREM = $207d
CSORT = $207e
CWANT = $207f   ; directory scan: $10 = XDP folder, 0 = CHEATS.DAT
CSEC = $2060
CLEFT = $2064
CNUM = $2066
CCUR = $2067
CDRAW = $2068
CROW = $2069
CSLOT = $206a
CPC = $206b
CPI = $206c
CSECTOR = $206d
CSPC = $206f
CLO = $2070
CHI = $2071
CEXPECT = $2072
CROOTLEFT = $2073
CSIZE = $2074  ; 4-byte directory entry size
CPOS = $2078   ; remaining sectors in current cluster
CSTAND = $2079 ; standalone cheat file active
CLABEL = $2080

 ; Standalone CHD2 filename hints, built once before splash. Up to 1023
; pairs of words in VRAM $6000..$67ff, terminated by zero. The menu
; independently checks the exact name, size and original bytes as before.
badge_init:
    stz CDRAW
    lda #$60
    sta CROW
    jsr cc_find
    jcs bi_end
    jsr cc_header
    jcs bi_end
bi_next:
    jsr cc_next
    jcs bi_end
    jsr read_scr
    jcs bi_end
    ldx #lo(SCR+6)
    lda #hi(SCR)
    jsr vram_r
    stz H
    stz H+1
    stz H+2
    stz H+3
    ldy #26
bi_name:
    lda $0002
    beq bi_save
    jsr bi_char
    lda $0003
    beq bi_save
    jsr bi_char
    dey
    bne bi_name
bi_save:
    lda H
    ora H+1
    beq bi_end
    ldx CDRAW
    lda CROW
    jsr vram_w
    tia H,$0002,4
    inc CDRAW
    inc CDRAW
    bne bi_count
    inc CROW
bi_count:
    lda CLEFT
    bne bi_dec
    dec CLEFT+1
bi_dec:
    dec CLEFT
    lda CLEFT
    ora CLEFT+1
    bne bi_next
bi_end:
    ldx CDRAW
    lda CROW
    jsr vram_w
    stz $0002
    stz $0003
    rts
bi_char:
    cmp #$21
    bcc bi_skip
    cmp #$2e
    beq bi_skip
    clc
    adc H
    sta H
    lda H+1
    adc #0
    sta H+1
    clc
    lda H+2
    adc H
    sta H+2
    lda H+3
    adc H+1
    sta H+3
bi_skip:
    rts
browser_check:
    clx
    lda #$60
    jsr vram_r
    ldy #4
    clx
bc_loop:
    lda $0002
    sta TMP
    lda $0003
    sta R
    ora TMP
    beq bc_done
    lda $0002
    sta R2
    lda $0003
    cmp SEL+3
    bne bc_next
    lda R2
    cmp SEL+2
    bne bc_next
    lda R
    cmp SEL+1
    bne bc_next
    lda TMP
    cmp SEL
    bne bc_next
    jmp bc_draw
bc_next:
    dex
    bne bc_loop
    dey
    bne bc_loop
bc_done:
    rts

cheat_menu:              ; returns A=0 to launch with selected overlay, 1 cancel
cm_lookup:
    sei
    jsr cm_norm
    jcs cm_none
    ; Never let an external database arm a patch for the reserved OS updater.
    ldx #7               ; canonical TOS.PCE plus NUL
cm_os_check:
    lda CLABEL,x
    cmp cos_name,x
    bne cm_game
    dex
    bpl cm_os_check
    jmp cm_none
cm_game:
    stz CSTAND
    jsr cc_find          ; prefer independent CHEATS.DAT (XDP folder, then root)
    bcs cm_legacy
    lda #1
    sta CSTAND
    jsr cc_header
    jcs cm_none
    jsr cc_next         ; first game record is sector 1
    jcs cm_none
    bra cm_scan
cm_legacy:               ; backward compatibility: CHDB extension in RGPOA.DAT
    lda FLAGS
    and #$02
    jeq cm_none
    jsr check_header
    jcs cm_none
    ldx #lo(SCR+16)
    lda #hi(SCR+16)
    jsr vram_r
    lda $0002
    cmp #$43             ; CHDB, bytes 32..35 of RGPOA.DAT
    jne cm_none
    lda $0003
    cmp #$48
    jne cm_none
    lda $0002
    cmp #$44
    jne cm_none
    lda $0003
    cmp #$42
    jne cm_none
    lda $0002
    sta T
    lda $0003
    sta T+1
    lda $0002
    sta T+2
    lda $0003
    sta T+3
    lda $0002
    sta CLEFT
    lda $0003
    sta CLEFT+1
    cmp #$04             ; limit scan to 1023 game sectors
    jcs cm_none
    ora CLEFT
    jeq cm_none
    jsr lba_from_dat
cm_scan:
    jsr read_scr
    jcs cm_none
    ldx #lo(SCR)
    lda #hi(SCR)
    jsr vram_r
    lda $0002
    cmp #$43             ; CHT1
    bne cm_next
    lda $0003
    cmp #$48
    bne cm_next
    lda $0002
    cmp #$54
    bne cm_next
    lda $0003
    cmp #$31
    bne cm_next
    lda $0002
    cmp $3b68
    bne cm_next
    lda $0003
    cmp $3b69
    bne cm_next
    lda $0002
    cmp $3b6a
    bne cm_next
    lda $0003
    cmp $3b6b
    bne cm_next
    lda $0002
    beq cm_next
    cmp #5
    bcs cm_next
    sta CNUM
    lda $0003
    lda $0002
    lda $0003
    clx
cm_name:
    lda $0002
    jsr cm_eq
    bne cm_next
    cmp #0
    jeq cm_found
    inx
    lda $0003
    jsr cm_eq
    bne cm_next
    cmp #0
    jeq cm_found
    inx
    cpx #52
    bne cm_name
    bra cm_next
cm_next:
    lda CSTAND
    beq cm_legacy_next
    jsr cc_next
    jcs cm_none
    bra cm_count
cm_legacy_next:
    jsr lba_inc
cm_count:
    lda CLEFT
    bne cm_dec
    dec CLEFT+1
cm_dec:
    dec CLEFT
    lda CLEFT
    ora CLEFT+1
    jne cm_scan
    jmp cm_none

; Standalone CHEATS.DAT: FAT lookup in XDP, then in the root, then follow its chain.
; Unlike the legacy RGPOA extension the file need not be contiguous.
cc_find:
    lda FS_BPC+1
    sta CSPC
    lda FS_BPC+2
    lsr a
    ror CSPC
    lda CSPC
    jeq cc_fail
    lda #$10
    sta CWANT
    jsr cc_rootcl
    jcs cc_fail
    jsr cc_dir
    bcs cc_plain        ; no XDP folder
    jsr cc_take
    stz CWANT
    jsr cc_dir
    bcc cc_found
cc_plain:
    stz CWANT
    jsr cc_rootcl
    jcs cc_fail
    jsr cc_dir
    jcs cc_fail
cc_found:
    jsr cc_take
    jsr cc_cluster
    clc
    rts
cc_take:                ; DCL = cluster of the entry just found
    ldx #3
cc_copy:
    lda CSEC,x
    sta DCL,x
    dex
    bpl cc_copy
    rts
cc_rootcl:              ; DCL = root cluster. C=1 on error
    ldx #3
cc_root:
    ; FS_ROOT follows the browser. Read BPB_RootClus from the FAT32 boot sector.
    lda FS_PART,x
    sta LBA,x
    dex
    bpl cc_root
    jsr read_scr
    jcs cc_fail
    ldx #lo(SCR+22)
    lda #hi(SCR)
    jsr vram_r
    lda $0002
    sta DCL
    lda $0003
    sta DCL+1
    lda $0002
    sta DCL+2
    lda $0003
    and #$0f
    sta DCL+3
    ora DCL+2
    ora DCL+1
    bne cc_root_ok
    lda DCL
    cmp #2
    jcc cc_fail
cc_root_ok:
    clc
    rts
cc_dir:                 ; DCL = directory -> C=0, CSEC = cluster and CSIZE of the entry wanted
    lda #64
    sta CROOTLEFT
    jsr cc_cluster
cc_sector:
    jsr read_scr
    jcs cc_fail
    ldx #lo(SCR)
    lda #hi(SCR)
    jsr vram_r
    ldy #16
cc_entry:
    stz TMP
    stz R2
    clx
cc_bytes:
    lda $0002
    jsr cc_byte
    inx
    lda $0003
    jsr cc_byte
    inx
    cpx #32
    bne cc_bytes
    lda R2
    jne cc_fail
    lda TMP
    beq cc_root_ok
    dey
    bne cc_entry
    dec CPOS
    beq cc_rootnext
    jsr lba_inc
    bra cc_sector
cc_rootnext:
    dec CROOTLEFT
    jeq cc_fail
    jsr fat_next
    jcs cc_fail
    jsr cc_cluster
    bra cc_sector
cc_fail:
    sec
    rts
cc_byte:
    cpx #0
    bne cc_name
    cmp #0
    bne cc_name
    inc R2
cc_name:
    cpx #11
    bcs cc_attr
    pha
    lda CWANT
    bne cc_xdp
    pla
    cmp cc_name83,x
    bra cc_cmp
cc_xdp:
    pla
    cmp cc_xdp83,x
cc_cmp:
    jeq cc_ret
    inc TMP
    rts
cc_attr:
    bne cc_c20
    and #$18
    cmp CWANT
    beq cc_ret
    inc TMP
    rts
cc_c20:
    cpx #20
    bne cc_c21
    sta CSEC+2
cc_c21:
    cpx #21
    bne cc_c26
    sta CSEC+3
cc_c26:
    cpx #26
    bne cc_c27
    sta CSEC
cc_c27:
    cpx #27
    bne cc_size
    sta CSEC+1
cc_size:
    cpx #28
    bcc cc_ret
    sta CSIZE-28,x
cc_ret:
    rts
cc_name83: .db "CHEATS  DAT"
cc_xdp83: .db "XDP        "
cc_cluster:
    ldx #3
cc_clcopy:
    lda DCL,x
    sta T,x
    dex
    bpl cc_clcopy
    jsr clus2lba
    lda CSPC
    sta CPOS
    rts
cc_next:
    dec CPOS
    beq cc_fatnext
    jsr lba_inc
    clc
    rts
cc_fatnext:
    jsr fat_next
    jcs cc_fail
    jsr cc_cluster
    clc
    rts
cc_header:
    jsr read_scr
    jcs cc_fail
    ldx #lo(SCR)
    lda #hi(SCR)
    jsr vram_r
    lda $0002
    cmp #$43             ; CHD2 standalone magic
    jne cc_fail
    lda $0003
    cmp #$48
    jne cc_fail
    lda $0002
    cmp #$44
    jne cc_fail
    lda $0003
    cmp #$32
    jne cc_fail
    lda $0002
    sta CLEFT
    lda $0003
    sta CLEFT+1
    cmp #4
    jcs cc_fail
    ora CLEFT
    jeq cc_fail
    ; Exact length = (records + 1) * 512, so no reading past the file.
    lda CSIZE
    ora CSIZE+3
    jne cc_fail
    lda CLEFT
    clc
    adc #1
    sta CPC
    lda CLEFT+1
    adc #0
    asl CPC
    rol a
    cmp CSIZE+2
    jne cc_fail
    lda CPC
    cmp CSIZE+1
    jne cc_fail
    clc
    rts

cm_eq:                   ; DB padded with zero; OS name buffer can have junk after nul
    pha
    lda CLABEL,x
    jsr cm_upper
    sta TMP
    pla
    cmp TMP
    rts
cm_norm:                 ; canonicalize OS SFN (8 padded chars + 3 extension) and LFN
    clx
    stz CROW             ; seen dot
cn_copy:
    lda NAMEBUF,x
    beq cn_done
    cmp #$2e
    bne cn_nodot
    inc CROW
cn_nodot:
    jsr cm_upper
    sta CLABEL,x
    inx
    cpx #51
    bcc cn_copy
    lda NAMEBUF,x
    bne cn_long
cn_done:
    stz CLABEL,x
    cpx #11
    bne cn_ok
    lda CROW
    bne cn_ok
    clx
cn_trim:
    lda CLABEL,x
    cmp #$20
    beq cn_ext
    inx
    cpx #8
    bne cn_trim
cn_ext:
    lda #$2e
    sta CLABEL,x
    lda NAMEBUF+8
    sta CLABEL+1,x
    lda NAMEBUF+9
    sta CLABEL+2,x
    lda NAMEBUF+10
    sta CLABEL+3,x
    stz CLABEL+4,x
cn_ok:
    clc
    rts
cn_long:
    sec
    rts
cm_upper:
    cmp #$61
    bcc cu_end
    cmp #$7b
    bcs cu_end
    and #$df
cu_end:
    rts
bc_draw:
    lda #6
    jsr cm_string
    ldx #12
    ldy #31
    lda #3
    jmp cm_print
cm_found:
cm_chooser:
    stz CMASK
    stz CCUR
    jsr $eda9
    jsr panel_hide
cm_redraw:
    sei
    jsr cm_game_name
    cla
    jsr cm_string
    ldx #1
    ldy #4
    lda #2
    jsr cm_print
    stz CDRAW
cm_draw:
    lda CDRAW
    jsr cm_slot
    ldy #0
cm_label:
    lda $0002
    sta CLABEL,y
    iny
    lda $0003
    sta CLABEL,y
    iny
    cpy #24
    bne cm_label
    stz CLABEL+24
    lda #lo(CLABEL)
    sta T
    lda #hi(CLABEL)
    sta T+1
    lda CDRAW
    asl a
    clc
    adc #7
    tay
    ldx #3
    lda CDRAW
    cmp CCUR
    beq cm_active
    lda #1
    bra cm_show
cm_active:
    cla
cm_show:
    jsr cm_print
    ; Draw the same visible cursor as other menus; erase the old marker.
    lda CDRAW
    cmp CCUR
    bne cm_unmarked
    lda #lo(s_cur)
    sta T
    lda #hi(s_cur)
    sta T+1
    bra cm_marker
cm_unmarked:
    lda #lo(cblank)
    sta T
    lda #hi(cblank)
    sta T+1
cm_marker:
    lda CDRAW
    asl a
    clc
    adc #7
    tay
    ldx #1
    cla
    jsr cm_print
    ldx CDRAW
    lda cbits,x
    and CMASK
    beq cm_off
    lda #lo(cplus)
    sta T
    lda #hi(cplus)
    bra cm_tick
cm_off:
    lda #lo(cblank)
    sta T
    lda #hi(cblank)
cm_tick:
    sta T+1
    txa
    asl a
    clc
    adc #7
    tay
    ldx #2
    lda #2
    jsr cm_print
    inc CDRAW
    lda CDRAW
    cmp CNUM
    jne cm_draw
    lda #4
    jsr cm_string
    ldx #1
    ldy #20
    lda #2
    jsr cm_print
    lda #1
    jsr cm_string
    ldx #1
    ldy #23
    lda #1
    jsr cm_print
    lda <$f7
    sta $0000
    cli
cm_keys:
    jsr wait_key
    bit #$01
    jne cm_cancel
    bit #$04
    beq cm_launch
    ldx CCUR
    lda cbits,x
    eor CMASK
    sta CMASK
    jmp cm_redraw
cm_launch:
    bit #$0a
    bne cm_pick
    bit #$10
    bne cm_up
    bit #$40
    beq cm_keys
    inc CCUR
    lda CCUR
    cmp CNUM
    jcc cm_redraw
    stz CCUR
    jmp cm_redraw
cm_up:
    lda CCUR
    bne cm_up1
    lda CNUM
    sta CCUR
cm_up1:
    dec CCUR
    jmp cm_redraw
cbits: .db 1,2,4,8
cplus: .db "+",0
cm_pick:
    sei
    lda CMASK
    bne cm_start
    ldx CCUR
    lda cbits,x
    sta CMASK
cm_start:
    stz CLEN
    stz CPC
    stz CSLOT
cm_collect:
    ldx CSLOT
    lda cbits,x
    and CMASK
    beq cm_nextslot
    txa
    jsr cm_slot
    ldx #12
cm_skip:
    lda $0002
    lda $0003
    dex
    bne cm_skip
    lda $0002
    jeq cm_invalid
    cmp #17
    jcs cm_invalid
    sta CREM
    clc
    adc CPC
    cmp #17
    jcs cm_conflict
    sta CPC
    lda $0003
    ldx #3
cm_skip2:
    lda $0002
    lda $0003
    dex
    bne cm_skip2
    ; Alternate VDC ports, starting low for each slot.
    ldx CLEN
    cly
cm_bytes:
    lda #5
    sta CPI
cm_byte:
    lda $0002,y
    sta TABLE,x
    inx
    tya
    eor #1
    tay
    dec CPI
    bne cm_byte
    dec CREM
    bne cm_bytes
    stx CLEN
cm_nextslot:
    inc CSLOT
    lda CSLOT
    cmp CNUM
    jcc cm_collect
    ; Stream helper consumes ascending bank, address high, address low.
cm_pass:
    stz CSORT
    clx
cm_pair:
    txa
    clc
    adc #5
    cmp CLEN
    beq cm_endpass
    lda TABLE,x
    cmp TABLE+5,x
    bne cm_order
    lda TABLE+2,x
    cmp TABLE+7,x
    bne cm_order
    lda TABLE+1,x
    cmp TABLE+6,x
    jeq cm_conflict
cm_order:
    bcc cm_sorted
    inc CSORT
    ldy #5
cm_swap:
    lda TABLE,x
    pha
    lda TABLE+5,x
    sta TABLE,x
    pla
    sta TABLE+5,x
    inx
    dey
    bne cm_swap
    bra cm_pair
cm_sorted:
    txa
    clc
    adc #5
    tax
    bra cm_pair
cm_endpass:
    lda CSORT
    bne cm_pass
    jsr verify_all
    bcs cm_invalid
    ldx #lo(ARM+1)
    lda #hi(ARM+1)
    jsr vram_w
    tia TABLE,$0002,80
    ldx #lo(ARM)
    lda #hi(ARM)
    jsr vram_w
    lda CPC
    sta $0002
    lda #$a7
    sta $0003
    lda <$f7
    sta $0000
    cli
    cla
    rts
cm_conflict:
    lda #5
    bra cm_message
cm_invalid:
    lda #3
    bra cm_message
cm_none:
cm_notfound:
    lda #2
cm_message:
    pha
    jsr $eda9
    jsr panel_hide
    jsr cm_game_name
    pla
    jsr cm_string
    ldx #1
    ldy #8
    lda #2
    jsr cm_print
    lda #7
    jsr cm_string
    ldx #1
    ldy #23
    lda #1
    jsr cm_print
    lda <$f7
    sta $0000
    cli
    jsr wait_key
cm_cancel:
    lda #1
    rts
cm_print:
    pha
    lda #30
    sta CNT
    pla
    jmp prt
cm_slot:                 ; A = option 0..3, set read address to 64+112*A
    tax
    lda cslots,x
    tax
    lda #hi(SCR)
    jmp vram_r
cslots: .db 32,88,144,200
cblank: .db " ",0
cos_name: .db "TOS.PCE",0

cm_game_name:           ; same 30-column two-line name as the action screen
    lda #lo(NAMEBUF)
    sta T
    lda #hi(NAMEBUF)
    sta T+1
    ldx #1
    ldy #1
    lda #2
    jsr cm_print
    clx
cm_name_len:
    lda NAMEBUF,x
    beq cm_name_done
    inx
    cpx #30
    bne cm_name_len
    lda #lo(NAMEBUF+30)
    sta T
    lda #hi(NAMEBUF+30)
    sta T+1
    ldx #1
    ldy #2
    lda #2
    jsr cm_print
cm_name_done:
    rts
cm_string:              ; A = string index; T/T+1 -> active language
    pha
    jsr lang_cur
    beq cm_string_pt
    pla
    asl a
    tax
    lda cwords1,x
    sta T
    lda cwords1+1,x
    sta T+1
    rts
cm_string_pt:
    pla
    asl a
    tax
    lda cwords0,x
    sta T
    lda cwords0+1,x
    sta T+1
    rts

verify_all:              ; validate every old byte from original SD file before arming
    stz CPI
    lda FS_BPC+1
    sta CSPC
    lda FS_BPC+2
    lsr a
    ror CSPC
    lda CSPC
    jeq va_bad
va_loop:
    ldx CPI
    lda TABLE,x
    sec
    sbc #$40
    jcc va_bad
    cmp #$80
    jcs va_bad
    stz CSECTOR+1
    asl a
    rol CSECTOR+1
    asl a
    rol CSECTOR+1
    asl a
    rol CSECTOR+1
    asl a
    rol CSECTOR+1
    sta CSECTOR
    lda TABLE+2,x
    cmp #$60
    jcc va_bad
    cmp #$80
    jcs va_bad
    sta CHI
    and #$1f
    lsr a
    clc
    adc CSECTOR
    sta CSECTOR
    bcc va_nc
    inc CSECTOR+1
va_nc:
    lda TABLE+1,x
    sta CLO
    lda TABLE+3,x
    sta CEXPECT
    ldx #3
va_copy:
    lda FILECL,x
    sta DCL,x
    dex
    bpl va_copy
va_cluster:
    lda CSECTOR+1
    bne va_sub
    lda CSECTOR
    cmp CSPC
    bcc va_in
va_sub:
    sec
    lda CSECTOR
    sbc CSPC
    sta CSECTOR
    lda CSECTOR+1
    sbc #0
    sta CSECTOR+1
    jsr fat_next
    bcs va_bad
    bra va_cluster
va_in:
    ldx #3
va_c2:
    lda DCL,x
    sta T,x
    dex
    bpl va_c2
    jsr clus2lba
    clc
    lda LBA
    adc CSECTOR
    sta LBA
    bcc va_rd
    inc LBA+1
    bne va_rd
    inc LBA+2
    bne va_rd
    inc LBA+3
va_rd:
    jsr read_scr
    bcs va_bad
    lda CHI
    and #1
    lsr a
    lda CLO
    ror a
    tax
    lda #hi(SCR)
    jsr vram_r
    lda CLO
    and #1
    bne va_hi
    lda $0002
    bra va_cmp
va_hi:
    lda $0003
va_cmp:
    cmp CEXPECT
    bne va_bad
    lda CPI
    clc
    adc #5
    sta CPI
    dec CPC
    jne va_loop
    ; restore count from byte size
    lda CPI
    ldx #0
va_cnt:
    inx
    sec
    sbc #5
    bne va_cnt
    stx CPC
    clc
    rts
va_bad:
    sec
    rts

cheat_prepare:          ; called only before flash programming, after normal copy to RAM
    ldx #lo(ARM)
    lda #hi(ARM)
    jsr vram_r
    lda $0002
    beq cp_none
    cmp #17
    bcs cp_none
    sta LEFT
    lda $0003
    cmp #$a7
    bne cp_none
    tai $0002,TABLE,80
    stz INDEX
    tii helper_data,HELPER,HELPER_LEN
    ; four SD-data fetches substituted, using exactly the same loader footprint
    lda #$20
    sta PATCH_SITE0
    sta PATCH_SITE1
    sta PATCH_SITE2
    sta PATCH_SITE3
    lda #lo(HELPER)
    sta PATCH_SITE0+1
    sta PATCH_SITE1+1
    sta PATCH_SITE2+1
    sta PATCH_SITE3+1
    lda #hi(HELPER)
    sta PATCH_SITE0+2
    sta PATCH_SITE1+2
    sta PATCH_SITE2+2
    sta PATCH_SITE3+2
cp_none:
    ldx #lo(ARM)
    lda #hi(ARM)
    jsr vram_w
    stz $0002
    stz $0003
    rts
'''
