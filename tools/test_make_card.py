"""make_card: cheats are matched by ROM contents, whatever the file is called."""
import hashlib, struct, tempfile, unittest
from pathlib import Path
from make_card import find_roms, match_cheats
from cheatpack import compile_database


class MakeCard(unittest.TestCase):
    def test_match(self):
        rom = bytes(range(256)) * 512; other = b'\x11' * 0x2000
        db = {'games': [{'rom': 'X\\Original name.pce', 'sha256': hashlib.sha256(rom).hexdigest(),
                         'cheats': [{'name': 'Lives', 'patches': [{'offset': 5, 'expected': 5, 'value': 9}]}]}]}
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / 'sub').mkdir()
            (d / 'sub' / 'My name.PCE').write_bytes(rom)
            (d / 'Headered.pce').write_bytes(bytes(512) + rom)
            (d / 'Unknown.pce').write_bytes(other)
            (d / ('L' * 52 + '.pce')).write_bytes(rom)
            (d / 'TOS.PCE').write_bytes(other); (d / 'notes.txt').write_text('x')
            roms = find_roms(d); self.assertEqual(len(roms), 4)
            man, notes = match_cheats(d, roms, db)
            self.assertEqual([Path(g['rom']).name for g in man['games']], ['My name.PCE'])
            text = '\n'.join(notes)
            for part in ('Headered.pce: has a 512-byte copier header; remove it', 'Unknown.pce: no cheats', '1..51'):
                self.assertIn(part, text)
            data = compile_database(man, d, d, allow_unverified=True)
            self.assertEqual(struct.unpack_from('<H', data, 4)[0], 1)
            self.assertIn(b'MY NAME.PCE\0', data)


if __name__ == '__main__':
    unittest.main()