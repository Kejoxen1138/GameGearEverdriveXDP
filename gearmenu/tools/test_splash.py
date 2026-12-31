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
def start():
    s = sim.Sim(rom, work); s.skip_splash = False
    while s.bank[2] != 3: s.frame()
    return s


# the blur: every picture on the screen is the one that tools/splash.py drew
import numpy as np, splash
from PIL import Image
s = start(); pal = np.array(splash.PAL, np.uint8) * 17; bad = []; shot = os.path.join(t, 'x.png')
for f, px in enumerate(splash.frames()[0]):
    s.shot(shot, 1)
    if (np.array(Image.open(shot).convert('RGB')) != pal[px]).any(): bad.append(f)
    s.frame()
check('the blur is drawn as designed, each picture in its own frame', not bad, bad)
for _ in range(200): s.frame()
check('writes slow enough for the real video chip', not s.vdp_fast and not s.fatal, (s.vdp_fast[:3], s.fatal))
font = bytes(s.vdp.vram[96 * 32:296 * 32])
r = open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'gearmenu.gg'), 'rb').read(); q = sim.Sim(r, work); q.skip_splash = False
while q.bank[2] != 3: q.frame()
check('the letters it borrowed are put back', font == bytes(q.vdp.vram[96 * 32:296 * 32]))
for at in (1, 20, 28, 40, 60, 70, 76, 90, 105):              # a button at any moment
    s = start()
    for _ in range(at): s.frame()
    s.buttons('1')
    for _ in range(3): s.frame()
    s.buttons('')
    for _ in range(300): s.frame()
    check('button %d frames into it' % at, text(s) == quiet and font == bytes(s.vdp.vram[96 * 32:296 * 32]) and s.bank[2] == 2 and not s.vdp_fast, text(s))
shutil.rmtree(t); print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
