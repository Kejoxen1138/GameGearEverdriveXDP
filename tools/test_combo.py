from test_cheats import (Path, tempfile, unittest, machine, writes, payload, make_rom,
                         fixture_card, inject, compile_database, Machine, ROOT, hashlib)


class Combo(unittest.TestCase):
    def test_badge_and_combination(self):
        with tempfile.TemporaryDirectory() as d:
            m = machine(Path(d), standalone=True)
            m.press('DOWN',3,14)
            self.assertNotIn('CHEATS',m.text(rows=2))
            m.press('DOWN',3,24)
            self.assertIn('CHEATS',m.text(rows=2),m.text(rows=28))
            m.press('UP',3,12)
            self.assertNotIn('CHEATS',m.text(rows=2))
            m.press('DOWN',3,14)
            m.press('RUN',3,25)
            m.press('SEL',3,25)
            self.assertIn('SEL: toggle',m.text(rows=28))
            m.press('SEL',3,12)
            m.press('DOWN',3,12)
            m.press('SEL',3,12)
            self.assertEqual(m.text(rows=18).count('+'),2,m.text(rows=28))
            w=writes(m)
            m.press('RUN',3,160)
            expected=bytearray(make_rom())
            expected[17]=0x99
            expected[511:513]=bytes([0xa1,0xa2])
            expected[8193:8195]=b'ZZ'
            self.assertEqual(bytes(v for _,_,v in payload(w)),bytes(expected))

    def test_sorted_and_conflicting(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            b=make_rom()
            (root/'TEST.PCE').write_bytes(b)
            groups=[dict(name='Group '+str(i),patches=[dict(offset=j,value=b[j]^1) for j in offsets])
                    for i,offsets in enumerate([[8193,9000],[1,511,514],[1],range(40,56)])]
            g=dict(rom='TEST.PCE',sha256=hashlib.sha256(b).hexdigest(),cheats=groups)
            sd=fixture_card()
            inject(sd,b'TEST    PCE',b)
            inject(sd,b'CHEATS  DAT',compile_database(dict(games=[g]),root,root))
            m=Machine((ROOT/'out/TOS.PCE').read_bytes(),sd)
            m.run_frames(360)
            m.press('DOWN',3,18)
            m.press('RUN',3,25)
            w=writes(m)
            for keys in ('DOWN SEL DOWN SEL','SEL UP SEL','SEL DOWN SEL'):
                m.press('SEL',3,20)
                for key in keys.split():
                    m.press(key,3,12)
                if keys.startswith('SEL DOWN'):
                    m.press('RUN',3,160)
                    expected=bytearray(b)
                    for j in (1,511,514,8193,9000):
                        expected[j]^=1
                    self.assertEqual(bytes(v for _,_,v in payload(w)),bytes(expected))
                else:
                    m.press('RUN',3,24)
                    self.assertIn('Overlap',m.text(rows=28),m.text(rows=28))
                    self.assertFalse(w)
                    m.press('I',3,20)


if __name__=='__main__':
    unittest.main()
