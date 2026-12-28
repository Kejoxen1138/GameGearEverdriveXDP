import json
import struct
import unittest
from pathlib import Path
from artlink import index, link
from artpack import name_hash


def pack():
    d = bytearray(b'RGPOA-DAT-v3'.ljust(75 * 512, b'\0'))
    d[17] = 64
    key = name_hash('Old Name (Japan).pce')
    struct.pack_into('<HHI', d, (11 + ((key[0] ^ key[1]) & 63)) * 512, *key, 75)
    return bytes(d) + b'RGA1'.ljust(13 * 512, b'\1')


class ArtLink(unittest.TestCase):
    def test_link(self):
        old = pack()
        new = link(old, {'New Name (USA).pce': 'Old Name (Japan).pce'})
        self.assertEqual(index(new)[name_hash('New Name (USA).pce')], 75)
        self.assertEqual(index(new)[name_hash('Old Name (Japan).pce')], 75)
        self.assertEqual((len(new), new[:11*512], new[75*512:]), (len(old), old[:11*512], old[75*512:]))
        self.assertEqual(link(new, {'New Name (USA).pce': 'Old Name (Japan).pce'}), new)

    def test_missing_source(self):
        with self.assertRaises(ValueError):
            link(pack(), {'A.pce': 'Absent.pce'})

    def test_shipped_links_fit_the_cheat_name_limit(self):
        p = Path(__file__).resolve().parents[1] / 'artwork' / 'links.json'
        for name in json.loads(p.read_text(encoding='utf-8')):
            self.assertLessEqual(len(name), 51, name)


if __name__ == '__main__':
    unittest.main()
