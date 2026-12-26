"""Capture current English screens and cheat themes from the real emulator.

Uses a synthetic FAT32 fixture and invented demo ROM/patch labels. No source
ROMs, saved card images, or cover artwork downloads are required. Run after
build.py; images are original framebuffer output, scaled 2x by Machine.render.
"""
import argparse
import hashlib
from pathlib import Path
import tempfile
from machine import Machine
from fatinject import inject
from test_cheats import fixture_card, base_dat, make_rom
from cheatpack import compile_database
from build import VERSION_STR_EN

ROOT=Path(__file__).resolve().parent.parent


def boot(theme, root, firmware, capture_splash=None):
    rom=make_rom(); (root/'DEMO.PCE').write_bytes(rom)
    names=['Infinite lives','Infinite energy','Invincible','Unlimited ammo']
    manifest={'games':[{'rom':'DEMO.PCE','sha256':hashlib.sha256(rom).hexdigest(),
                        'cheats':[{'name':name,'patches':[{'offset':17+i,'value':0x99}]} for i,name in enumerate(names)]}]}
    data=bytearray(base_dat()); data[16]=theme; data[24]=1
    sd=fixture_card(); inject(sd,b'DEMO    PCE',rom); inject(sd,b'RGPOA   DAT',bytes(data))
    inject(sd,b'CHEATS  DAT',compile_database(manifest,root,root))
    m=Machine(firmware,sd)
    if capture_splash is not None:
        for _ in range(120):
            m.run_frames(1)
            if sum(1 for r in range(32) for c in range(32) if m.vram[r*64+c]>>12==5)>500:
                m.run_frames(20); m.render(str(capture_splash)); break
        else:
            raise RuntimeError('splash did not appear')
    m.run_frames(400)
    assert m.mpr[2]==14 and 'Open' in m.text(rows=28)
    return m


def select_game(m):
    m.press('DOWN',3,10); m.press('RUN',3,25)
    text=m.text(rows=28)
    assert 'DEMO    PCE' in text and 'Load' in text, text


def select_cheats(m):
    m.press('SEL',3,25)
    text=m.text(rows=28)
    assert 'Select cheat' in text and '> Infinite lives' in text, text


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'docs/screenshots'); args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    firmware=(ROOT/'out/TOS.PCE').read_bytes()
    with tempfile.TemporaryDirectory() as d:
        p=Path(d); m=boot(0,p,firmware,args.out/'splash_en_current.png')
        m.render(str(args.out/'browser_en_current.png'))
        snap=m.snapshot()
        m.press('I',3,35); assert 'Language: English' in m.text(rows=28)
        m.render(str(args.out/'menu_en_current.png'))
        for _ in range(3): m.press('DOWN',3,8)
        m.press('RUN',3,35); assert VERSION_STR_EN in m.text(rows=28)
        m.render(str(args.out/'about_en_current.png'))
        m=Machine.restore(snap); m.press('I',3,25)
        for _ in range(2): m.press('DOWN',3,8)
        m.press('RUN',3,35); assert 'Search game' in m.text(rows=28)
        m.render(str(args.out/'search_en_current.png'))
        m=Machine.restore(snap); select_game(m)
        m.render(str(args.out/'game_actions_en.png'))
        select_cheats(m); m.render(str(args.out/'cheats_en.png'))
        for theme,name in ((5,'cheats_synthwave.png'),(7,'cheats_paper.png')):
            m=boot(theme,p,firmware); select_game(m); select_cheats(m)
            m.press('DOWN',3,10); assert '> Infinite energy' in m.text(rows=28)
            m.render(str(args.out/name))
    print('Captured English splash, browser, menu, About, search, game actions and 3 themes in',args.out)


if __name__=='__main__':
    main()
