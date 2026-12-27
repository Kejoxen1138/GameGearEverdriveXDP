"""v25: data files in XDP with root fallback, and Roms as the one-time start folder."""
import os
import struct
import tempfile
import unittest
from pathlib import Path
from test_cheats import Machine, ROOT, base_dat, fixture_card, inject, make_pack, make_rom
from artpack import name_hash

ROOT_LBA = 1233


def folder(sd, name83, files, long_name=None, raw=b'', attr=16):
    """Create a root folder. files = [(name83, bytes)]; returns nothing."""
    raw = bytearray(raw)
    for n, data in files:
        sd_root = bytes(sd.block(ROOT_LBA))
        inject(sd, n, data)
        now = bytearray(sd.block(ROOT_LBA))
        pos = next(i for i in range(0, 512, 32) if now[i:i+32] != sd_root[i:i+32])
        raw += now[pos:pos+32]
        sd.overlay[ROOT_LBA] = sd_root
    # like every real folder it starts with '.' and '..'; the OS reads its current folder from '.'
    dots = [bytearray(n.ljust(11) + b'\x10' + bytes(20)) for n in (b'.', b'..')]
    lba = inject(sd, name83, (dots[0] + dots[1] + raw).ljust(4096, b'\0'))
    entry = next(e for e in (sd.block(ROOT_LBA)[i:i+32] for i in range(0, 512, 32)) if e[:11] == name83)
    dots[0][20:22], dots[0][26:28] = entry[20:22], entry[26:28]
    sd.overlay[lba] = bytes(dots[0]) + bytes(sd.block(lba))[32:]
    root = bytearray(sd.block(ROOT_LBA))
    pos = next(i for i in range(0, 512, 32) if root[i:i+11] == name83)
    root[pos+11] = attr
    root[pos+28:pos+32] = bytes(4)
    if long_name:
        ck = 0
        for x in name83:
            ck = (((ck & 1) << 7) + (ck >> 1) + x) & 255
        ent = bytearray(32); ent[0] = 0x41; ent[11] = 15; ent[13] = ck
        text = (long_name + '\0' + '\uffff' * 13)[:13]
        for at, ch in zip([1,3,5,7,9,14,16,18,20,22,24,28,30], text):
            ent[at:at+2] = ch.encode('utf-16le')
        root[pos+32:] = root[pos:-32]
        root[pos:pos+32] = ent
    sd.overlay[ROOT_LBA] = bytes(root)
    return lba


def nest(sd, name83, names, long_name=None):
    """Move entries already in the root (short names only) into a new root folder."""
    root = bytes(sd.block(ROOT_LBA))
    ents = [root[i:i+32] for i in range(0, 512, 32)]
    raw = b''.join(next(e for e in ents if e[:11] == n) for n in names)
    sd.overlay[ROOT_LBA] = b''.join(e for e in ents if e[:11] not in names).ljust(512, b'\0')
    folder(sd, name83, [], long_name, raw)


def art_dat():
    data = bytearray(base_dat())
    struct.pack_into('<HHI', data, 11*512, *name_hash('TEST    PCE'), len(data)//512)
    data += b'RGA1' + bytes(4) + bytes([5,0])*16 + bytes(472) + bytes([7])*6144
    return bytes(data)


def cheats():
    with tempfile.TemporaryDirectory() as tmp:
        return b'CHD2\x01'.ljust(512, b'\0') + make_pack(Path(tmp), make_rom())[-512:]


def boot(sd, frames=520):
    m = Machine((ROOT/'out'/os.getenv('XDP_TEST_ROM','TOS.PCE')).read_bytes(), sd)
    m.run_frames(frames)
    return m


class Folders(unittest.TestCase):
    def check_game(self, m):
        m.run_frames(60)
        self.assertIn('CHEATS', m.text(rows=2), m.text(rows=28))
        slot = m.vram[0x7f03] & 15
        self.assertEqual(set(m.vram[0x4000+slot*4096:0x4c00+slot*4096]), {7*257})
        m.press('RUN',3,35)
        m.press('SEL',3,75)
        self.assertIn('Single byte', m.text(rows=28))

    def test_xdp_and_roms(self):
        for long_name in (None, 'Roms'):
            sd = fixture_card()
            folder(sd, b'AAA        ', [])
            folder(sd, b'ROMS       ', [(b'TEST    PCE', make_rom())], long_name)
            folder(sd, b'ROMSOLD    ', [])
            folder(sd, b'XDP        ', [(b'RGPOA   DAT', art_dat()), (b'CHEATS  DAT', cheats())])
            m = boot(sd)
            self.assertIn('TEST', m.text(rows=28))
            self.assertNotIn('XDP', m.text(rows=28))
            self.check_game(m)

    def test_back_stays_at_root(self):
        sd = fixture_card()
        folder(sd, b'ROMS       ', [(b'TEST    PCE', make_rom())])
        folder(sd, b'XDP        ', [(b'RGPOA   DAT', art_dat())])
        m = boot(sd)
        self.assertIn('TEST', m.text(rows=28))
        m.press('I',3,200)
        self.assertIn('XDP', m.text(rows=28))
        m.press('II',3,90)
        self.assertIn('TEST', m.text(rows=28))

    def test_root_fallback(self):
        for xdp in (False, True):
            sd = fixture_card()
            inject(sd, b'CHEATS  DAT', cheats())
            inject(sd, b'RGPOA   DAT', art_dat())
            if xdp:
                folder(sd, b'XDP        ', [])
            inject(sd, b'TEST    PCE', make_rom())
            m = boot(sd)
            for _ in range(3 if xdp else 2):
                m.press('DOWN',3,40)
            self.check_game(m)

    def test_no_files_no_roms(self):
        sd = fixture_card()
        folder(sd, b'ROMSOLD    ', [])
        inject(sd, b'TEST    PCE', make_rom())
        m = boot(sd)
        self.assertIn('ROMSOLD', m.text(rows=28))
        m.press('DOWN',3,40)
        m.press('RUN',3,35)
        m.press('SEL',3,75)
        self.assertIn('No cheats', m.text(rows=28))


    def test_card_layout_favourite_and_menu(self):
        """The real card: hidden Windows folder, TOS.PCE, XDP and Roms/A/game."""
        sd = fixture_card()
        folder(sd, b'SYSTEM~1   ', [], attr=0x16)
        folder(sd, b'A          ', [(b'TEST    PCE', make_rom())])
        nest(sd, b'ROMS       ', [b'A          '], 'Roms')
        inject(sd, b'CHEATS  DAT', cheats())
        dat = inject(sd, b'RGPOA   DAT', art_dat())
        nest(sd, b'XDP        ', [b'CHEATS  DAT', b'RGPOA   DAT'])
        inject(sd, b'TOS     PCE', make_rom())
        m = boot(sd)
        self.assertNotIn('TOS', m.text(rows=28))
        self.assertNotIn('XDP', m.text(rows=28))
        m.press('II',3,90)
        self.assertIn('TEST', m.text(rows=28))
        before = bytes(sd.block(dat+1))
        m.press('RUN',3,35)
        m.press('DOWN',3,15)
        m.press('RUN',3,40)
        self.assertNotEqual(bytes(sd.block(dat+1)), before)
        self.assertIn(b'TEST    PCE', bytes(sd.block(dat+1)))
        m.press('I',3,60)
        m.press('I',3,200)
        self.assertNotIn('XDP', m.text(rows=28))
        m.press('I',3,200)
        self.assertIn('XDP', m.text(rows=28))       # Back returns to the root, and stays there
        m.press('I',3,60)
        m.press('RUN',3,60)                         # Menu > Favorites
        m.press('RUN',3,300)
        self.assertIn('Load', m.text(rows=28))

if __name__ == '__main__':
    unittest.main()
