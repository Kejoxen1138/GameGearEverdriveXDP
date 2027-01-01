"""Install and way back with a real cartridge's own system area, as saved by the cartridge check (ggcheck.bin). Every power-on starts
with the cartridge's own start program in page 0. The simulator was written from the same notes as the menu, so this does not prove how
the real flash chip behaves.
usage: test_rescue.py SYSTEM_AREA.bin GEARMENU.mso GGEDXDP.gg ORIGINAL.mso OTHER_ORIGINAL.mso WORK_FOLDER"""
import os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim, mkfixture, fatimg
from test_install import osrows

if __name__ == '__main__':
    area, mso, gg, orig, other = (open(a, 'rb').read() for a in sys.argv[1:6]); d = Path(sys.argv[6]); d.mkdir(parents=True, exist_ok=True); ok = True
    for name, data in (('ggstart.mso', mso), ('original.mso', orig), ('newer.mso', other), ('ggedxdp.gg', gg)): (d / name).write_bytes(data)
    mkfixture.build(d / 'card', True, [d / n for n in ('ggstart.mso', 'original.mso', 'newer.mso', 'ggedxdp.gg')])
    img = str(d / 'card.img'); fatimg.build(str(d / 'card'), img)
    def check(what, t, extra=''):
        global ok
        print('%s: %s %s' % (what, 'OK' if t else 'FAILED', extra)); ok &= bool(t)
    def power_on(system, hold='', old=None):
        global s
        s = sim.Sim(bytes(old.flash) if old else None, img, os_image=b''); s.sysflash[:] = system; s.allow_sys = True; s.skip_splash = False
        if old: s.sram = old.sram
        s.bank = [0, 1, 0]; s.area = [0, 0, 0]
        for slot in range(3): s.map_slot(slot)
        s.buttons(hold); fr(40); s.buttons(''); fr(60)
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k): s.buttons(k); fr(5); s.buttons(''); fr(14)
    def original(pages):                                     # Krikzz's menu is running from these pages
        if 'page:' not in ' '.join(osrows(s)): tap('1'); fr(200)
        return 'page:' in ' '.join(osrows(s)) and s.bank[:2] == pages and s.area[:2] == [0, 0]
    def update(name, cut=None):                              # "Update OS"; cut = bytes written when the power goes
        for _ in range(12):
            if osrows(s)[-1].upper().startswith(name): break
            tap('D')
        else: return False
        tap('1'); fr(60); tap('D'); tap('1')
        for _ in range(4000):
            fr(1)
            if cut is not None and s.syserased and getattr(s, 'sysprog', 0) >= cut: return True
            if getattr(s, 'sysprog', 0) >= 0x8000: fr(60); return cut is None
        return False
    def starts_ours():
        while s.area[0] == 0 and s.frames < 1500: fr(1)
        s.skip_splash = True; fr(400); t = ' '.join(s.text(base=0))
        return 'GGEDXDP' in t and s.area[0] == 2 and s.bank[1] == 61 and bytes(s.flash[:0x4000]) == gg[:0x4000] and bytes(s.flash[60 * 0x4000:-32]) == gg[:-32]
    def spare_kept(): return bytes(s.sysflash[:0x10000]) == area[:0x10000] and not s.fatal
    SP, OWN = [2, 3], [4, 5]

    power_on(area); check('power-on as it is now: own menu', original(OWN))
    power_on(area, 'R2'); check('Right+2 as it is now: spare menu', original(SP))
    # first another version of Krikzz's own menu: then the spare one is easy to tell apart, before anything of ours goes in
    power_on(area); original(OWN); t = update('NEWER'); newer = bytes(s.sysflash)
    check('install of the other original', t and newer[0x10000:0x18000] == other and spare_kept())
    power_on(newer, old=s); t = original(OWN); power_on(newer, 'R2', s); check('  it starts, and Right+2 opens the spare menu', t and original(SP))
    power_on(newer, old=s); original(OWN); t = update('GGSTART'); check('  our menu installs from it', t and bytes(s.sysflash[0x10000:0x18000]) == mso and spare_kept())
    power_on(area); original(OWN); t = update('GGSTART')
    check('install from the own menu', t and bytes(s.sysflash[0x10000:0x18000]) == mso and spare_kept())
    installed = bytes(s.sysflash); power_on(installed, old=s); check('power-on: our menu', starts_ours() and spare_kept())
    power_on(installed, 'R2', s); check('Right+2: spare menu', original(SP))
    t = update('ORIGINAL'); check('way back from the spare menu', t and bytes(s.sysflash[0x10000:0x18000]) == orig and spare_kept())
    power_on(bytes(s.sysflash), old=s); check('power-on: the original menu', original(OWN))
    for cut in (0, 1, 0x200, 0x4000, 0x7000):
        power_on(area); original(OWN); t = update('GGSTART', cut); broken = bytes(s.sysflash)
        t &= broken[0x10000:0x18000] != mso and spare_kept()
        power_on(broken, 'R2', s); t &= original(SP) and update('ORIGINAL') and bytes(s.sysflash[0x10000:0x18000]) == orig and spare_kept()
        power_on(bytes(s.sysflash), old=s); check('power lost after %d bytes: rescued' % cut, t and original(OWN))
    print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
