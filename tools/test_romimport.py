import hashlib
import unittest
from romimport import resolve


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.rom = bytes.fromhex('1122334455')
        self.edit = dict(pattern='112233',at=1,expected='22',value='ff')
        self.entry = dict(name='Test',author='Test',url='local',title='Test',edits=[self.edit])

    def test_pattern(self):
        self.assertEqual(resolve(self.entry,self.rom)['patches'],
                         [dict(offset=1,expected=34,value=255)])

    def test_ambiguous(self):
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            resolve(self.entry,self.rom*2)
        self.edit.update(pattern='111111',expected='11')
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            resolve(self.entry,bytes.fromhex('11111111'))

    def test_conflict(self):
        self.entry['edits'].append(dict(self.edit,value='aa'))
        with self.assertRaisesRegex(ValueError,'conflicting'):
            resolve(self.entry,self.rom)

    def test_offset(self):
        self.entry['edits'] = [dict(offset=2,expected='33',value='ff')]
        with self.assertRaisesRegex(ValueError,'require'):
            resolve(self.entry,self.rom)
        self.entry['sha256'] = hashlib.sha256(self.rom).hexdigest()
        self.assertEqual(resolve(self.entry,self.rom)['patches'][0]['offset'],2)
        with self.assertRaisesRegex(ValueError,'revision'):
            resolve(self.entry,self.rom+b'x')
        self.entry['edits'][0]['expected']='44'
        with self.assertRaisesRegex(ValueError,'original'):
            resolve(self.entry,self.rom)

    def test_noop(self):
        self.edit['value']='22'
        with self.assertRaises(ValueError):
            resolve(self.entry,self.rom)
