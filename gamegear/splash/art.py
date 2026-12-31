"""Original artwork for the GGEDXDP splash, drawn as shapes and turned into palette pixels."""
import numpy as np, math
from PIL import Image, ImageDraw
S = 8
# ---- palette 2 (cat); 0-3 are the rays in both palettes
INK, DK, MD, LT, WH, PG, BD, BM, BL, IRIS, LENS, LENL = 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
CAT = {INK: (1, 1, 4), DK: (1, 3, 9), MD: (2, 6, 13), LT: (6, 11, 15), WH: (15, 15, 15), PG: (10, 12, 15), BD: (8, 4, 1),
       BM: (13, 9, 2), BL: (15, 14, 7), IRIS: (9, 15, 3), LENS: (1, 8, 9), LENL: (7, 15, 14)}

def spline(p, closed=True, n=10):
    p = [np.array(q, float) for q in p]; out = []; N = len(p)
    for i in range(N if closed else N - 1):
        a, b, c, d = (p[(i + k) % N] if closed else p[min(max(i + k, 0), N - 1)] for k in (-1, 0, 1, 2))
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed: out.append(p[-1])
    return out

class Cv:
    def __init__(s, w, h, bg=0): s.w, s.h = w, h; s.im = Image.new('L', (w * S, h * S), bg); s.d = ImageDraw.Draw(s.im)
    def poly(s, c, pts, smooth=True, mx=None):
        for m in ((0,) if mx is None else (0, 1)):
            q = [((2 * mx - x) if m else x, y) for x, y in pts]
            s.d.polygon([(x * S, y * S) for x, y in (spline(q) if smooth else q)], fill=c)
    def ell(s, c, x, y, rx, ry, mx=None):
        for m in ((0,) if mx is None else (0, 1)):
            X = 2 * mx - x if m else x; s.d.ellipse([(X - rx) * S, (y - ry) * S, (X + rx) * S, (y + ry) * S], fill=c)
    def line(s, c, pts, w0, w1=None, mx=None, smooth=True):
        w1 = w0 if w1 is None else w1
        for m in ((0,) if mx is None else (0, 1)):
            q = [((2 * mx - x) if m else x, y) for x, y in pts]
            q = spline(q, False, 24) if smooth and len(q) > 2 else [tuple(np.array(q[0]) + (np.array(q[-1]) - np.array(q[0])) * t) for t in np.linspace(0, 1, 60)] if len(q) == 2 else q
            for i, (x, y) in enumerate(q):
                r = (w0 + (w1 - w0) * i / (len(q) - 1)) / 2
                s.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=c)
    def out(s, prio=()):
        a = np.asarray(s.im).reshape(s.h, S, s.w, S).transpose(0, 2, 1, 3).reshape(s.h, s.w, -1)
        cnt = np.stack([(a == k).sum(2) * (1.6 if k in prio else 1) for k in range(256 if a.max() > 31 else 32)], 2)
        return cnt.argmax(2).astype(np.uint8)

NONE = 31
def portrait():
    W, H, C = 128, 96, 64
    c = Cv(W, H, NONE); M = C
    # ears
    c.poly(INK, [(20, 33), (15, 20), (19, 8), (29, 5), (41, 12), (45, 24)], mx=M)
    c.poly(MD, [(22, 31), (18, 20), (21, 11), (29, 8), (39, 14), (42, 24)], mx=M)
    c.poly(DK, [(24, 29), (22, 20), (24, 14), (30, 12), (36, 17), (38, 26)], mx=M)
    c.poly(INK, [(27, 28), (25, 20), (28, 16), (32, 18), (35, 26)], mx=M)
    # head outline
    head = [(64, 11), (47, 13), (33, 20), (24, 33), (20, 46), (14, 55), (19, 58), (16, 66), (23, 68), (24, 75), (32, 76), (42, 86), (54, 92), (64, 93)]
    full = head + [(2 * C - x, y) for x, y in head[-2:0:-1]]
    c.poly(INK, full)
    sh = [(C + (x - C) * .955, 52 + (y - 52) * .945) for x, y in full]; c.poly(MD, sh)
    # side shading and light brow
    c.poly(DK, [(25, 38), (21, 52), (18, 57), (22, 58), (20, 65), (26, 66), (27, 73), (34, 74), (42, 83), (52, 89), (44, 80), (35, 70), (29, 58), (28, 46)], mx=M)
    c.poly(LT, [(64, 14), (52, 15), (42, 19), (38, 25), (50, 24), (64, 23)], mx=M)
    c.poly(LT, [(31, 46), (29, 54), (32, 63), (38, 69), (36, 60), (36, 50)], mx=M)
    c.poly(LT, [(64, 36), (58, 40), (58, 52), (56, 62), (64, 64)], mx=M)
    # cheek tufts
    for t in ([(17, 57), (30, 60), (29, 64)], [(20, 67), (32, 67), (32, 71)]): c.poly(PG, t, False, mx=M)
    # muzzle
    c.poly(PG, [(64, 62), (55, 63), (45, 68), (41, 76), (46, 83), (56, 89), (64, 90)], mx=M)
    c.poly(WH, [(64, 63), (56, 64), (47, 69), (44, 75), (49, 79), (57, 80), (63, 77)], mx=M)
    # eyes: angry-happy racing eyes
    c.poly(INK, [(33, 45), (38, 42), (48, 44), (57, 52), (58, 58), (50, 59), (41, 57), (35, 52)], mx=M)
    c.poly(WH, [(36, 46), (40, 45), (48, 47.5), (55, 54), (54, 57), (48, 57), (41, 54.5)], mx=M)
    c.ell(IRIS, 48, 52, 5, 5, mx=M); c.ell(INK, 48.6, 52, 2.4, 4.4, mx=M)
    for x in (46.6, 78): c.ell(WH, x, 49.8, 1.3, 1.3)
    c.poly(INK, [(32, 43), (38, 40), (48, 41), (58, 49), (58, 53), (48, 46.5), (38, 45)], mx=M)
    c.poly(WH, [(36, 58), (43, 60), (51, 61), (47, 63), (40, 62)], mx=M)
    # tear marks
    c.line(INK, [(56, 57), (54, 63), (48, 67), (43, 73), (41, 79)], 4.2, 2.2, mx=M)
    # nose and mouth
    c.poly(INK, [(56, 61), (64, 60), (72, 61), (71, 66), (64, 71), (57, 66)])
    c.poly(DK, [(59, 62), (64, 61.5), (69, 62), (67, 64), (61, 64)])
    c.line(INK, [(64, 69), (64, 75)], 1.8)
    # grin: fuller on the right
    c.poly(INK, [(46, 75), (52, 78.5), (59, 78), (64, 75.5), (69, 78), (77, 78), (85, 72.5), (83, 80), (76, 86), (66, 88), (56, 86), (50, 81)])
    c.poly(WH, [(50, 78.6), (57, 80), (64, 78), (71, 80), (78, 79.4), (82, 76.5), (80, 80.5), (72, 83), (62, 83), (54, 82)], True)
    c.poly(BD, [(57, 85), (64, 84), (72, 84.6), (67, 86.5), (60, 86.5)])
    for x, y in ((58, 80), (71, 80)): c.poly(WH, [(x - 2, y), (x + 2, y), (x, y + 6)], False)
    for x in (54.5, 61, 64.2, 67.5, 75): c.line(PG, [(x, 80), (x, 82.4)], .7)
    # whisker dots
    for x, y in ((49, 72), (53, 70), (54, 74)): c.ell(INK, x, y, .8, .8, mx=M)
    # spots
    for x, y, a, b in ((29.5, 40, 2, 2.6), (27, 47.5, 1.6, 2.2), (32, 34, 2, 1.8), (28.5, 55, 1.6, 1.8), (33, 60, 1.7, 1.5), (31, 66, 1.4, 1.4), (37, 65.5, 1.5, 1.4), (38, 71.5, 1.3, 1.3)):
        c.ell(INK, x, y, a, b, mx=M)
    for x, y in ((64, 41), (64, 47)): c.ell(MD, x, y, 1.8, 1.6)
    for x, y in ((59.5, 44),): c.ell(DK, x, y, 1.3, 1.5, mx=M)
    # goggles on the forehead
    c.poly(INK, [(24, 29), (40, 17), (64, 13), (88, 17), (104, 29), (103, 37), (88, 28), (64, 24), (40, 28), (25, 37)])
    c.poly(BD, [(26, 30), (41, 19), (64, 15), (87, 19), (102, 30), (101, 34), (87, 26), (64, 22), (41, 26), (27, 34)])
    for x in (47, 81):
        for k in range(12):
            a = k * math.pi / 6 + .13; c.line(INK, [(x + 11 * math.cos(a), 25 + 11 * math.sin(a)), (x + 14 * math.cos(a), 25 + 14 * math.sin(a))], 5.4, 4.6)
        c.ell(INK, x, 25, 13, 13)
        for k in range(12):
            a = k * math.pi / 6 + .13; c.line(BM, [(x + 10 * math.cos(a), 25 + 10 * math.sin(a)), (x + 13.6 * math.cos(a), 25 + 13.6 * math.sin(a))], 3.2, 2.8)
        c.ell(BM, x, 25, 11.8, 11.8); c.d.chord([(x - 11.8) * S, 13.2 * S, (x + 11.8) * S, 36.8 * S], 190, 300, fill=BL)
        c.ell(BD, x, 25, 9.6, 9.6); c.ell(INK, x, 25, 8.6, 8.6); c.ell(LENS, x, 25, 7.6, 7.6)
        c.poly(LENL, [(x - 7, 26), (x - 3, 18.6), (x + 1, 18), (x - 5, 29.5)], False); c.poly(LENL, [(x - 2.5, 31), (x + 4, 19.6), (x + 5.6, 21), (x, 32)], False)
    c.poly(INK, [(57, 21), (71, 21), (71, 28), (57, 28)], False); c.poly(BM, [(58, 22.5), (70, 22.5), (70, 26.5), (58, 26.5)], False); c.poly(BL, [(58, 22.5), (70, 22.5), (70, 24), (58, 24)], False)
    return c.out((INK,))

def show(a, pal, bg=(15, 10, 3), k=5):
    o = np.zeros(a.shape + (3,), np.uint8); o[:] = np.array(bg) * 17
    for i, v in pal.items(): o[a == i] = np.array(v) * 17
    return Image.fromarray(o).resize((a.shape[1] * k, a.shape[0] * k), 0)
if __name__ == '__main__': show(portrait(), CAT).save('portrait.png')
