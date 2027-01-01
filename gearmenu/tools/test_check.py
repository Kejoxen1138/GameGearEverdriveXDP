"""The cartridge check (ggcheck.gg) in the simulator: what it says, what it saves, and that it changes nothing in the cartridge.
usage: test_check.py GGCHECK.gg GEARMENU.mso IMAGE [SCREENSHOT_FOLDER]"""
import os, random, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from test_save import Fat

if __name__ == '__main__':
    rom, mso = (open(a, 'rb').read() for a in sys.argv[1:3]); img = sys.argv[3]; work = img + '.run'; ok = True
    shots = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    if shots: shots.mkdir(parents=True, exist_ok=True)
    def check(what, t, extra=''):
        global ok
        print('%s: %s %s' % (what, 'OK' if t else 'FAILED', extra)); ok &= bool(t)
    r = random.Random(1)
    boot = bytearray(r.randbytes(0x8000)); boot[0x1FE:0x202] = b'\xe6\x28\xfe\x28'          # across two sectors
    spare = bytearray(mso); spare[0x200] = 8
    def run(system, breaks=False):
        sim.clone(img, work)
        s = sim.Sim(rom, work, 0x5A); s.skip_splash = False; s.sysflash[:] = bytes(system).ljust(0x20000, b'\xff')
        before = [bytes(x) for x in s.sram] + [bytes(s.flash), bytes(s.sysflash)]
        if breaks:                                                        # a cartridge that ignores the switch to the system area
            page = s.page_bytes
            def page_bytes(slot):
                s.area[slot] = 2
                return page(slot)
            s.page_bytes = page_bytes
        while s.frames < 6000:
            for _ in range(20): s.frame()
            t = ' / '.join(x.strip() for x in s.text(base=0) if x.strip(' .'))
            if 'switch off' in t or "can't" in t or 'not' in t: break
        f = Fat(work); c, size = f.find('ggcheck.bin'); saved = b''.join(f.sec(l) for l in f.lbas(c, 256))
        quiet = not s.fatal and not s.vdp_fast and not s.erased and not s.programmed and not s.syserased and not s.fcount
        quiet &= before == [bytes(x) for x in s.sram] + [bytes(s.flash), bytes(s.sysflash)]
        quiet &= set(s.sd.writes) <= set(f.lbas(c, 256))
        return s, t, saved, quiet
    full = bytes(boot) + bytes(spare) + mso
    s, t, saved, quiet = run(full)
    if shots: s.shot(shots / 'check.png', 3)
    check('spare menu there', t.count('YES') == 4 and '008' in t and '100' in t and quiet, t)
    check('  saved file == system area', saved == full.ljust(0x20000, b'\xff'), 'after %d frames' % s.frames)
    s, t, saved, quiet = run(bytes(r.randbytes(0x10000)) + mso)
    check('no spare menu: says NO', 'NO' in t.split('Same')[0] and '?' in t and quiet, t)
    s, t, saved, quiet = run(full, True)
    check('system area cannot be read: says so', "can't" in t and quiet, t)
    os.remove(work)
    print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
