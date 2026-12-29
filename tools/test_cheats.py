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
from cheatpack import compile_pack, compile_database, ips_changes, import_ips
from machine import Machine, SDCard
from fatinject import inject
from cheatcatalog import extract_catalog, bind_catalog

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
    return compile_pack(base_dat(),manifest,tmp,tmp,allow_unverified=True)


def machine(tmp, game=None, firmware=None, with_cheats=True, standalone=False):
    rom = make_rom(); data = make_pack(tmp, rom)
    sd = fixture_card()
    inject(sd, b'TEST    PCE', rom if game is None else game)
    inject(sd, b'RGPOA   DAT', data if with_cheats and not standalone else base_dat())
    if standalone:
        # Standalone header + unchanged per-game sector records.
        import struct
        n=struct.unpack_from('<H',data,40)[0]
        hdr=bytearray(512); hdr[:4]=b'CHD2'; struct.pack_into('<H',hdr,4,n)
        inject(sd,b'CHEATS  DAT',bytes(hdr)+data[-n*512:])
    m = Machine(firmware if firmware is not None else (ROOT/'out/TOS.PCE').read_bytes(), sd)
    m.run_frames(360)
    return m


def action(m):
    m.press('DOWN',3,10)  # TEST sorts after RGPOA
    m.press('RUN',3,25)
    t = m.text(rows=28)
    assert 'TEST    PCE' in t and 'Load' in t, t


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
            self.assertEqual(compile_pack(base_dat(),manifest,r,p,allow_unverified=True)[-512:-508],b'CHT1')
    def test_standalone(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); rom=make_rom(); (p/'TEST.PCE').write_bytes(rom)
            m=machine(p,standalone=True)
            # CHEATS.DAT sorts before RGPOA and TEST.
            m.press('DOWN',3,10); action(m)
            m.press('SEL',3,25)
            self.assertIn('Single byte',m.text(rows=28))
            w=writes(m); m.press('RUN',3,150)
            expected=bytearray(rom); expected[17]=0x99
            self.assertEqual(bytes(x[2] for x in payload(w)),bytes(expected))
            manifest={'games':[{'rom':'TEST.PCE','sha256':hashlib.sha256(rom).hexdigest(),
                                 'cheats':[{'name':'Single byte','patches':[{'offset':17,'value':0x99}]}]}]}
            output=compile_database(manifest,p,p)
            self.assertEqual(output[:6],b'CHD2\x01\0'); self.assertEqual(len(output),1024)
    def test_catalog(self):
        import io, zipfile
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); rom=make_rom(); (p/'Demo (Japan).pce').write_bytes(rom)
            b=io.BytesIO()
            with zipfile.ZipFile(b,'w') as z:
                z.writestr('Demo (J).ips',b'PATCH\0\0\x11\0\x01\x99EOF')
                z.writestr('Demo (J) Energy.ips',b'PATCH\0\0\x12\0\x01\x88EOF')
                z.writestr('Other (J) [h1].ips',b'PATCH\0\0\x11\0\x01\x99EOF')
            (p/'Other (Japan).pce').write_bytes(rom)
            cat=extract_catalog(b.getvalue())
            self.assertEqual(len(cat['games']),2)
            manifest,skipped=bind_catalog(cat,p)
            self.assertEqual(len(manifest['games']),1)
            self.assertEqual(len(skipped),1)  # never strip revision/hack tags
            self.assertEqual(len(manifest['games'][0]['cheats']),2)
            with self.assertRaisesRegex(ValueError,'unreviewed IPS'):
                compile_database(manifest,p,p)
            self.assertEqual(compile_database(manifest,p,p,allow_unverified=True)[512+8],2)
            mapped={'Other (J) [h1]':{'rom':'Other (Japan).pce','sha256':hashlib.sha256(rom).hexdigest()}}
            manifest,skipped=bind_catalog(cat,p,mapped)
            self.assertEqual(len(manifest['games']),2); self.assertEqual(skipped,[])
            # The imported catalog is data, not firmware source; all entries fit.
            real=json.loads((ROOT/'cheats/kyle-pce-cheats.json').read_text())
            self.assertEqual(len(real['games']),125)
            self.assertEqual(sum(len(x['cheats']) for x in real['games']),154)
            self.assertEqual(sum(len(g['patches']) for x in real['games'] for g in x['cheats']),180)
    def test_reviewed_offsets(self):
        from unittest.mock import patch
        rom=make_rom()
        digest=hashlib.sha256(rom).hexdigest()
        profile=dict(sha256=digest,offset_adjustment=-512,
                     groups={'Lives':[dict(offset=17,value=153,expected=rom[17])]})
        catalog=dict(format='pce-rom-cheat-catalog-v1',games=[dict(source_rom='Demo',
                     cheats=[dict(name='Lives',patches=[dict(offset=529,value=153)])])])
        with tempfile.TemporaryDirectory() as d, patch.dict('cheatpack.PROFILES',{'Demo':profile}):
            root=Path(d)
            path=root/'Demo.pce'
            path.write_bytes(rom)
            manifest,skipped=bind_catalog(catalog,root)
            self.assertFalse(skipped)
            self.assertEqual(len(compile_database(manifest,root,root)),1024)
            edit=manifest['games'][0]['cheats'][0]['patches'][0]
            self.assertEqual(edit['offset'],17)
            edit['offset']=529
            with self.assertRaisesRegex(ValueError,'reviewed profile'):
                compile_database(manifest,root,root,allow_unverified=True)
            profile['groups']['Lives'][0]['expected']=0
            self.assertIn('original byte mismatch',bind_catalog(catalog,root)[1][0]['reason'])
            path.write_bytes(rom[:-1]+bytes([rom[-1]^1]))
            self.assertIn('unsupported ROM revision',bind_catalog(catalog,root)[1][0]['reason'])

    def test_fragmented_database(self):
        # Put the only matching record in the second, deliberately relocated
        # cluster. Other database entries must not be mistaken for this ROM.
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); rom=make_rom(); pack=make_pack(p,rom)
            valid=pack[-512:]; dummy=bytearray(valid); dummy[12:64]=b'NOPE.PCE'.ljust(52,b'\0')
            hdr=bytearray(512); hdr[:4]=b'CHD2'; struct.pack_into('<H',hdr,4,12)
            database=bytes(hdr)+bytes(dummy)*11+valid
            sd=fixture_card(); inject(sd,b'TEST    PCE',rom); inject(sd,b'RGPOA   DAT',base_dat())
            start=inject(sd,b'CHEATS  DAT',database)
            fat=33; datab=1233; spc=8; cluster=(start-datab)//spc+2; target=100
            self.assertGreater(cluster,2)
            # Follow first -> target rather than contiguous first -> second.
            for k in (0,600):
                block=bytearray(sd.block(fat+k))
                struct.pack_into('<I',block,cluster*4,target)
                struct.pack_into('<I',block,(cluster+1)*4,0)
                struct.pack_into('<I',block,target*4,0x0fffffff)
                sd.overlay[fat+k]=bytes(block)
            for j in range(spc):
                old=start+spc+j; new=datab+(target-2)*spc+j
                sd.overlay[new]=sd.block(old); sd.overlay[old]=bytes(512)
            m=Machine((ROOT/'out/TOS.PCE').read_bytes(),sd); m.run_frames(360)
            m.press('DOWN',3,10); action(m); m.press('SEL',3,80)
            self.assertIn('Single byte',m.text(rows=28))
            w=writes(m); m.press('RUN',3,150)
            expected=bytearray(rom); expected[17]=0x99
            self.assertEqual(bytes(x[2] for x in payload(w)),bytes(expected))
    def test_independent_database(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); rom=make_rom(); (p/'TEST.PCE').write_bytes(rom)
            manifest={'games':[{'rom':'TEST.PCE','sha256':hashlib.sha256(rom).hexdigest(),
                                 'cheats':[{'name':'Single byte','patches':[{'offset':17,'value':0x99}]}]}]}
            sd=fixture_card(); inject(sd,b'TEST    PCE',rom)
            inject(sd,b'CHEATS  DAT',compile_database(manifest,p,p))
            m=Machine((ROOT/'out/TOS.PCE').read_bytes(),sd); m.run_frames(360)
            action(m); m.press('SEL',3,25)
            self.assertIn('Single byte',m.text(rows=28))
            w=writes(m); m.press('RUN',3,150)
            expected=bytearray(rom); expected[17]=0x99
            self.assertEqual(bytes(x[2] for x in payload(w)),bytes(expected))
    def test_english_theme_and_language(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); m=machine(p)
            self.assertEqual(m.mpr[2],14)  # legacy DAT: byte 24 = 0
            self.assertIn('Open',m.text(rows=28))
            # Select Portuguese explicitly and persist, then switch back.
            m.press('I',3,20)
            for _ in range(4): m.press('DOWN',3,8)
            m.press('RUN',3,20)
            self.assertEqual(m.mpr[2],3)
            self.assertEqual(m.sd.block(int.from_bytes(m.ram[0x20:0x24],'little'))[24],2)
            m.press('RUN',3,20); self.assertEqual(m.mpr[2],14)
            self.assertEqual(m.sd.block(int.from_bytes(m.ram[0x20:0x24],'little'))[24],1)
            m.press('I',3,20)
            before=list(m.cram[:0x40])
            m.press('SEL',3,20)
            self.assertNotIn('Theme',m.text(rows=4))
            self.assertEqual(before,m.cram[:0x40])
            self.assertIn('Favorites',m.text(rows=28))  # v26: SELECT opens the menu
            m.press('I',3,30)
            action(m)
            colors=list(m.cram[:0x40]); banner=list(m.vram[30*64:32*64])
            m.press('SEL',3,20)
            t=m.text(rows=28)
            self.assertIn('TEST    PCE',t); self.assertIn('Select cheat',t)
            self.assertIn('> Single byte',t)
            self.assertEqual(colors,m.cram[:0x40]); self.assertEqual(banner,m.vram[30*64:32*64])
            m.press('DOWN',3,10); t=m.text(rows=28)
            self.assertIn('> IPS group',t); self.assertNotIn('> Single byte',t)
            self.assertEqual(colors,m.cram[:0x40])
            m.press('I',3,20); self.assertIn('Load',m.text(rows=28))
            # Persisted explicit Portuguese should also localise cheat navigation.
            data=bytearray(make_pack(p,make_rom())); data[24]=2
            sd=fixture_card(); inject(sd,b'TEST    PCE',make_rom()); inject(sd,b'RGPOA   DAT',data)
            m=Machine((ROOT/'out/TOS.PCE').read_bytes(),sd); m.run_frames(360)
            self.assertEqual(m.mpr[2],3)
            m.press('DOWN',3,10); m.press('RUN',3,25); m.press('SEL',3,20)
            self.assertIn('Escolher trapa',m.text(rows=28))
    def test_device(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); m = machine(p)
            action(m)
            m.press('SEL',3,45)
            self.assertIn('Select cheat',m.text(rows=28))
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
            # The emulator restarts the OS instead of the game, so the splash is up again.
            self.assertTrue(m.splash_visible()); m.press('I',3,120)
            action(m); w.clear(); m.press('RUN',3,150)
            self.assertEqual(bytes(x[2] for x in payload(w)),make_rom())
            # Cancel the cheat menu and return to normal loading.
            m = machine(p); action(m); m.press('SEL',3,20); m.press('I',3,20)
            self.assertIn('Load',m.text(rows=28))
            w = writes(m); m.press('RUN',3,150)
            self.assertEqual(bytes(x[2] for x in payload(w)),make_rom())
            # Base DAT (no cheat section) remains compatible.
            m = machine(p,with_cheats=False); action(m); w = writes(m)
            m.press('RUN',3,150)
            self.assertEqual(bytes(x[2] for x in payload(w)),make_rom())

if __name__ == '__main__': unittest.main()
