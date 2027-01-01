"""A 1 MB game started by the menu that is kept at the end of the game area, which that game erases, and the next power-ons;
and, with OLD_STARTER.mso, this menu started by an older starter (from page 0).
usage: test_big.py GEARMENU.mso GGEDXDP.gg WORK_FOLDER [OLD_STARTER.mso]"""
import os, random, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim, mkfixture, fatimg

if __name__ == '__main__':
    mso, gg = (Path(a).read_bytes() for a in sys.argv[1:3]); d = Path(sys.argv[3]); d.mkdir(parents=True, exist_ok=True); ok = True
    big = bytearray(random.Random(9).randbytes(0x100000)); big[:3] = b'\xf3\x18\xfe'; big[0x7FF0:0x7FF8] = b'TMR SEGA'; big[0x7FE6:0x7FEA] = bytes(4)
    (d / 'ggedxdp.gg').write_bytes(gg); (d / 'AAA Big.gg').write_bytes(big)
    mkfixture.build(d / 'card', True, [d / 'ggedxdp.gg', d / 'AAA Big.gg']); img = str(d / 'card.img'); fatimg.build(str(d / 'card'), img)
    def check(what, t, extra=''):
        global ok
        print('%s: %s %s' % (what, 'OK' if t else 'FAILED', extra)); ok &= bool(t)
    def power_on(system, flash, sram=None):
        global s
        s = sim.Sim(flash, img, os_image=system)
        if sram: s.sram = sram
        s.skip_splash = False
    def launched(limit=900):
        while s.frames < limit:
            s.frame()
            if s.area[0] == 2 and not s.regs_on: return s.bank[1] - 1
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k): s.buttons(k); fr(4); s.buttons(''); fr(14)
    power_on(mso, b'\x76' * 0x100000); t = launched(); s.skip_splash = True; fr(400)
    for _ in range(12):
        if 'AAA Big' in s.text(base=0)[-3] + s.text(base=0)[-2] + s.text(base=0)[-1]: break
        tap('D')
    tap('1'); fr(60); tap('1'); fr(60)
    limit = s.frames + 4000; tap('1')
    while s.frames < limit and not (s.bank[0] == 0 and not s.regs_on): s.frame()
    check('a 1 MB game starts from the kept menu', t == 60 and bytes(s.flash) == bytes(big) and s.bank == [0, 1, 2] and not s.fatal, [r.strip() for r in s.text(base=0) if r.strip(' .')][:4])
    power_on(mso, bytes(s.flash), s.sram); t = launched()
    check('  the next power-on writes the menu again', t == 60 and s.flash[0xF0000:-32] == gg[:-32] and s.flash[0x4000:0xF0000] == big[0x4000:0xF0000] and s.flash[:0x4000] == gg[:0x4000] and not s.fatal)
    power_on(mso, bytes(s.flash), s.sram); check('  and then it starts at once', launched() == 60 and not s.programmed)
    if len(sys.argv) > 4:
        power_on(Path(sys.argv[4]).read_bytes(), b'\x76' * 0x100000); t = launched(); s.skip_splash = True; fr(400)
        check('an older starter: this menu runs from page 0', t == 0 and bytes(s.flash[:0x10000]) == gg and 'OPEN' in ' '.join(s.text(base=0)) and not s.fatal)
    os.remove(img)
    print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
