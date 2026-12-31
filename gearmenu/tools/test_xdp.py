"""What GGEDXDP adds to Gear Menu: English on first start, cartridge info, and leaving unknown cartridges alone.
usage: test_xdp.py GEARMENU.gg PREPARED_IMAGE [SCREENSHOT_FOLDER]"""
import os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read(); img = sys.argv[2]; work = img + '.xdp'; ok = True
    shots = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    if shots: shots.mkdir(parents=True, exist_ok=True)
    sim.clone(img, work)
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(10)
    def scr(): return ' / '.join(r.strip() for r in s.text(base=0) if r.strip(' .'))
    def snap(name):
        if shots: s.shot(shots / (name + '.png'), 2)
    def check(what, t, extra=''):
        global ok
        print('%s: %s %s' % (what, 'OK' if t else 'FAILED', extra)); ok &= bool(t)

    for fill in (0x00, 0xFF, 0x5A):                                  # a cartridge that never saw this menu
        s = sim.Sim(rom, work, fill); game = bytes(s.sram[0]); s.skip_splash = False; fr(120)
        if not fill: snap('splash')
        s.skip_splash = True; fr(160); t = scr()
        check('first start in English, save memory full of %02X' % fill,
              'GGEDXDP' in t and '1:OPEN' in t and 'Game Gear' in t and not s.fatal, t[:60])
        check('  game save untouched', bytes(s.sram[0]) == game)
        if not fill:
            snap('folders'); tap('1'); fr(90); tap('D', 2); fr(40); snap('list'); tap('1'); fr(60); snap('game')
            tap('D'); fr(40); snap('cheats'); tap('2'); fr(50); tap('2'); fr(60); tap('2'); fr(60)
    s = sim.Sim(rom, work, 0); fr(220); tap('S'); fr(30); snap('menu'); tap('D', 2); tap('1'); fr(30); t = scr(); snap('cartridge')
    check('cartridge info', 'Cartridge info' in t and 'CPLD' in t and '03' in t and 'SDHC' in t and not s.fatal, t)
    tap('2'); fr(30); tap('2'); fr(60); tap('1'); fr(90)
    check('  the card still reads afterwards', 'Hook' in scr() and not s.fatal, scr()[:50])
    check('writes slow enough for the real video chip', not s.vdp_fast, s.vdp_fast[:3])

    for pages in (1, 0):
        s = sim.Sim(rom, work, 0x5A, save_pages=pages); before = [bytes(x) for x in s.sram]; flash = bytes(s.flash)
        fr(400); t = scr()
        for k in '12SUD': tap(k)
        if pages: snap('unsupported')
        check('%d save page(s): stops and changes nothing' % pages, 'NOT SUPPORTED' in t and [bytes(x) for x in s.sram] == before
              and not s.sd.writes and not s.erased and not s.programmed and bytes(s.flash) == flash, t)
    s = sim.Sim(rom, None, 0, cart=False); fr(220); t = scr()
    check('plain emulator: demo mode', 'DEMO' in t and 'Game Gear' in t, t[:50])
    tap('1'); fr(60); tap('1'); fr(60); snap('demo-game'); a = scr()     # Aladdin, the first game of the first folder
    tap('D'); fr(40); b = scr(); snap('demo-cheats'); tap('D'); tap('1'); fr(20); tap('2'); fr(60); tap('2'); fr(60)
    tap('1'); fr(60); tap('D'); fr(40); c = scr(); snap('demo-cheats-on')
    check('  demo shows cheats, and remembers one that is on', 'CHEATS' in a.upper() and 'Infinite Life' in b and 'Invulnerability' in b
          and '*' not in b and c.count('*') == 1, ' | '.join((a[-60:], b[:70], c[:70])))
    tap('2'); fr(60); tap('2'); fr(60); tap('D', 6); tap('1'); fr(60)
    check('  a demo game without cheats offers none', 'Out Run' in scr() and 'CHEATS' not in scr().upper(), scr()[:60])
    s = sim.Sim(rom, None, 0); fr(400)
    check('no SD card: says so', 'NO SD CARD' in scr() and not s.fatal, scr())
    os.remove(work)
    print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
