from art import *
def limb(c, pts, w0, w1, col, paw=True, back=False):
    c.line(INK, pts, w0 + 2.6, w1 + 2.6)
    x, y = pts[-1]
    if paw: c.ell(INK, x + 2, y + .3, 4.6, 3.1)
    c.line(col, pts, w0, w1)
    if paw: c.ell(PG if not back else DK, x + 2, y + .3, 3.3, 1.9)
# hip/shoulder heights and legs per gallop pose (x right = forward); the body stretches and bunches
POSES = [
 dict(hip=(34, 26), sh=(76, 25), arch=-1, tail=[(30, 24), (18, 18), (8, 20), (1, 12)],                              # stretched, in the air
      hn=[(36, 30), (22, 36), (14, 44), (4, 45)], hf=[(38, 30), (26, 38), (20, 46), (11, 49)], fn=[(78, 30), (92, 36), (104, 37)], ff=[(80, 28), (95, 31), (107, 30)]),
 dict(hip=(37, 24), sh=(74, 27), arch=-4, tail=[(32, 22), (20, 14), (11, 16), (3, 9)],                              # front paws land
      hn=[(38, 29), (32, 40), (22, 42), (16, 49)], hf=[(40, 28), (40, 38), (30, 42), (25, 48)], fn=[(76, 32), (82, 42), (88, 51)], ff=[(78, 32), (90, 38), (98, 45)]),
 dict(hip=(42, 24), sh=(72, 27), arch=-8, tail=[(37, 22), (26, 13), (15, 13), (7, 20)],                             # gathered: hind paws pass the front ones
      hn=[(43, 29), (52, 40), (62, 44), (71, 50)], hf=[(45, 29), (56, 38), (67, 42), (78, 47)], fn=[(73, 32), (66, 41), (55, 47)], ff=[(74, 32), (70, 42), (60, 50)]),
 dict(hip=(37, 27), sh=(75, 23), arch=-3, tail=[(32, 25), (21, 21), (11, 25), (3, 18)],                             # push off
      hn=[(38, 32), (44, 42), (34, 45), (30, 52)], hf=[(40, 32), (49, 41), (41, 46), (39, 52)], fn=[(77, 28), (90, 31), (92, 40)], ff=[(79, 27), (95, 28), (99, 36)])]
def runner(i):
    p = {k: ([(x + 4, y) for x, y in v] if isinstance(v, list) else (v[0] + 4, v[1]) if isinstance(v, tuple) else v) for k, v in POSES[i].items()}; c = Cv(120, 56, NONE); (hx, hy), (sx, sy) = p['hip'], p['sh']; mx = (hx + sx) / 2; top = min(hy, sy) - 9 + p['arch']
    c.line(INK, p['tail'], 7, 5.4); c.line(MD, p['tail'], 4.4, 3); 
    t = spline(p['tail'], False)
    for k in (.45, .65): c.ell(INK, *t[int(len(t) * k)], 1.5, 2.2)
    c.line(WH, t[int(len(t) * .84):], 3, 2.6, smooth=False)
    limb(c, p['hf'], 8, 3.4, DK, back=True); limb(c, p['ff'], 6, 3.2, DK, back=True)
    hd = (sx + 20, sy - 9)
    body = [(hx - 9, hy - 3), (hx - 2, hy - 10), (mx, top + 3), (sx, sy - 9), (sx + 9, sy - 12), (sx + 14, sy - 3), (sx + 9, sy + 8), (sx - 3, sy + 10), (mx + 2, max(hy, sy) + 4 + p['arch'] * .7), (hx + 4, hy + 8), (hx - 6, hy + 7)]
    cx, cy = np.mean(body, 0)
    c.poly(INK, [(cx + (x - cx) * 1.045, cy + (y - cy) * 1.14) for x, y in body]); c.poly(MD, body)
    c.poly(LT, [(hx - 4, hy - 8), (mx, top + 4), (sx + 2, sy - 8), (mx, top + 7), (hx, hy - 6)])
    c.poly(PG, [(sx + 11, sy + 4), (sx - 3, sy + 9), (mx + 2, max(hy, sy) + 3 + p['arch'] * .7), (hx + 8, hy + 7), (mx, max(hy, sy) + p['arch'] * .7), (sx - 2, sy + 5)])
    limb(c, p['hn'], 11, 3.8, MD); limb(c, p['fn'], 8, 3.6, MD)
    c.ell(MD, hx + 1, hy + 1, 8, 8.5); c.ell(MD, sx + 1, sy + 1, 7, 7.5)
    for dx, dy in ((-3, -3), (2, 1), (-3, 4), (4, -5)): c.ell(INK, hx + dx, hy + dy, 1.25, 1.1)
    for f, dy in ((.38, 4), (.5, 8), (.62, 4), (.75, 8)): c.ell(INK, hx + (sx - hx) * f, top + dy + 3, 1.3, 1.1)
    for dx, dy in ((-2, -3), (3, 1), (-2, 4)): c.ell(INK, sx + dx, sy + dy, 1.2, 1.1)
    # head
    x, y = hd
    c.poly(INK, [(x - 10, y - 5), (x - 13, y - 12), (x - 7, y - 13), (x - 3, y - 7)])
    c.poly(INK, [(x - 11, y + 1), (x - 6, y - 8), (x + 3, y - 9), (x + 9, y - 3), (x + 15, y - 1), (x + 15, y + 4), (x + 9, y + 8), (x, y + 9), (x - 8, y + 7)])
    c.poly(MD, [(x - 9.4, y + 1), (x - 5, y - 6.4), (x + 2, y - 7.4), (x + 8, y - 2), (x + 13.4, y), (x + 13, y + 3), (x + 8, y + 6.4), (x, y + 7.4), (x - 7, y + 6)])
    c.poly(MD, [(x - 9.6, y - 6), (x - 11, y - 11), (x - 7.4, y - 11.4), (x - 5, y - 7)])
    c.poly(WH, [(x + 5, y + 2), (x + 13, y + 1.6), (x + 12, y + 4), (x + 7, y + 6), (x + 1, y + 6.4)])
    c.line(INK, [(x + 6, y - .5), (x + 5, y + 3), (x + 2, y + 6)], 1.7, 1.3)
    c.ell(INK, x + 13.6, y + .2, 1.9, 1.6)
    # goggles worn over the eyes for the run
    c.line(INK, [(x - 9, y - 1), (x + 2, y - 3)], 4); c.line(BD, [(x - 9, y - 1), (x + 2, y - 3)], 2)
    c.ell(INK, x + 4, y - 3.4, 5.4, 5.2); c.ell(BM, x + 4, y - 3.4, 4.3, 4.1); c.ell(LENS, x + 4.3, y - 3.4, 2.7, 2.6); c.ell(LENL, x + 3.8, y - 4.2, 1.2, 1.1)
    return c.out((INK,))
# ---- logo: slanted block letters; roles 4 outline, 5-9 blues top to bottom, 10 white edge
LINK, LWH = 4, 10
LOGO_T = 26
def logo():
    W, H, sl = 160, 40, .22; g = Cv(W, H, 0); T, B = 6, 34; w = 8.6; hw = w / 2
    # letters as centre-line strokes with square ends, in a 19 px cell
    L = dict(G=[[(15.5, 3.5), (3.5, 3.5), (3.5, 24.5), (14.5, 24.5), (14.5, 16.5), (10.5, 16.5)]], E=[[(16, 3.5), (3.5, 3.5), (3.5, 24.5), (16, 24.5)], [(3.5, 14), (13.5, 14)]],
             D=[[(4, 4), (11, 4), (15, 9), (15, 19), (11, 24), (4, 24), (4, 4)]], X=[[(3, 0), (15, 28)], [(15, 0), (3, 28)]], P=[[(4, 28), (4, 4), (15, 4), (15, 16), (4, 16)]])
    m = Image.new('L', (W * S, H * S), 0); d = ImageDraw.Draw(m); x0 = 5.5
    for i, ch in enumerate('GGEDXDP'):
        l = Image.new('L', (W * S, H * S), 0); dl = ImageDraw.Draw(l)
        for path in L[ch]:
            closed = path[0] == path[-1]
            for (ax, ay), (bx, by) in zip(path, path[1:]):
                n = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / n, (by - ay) / n; ww = 2.75
                e = ww if ch != 'X' else 0
                P = [(ax - ux * e - uy * ww, ay - uy * e + ux * ww), (ax - ux * e + uy * ww, ay - uy * e - ux * ww), (bx + ux * e + uy * ww, by + uy * e - ux * ww), (bx + ux * e - uy * ww, by + uy * e + ux * ww)]
                dl.polygon([((x0 + X + (28 - Y) * sl) * S, (T + Y) * S) for X, Y in P], fill=255)
        a = np.asarray(l).copy(); a[:int((T + .5) * S)] = 0; a[int((B - .2) * S):] = 0
        m.paste(255, (0, 0), Image.fromarray(a)); x0 += 20.4
    a = np.asarray(m).reshape(H, S, W, S).mean((1, 3)) > 127
    def grow(b, k=1):
        for _ in range(k):
            b = b | np.roll(b, 1, 0) | np.roll(b, -1, 0) | np.roll(b, 1, 1) | np.roll(b, -1, 1)
        return b
    o = np.zeros((H, W), np.uint8); e1 = grow(a); e2 = grow(e1); e2 |= np.roll(e2, 1, 0) | np.roll(np.roll(e2, 1, 0), 1, 1)
    o[e2] = LINK; o[e1] = LWH
    ys = np.arange(H)[:, None] * np.ones((1, W)); band = np.clip(((ys - T) / (B - T) * 5).astype(int), 0, 4)
    o[a] = (5 + band)[a]
    return o
LOGO = {4: (1, 1, 4), 5: (7, 13, 15), 6: (3, 9, 15), 7: (1, 6, 14), 8: (1, 4, 11), 9: (0, 2, 8), 10: (15, 15, 15), 11: (10, 12, 15), 12: (15, 13, 3), 13: (8, 9, 13)}
if __name__ == '__main__':
    k = 5; r = [show(runner(i), CAT, (15, 15, 15), k) for i in range(4)]
    o = Image.new('RGB', (120 * k * 2, 56 * k * 2 + 40 * k)); [o.paste(q, ((i % 2) * 120 * k, i // 2 * 56 * k)) for i, q in enumerate(r)]
    o.paste(show(logo(), LOGO, (15, 10, 3), k), (0, 120 * k)); o.save('run.png')
