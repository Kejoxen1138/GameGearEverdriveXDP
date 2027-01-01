"""The memory test (ggslots.gg) in the simulator: on a cartridge that shows any page in slot 0, and on ones that do so only in part.
usage: test_slots.py GGSLOTS.gg IMAGE [SCREENSHOT]"""
import os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); ok = True
    flash = bytearray(random.Random(2).randbytes(0x100000)); flash[:len(rom)] = rom
    class Slow(sim.SD):                                  # a card that says 300 times that it is not ready
        busy = 300
        def run(self, c, arg):
            was = self.acmd; super().run(c, arg)
            if c == 41 and was and self.busy: self.busy -= 1; self.out.clear(); self.out.extend([0xFF, 0x01])
    def run(fixed, slow=False):                                      # fixed: part of slot 0 that always shows page 0
        s = sim.Sim(bytes(flash), sys.argv[2], 0x5A); s.skip_splash = False; page_bytes = s.page_bytes
        def view(slot):
            b = bytearray(page_bytes(slot))
            if slot == 0 and fixed: b[slice(*fixed)] = s.flash[slice(*fixed)]
            return bytes(b)
        s.page_bytes = view
        if slow: s.sd = Slow(sys.argv[2])
        before = [bytes(s.flash), bytes(s.sysflash)] + [bytes(x) for x in s.sram]
        for _ in range(1500): s.frame()
        quiet = not s.fatal and not s.vdp_fast and not s.fcount and not s.sd.writes and before == [bytes(s.flash), bytes(s.sysflash)] + [bytes(x) for x in s.sram]
        return s, [r.strip() for r in s.text(base=0) if r.strip(' .')], quiet
    for fixed, want in ((None, 'YYY  YYY'), ((0, 0x400), 'NYY  NYY'), ((0x400, 0x4000), 'YNY  YNY')):
        s, t, quiet = run(fixed); good = sum(x.endswith(want) for x in t) == 3 and quiet and 'You can switch off' in t[-1]
        print('slot 0 fixed at %s: %s %s' % (fixed, 'OK' if good else 'FAILED', '' if good else t)); ok &= good
        if fixed is None and len(sys.argv) > 3: s.shot(sys.argv[3], 3)
        if fixed is None:
            want = t; print(t)
            s, t, quiet = run(None, True); print('slow card:', t[5:7]); get = lambda x: int(x.split()[-1])
            good = quiet and get(t[6]) == 300 and get(t[5]) > get(want[5]) + 10; print('slow card:', 'OK' if good else 'FAILED'); ok &= good
    print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
