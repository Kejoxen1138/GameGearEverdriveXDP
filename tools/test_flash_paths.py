"""Emulator-only update-path and reserved filename tests.

Never talks to an actual cartridge or physical SD card. The headless model
logs commands but does not model real flash contents, timing or game-mode
mapping. Passing these tests cannot establish safe power-loss recovery.
"""
from pathlib import Path
import hashlib
import tempfile
import unittest
from cheatpack import compile_database
from fatinject import inject
from machine import Machine
from test_cheats import fixture_card, payload

ROOT = Path(__file__).resolve().parent.parent


def boot(firmware, name, data, cheat_database=None):
    sd = fixture_card()
    inject(sd, name, data)
    if cheat_database is not None:
        inject(sd, b'CHEATS  DAT', cheat_database)
    m = Machine(firmware, sd)
    m.run_frames(360)
    return m


def capture(m):
    flash, modes = [], []
    original_write = m.write
    original_cart_write = m.cart_write

    def write(addr, value):
        bank = m.mpr[addr >> 13]
        off = addr & 0x1fff
        if bank < 0xf8 and not (bank == 0 and off < 16):
            flash.append((bank, off, value))
        original_write(addr, value)

    def cart_write(reg, value):
        if reg in (3, 5, 6, 7, 10):
            modes.append((reg, value))
        original_cart_write(reg, value)

    m.write = write
    m.cart_write = cart_write
    return flash, modes


def launch(firmware, name, target, modified=False):
    m = boot(firmware, name, target)
    trace = capture(m)
    m.press('RUN', 3, 35)
    if modified:
        m.press('RUN', 3, 35)
    m.run_frames(1000)
    return m, trace


class FlashPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = (ROOT / 'stock/tos.pce').read_bytes()
        cls.mod = (ROOT / 'out/TOS.PCE').read_bytes()
        assert len(cls.stock) == len(cls.mod) == 128 * 1024

    def test_update_trace_matches_stock(self):
        # Same valid OS image and same reserved filename, different resident OS.
        _, (a, am) = launch(self.stock, b'TOS     PCE', self.mod)
        _, (b, bm) = launch(self.mod, b'TOS     PCE', self.mod, modified=True)
        self.assertTrue(a)
        self.assertEqual(a, b)
        self.assertEqual(am, bm)
        self.assertEqual(a[0][0], 0x50)
        self.assertEqual(bytes(v for _, _, v in payload(a)), self.mod)
        self.assertTrue(any(bank == 0x5f for bank, _, _ in a))
        self.assertTrue(any(bank == 0x40 for bank, _, _ in a))
        print('OS update: %d flash-bus writes, identical stock/mod trace' % len(a))

    def test_renamed_image_uses_game_loader(self):
        # This checks only loading, NOT execution of the renamed OS image.
        _, (a, modes) = launch(self.stock, b'PREVIEW PCE', self.mod)
        self.assertEqual(a[0][0], 0x40)
        self.assertEqual(bytes(v for _, _, v in payload(a)), self.mod)
        self.assertFalse(any(0x50 <= bank <= 0x5f for bank, _, _ in a))
        self.assertIn((7, 0x43), modes)  # stock game-launch mapper settings
        print('Ordinary filename: %d payload bytes via game loader' % len(payload(a)))

    def test_os_file_cannot_select_cheat(self):
        # Deliberately edit a valid binary catalog record after packing; the
        # supported packer would not allow an entry named TOS.PCE.
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'PREVIEW.PCE').write_bytes(self.mod)
            manifest = {'games': [{'rom': 'PREVIEW.PCE',
                'sha256': hashlib.sha256(self.mod).hexdigest(),
                'cheats': [{'name': 'Forbidden OS patch', 'patches': [
                    {'offset': 17, 'value': self.mod[17] ^ 1}]}]}]}
            data = bytearray(compile_database(manifest, p, p))
            data[512+12:512+64] = b'TOS.PCE'.ljust(52, b'\0')
            m = boot(self.mod, b'TOS     PCE', self.mod, data)
            m.press('DOWN', 3, 10)  # CHEATS.DAT sorts before TOS.PCE
            m.press('RUN', 3, 25)
            self.assertIn('TOS     PCE', m.text(rows=28))
            flash, _ = capture(m)
            m.press('SEL', 3, 25)
            t = m.text(rows=28)
            self.assertIn('No cheats for this ROM', t)
            self.assertNotIn('Forbidden OS patch', t)
            self.assertEqual(flash, [])


if __name__ == '__main__':
    unittest.main()
