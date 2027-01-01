"""The system version starting the full menu by itself at power-on, in the simulator.
usage: test_boot.py GEARMENU.mso GGEDXDP.gg IMAGE_WITH_GGEDXDP IMAGE_WITHOUT_IT"""
import os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from test_save import Fat, PATTERN

if __name__ == '__main__':
    mso, gg = (open(a, 'rb').read() for a in sys.argv[1:3]); work = sys.argv[3] + '.run'; ok = True
    sim.clone(sys.argv[3], work)
    def check(what, t, extra=''):
        global ok
        print('%s: %s %s' % (what, 'OK' if t else 'FAILED', extra)); ok &= bool(t)
    def power_on(card, flash=b'\x76' * 0x100000, sram=None, hold='', noise=0):
        global s
        s = sim.Sim(flash, card, os_image=mso); s.sys0 = bytes(s.sysflash)
        if sram: s.sram = [bytearray(x) for x in sram]
        s.buttons(hold)
        if noise:                                       # a real power-on leaves anything in the memories
            r = random.Random(noise); s.vdp.vram[:] = r.randbytes(0x4000); s.vdp.cram[:] = r.randbytes(64); s.vdp.first = 0x55
            s.mem[0xC000:0xDFF0] = r.randbytes(0x1FF0)
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(10)
    def scr(): return ' / '.join(r.strip() for r in s.text(base=0) if r.strip(' .'))
    def started(limit=900):                          # a game-area program was started
        while s.frames < limit:
            fr(1)
            if s.area[0] == 2 and not s.regs_on and s.programmed: return True
        return False
    def clean(): return not s.fatal and not s.vdp_fast and not s.syserased and bytes(s.sysflash) == s.sys0
    def record(name, save):
        p1 = bytearray(0x4000); p1[:len(name)] = name; p1[0x201:0x203] = b'\x55\xaa'
        return [save, p1]
    def small(): return 'GGEDXDP' in scr() and s.area[0] == 0 and not s.programmed and not s.erased

    power_on(work); t = started(); n = s.frames
    check('1. power-on starts the full menu from the card', t and bytes(s.flash[:len(gg)]) == gg and clean(), 'after %d frames, not counting flash erase time' % n)
    s.skip_splash = True; fr(400); check('   and it works', 'Game Gear' in scr() and '1:OPEN' in scr() and not s.fatal, scr()[:60])

    fat = Fat(work); c, size = fat.find('SAVE/Hook (USA).srm'); where = fat.lbas(c, 32)
    power_on(work, sram=record(b'Hook (USA).gg', PATTERN)); t = started()
    check('2. after a game, its save goes to the card first', t and b''.join(Fat(work).sec(l) for l in where) == PATTERN and set(s.sd.writes) <= set(where) and clean())

    power_on(work, sram=record(b'No such game.gg', PATTERN)); t = started(600)
    check('3. a save with no file on the card is not erased: small menu', not t and small() and bytes(s.sram[0]) == PATTERN and clean(), scr()[:50])

    power_on(work, sram=record(b'No such game.gg', bytes(0x4000)))
    check('   a game without a save does not stop it', started() and clean())

    power_on(work, hold='S'); fr(60); s.buttons(''); t = started(500)
    check('4. START held: small menu', not t and small() and clean(), scr()[:50])

    power_on(sys.argv[4]); t = started(600)
    check('5. no ggedxdp.gg on the card: small menu', not t and small() and clean(), scr()[:50])

    power_on(None); t = started(600)
    check('6. no card: says so', not t and 'NO SD CARD' in scr() and clean(), scr()[:50])

    for noise in (1, 2, 3):
        power_on(work, noise=noise, hold='S'); fr(60); s.buttons(''); fr(60); a = s.vdp.render(gg=True); t1 = clean()
        power_on(work, hold='S'); fr(60); s.buttons(''); fr(60); t1 &= a.tobytes() == s.vdp.render(gg=True).tobytes()
        power_on(work, noise=noise); t = started(); fr(1); t &= t1 and bytes(s.flash[:len(gg)]) == gg and clean()
        check('7. same picture and same start with random memory contents (%d)' % noise, t)
    os.remove(work)
    print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
