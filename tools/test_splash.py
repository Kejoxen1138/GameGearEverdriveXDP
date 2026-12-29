"""The boot splash stays for about 30 seconds and any button ends it, without acting on the next screen."""
import unittest
from test_cheats import ROOT, Machine, fixture_card, inject, make_rom
from test_folders import nest


def boot():
    sd = fixture_card()
    inject(sd, b'GAME    PCE', make_rom()); nest(sd, b'GAMES      ', [b'GAME    PCE'])
    m = Machine((ROOT / 'out/TOS.PCE').read_bytes(), sd); m.skip_splash = False
    while not m.splash_visible(): m.run_frames(1)
    return m


class Splash(unittest.TestCase):
    def test_times_out_after_30_seconds(self):
        m = boot(); start = m.frame
        while m.splash_visible() and m.frame < start + 2000: m.run_frames(1)
        self.assertAlmostEqual(m.frame - start, 1800, delta=30)
        m.run_frames(200); self.assertIn('GAMES', m.text(rows=28))

    def test_button_ends_it_and_does_nothing_else(self):
        m = boot(); m.run_frames(300); self.assertTrue(m.splash_visible())
        snap = m.snapshot()
        quiet = None
        for button in ('UP', 'I', 'II', 'SEL', 'RUN'):
            for how in ('tap', 'hold', 'turbo'):
                with self.subTest(button=button, how=how):
                    m = Machine.restore(snap)
                    if how == 'turbo':
                        for _ in range(8): m.press(button, 2, 2)
                    else: m.press(button, 3 if how == 'tap' else 40, 5)
                    self.assertFalse(m.splash_visible())
                    m.run_frames(150)
                    text = m.text(rows=28)
                    if quiet is None: quiet = text; self.assertIn('GAMES', text)
                    self.assertEqual(text, quiet)


if __name__ == '__main__':
    unittest.main()
