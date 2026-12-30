"""Self-contained tests for the Game Gear cheat tools, with made-up ROMs."""
import contextlib, hashlib, io, json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gamegenie as gg, import_libretro as imp, make_gg_card as card


def encode(address, value, expected=None):
    """The inverse of gamegenie.decode, written separately from it."""
    s = '%02X%03X%X' % (value, address & 0xFFF, 0xF - (address >> 12))
    if expected is None: return s[:3] + '-' + s[3:]
    x = expected ^ 0xBA; x = (x << 2 & 0xFF) | x >> 6
    return '%s-%s-%X0%X' % (s[:3], s[3:], x >> 4, x & 15)


def rom(banks=4, **at):
    r = bytearray(banks * gg.BANK)
    for k, v in at.items(): r[int(k[1:], 16)] = v
    return bytes(r)


class Codes(unittest.TestCase):
    def test_known_code(self):           # LD (nn),A becomes LD A,(nn): the usual shape of an "infinite lives" code
        self.assertEqual(gg.decode('3A4-D1F-2A2'), (0x04D1, 0x3A, 0x32))

    def test_round_trip(self):
        for a in (0, 0x1234, 0x3FFF, 0x4000, 0xBFFF, 0xC123):
            for e in (None, 0, 0x32, 0xBA, 0xFF): self.assertEqual(gg.decode(encode(a, 0x5A, e)), (a, 0x5A, e))

    def test_rejects(self):
        for bad in ('', '3A4D1F', '00C-0A9-09', '3A4-D1F-2A', '3A4-D1G', '00C0:A909'):
            with self.assertRaises(ValueError): gg.decode(bad)

    def test_first_bank(self):
        r = rom(x04D1=0x32)
        self.assertEqual(gg.edits(['3A4-D1F-2A2'], r), {0x4D1: (0x32, 0x3A)})
        with self.assertRaisesRegex(ValueError, 'expects 32'): gg.edits(['3A4-D1F-2A2'], rom())

    def test_paged_area_changes_every_matching_bank(self):
        r = rom(x5000=7, xD000=7)
        self.assertEqual(sorted(gg.edits([encode(0x5000, 9, 7)], r)), [0x5000, 0xD000])
        self.assertEqual(sorted(gg.edits([encode(0x9000, 9, 7)], r)), [0x5000, 0xD000])
        with self.assertRaisesRegex(ValueError, 'no bank'): gg.edits([encode(0x5000, 9, 8)], r)
        with self.assertRaisesRegex(ValueError, 'bank is unknown'): gg.edits([encode(0x5000, 9)], r)

    def test_ram_conflict_and_no_change(self):
        for codes, why in (([encode(0xC100, 1, 0)], 'RAM'), ([encode(5, 1), encode(5, 2)], 'same byte'), ([encode(5, 0)], 'nothing')):
            with self.assertRaisesRegex(ValueError, why): gg.edits(codes, rom())


class Import(unittest.TestCase):
    def test_release_matching(self):
        for source, release, want in (
                ('Hook (USA) (Game Genie)', 'Hook (USA)', 'exact'),
                ('A _ B (USA, Europe)', 'A & B (USA, Europe, Brazil) (En)', 'exact'),
                ('Long Name _ Short (World) (Rev 1)', 'Short (World) (Rev A)', 'exact'),
                ('Hook (World)', 'Hook (Japan) (En)', 'title'), ('Hook (USA)', 'Hook (Japan)', 'title'),
                ('Hook (USA)', 'Hook (USA) (Rev A)', 'title'),
                ('Hook (USA)', 'Hook (USA) (Beta)', None), ('Hook (J) [T+Eng]', 'Hook (Japan)', None),
                ('Hook (diff) (USA)', 'Hook (USA)', None), ('Hook 2 (USA)', 'Hook (USA)', None)):
            self.assertEqual(imp.match(source, release), want, (source, release))

    def test_only_rom_codes(self):
        got, other = imp.read_cheats('cheat0_desc = "A  b"\ncheat0_code = "3a4-d1f-2a2+3A4-D1F"\ncheat1_desc = "R"\n'
                                     'cheat1_code = "00C0:A909"\ncheat2_desc = "S"\ncheat2_code = "%s"\n' % encode(0xC100, 1))
        self.assertEqual((got, other), ([('A b', ['3A4-D1F-2A2', '3A4-D1F'])], 2))

    def test_shipped_list(self):
        d = json.loads(card.DATABASE.read_text(encoding='utf-8'))
        self.assertEqual(len({g['sha1'] for g in d['games']}), len(d['games']))
        for g in d['games']:
            self.assertTrue(g['cheats'])
            for c in g['cheats']:
                codes = [gg.decode(x) for x in c['codes']]
                self.assertTrue(all(x.address < 0xC000 for x in codes))
                self.assertTrue(c['match'] == 'exact' or all(x.expected is not None for x in codes), c)


class Card(unittest.TestCase):
    def test_whole_run(self):
        r = rom(x04D1=0x32)
        cheats = [{'name': n, 'codes': [c], 'source': 's', 'match': m} for n, c, m in
                  (('Fits', '3A4-D1F-2A2', 'title'), ('Wrong byte', encode(0x10, 1, 9), 'exact'))]
        db = {'games': [{'name': 'Made up (World)', 'sha1': hashlib.sha1(r).hexdigest(), 'cheats': cheats}]}
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); roms = t / 'roms'; (roms / 'sub').mkdir(parents=True)
            files = {'any name é.gg': r, 'sub/copier.GG': bytes(512) + r, 'other.gg': rom(2), 'big.gg': bytes(card.MAX_ROM + 1024)}
            for n, b in files.items(): (roms / n).write_bytes(b)
            (t / 'db.json').write_text(json.dumps(db)); saved = card.DATABASE; card.DATABASE = t / 'db.json'
            try:
                with contextlib.redirect_stdout(io.StringIO()): card.main([str(roms), '--out', str(t / 'out')])
                with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                    card.main([str(roms), '--out', str(t / 'out')])              # never overwrites
            finally: card.DATABASE = saved
            got = json.loads((t / 'out/cheats.json').read_text(encoding='utf-8'))['games']
            text = (t / 'out/report.txt').read_text(encoding='utf-8')
            self.assertEqual({g['file'] for g in got}, {'any name é.gg', 'sub/copier.GG'})
            for g in got:
                self.assertEqual([c['edits'] for c in g['cheats']], [[{'offset': 0x4D1, 'old': 0x32, 'new': 0x3A}]])
                self.assertEqual([b[0] for b in g['left_out']], ['Wrong byte'])
            pack = (t / 'out/GEARMENU/cheats.gmc').read_bytes()
            self.assertEqual((pack[:5], pack[8:10], len(pack)), (b'GMCH\2', b'\2\0', 512 * 6))
            self.assertEqual(pack[1024:1024 + 28], b'\1' + b'Fits'.ljust(21, b'\0') + bytes([1, 0xD1, 4, 0x3A, 0x32, 1]))
            self.assertIn('made for another release', text); self.assertIn('Without cheats: 2', text)
            self.assertEqual({n: (roms / n).read_bytes() for n in files}, files)

    def test_menu_limits(self):
        c = [{'name': 'n%d' % i, 'codes': ['3A4-D1F-2A2'] * (9 if i == 0 else 1), 'match': 'title' if i < 5 else 'exact', 'edits': []}
             for i in range(25)]
        got = card.menu_cheats(c)
        self.assertEqual([x['name'] for x in got], ['n%d' % i for i in range(5, 21)])
        same = [{'file': '%s/A.gg' % d, 'cheats': [x]} for d, x in zip('ab', got)]
        with self.assertRaisesRegex(ValueError, 'share the name'): card.cheat_file(same)


if __name__ == '__main__':
    unittest.main()
