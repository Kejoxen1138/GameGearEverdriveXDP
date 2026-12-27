import struct
from test_cheats import Machine, fixture_card, base_dat, inject, make_rom, ROOT
from artpack import name_hash
import unittest
import os


class ArtSwitch(unittest.TestCase):
    def test_buffers(self):
        rom = (ROOT / "out" / os.getenv("XDP_TEST_ROM", "TOS.PCE")).read_bytes()
        sd=fixture_card()
        data=bytearray(base_dat())
        for i in range(2):
            name='GAME000%dPCE'%i
            inject(sd,name.encode(),make_rom())
            struct.pack_into('<HHI',data,11*512+i*8,*name_hash(name),len(data)//512)
            data.extend(b'RGA1'+bytes(4)+bytes([i+1,0])*16+bytes(472)+bytes([i+1])*6144)
        inject(sd,b'GAME0002PCE',make_rom())
        inject(sd,b'RGPOA   DAT',bytes(data))

        m = Machine(rom, sd)
        m.run_frames(390)
        last = None
        for key, value in [(None,1), ('DOWN',2), ('UP',1), ('RUN',1), ('RIGHT',2),
                           ('LEFT',1), ('I',1), ('DOWN',2), ('DOWN',0), ('UP',2)]:
            if key:
                m.press(key,3,55)
            if not value:
                self.assertEqual(list(m.vram[0x7f00:0x7f18]), [0]*24)
                last = None
                continue
            slot = m.vram[0x7f03] & 15
            self.assertIn(slot, (0,1))
            for i in range(6):
                base = 0x7f00 + 4*i
                self.assertEqual(m.vram[base+2], 0x200 + slot*128 + i*16)
                self.assertEqual(m.vram[base+3], 0x3180 | slot)
            for bank, color in [(slot,value)] + ([last] if last else []):
                start = 0x4000 + bank*4096
                self.assertEqual(set(m.vram[start:start+3072]), {color*257})
                self.assertEqual(set(m.cram[256+16*bank:272+16*bank]), {color})
            if last:
                self.assertNotEqual(slot,last[0])
            last = slot,value
