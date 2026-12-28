"""Build an original, passive PC Engine HuCard diagnostic (not a TOS update).

After the existing OS loads it as an ordinary game, the program reads only
$E004 and $E007 from the currently mapped cartridge bank. It never writes
any cartridge register, flash command, or SD sector. The values A5 and 5A
are known bytes in the probe ROM itself. Different reads suggest a mapping
or register overlay, but do not by themselves prove usable SD access.
"""
from pathlib import Path
import argparse
from asm import assemble

ROOT = Path(__file__).resolve().parent.parent
# Small legible original 5x7 character patterns, encoded as five-bit rows.
FONT = {
    'A': '0e11111f111111', 'B': '1e111e1111111e', 'C': '0e11101010110e',
    'D': '1e11111111111e', 'E': '1f101e1010101f', 'F': '1f101e10101010',
    'G': '0e11101711110f', 'H': '1111111f111111', 'I': '0e04040404040e',
    'J': '0702020212120c', 'K': '11121418141211', 'L': '1010101010101f',
    'M': '111b1515111111', 'N': '11191513111111', 'O': '0e11111111110e',
    'P': '1e11111e101010', 'Q': '0e11111115120d', 'R': '1e11111e141211',
    'S': '0f10100e01011e', 'T': '1f040404040404', 'U': '1111111111110e',
    'V': '11111111110a04', 'W': '11111115151b11', 'X': '11110a040a1111',
    'Y': '11110a04040404', 'Z': '1f01020408101f',
    '0': '0e11131519110e', '1': '040c040404040e', '2': '0e11010204081f',
    '3': '1e01010601011e', '4': '02060a121f0202', '5': '1f10101e01011e',
    '6': '0e10101e11110e', '7': '1f010204080808', '8': '0e11110e11110e',
    '9': '0e11110f01010e', ':': '00040400040400', '/': '01010204081010',
    '-': '0000001f000000', '=': '00001f001f0000', '$': '040f140e051e04',
    ' ': '00000000000000', '.': '00000000000c0c',
}


def font_data():
    out = bytearray()
    for value in range(32, 96):
        rows = bytes.fromhex(FONT.get(chr(value), FONT[' ']))
        for row in [0] + list(rows):
            out.extend((row << 2, 0))
        out.extend(bytes(16))
    return out


def bat(text):
    assert all(c in FONT for c in text), text
    return ','.join(str(0x100 + ord(c) - 32) for c in text)


def build():
    # Standard 256x224 timing, 64x32 BAT, background only.
    registers = {5: 0, 6: 0, 7: 0, 8: 0, 9: 0x10, 10: 0x0202,
                 11: 0x041f, 12: 0x1702, 13: 0xdf, 14: 0x0c, 15: 0,
                 19: 0x7f00}
    src = '''
start:
    sei
    csh
    cld
    ldx #$ff
    txs
    lda #$ff
    tam #1
    lda #$f8
    tam #2
    ; Exactly two passive cartridge reads; do NOT map or write cart registers.
    lda $e004
    sta <$10
    lda $e007
    sta <$11
    stz $0400
    stz $0402
    stz $0403
    stz $0404
    stz $0405
    lda #$ff
    sta $0404
    lda #1
    sta $0405
'''
    for reg, value in registers.items():
        src += f'    st0 #{reg}\n    st1 #{value & 255}\n    st2 #{value >> 8}\n'
    src += '''
    st0 #0
    st1 #0
    st2 #0
    st0 #2
    ldx #8
    cly
clear:
    st1 #0
    st2 #1
    dey
    bne clear
    dex
    bne clear
    st0 #0
    st1 #0
    st2 #$10
    st0 #2
    tia font,$0002,2048
'''
    lines = [(2, 'FLASHMASTER V1 - READ PROBE'),
             (5, 'READ $E004 = '), (7, 'READ $E007 = '),
             (9, 'ROM BYTES: A5 / 5A'), (17, 'NO CART OR SD WRITES BY PROBE'),
             (20, 'RESET CART TO RETURN TO MENU')]
    for i, (row, line) in enumerate(lines):
        addr = row*64 + 2
        src += f'    st0 #0\n    st1 #{addr & 255}\n    st2 #{addr >> 8}\n    st0 #2\n    tia line{i},$0002,{2*len(line)}\n'
        if row in (5, 7):
            src += '    lda <$10\n' if row == 5 else '    lda <$11\n'
            src += '    jsr put_hex\n'
    addr = 13*64 + 2
    src += f'''
    st0 #0
    st1 #{addr & 255}
    st2 #{addr >> 8}
    st0 #2
    lda <$10
    cmp #$a5
    bne different
    lda <$11
    cmp #$5a
    bne different
    tia plain,$0002,{2*len('ROM BYTES VISIBLE')}
    bra done
 different:
    tia changed,$0002,{2*len('DIFFERENT READ VALUES')}
 done:
    st0 #5
    st1 #$80
    st2 #0
 hold:
    bra hold
 put_hex:
    pha
    lsr a
    lsr a
    lsr a
    lsr a
    jsr put_digit
    pla
    and #$0f
 put_digit:
    cmp #10
    bcc number
    clc
    adc #7
 number:
    clc
    adc #$10
    sta $0002
    st2 #1
    rts
'''
    for i, (_, line) in enumerate(lines):
        src += f'line{i}: .dw {bat(line)}\n'
    src += f'plain: .dw {bat("ROM BYTES VISIBLE")}\nchanged: .dw {bat("DIFFERENT READ VALUES")}\n'
    src += 'font: .db ' + ','.join(str(n) for n in font_data()) + '\n'
    code, symbols = assemble(src, 0xe100)
    assert len(code) < 0x1ef6
    rom = bytearray([0xff] * 0x4000)
    rom[4] = 0xa5
    rom[7] = 0x5a
    rom[0x100:0x100+len(code)] = code
    # CPU reset and all interrupt vectors: interrupts are disabled by probe.
    for vector in range(0x1ff6, 0x2000, 2):
        rom[vector:vector+2] = symbols['start'].to_bytes(2, 'little')
    return bytes(rom)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, default=ROOT/'out/PROBE.PCE')
    args = ap.parse_args()
    if args.out.name.upper() == 'TOS.PCE':
        ap.error('TOS.PCE is reserved for OS updates; use PROBE.PCE')
    rom = build()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(rom)
    print(f'{args.out}: {len(rom)} bytes (ordinary diagnostic HuCard)')
