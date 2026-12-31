"""GGEDXDP splash mock-up: every frame is made of 8x8 tiles, two 16-colour palettes and sprites, and checked against the Game Gear's limits."""
import os, sys; GM = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'gearmenu')
from runner import *
sys.path.insert(0, GM + '/tools')
import sim
ROM = open(GM + '/build/gearmenu.gg', 'rb').read()
# menu font from the current build
sm = sim.Sim(ROM, GM + '/build/test.img'); sm.skip_splash = False
for _ in range(90): sm.frame()
base = 32
V = bytes(sm.vdp.vram)
def glyph(ch):
    n = ord(ch) - 32; t = V[n * 32:n * 32 + 32]
    return np.array([[any((t[y * 4 + p] >> (7 - x)) & 1 for p in range(4)) for x in range(8)] for y in range(8)])
W3 = (15, 15, 15); WHITE = {i: W3 for i in range(4)}
RAYS = [(15, 7, 1), (15, 9, 2), (15, 11, 4), (15, 9, 2)]
RUN = [np.where(runner(i) == NONE, 0, runner(i)) for i in range(4)]
RP = RUN; LG = logo()
CATP = {**WHITE, **CAT}; LOGOP = {**WHITE, **LOGO}
class Fr:
    def __init__(s): s.px = np.zeros((144, 160), np.uint8); s.pal = np.zeros((18, 20), np.uint8); s.p1 = dict(LOGOP); s.p2 = dict(CATP); s.spr = []; s.dx = s.dy = 0; s.snd = None
def mix(p, q, t): return {k: tuple(int(round(a + (b - a) * t)) for a, b in zip(p[k], q[k])) for k in p}
WALL = lambda p: {k: W3 for k in p}
frames = []
# streak tiles: whole cells of thin lines
def streak(kind):
    t = np.zeros((8, 8), np.uint8)
    if kind == 0: t[2] = LT; t[3] = PG; t[6] = PG
    if kind == 1: t[1] = PG; t[4] = MD; t[5] = LT
    if kind == 2: t[3] = PG
    if kind == 3: t[5] = PG; t[2, ::2] = PG
    return t
ST = [streak(k) for k in range(4)]
LEN = [3, 7, 5, 9, 6, 8, 4]
Y1 = 5            # first cell row of the runner's band (7 rows)
LY = 6            # logo row on white (5 rows)
def put_logo(f, row, cols=range(20)):
    for cy in range(5):
        for cx in cols:
            b = LG[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]
            if b.any(): f.px[(row + cy) * 8:(row + cy) * 8 + 8, cx * 8:cx * 8 + 8] = b
def dash(right, reveal):
    n = 0
    for c in range(-15, 20 + 11, 2):         # leading position of the runner's left edge, in cells, moving right
        f = Fr(); img = RP[(n // 3) % 4]; n += 1
        if reveal:                            # the runner goes left; everything behind it (right of it) shows the logo
            edge = 19 - c - 14                # left edge cell of the runner on screen
            put_logo(f, LY, [x for x in range(20) if x >= edge + 6])
        g = np.zeros((7, 20), object)
        for ry in range(7):
            for cx in range(20):
                rx = cx - c                   # cell column inside the runner
                sx = cx if right else 19 - cx
                y0, x0 = (Y1 + ry) * 8, sx * 8
                cell = None
                if 0 <= rx < 15:
                    cell = img[ry * 8:ry * 8 + 8, rx * 8:rx * 8 + 8]
                    if not cell.any(): cell = None
                if cell is None and rx < 6 and rx >= -LEN[ry] and not (rx > 1 and ry in (0, 6)):
                    d = -rx; cell = ST[(ry + (0 if d < LEN[ry] * .45 else 2)) % 2 + (0 if d < LEN[ry] * .5 else 2)]
                if cell is not None:
                    f.px[y0:y0 + 8, x0:x0 + 8] = cell if right else cell[:, ::-1]; f.pal[Y1 + ry, sx] = 1
                elif reveal and 0 <= rx < 15: f.px[y0:y0 + 8, x0:x0 + 8] = 0
        f.snd = 'dash'
        frames.append(f)
def still(n, logo=False, shine=None):
    for i in range(n):
        f = Fr()
        if logo: put_logo(f, LY)
        if shine is not None: f.p1 = shine_pal(f.p1, i - shine)
        frames.append(f)
def shine_pal(p, t):                          # a light band runs up the letters
    p = dict(p); k = t // 3
    for i in range(5):
        d = abs((4 - i) - k)
        if t >= 0 and d < 2: p[5 + i] = mix({0: p[5 + i]}, {0: W3}, .85 if d == 0 else .4)[0]
    return p
# ---- final picture
yy, xx = np.mgrid[0:144, 0:160]
ang = np.arctan2(yy - 46 + .5, xx - 80 + .5)
ray = (np.floor(ang / (2 * np.pi) * 14 * 4).astype(int) % 4).astype(np.uint8)
def eyes_closed(p):
    c = Cv(128, 96, NONE); M = 64
    c.poly(INK, [(32, 43), (38, 40), (48, 41), (58, 49), (58, 58), (50, 59.5), (41, 57.5), (35, 52)], mx=M)
    c.poly(MD, [(36, 45), (40, 43.6), (48, 45), (55.6, 52), (54, 55), (48, 55), (41, 52.5)], mx=M)
    c.poly(DK, [(37, 45.4), (40, 44), (48, 45.4), (54, 50.6), (47, 48.6)], mx=M)
    o = c.out((INK,)); return np.where(o == NONE, p, o)
LROW = 11
def final(cat):
    px = ray.copy(); own = np.zeros((144, 160), np.uint8)                 # 0 rays, 1 logo/text, 2 cat
    PX, PY = 16, -4
    for y in range(144):
        if 0 <= y - PY < 96:
            r = cat[y - PY]; m = r != NONE; px[y, PX:PX + 128][m] = r[m]; own[y, PX:PX + 128][m] = 2
    px[132 - 4:, :] = LINK; own[128:, :] = 1
    m = LG > 0; Y = LROW * 8 - 2
    px[Y:Y + 40][m] = LG[m]; own[Y:Y + 40][m] = 1
    for row, s, c in ((16, 'v0.10-dev', 13), (17, 'Press any button', 12)):
        x = (20 - len(s)) // 2 * 8
        for ch in s: px[row * 8:row * 8 + 8, x:x + 8][glyph(ch)] = c; x += 8
    pal = np.zeros((18, 20), np.uint8); lab = lambda c: np.array(c, float)
    for cy in range(18):
        for cx in range(20):
            sl = np.s_[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]; o = own[sl]; b = px[sl]
            if (o == 2).any() and not (o == 1).any(): pal[cy, cx] = 1
            elif (o == 2).any():                                          # both: use the logo's colours, nearest match for the cat
                for v in np.unique(b[o == 2]):
                    k = min(range(4, 14), key=lambda k: ((lab(LOGO[k]) - lab(CAT[v])) ** 2).sum()); q = b.copy(); q[(o == 2) & (b == v)] = 100 + k; b[:] = q
                b[b >= 100] -= 100
    return px, pal
FO, FP = final(portrait()); FC, FQ = final(eyes_closed(portrait()))
star = [np.array([[c == '#' for c in r] for r in t]) for t in (
 ["........", "...#....", "...#....", ".#####..", "...#....", "...#....", "........", "........"],
 ["...#....", "...#....", "..###...", "#######.", "..###...", "...#....", "...#....", "........"])]
def ray_pal(p, t, sp=5):
    p = dict(p); k = t // sp
    for i in range(4): p[i] = RAYS[(i - k) % 4]
    return p
def hero(n):
    for t in range(n):
        f = Fr(); blink = t in range(150, 158) or t in range(330, 337) or t in range(345, 351); f.px, f.pal = (FC, FQ) if blink else (FO, FP)
        f.p1 = ray_pal(LOGO, t); f.p2 = ray_pal(CAT, t)
        if t < 8: k = [1, .85, .65, .5, .35, .25, .15, .07][t]; f.p1 = mix(f.p1, WALL(f.p1), k); f.p2 = mix(f.p2, WALL(f.p2), k)
        if t < 14: f.dy = [0, 4, -4, 3, -3, 3, -2, 2, -2, 1, -1, 1, 0, 0][t]; f.dx = [0, 2, -3, -2, 3, 1, -2, 1, 1, -1, 0, 0, 0, 0][t]
        for s0 in (40, 230, 420):
            f.p1 = shine_pal(f.p1, t - s0) if s0 <= t < s0 + 24 else f.p1
            q = t - s0 - 26
            if 0 <= q < 16:
                f.spr = [(16 + 81 + 5 - 4, 25 - 4 - 9, 1 if 4 <= q < 12 else 0)]
                f.p2[LENS] = [(1, 8, 9), (4, 11, 12), (9, 15, 14), (4, 11, 12)][q // 4]; f.p2[LENL] = W3 if q < 12 else (11, 15, 15)
        if t == 0: f.snd = 'hit'
        frames.append(f)
still(24); dash(True, False); still(12); dash(False, True); still(48, True, 12); hero(560)
# ---- hardware check
def key(b): return b.tobytes()
def canon(b): return min((b, b[:, ::-1], b[::-1], b[::-1, ::-1]), key=lambda q: q.tobytes()).tobytes()
use = []; names = []; prev = None; ntb = []
for f in frames:
    c = [[(b := f.px[y * 8:y * 8 + 8, x * 8:x * 8 + 8]).tobytes() + bytes([f.pal[y, x]]) for x in range(20)] for y in range(18)]
    ts = {canon(f.px[y * 8:y * 8 + 8, x * 8:x * 8 + 8]) for y in range(18) for x in range(20)}
    if f.spr: ts |= {('star', f.spr[0][2])}
    use.append(ts); flat = sum(c, [])
    ntb.append(0 if prev is None else 2 * sum(a != b for a, b in zip(flat, prev))); prev = flat
first, last = {}, {}
for i, ts in enumerate(use):
    for t in ts: first.setdefault(t, i); last[t] = i
BUD = 800; left = [BUD - n for n in ntb]; up = {}
for t in sorted(first, key=lambda t: -first[t]):
    if first[t] < 24: up[t] = 0; continue               # drawn with the screen off, before the animation
    j = first[t] - 1
    while j >= 0 and left[j] < 32: j -= 1
    if j < 0: up[t] = 0; continue
    left[j] -= 32; up[t] = j
initial = [t for t in first if first[t] < 24 or up[t] == 0]
occ = [sum(up[t] <= i <= last[t] for t in first) for i in range(len(frames))]
print('frames', len(frames), 'different tiles', len(first), 'most in memory at once', max(occ), 'at', occ.index(max(occ)), 'limit 440')
print('most name table bytes in a frame', max(ntb), '; most bytes in a frame', max(BUD - l for l in left), 'uploaded before the start', len(initial))
import zlib
raw = b''.join(t for t in first if isinstance(t, bytes)); print('tile data', len(first) * 32, 'bytes; packed about', len(zlib.compress(bytes(sum(int(raw[i + 2 * k]) << (4 * (1 - k)) if 0 else 0 for k in range(1)) for i in range(0)) + bytes((raw[i] << 4) | raw[i + 1] for i in range(0, len(raw), 2)), 9)))
assert all(f.px.max() < 16 for f in frames)
# ---- pictures
def render(f):
    P = np.array([[f.p1.get(i, (0, 0, 0)) for i in range(16)], [f.p2.get(i, (0, 0, 0)) for i in range(16)]], np.uint8) * 17
    o = P[np.repeat(np.repeat(f.pal, 8, 0), 8, 1), f.px]
    for x, y, k in f.spr: o[y:y + 8, x:x + 8][star[k]] = P[1][WH]
    if f.dx or f.dy:
        q = np.empty_like(o); q[:] = P[0][1]; h, w = 144, 160; dx, dy = f.dx, f.dy
        q[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = o[max(-dy, 0):h - max(dy, 0), max(-dx, 0):w - max(dx, 0)]; o = q
    return o
if __name__ == '__main__':
    R = [render(f) for f in frames]; np.save('frames.npy', np.array(R))
    pick = [26, 30, 34, 38, 64, 67, 70, 73, 78, 100, 109, 112, 116, 140, 175, 178, 260, 263]
    o = Image.new('RGB', (6 * 324, 3 * 292), (90, 90, 90))
    for i, p in enumerate(pick): o.paste(Image.fromarray(R[min(p, len(R) - 1)]).resize((320, 288), 0), (i % 6 * 324, i // 6 * 292))
    o.save('sheet.png'); print('dash', [i for i, f in enumerate(frames) if f.snd][0], 'hero', [i for i, f in enumerate(frames) if f.snd == 'hit'])
