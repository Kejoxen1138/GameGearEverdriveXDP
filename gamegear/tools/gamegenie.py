"""Cheat codes for Game Gear and Master System: decode them and check them against a ROM.

Game Genie codes, DDA-AAA or DDA-AAA-XYX, change the ROM: new byte, address, and optionally the byte the game must
hold there. The real device sits between the console and the cartridge, so an address in the paged area applies to
every 16 KB bank that holds the expected byte.

Action Replay codes, 00AA-AADD, hold a byte in RAM while the game runs. See ramhook.py.
"""
import re
from collections import namedtuple

Code = namedtuple('Code', 'address value expected')      # expected is None for six-digit and RAM codes
BANK = 0x4000


def decode(text):
    """'3A4-D1F-2A2' or '00C9-07FF' -> Code. ValueError if it is neither."""
    ram = re.fullmatch(r'00([0-9A-Fa-f]{2})-?([0-9A-Fa-f]{2})([0-9A-Fa-f]{2})', text)
    if ram:
        address = int(ram[1] + ram[2], 16)
        if address >= 0xE000: address -= 0x2000          # the same 8 KB of RAM appears twice
        if not 0xC000 <= address < 0xDFF8: raise ValueError('not a RAM address: %r' % text)
        return Code(address, int(ram[3], 16), None)
    if not re.fullmatch(r'[0-9A-Fa-f]{3}-[0-9A-Fa-f]{3}(-[0-9A-Fa-f]{3})?', text):
        raise ValueError('not a cheat code: %r' % text)
    d = [int(c, 16) for c in text.replace('-', '')]
    address = (d[5] ^ 0xF) << 12 | d[2] << 8 | d[3] << 4 | d[4]
    if address >= 0xC000: raise ValueError('a Game Genie code outside the ROM: %r' % text)
    expected = None
    if len(d) == 9:                                      # the 8th digit carries no data
        x = d[6] << 4 | d[8]
        expected = (x >> 2 | (x & 3) << 6) ^ 0xBA
    return Code(address, d[0] << 4 | d[1], expected)


def is_ram(code): return code.address >= 0xC000


def offsets(code, rom):
    """File offsets a ROM code changes. ValueError says why it cannot be used."""
    if code.address < BANK:                              # the first bank stays in place in nearly all games
        if code.address >= len(rom): raise ValueError('address is outside the ROM')
        if code.expected is not None and rom[code.address] != code.expected:
            raise ValueError('the ROM holds %02X at %04X, the code expects %02X'
                             % (rom[code.address], code.address, code.expected))
        return [code.address]
    if code.expected is None: raise ValueError('no expected byte for a paged address, so the bank is unknown')
    first = code.address % BANK
    found = [o for o in range(first, len(rom), BANK) if rom[o] == code.expected]
    if not found: raise ValueError('no bank holds %02X at %04X' % (code.expected, code.address))
    return found


def edits(codes, rom):
    """-> ({offset: (old, new)}, {RAM address: value}) for one cheat. ValueError if any code fails or two disagree."""
    out, ram = {}, {}
    for code in map(decode, codes):
        if is_ram(code):
            if ram.setdefault(code.address, code.value) != code.value: raise ValueError('two codes hold different values')
            continue
        for o in offsets(code, rom):
            if o in out and out[o][1] != code.value: raise ValueError('two codes change the same byte')
            out[o] = (rom[o], code.value)
    if not ram and all(old == new for old, new in out.values()): raise ValueError('changes nothing in this ROM')
    return out, ram
