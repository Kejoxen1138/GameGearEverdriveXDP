"""Exercise both directions with a late hit, a miss and no artwork file."""
import os
import unittest
from test_cheats import Machine, ROOT, fixture_card, inject, make_rom


class BrowserCache(unittest.TestCase):
    def test_move(self):
        sd = fixture_card()
        for name in (b'GAME0000PCE', b'GAME0001PCE'):
            inject(sd, name, make_rom())
        def record(name):
            return (b'CHT1' + len(make_rom()).to_bytes(4, 'little') +
                    bytes([1,0,0,0]) + name).ljust(512, bytes(1))
        count = 130
        database = (b'CHD2' + count.to_bytes(2,'little')).ljust(512,bytes(1))
        database += record(b'OTHER.PCE')*(count-1) + record(b'GAME0001.PCE')
        start = inject(sd, b'CHEATS  DAT', database)
        m = Machine((ROOT/'out'/os.getenv('XDP_TEST_ROM','TOS.PCE')).read_bytes(),sd)
        m.run_frames(490)
        for key, badge in [('DOWN',False), ('DOWN',True), ('UP',False), ('DOWN',True)]:
            sd.log.clear()
            m.press(key,3,36)
            reads = [arg for kind,op,arg in sd.log if op in (17,18) and start <= arg <= start+count]
            self.assertEqual(reads, [])
            self.assertEqual('CHEATS' in m.text(rows=2), badge)
            self.assertEqual(list(m.cram[49:51]), [0x1ff,0x43])
        m.press('RUN',3,35)
        self.assertIn('GAME0001PCE',m.text(rows=28))
