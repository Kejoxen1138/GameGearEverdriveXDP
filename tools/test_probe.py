"""Verify the standalone diagnostic in two simplified mapper scenarios."""
import unittest
from build_probe import build
from machine import Machine


class Probe(unittest.TestCase):
    def test_passive_reads(self):
        for raw in (False, True):
            with self.subTest(raw_rom_visible=raw):
                m = Machine(build())
                original_read, original_write = m.cart_read, m.write
                reads = []

                def read(reg):
                    reads.append(reg)
                    return m.rom[reg] if raw else original_read(reg)

                def write(addr, value):
                    bank = m.mpr[addr >> 13]
                    self.assertTrue(bank == 0xff or 0xf8 <= bank <= 0xfb,
                                    (addr, bank, value))
                    original_write(addr, value)

                m.cart_read, m.write = read, write
                m.run_frames(15)
                self.assertEqual(reads, [4, 7])
                self.assertEqual(m.flash_writes, [])
                status = 'ROM BYTES VISIBLE' if raw else 'DIFFERENT READ VALUES'
                screen = m.text(font_base=0xe0, rows=28)
                self.assertIn(status, screen)
                if raw:
                    self.assertIn('READ $E004 = A5', screen)
                    self.assertIn('READ $E007 = 5A', screen)


if __name__ == '__main__':
    unittest.main()
