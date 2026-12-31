"""Splash mock-up 2: the present white start screen; a blue blur crosses twice and leaves the logo, one line each way."""
import os, sys, numpy as np
from PIL import Image
GM = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'gearmenu'); sys.path.insert(0, GM + '/tools')
import logo, sim
s = sim.Sim(open(GM + '/build/gearmenu.gg', 'rb').read(), GM + '/build/test.img'); s.skip_splash = False
for _ in range(90): s.frame()
V = bytes(s.vdp.vram)
def glyph(ch):
    t = V[(ord(ch) - 32) * 32:][:32]
    return np.array([[any((t[y * 4 + p] >> (7 - x)) & 1 for p in range(4)) for x in range(8)] for y in range(8)])
# palette: 0 white, 1-10 the letters' blue in ten slanted bands (for the shine), 11 letter edge, 12-15 blur; text has its own palette
WH, BLUE, EDGE = (15, 15, 15), (0, 6, 10), (8, 11, 13)
P1 = [WH] + [BLUE] * 10 + [EDGE, (0, 3, 8), (1, 9, 14), (6, 13, 15), (11, 14, 15)]
P2 = [WH, EDGE, BLUE] + [WH] * 13
DEEP, SKY, PALE, MIST = 12, 13, 14, 15
R = logo.roles(); LY, LX = 24, (160 - logo.BW) // 2                        # the same place as now: row 3, centred
full = np.zeros((144, 160), np.uint8); yy, xx = np.mgrid[0:144, 0:160]
band = 1 + np.clip((xx + (72 - (yy - LY)) // 2 - 10) // 18, 0, 9)
box = full[LY:LY + logo.BH, LX:LX + logo.BW]; box[R == 1] = band[LY:LY + logo.BH, LX:LX + logo.BW][R == 1]; box[R == 2] = 11
LINES = [np.where(yy < LY + 36, full, 0), np.where(yy >= LY + 36, full, 0)]
# the blur: a rounded front, a solid core and lines of uneven length behind it
BLH, BLW = 40, 176
def blur(k):
    r = np.random.RandomState(5); o = np.zeros((BLH, BLW), np.uint8); core = r.randint(0, 14, BLH); tail = r.randint(0, 60, BLH); r2 = np.random.RandomState(50 + k)
    for y in range(BLH):
        u = (y - 19.5) / 20; c = (1 - u * u) ** .5; nose = BLW - 1 - int((1 - c) * 34) - r2.randint(0, 7)
        a = nose - int(34 * c + core[y] + r2.randint(0, 6)); b = a - int(26 * c + tail[y] * .5); d = b - int(24 * c + tail[y] * .8)
        t = min(.99, max(0, y / BLH + r2.uniform(-.13, .13)))      # each line picks its own blue, so no solid shape forms
        for x in range(max(0, d), nose + 1):
            q = nose - x
            if q < 9 and y % 3 == 0: v = SKY if q > 4 else PALE
            elif x >= a: v = PALE if t < .16 + q * .0015 else SKY if t < .36 + q * .002 else 1 if t < .74 else DEEP
            elif x >= b: v = (SKY if y % 4 < 2 else 1) if y % 4 != 3 else MIST
            else: v = (PALE if y % 4 == 1 else MIST if y % 4 == 2 else 0)
            o[y, x] = v
    return o
BL = [blur(k) for k in range(2)]
frames = []                                 # (pixels, palette of each cell, palette 1, palette 2)
NOP = np.zeros((18, 20), np.uint8)
def add(px, p1=P1, p2=P2, pal=NOP): frames.append((px, pal, list(p1), list(p2)))
def dash(right, row, before, line):
    for n, head in enumerate(range(8, 160 + BLW, 16)):       # head: how far the front has come
        px = before.copy(); b = BL[n % 2]; x0 = head - BLW; new = LINES[line]
        X = np.arange(160) if right else 159 - np.arange(160)                                    # distance along the run
        shown = X < head - 40; px[:, shown] = np.maximum(px, new)[:, shown]
        for i in range(160):
            j = X[i] - x0
            if 0 <= j < BLW: c = b[:, j]; m = c > 0; px[row:row + BLH, i][m] = c[m]
        add(px)
def shine(t):
    p = list(P1); c = t / 2.6 - 1.5
    for i in range(10):
        k = max(0, 1 - abs(i - c) / 1.9); p[1 + i] = tuple(int(round(a + (b - a) * k * .8)) for a, b in zip(BLUE, (10, 15, 15)))
    return p
blank = np.zeros((144, 160), np.uint8)
for _ in range(24): add(blank)
D1 = len(frames); dash(True, LY - 4, blank, 0)
for _ in range(8): add(LINES[0])
D2 = len(frames); dash(False, LY + 36, LINES[0], 1)
SONG = len(frames)
text = full.copy(); TP = np.zeros((18, 20), np.uint8)
for row, w, c in ((14, 'v0.10-dev', 1), (16, 'Press any button', 2)):
    x = (20 - len(w)) // 2; TP[row, x:x + len(w)] = 1
    for i, ch in enumerate(w): text[row * 8:row * 8 + 8, (x + i) * 8:(x + i) * 8 + 8][glyph(ch)] = c
for t in range(480):
    p2 = list(P2); k = min(1, max(0, (t - 34) / 14))
    for i, c in ((1, EDGE), (2, BLUE)): p2[i] = tuple(int(round(15 + (v - 15) * k)) for v in c)
    q = t % 240; add(full if t < 30 else text, shine(q) if q < 34 else P1, p2, NOP if t < 30 else TP)
# ---- hardware check
def canon(b): return min(q.tobytes() for q in (b, b[:, ::-1], b[::-1], b[::-1, ::-1]))
use, nt, prev = [], [], None
for px, pal, _, _ in frames:
    c = [px[y * 8:y * 8 + 8, x * 8:x * 8 + 8] for y in range(18) for x in range(20)]; use.append({canon(b) for b in c})
    k = [b.tobytes() + bytes([pal[i // 20, i % 20]]) for i, b in enumerate(c)]; nt.append(0 if prev is None else 2 * sum(a != b for a, b in zip(k, prev))); prev = k
first, last = {}, {}
for i, ts in enumerate(use):
    for t in ts: first.setdefault(t, i); last[t] = i
BUD = 800; left = [BUD - n for n in nt]; up = {}; early = 0
for t in sorted(first, key=lambda t: -first[t]):
    j = first[t] - 1
    while j >= 0 and left[j] < 32: j -= 1
    if j < 0: early += 1; up[t] = 0; continue
    left[j] -= 32; up[t] = j
occ = [sum(up[t] <= i <= last[t] for t in first) for i in range(len(frames))]
print('frames', len(frames), '; tiles', len(first), '; most in memory', max(occ), 'of 440 ; most cell bytes in a frame', max(nt), '; most bytes in a frame', max(BUD - l for l in left), 'of 800 ; loaded with the screen off', early)
print('dash 1, dash 2, song at frames', D1, D2, SONG)
def render(f):
    px, pal, a, b = f; P = np.array([a, b], np.uint8) * 17
    return P[np.repeat(np.repeat(pal, 8, 0), 8, 1), px]
F = np.array([render(f) for f in frames]); np.save('frames.npy', F); np.save('marks.npy', [D1, D2, SONG])
o = Image.new('RGB', (4 * 324, 4 * 292), (90, 90, 90))
for i, p in enumerate((D1 + 2, D1 + 6, D1 + 10, D1 + 15, D1 + 19, D2 + 4, D2 + 7, D2 + 11, D2 + 16, D2 + 20, SONG + 6, SONG + 12, SONG + 20, SONG + 33, SONG + 40, SONG + 100)): o.paste(Image.fromarray(F[p]).resize((320, 288), 0), (i % 4 * 324, i // 4 * 292))
o.save('sheet.png')
