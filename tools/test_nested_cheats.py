"""Regression for the standalone database when games are two folders deep."""
import os
import tempfile
import unittest
from pathlib import Path
from test_cheats import Machine, ROOT, fixture_card, inject, make_pack, make_rom


class NestedCheats(unittest.TestCase):
    def test_root_database(self):
        sd = fixture_card()
        rom = make_rom()
        with tempfile.TemporaryDirectory() as tmp:
            sector = make_pack(Path(tmp), rom)[-512:]
        inject(sd, b'TEST    PCE', rom)
        inject(sd, b'CHEATS  DAT', b'CHD2\x01'.ljust(512, b'\0') + sector)
        inner = inject(sd, b'A          ', bytes(512))
        outer = inject(sd, b'HUCARDS    ', bytes(512))
        entries = bytearray(sd.block(1233))
        for pos in (64, 96):
            entries[pos+11] = 16
            entries[pos+28:pos+32] = bytes(4)
        sd.overlay[inner] = bytes(entries[:32]).ljust(512,b'\0')
        sd.overlay[outer] = bytes(entries[64:96]).ljust(512,b'\0')
        sd.overlay[1233] = bytes(entries[96:128]+entries[32:64]).ljust(512,b'\0')
        m = Machine((ROOT/'out'/os.getenv('XDP_TEST_ROM','TOS.PCE')).read_bytes(),sd)
        m.run_frames(380)
        for key in ('II','II'):
            m.press(key,3,75)
        self.assertIn('CHEATS',m.text(rows=2))
        m.press('RUN',3,35)
        m.press('SEL',3,75)
        self.assertIn('Single byte',m.text(rows=28))
