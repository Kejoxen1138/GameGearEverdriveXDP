"""The start screen stays for 30 seconds, asks for a button, and any button ends it without acting on the next screen.
usage: test_splash.py GEARMENU.gg CARD.img"""
import os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

rom = open(sys.argv[1], 'rb').read(); t = tempfile.mkdtemp(); work = os.path.join(t, 'card.img'); shutil.copy(sys.argv[2], work); ok = True


def check(what, good, extra=''):
    global ok
    print('%s: %s %s' % (what, 'OK' if good else 'FAILED', '' if good else extra)); ok &= bool(good)


def boot():
    s = sim.Sim(rom, work); s.skip_splash = False
    while not up(s): s.frame()
    return s


def text(s): return '\n'.join(s.text() + s.text(base=0))
def up(s): return 'Press any button' in text(s)


s = boot(); start = s.frames
for _ in range(30): s.frame()
if len(sys.argv) > 3: s.shot(sys.argv[3])
while up(s) and s.frames < start + 2500: s.frame()
check('closes by itself after 30 seconds', abs(s.frames - start - 1800) < 30, s.frames - start)
for _ in range(300): s.frame()
quiet = text(s); check('then shows the folders', 'Game Gear' in quiet, quiet)
for b in 'UDLR12S':
    for how, n, gap, times in (('tapped', 3, 0, 1), ('held', 60, 0, 1), ('turbo', 2, 2, 20)):
        s = boot()
        for _ in range(100): s.frame()
        gone = 0
        for _ in range(times):
            s.buttons(b)
            for _ in range(n): s.frame(); gone += up(s)
            s.buttons('')
            for _ in range(gap): s.frame(); gone += up(s)
        for _ in range(300): s.frame()
        check('%s %s' % (b, how), gone <= 8 and text(s) == quiet, (gone, text(s)))
shutil.rmtree(t); print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
