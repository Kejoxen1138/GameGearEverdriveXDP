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
    def started(limit=900, page=60):                 # a program in the game area was started from this page
        while s.frames < limit:
            fr(1)
            if s.area[0] == 2 and not s.regs_on: return s.bank == [0, page + 1, page + 2]
        return False
    def kept(): return bytes(s.flash[:0x4000]) == gg[:0x4000] and bytes(s.flash[60 * 0x4000:-32]) == gg[:-32] and s.flash[-32:-28] == b'GGR1'
    def same(save): return bytes(s.sram[0]) == bytes(save[0]) and bytes(s.sram[1][:0x203]) == bytes(save[1][:0x203])     # the save and the last game's name
    def quick(): return started() and not s.erased and not s.programmed and kept() and clean()
    def patch(off, data):                            # change ggedxdp.gg on the card
        fat = Fat(work); c, size = fat.find('ggedxdp.gg'); lba = fat.lbas(c, 128)[off // 512]; b = bytearray(fat.sec(lba)); fat.f.close()
        old = bytes(b[off % 512:off % 512 + len(data)]); b[off % 512:off % 512 + len(data)] = data
        with open(work, 'r+b') as f: f.seek(lba * 512); f.write(b)
        return old
    def clean(): return not s.fatal and not s.vdp_fast and not s.syserased and bytes(s.sysflash) == s.sys0
    def record(name, save):
        p1 = bytearray(0x4000); p1[:len(name)] = name; p1[0x201:0x203] = b'\x55\xaa'
        return [save, p1]
    def small(): return 'GGEDXDP' in scr() and s.area[0] == 0 and not s.programmed and not s.erased

    random_flash = random.Random(5).randbytes(0x100000)
    power_on(work, random_flash); fr(28); t = 'Starting...' in scr() and not s.sd.reads
    check('0. a picture comes before the card is read', t, scr()[:60])
    t = started(); n = s.frames
    check('1. first power-on: the full menu goes to the end of the game area and starts', t and kept() and bytes(s.flash[0x4000:60 * 0x4000]) == random_flash[0x4000:60 * 0x4000] and clean(), 'after %d frames, not counting flash erase time' % n)
    s.skip_splash = True; fr(400); check('   and it works', 'Game Gear' in scr() and '1:OPEN' in scr() and not s.fatal, scr()[:60])
    flash = bytes(s.flash)
    power_on(work, flash); t = quick(); n = s.frames; check('   second power-on: starts at once, without writing anything', t, 'after %d frames' % n)
    s.skip_splash = True; fr(400); check('   and it works', 'Game Gear' in scr() and '1:OPEN' in scr() and not s.fatal, scr()[:60])

    save = record(b'Hook (USA).gg', PATTERN)
    power_on(work, flash, save); t = quick() and same(save) and not s.sd.writes
    check('   the last game\'s save is not touched at power-on', t)
    fat = Fat(work); c, size = fat.find('SAVE/Hook (USA).srm'); where = fat.lbas(c, 32)
    s.skip_splash = True; fr(300); tap('1'); fr(60); tap('1'); fr(60); tap('1'); t = False
    while s.frames < 4000 and not t: fr(1); t = s.bank[0] == 0 and not s.regs_on and s.programmed
    game = bytes(s.flash[:0x4000])
    check('   and goes to the card when the next game starts', t and b''.join(Fat(work).sec(l) for l in where) == PATTERN and set(s.sd.writes) <= set(where) and s.flash[60 * 0x4000:] == flash[60 * 0x4000:] and clean(), game[:4].hex())
    power_on(work, bytes(s.flash), s.sram); t = started()
    check('   after that game: only its first 16 KB are replaced by the menu\'s', t and kept() and sorted(s.erased) == [0, 0x2000] and s.programmed <= 0x4000 and clean(), 'after %d frames, not counting flash erase time' % s.frames)
    power_on(work, bytes(s.flash), s.sram); check('   and then it starts at once again', quick())
    for n in (0, 1, 0x1000, 0x3F80):                     # the power goes while those 16 KB are written
        f = bytearray(flash); f[:0x4000] = gg[:n] + b'\xff' * (0x4000 - n); power_on(work, f, save); t = started()
        check('   power lost there after %d bytes: written again' % n, t and s.programmed and kept() and same(save) and clean())

    power_on(work, flash, record(b'No such game.gg', PATTERN)); t = quick(); check('   a save with no file on the card does not stop it, and stays', t and bytes(s.sram[0]) == PATTERN)
    power_on(work, flash, save, hold='S'); fr(90); s.buttons(''); fr(60); tap('1'); fr(150); tap('S'); fr(20)
    fr(5); tap('D', 2); tap('1'); fr(60)
    check('   START held, "Game in flash": none, as the menu took its place', 'No game in flash' in scr() and s.area[0] == 0 and clean(), scr()[-60:])
    for what, a, n in (('a game over 960 KB erased the copy', 60 * 0x4000, 0x10000), ('the erase was cut after one sector', 60 * 0x4000, 0x2000), ('a sector in the middle is gone', 62 * 0x4000, 0x2000), ('the mark is gone', 0xFFFE0, 32)):
        f = bytearray(flash); f[a:a + n] = b'\xff' * n; power_on(work, f, save); t = started()
        check('2. %s: written again' % what, t and s.programmed and kept() and same(save) and clean())
    old = patch(0x7FFA, bytes(b ^ 1 for b in gg[0x7FFA:0x7FFC])); real, gg = gg, gg[:0x7FFA] + bytes(b ^ 1 for b in gg[0x7FFA:0x7FFC]) + gg[0x7FFC:]
    power_on(work, flash, save); t = started(); check('   a changed file on the card: written again', t and s.programmed and kept() and clean())
    power_on(work, bytes(s.flash)); check('   and then it starts at once', quick())
    gg = real; patch(0x7FFA, old)
    for cut in ('mark', 'erase', 1, 0x9000, 0xFFF0):     # the power goes while the copy is written
        f = bytearray(flash); f[0xF7FFA] ^= 1; f[-16] ^= 1 if f[-16] else 0; f[-15:] = bytes(15)
        power_on(work, f, save)
        while not (s.programmed >= 32 if cut == 'mark' else s.erased if cut == 'erase' else s.erased and s.programmed >= 32 + cut) and s.frames < 900: fr(1)
        part = bytes(s.flash); power_on(work, part, save); t = started()
        check('   power lost (%s): the next start writes it again' % cut, t and s.programmed and kept() and clean())

    # a menu from before 1.2 can't run from there: it is loaded as before
    mark = patch(0x7FD0, b'\xff' * 4); gg = gg[:0x7FD0] + b'\xff' * 4 + gg[0x7FD4:]
    power_on(work, flash); t = started(page=0); check('3. an older menu goes to the start of the game area', t and bytes(s.flash[:len(gg)]) == gg and clean())
    fat = Fat(work); c, size = fat.find('SAVE/Hook (USA).srm'); where = fat.lbas(c, 32)
    power_on(work, sram=record(b'Hook (USA).gg', PATTERN)); t = started(page=0)
    check('   after a game, its save goes to the card first', t and b''.join(Fat(work).sec(l) for l in where) == PATTERN and set(s.sd.writes) <= set(where) and clean())

    power_on(work, sram=record(b'No such game.gg', PATTERN)); t = started(600)
    check('   a save with no file on the card is not erased: small menu', not t and small() and bytes(s.sram[0]) == PATTERN and clean(), scr()[:50])

    power_on(work, sram=record(b'No such game.gg', bytes(0x4000)))
    check('   a game without a save does not stop it', started(page=0) and clean())
    patch(0x7FD0, mark); gg = real

    power_on(work, hold='S'); fr(60); s.buttons(''); t = started(500)
    check('4. START held: small menu', not t and small() and clean(), scr()[:50])

    power_on(sys.argv[4]); t = started(600)
    check('5. no ggedxdp.gg on the card: small menu', not t and small() and clean(), scr()[:50])

    power_on(None); t = started(600)
    check('6. no card: says so', not t and 'NO SD CARD' in scr() and clean(), scr()[:50])

    for noise in (1, 2, 3):
        power_on(work, noise=noise, hold='S'); fr(60); s.buttons(''); fr(60); a = s.vdp.render(gg=True); t1 = clean()
        power_on(work, hold='S'); fr(60); s.buttons(''); fr(60); t1 &= a.tobytes() == s.vdp.render(gg=True).tobytes()
        power_on(work, noise=noise); t = started(); fr(1); t &= t1 and kept() and clean()
        check('7. same picture and same start with random memory contents (%d)' % noise, t)
    os.remove(work)
    print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
