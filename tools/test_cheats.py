"""Synthetic, self-contained cheatpack + firmware emulator tests (no game ROMs).
Run after tools/build.py. The emulated card never writes a real SD card.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cheatpack import compile_pack, ips_changes, import_ips
from machine import Machine, SDCard
from fatinject import inject

ROOT = Path(__file__).resolve().parent.parent


def base_dat():
    out = bytearray(12 * 512)
    out[:16] = b'RGPOA-DAT-v3\0\0\0\0'
    out[17:19] = b'\x01\x03'
    out[26] = 1  # music off, simplify flash timing checks
    for n in range(1, 11):
        p = n * 512
        out[p:p+12] = b'RGPOA-SLOT' + (b'F' if n < 9 else b'R') + bytes([n])
    return bytes(out)


def fixture_card():
    sd = SDCard(image=b'')
    mbr = bytearray(512)
    part = 1; spc = 8; res = 32; fsz = 600; total = 530000
    mbr[0x1c2] = 0x0c
    struct.pack_into('<II', mbr, 0x1c6, part, total)
    mbr[510:] = b'\x55\xaa'
    b = bytearray(512)
    b[:3] = b'\xeb\x58\x90'; b[3:11] = b'MSDOS5.0'
    struct.pack_into('<H', b, 11, 512)
    b[13] = spc; struct.pack_into('<H', b, 14, res)
    b[16] = 2; b[21] = 0xf8
    struct.pack_into('<I', b, 28, part)
    struct.pack_into('<I', b, 32, total)
    struct.pack_into('<I', b, 36, fsz)
    struct.pack_into('<I', b, 44, 2)
    b[66] = 0x29; b[71:82] = b'TEST       '; b[82:90] = b'FAT32   '
    b[510:] = b'\x55\xaa'
    fat = bytearray(512)
    struct.pack_into('<III', fat, 0, 0x0ffffff8, 0xffffffff, 0x0fffffff)
    sd.overlay.update({0: bytes(mbr), part: bytes(b), part+res: bytes(fat)})
    return sd


def make_rom():
    return bytes((i * 13 + 19) & 255 for i in range(16384))


def make_pack(tmp, rom):
    (tmp/'TEST.PCE').write_bytes(rom)
    # multi-record IPS exercising both banks and a sector edge
    ips = b'PATCH' + b'\x00\x01\xff\x00\x02\xa1\xa2' + b'\x00\x20\x01\x00\x00\x00\x02\x5a' + b'EOF'
    (tmp/'demo.ips').write_bytes(ips)
    manifest = {'games':[{'rom':'TEST.PCE','sha256':hashlib.sha256(rom).hexdigest(),
                         'cheats':[{'name':'Single byte','patches':[{'offset':17,'value':0x99}]},
                                   {'name':'IPS group','ips':'demo.ips'}]}]}
    return compile_pack(base_dat(),manifest,tmp,tmp)


def machine(tmp, game=None, firmware=None, with_cheats=True):
    rom = make_rom(); data = make_pack(tmp, rom)
    sd = fixture_card()
    inject(sd, b'TEST    PCE', rom if game is None else game)
    inject(sd, b'RGPOA   DAT', data if with_cheats else base_dat())
    m = Machine(firmware if firmware is not None else (ROOT/'out/TOS.PCE').read_bytes(), sd)
    m.run_frames(360)
    return m


def action(m):
    m.press('DOWN',3,10)  # TEST sorts after RGPOA
    m.press('RUN',3,25)
    t = m.text(rows=28)
    assert 'TEST    PCE' in t and 'Carregar' in t, t


def writes(m):
    allw = []
    orig = m.write
    def w(a,v):
        if 0x40 <= m.mpr[a >> 13] < 0xf8:
            allw.append((m.mpr[a >> 13], a & 0x1fff, v))
        orig(a,v)
    m.write = w
    return allw


def payload(w):
    # AMD command burst marker $56 at $aaa; the next four consecutive data
    # writes are the SD payload. Preserve exact ordering and raw addresses.
    out = []
    i = 0
    while i < len(w):
        bank, off, v = w[i]
        if off == 0xaaa and v == 0x56:
            out.extend(w[i+1:i+5]); i += 5
        else:
            i += 1
    return out


class Cheats(unittest.TestCase):
    def test_pack(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); rom = make_rom(); packed = make_pack(p, rom)
            self.assertEqual(packed[32:36],b'CHDB')
            self.assertEqual(struct.unpack_from('<IH',packed,36),(12,1))
            s = packed[-512:]; self.assertEqual(s[:4],b'CHT1'); self.assertEqual(s[8],2)
            self.assertEqual(struct.unpack_from('<BHBB',s,96),(0x40,0x6011,rom[17],0x99))
            self.assertEqual(s[64+112+24],4)
            self.assertEqual(ips_changes((p/'demo.ips').read_bytes(),len(rom)),{511:0xa1,512:0xa2,8193:0x5a,8194:0x5a})
            with self.assertRaises(ValueError): ips_changes(b'PATCH\0\0\x01\0\x02\xff',len(rom))
            with self.assertRaises(ValueError): ips_changes(b'PATCHEOF\0\0\0',len(rom))
    def test_import(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); r=p/'roms'; r.mkdir(); i=p/'patches'; i.mkdir()
            rom=make_rom(); (r/'TEST.PCE').write_bytes(rom)
            (i/'test.ips').write_bytes(b'PATCH\0\0\x11\0\x01\x99EOF')
            (i/'unmatched.ips').write_bytes(b'PATCHEOF')
            manifest, skipped=import_ips(r,i,p)
            self.assertEqual(len(manifest['games']),1)
            self.assertEqual(len(skipped),1)
            self.assertEqual(manifest['games'][0]['sha256'],hashlib.sha256(rom).hexdigest())
            self.assertEqual(compile_pack(base_dat(),manifest,r,p)[-512:-508],b'CHT1')
    def test_device(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); m = machine(p)
            action(m)
            m.press('SEL',3,45)
            self.assertIn('SELECT CHEAT',m.text(rows=28))
            self.assertIn('Single byte',m.text(rows=28))
            self.assertIn('IPS group',m.text(rows=28))
            m.press('DOWN',3,10)
            w = writes(m); m.press('RUN',3,150)
            clean = machine(p); action(clean); w0 = writes(clean); clean.press('RUN',3,150)
            a,b = payload(w0),payload(w)
            self.assertEqual(len(a),16384); self.assertEqual(len(b),len(a))
            self.assertEqual(bytes(x[2] for x in a),make_rom())
            self.assertEqual([(i,x[2],y[2]) for i,(x,y) in enumerate(zip(a,b)) if x!=y],
                             [(i,make_rom()[i],v) for i,v in [(511,0xa1),(512,0xa2),(8193,0x5a),(8194,0x5a)]])
            # Wrong expected byte must block before any flash programming.
            wrong=bytearray(make_rom()); wrong[17]^=1
            bad=machine(p,bytes(wrong)); action(bad); bad.press('SEL',3,45)
            wb=writes(bad); bad.press('RUN',3,40)
            self.assertIn('Patch rejected',bad.text(rows=28)); self.assertEqual(wb,[])

    def test_large_rom(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); rom=make_rom()*8
            (p/'BIG.PCE').write_bytes(rom)
            edits={17:0x99,65536:0x88,131071:0x77}
            manifest={'games':[{'rom':'BIG.PCE','sha256':hashlib.sha256(rom).hexdigest(),
                                'cheats':[{'name':'Boundary test','patches':[
                                    {'offset':i,'value':v} for i,v in edits.items()]}]}]}
            pack=compile_pack(base_dat(),manifest,p,p)
            sd=fixture_card(); inject(sd,b'BIG     PCE',rom); inject(sd,b'RGPOA   DAT',pack)
            m=Machine((ROOT/'out/TOS.PCE').read_bytes(),sd); m.run_frames(360)
            m.press('RUN',3,25); m.press('SEL',3,25)
            self.assertIn('Boundary test',m.text(rows=28))
            w=writes(m); m.press('RUN',3,900)
            expected=bytearray(rom)
            for i,v in edits.items(): expected[i]=v
            self.assertEqual(bytes(x[2] for x in payload(w)),bytes(expected))
    def test_single_and_normal(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            m = machine(p); action(m); m.press('SEL',3,20)
            w = writes(m); m.press('RUN',3,150)
            patched = bytearray(make_rom()); patched[17] = 0x99
            self.assertEqual(bytes(x[2] for x in payload(w)), bytes(patched))
            # After a patched load, a normal load must not reuse the overlay.
            action(m); w.clear(); m.press('RUN',3,150)
            self.assertEqual(bytes(x[2] for x in payload(w)),make_rom())
            # Cancel the cheat menu and return to normal loading.
            m = machine(p); action(m); m.press('SEL',3,20); m.press('I',3,20)
            self.assertIn('Carregar',m.text(rows=28))
            w = writes(m); m.press('RUN',3,150)
            self.assertEqual(bytes(x[2] for x in payload(w)),make_rom())
            # Base DAT (no cheat section) remains compatible.
            m = machine(p,with_cheats=False); action(m); w = writes(m)
            m.press('RUN',3,150)
            self.assertEqual(bytes(x[2] for x in payload(w)),make_rom())

if __name__ == '__main__': unittest.main()
