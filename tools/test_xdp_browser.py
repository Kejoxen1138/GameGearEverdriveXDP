"""Browser pagination with the two former title rows reclaimed."""
import unittest
from test_cheats import Machine, ROOT, fixture_card, inject, make_rom


class Browser(unittest.TestCase):
    def test_paging(self):
        sd = fixture_card()
        for i in range(47):
            inject(sd, ('GAME%04dPCE' % i).encode(), make_rom())
        m = Machine((ROOT/'out/TOS.PCE').read_bytes(), sd)
        m.run_frames(380)

        def check(start, selected):
            rows = m.text(rows=28).splitlines()
            self.assertIn('Open', rows[0])
            self.assertIn('Page: %d/ 3' % (1 + start//22), rows[1])
            titles = [line.split('|')[1].strip() for line in rows[3:25]]
            expected = ['GAME%04dPCE' % i for i in range(start,min(47,start+22))]
            self.assertEqual(titles, expected + ['']*(22-len(expected)))
            self.assertIn('GAME%04dPCE' % selected, rows[26])

        check(0,0)
        m.press('RIGHT',3,35)
        check(22,22)
        m.press('UP',3,35)
        check(22,43)  # Up/Down wrap within a page
        m.press('DOWN',3,35)
        check(22,22)
        m.press('RUN',3,35)
        self.assertIn('GAME0022PCE',m.text(rows=28))
        m.press('LEFT',3,35)
        self.assertIn('GAME0021PCE',m.text(rows=28))
        m.press('I',3,55)
        check(0,21)
        m.press('DOWN',3,35)
        check(0,0)
        m.press('RIGHT',3,45)
        check(22,22)
        m.press('RIGHT',3,45)
        check(44,44)
        m.press('LEFT',3,35)
        check(22,22)


if __name__ == '__main__':
    unittest.main()
