"""Find how a game's per-frame interrupt can also hold cheat values in RAM.

At 0038h, where the console jumps on every interrupt, the menu puts a jump to a routine in unused space of the first
bank, or of the second if the game never seems to switch that. The routine writes the values, runs the instructions that the jump replaced and continues in the game.

    push af / ld a,value / ld (address),a / ... / pop af / replaced instructions / jp back

find() returns what the menu needs to build it for whichever cheats are on. It cannot show what a cheat does in play.
"""
import re
from collections import namedtuple

Hook = namedtuple('Hook', 'offset room replaced back original second', defaults=(False,))
# back: where the game goes on, 0 if it never does. original: the ROM's three bytes at VECTOR.
# second: the routine is in the second bank of a larger game, which nothing seems to switch away.
VECTOR = 0x38
MAX_REPLACED = 8


def length(b):
    """Length of the Z80 instruction at the start of b."""
    op = b[0]
    if op == 0xCB: return 2
    if op == 0xED: return 4 if b[1] & 0xC7 == 0x43 else 2
    if op in (0xDD, 0xFD):
        if b[1] == 0xCB: return 4
        n = length(b[1:])
        return 1 + n + (b[1] in (0x34, 0x35, 0x36) or 0x40 <= b[1] < 0xC0 and b[1] != 0x76 and (b[1] & 7 == 6 or b[1] & 0xF8 == 0x70))
    if op in (0x01, 0x11, 0x21, 0x31, 0x22, 0x2A, 0x32, 0x3A, 0xC3, 0xCD) or op & 0xC7 in (0xC2, 0xC4): return 3
    if op in (0x10, 0x18, 0x20, 0x28, 0x30, 0x38, 0xD3, 0xDB) or op & 0xC7 in (0x06, 0xC6): return 2
    return 1


def replaced(rom):
    """-> (the instructions under the 3-byte jump, moved so that they work elsewhere, the address after them or 0 if they end there)"""
    at, out = VECTOR, b''
    if rom[at] in (0x00, 0xFF): raise ValueError('the game has no interrupt routine to use')
    while at < VECTOR + 3:
        op, n = rom[at], length(rom[at:at + 4]); ins = rom[at:at + n]; at += n
        target = (at + ins[1] - (ins[1] & 0x80) * 2) & 0xFFFF if n == 2 else 0
        if op == 0x10: raise ValueError('its interrupt routine starts with a loop')
        if n == 2 and VECTOR < target < VECTOR + 3 and op in (0x18, 0x20, 0x28, 0x30, 0x38):
            raise ValueError('its interrupt routine cannot be moved')
        if op == 0x18: return out + bytes([0xC3]) + target.to_bytes(2, 'little'), 0
        if op in (0x20, 0x28, 0x30, 0x38): ins = bytes([op + 0xA2]) + target.to_bytes(2, 'little')      # jr cc -> jp cc
        out += ins
        if op in (0xC3, 0xC9, 0xE9) or ins in (b'\xED\x4D', b'\xED\x45', b'\xDD\xE9', b'\xFD\xE9'): return out, 0
    return out, at


def second_bank_stays(rom):
    """Whether no instruction seems to change what is at 4000h-7FFFh. A register that passes through FFFEh while it sets up
    all banks at the start is not seen, so this is likely but not certain."""
    head = [int.from_bytes(rom[o:o + 2], 'little') for o in (0x7FE6, 0x7FE8)]
    if head[0] and sum(head) == 0x10000 and not any(rom[0x7FEA:0x7FF0]): return b'\x32\x00\x40' not in rom       # Codemasters
    return re.search(rb'(?<!\x3E\x01)\x32\xFE\xFF|[\x01\x11\x21\x22]\xFE\xFF|\xED[\x43\x53\x63\x73]\xFE\xFF', rom) is None


def find(rom):
    """-> Hook. ValueError says why the game cannot take RAM codes."""
    code, back = replaced(rom)
    if len(code) > MAX_REPLACED: raise ValueError('its interrupt routine cannot be moved')
    need = 2 + 5 + len(code) + (3 if back else 0)
    limit = 0x7FE0 if len(rom) <= 0x8000 else 0x4000     # a game without paging keeps both banks in place
    def look(first, limit, ones, zeros):
        best = None
        for m in re.finditer(rb'\xff{%d,}|\x00{%d,}' % (ones, zeros), rom[first:limit]):
            edge = 2 if m[0][0] else 16                  # the ends of a run may belong to the data around it
            start = max(first + m.start() + edge, VECTOR + 3 + edge); room = first + m.end() - edge - start
            if room >= need and (best is None or (m[0][0] == 255, min(room, 120)) > (best[2], min(best[1], 120))):
                best = (start, room, m[0][0] == 255)
        return best
    best, second = look(0, limit, need + 4, need + 32), False
    if best is None and limit == 0x4000 and second_bank_stays(rom):      # pictures also have runs of one value, so ask for long ones
        best, second = look(0x4000, 0x7FE0, 64, 256), True
    if best is None: raise ValueError('no unused space for it in the game')
    return Hook(best[0], min(best[1], 255), code, back, bytes(rom[VECTOR:VECTOR + 3]), second)


def routine(hook, values):
    """The routine for {address: value}, as the menu builds it."""
    out = b'\xF5' + b''.join(bytes([0x3E, v, 0x32, a & 255, a >> 8]) for a, v in values.items()) + b'\xF1' + hook.replaced
    return out + (b'\xC3' + hook.back.to_bytes(2, 'little') if hook.back else b'')


def record(hook):
    """15 bytes for the menu: offset, room, length of the replaced code, address to go on at (low byte), the replaced
    code, and a check on the original bytes, so that the menu notices when the file is another version by now."""
    if hook is None: return bytes(15)
    return hook.offset.to_bytes(2, 'little') + bytes([hook.room, len(hook.replaced), hook.back]) + hook.replaced.ljust(MAX_REPLACED, b'\0') + \
        bytes([hook.original[0], hook.original[1] + hook.original[2] & 255])
