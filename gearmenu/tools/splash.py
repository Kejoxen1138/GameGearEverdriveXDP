"""The start screen's animation: a blue blur crosses twice and leaves the logo, one line each way.
Draws the frames, turns them into 8x8 tiles and packs them for the player in src/splash.c and src/splash_play.s.
usage: splash.py OUT.bin OUT.h          (OUT.bin is page 3 of the ROM)

Page 3: 0x8000 four tables of 256 bytes, one per bit plane, with the 255 commonest tile rows; then one record per frame:
  runs of cells:  count; { cells, address (2 bytes, with the write bit), attribute byte, [cells x low byte of the tile] }, attribute 0 = blank, no list
  tiles:          twice, for the slots from 192 and then for those from 96: count; { slot - 192 or 96, eight rows: a table index,
                  or 255 and four plane bytes }
A tile is always loaded at least one frame before a cell shows it, and never over one that is on the screen."""
import collections, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logo

WHITE, BLUE, EDGE = (15, 15, 15), (0, 6, 10), (8, 11, 13)
# 0 white, 1-10 the letters' blue in ten slanted bands (for the shine), 11 letter edge, 12-15 blur
DEEP, SKY, PALE, MIST = 12, 13, 14, 15
PAL = [WHITE] + [BLUE] * 10 + [EDGE, (0, 3, 8), (1, 9, 14), (6, 13, 15), (11, 14, 15)]
LEAD, GAP = 24, 8                            # white frames before the first dash (the first tiles load then), frames between the two
LY, LX = 24, (160 - logo.BW) // 2
BLH, BLW = 40, 176                           # size of the blur with its tail
LOW, MID, HIGH, TOP = 96, 192, 296, 448      # tile slots: below HIGH they are put back afterwards (dim and accent letters, icons)
TILES = 20                                   # most tiles loaded in one frame

def full():
    f = np.zeros((144, 160), np.uint8); yy, xx = np.mgrid[0:144, 0:160]; R = logo.roles()
    band = 1 + np.clip((xx + (72 - (yy - LY)) // 2 - 10) // 18, 0, 9)
    box = np.s_[LY:LY + logo.BH, LX:LX + logo.BW]; f[box] = np.where(R == 1, band[box], np.where(R == 2, 11, 0)); return f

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
            else: v = PALE if y % 4 == 1 else MIST if y % 4 == 2 else 0
            o[y, x] = v
    return o

def dash(right, row, before, new):
    out = []; bl = [blur(k) for k in range(2)]; X = np.arange(160) if right else 159 - np.arange(160)          # X: distance along the run
    for n, head in enumerate(range(8, 160 + BLW, 16)):       # head: how far the front has come
        px = before.copy(); px[:, X < head - 40] = np.maximum(px, new)[:, X < head - 40]
        for i in range(160):
            j = X[i] - (head - BLW)
            if 0 <= j < BLW: c = bl[n % 2][:, j]; px[row:row + BLH, i][c > 0] = c[c > 0]
        out.append(px)
    return out

def frames():
    """(pictures as 144 x 160 colour numbers, first frame of each dash); the last picture is the finished logo."""
    f = full(); rows = np.arange(144)[:, None]; one, two = np.where(rows < LY + 36, f, 0), np.where(rows >= LY + 36, f, 0); blank = np.zeros_like(f)
    a = dash(True, LY - 4, blank, one); b = dash(False, LY + 36, one, two)
    return [blank] * LEAD + a + [one] * GAP + b + [f], (LEAD, LEAD + len(a) + GAP)

def flips(b): return b, b[:, ::-1], b[::-1], b[::-1, ::-1]
def planes(row): return bytes(sum((int(v) >> p & 1) << (7 - x) for x, v in enumerate(row)) for p in range(4))

def build():
    pics, marks = frames(); seen = {}; art = []; cells = []; blank = bytes(64)
    for px in pics:                                                # each cell: (tile number, flips); None = blank
        c = []
        for i in range(360):
            y, x = i // 20 * 8, i % 20 * 8; b = px[y:y + 8, x:x + 8]; k = b.tobytes()
            if k == blank: c.append(None); continue
            if k not in seen:
                for f, q in enumerate(flips(b)): seen.setdefault(q.tobytes(), (len(art), f))
                art.append(b.copy())
            c.append(seen[k])
        cells.append(c)
    N = len(pics); first, last = {}, {}
    for f, c in enumerate(cells):
        for v in c:
            if v: first.setdefault(v[0], f); last[v[0]] = f
    load = [[] for _ in range(N)]                                   # latest frame with room, before the first use
    for t in sorted(first, key=lambda t: -first[t]):
        j = first[t] - 1
        while len(load[j]) >= TILES: j -= 1; assert j >= 0, 'too many tiles for the time there is'
        load[j].append(t)
    slot, free = {}, set(range(LOW, TOP))
    for f in range(N):
        for t in load[f]:                                          # the finished logo stays out of the slots that are put back
            want = [s for s in free if s >= HIGH] if last[t] == N - 1 else sorted(free, key=lambda s: (s >= HIGH, s))
            assert want, 'no room for a tile in frame %d' % f
            slot[t] = min(want) if last[t] == N - 1 else want[0]; free.discard(slot[t])
        for t in slot:
            if last[t] == f: free.add(slot[t])
    rows = collections.Counter(planes(r) for b in art for r in b); common = [r for r, _ in rows.most_common(255)]; code = {r: i for i, r in enumerate(common)}
    out = bytearray(b''.join(bytes(r[p] for r in common).ljust(256, b'\0') for p in range(4))); prev = [None] * 360
    for f in range(N):
        runs = []; at = -9
        for i, v in enumerate(cells[f]):
            if v == prev[i]: continue
            s = slot[v[0]] if v else 0; attr = (0x08 | v[1] << 1 | s >> 8) if v else 0
            if runs and at == i - 1 and i % 20 and runs[-1][1] == attr: runs[-1][2].append(s & 255)
            else: runs.append([0x7800 + (i // 20 + 3) * 64 + (i % 20 + 6) * 2, attr, [s & 255]])
            at = i
        prev = cells[f]; assert len(runs) < 256
        out.append(len(runs))
        for a, attr, lo in runs: out += bytes([len(lo), a & 255, a >> 8, attr]) + (bytes(lo) if attr else b'')
        for base, group in ((MID, [t for t in load[f] if slot[t] >= MID]), (LOW, [t for t in load[f] if slot[t] < MID])):
            out.append(len(group))
            for t in group:
                out.append(slot[t] - base)
                for r in art[t]: r = planes(r); out += bytes([code[r]]) if r in code else b'\xff' + r
    assert len(out) <= 0x4000, 'the splash is %d bytes, over one page' % len(out)
    return bytes(out), N, marks, len(art)

def gg(c): return c[0] | c[1] << 4 | c[2] << 8
def lerp(a, b, k): return tuple(int(round(x + (y - x) * k)) for x, y in zip(a, b))

def header(n, marks):
    # shine: 16 steps from the light's middle to nothing; whoosh: tone-3 period (sets the noise's pitch) and volume, one pair a frame
    t = '/* made by tools/splash.py */\n#define SP_FRAMES %d\n#define SP_DASH1 %d\n#define SP_DASH2 %d\n' % (n, *marks)
    t += 'static const u16 sp_pal[16] = {%s};\n' % ','.join('0x%03X' % gg(c) for c in PAL)
    t += 'static const u16 sp_shine[16] = {%s};\n' % ','.join('0x%03X' % gg(lerp(BLUE, (10, 15, 15), .8 * max(0, 1 - i / 15))) for i in range(16))
    t += 'static const u16 sp_text[8][2] = {%s};\n' % ','.join('{0x%03X,0x%03X}' % (gg(lerp(WHITE, EDGE, i / 7)), gg(lerp(WHITE, BLUE, i / 7))) for i in range(8))
    w = [(min(40, int(3 + abs(i - 11) * 1.3)), min(15, int(abs(i - 11) * .9) + 4)) for i in range(24)]
    return t + '#define SP_WHOOSH %d\nstatic const u8 sp_whoosh[] = {%s};\n' % (len(w), ','.join('%d,%d' % p for p in w))

if __name__ == '__main__':
    data, n, marks, tiles = build()
    open(sys.argv[1], 'wb').write(data); open(sys.argv[2], 'w').write(header(n, marks))
    print('splash: %d frames, %d tiles, page 3: %d bytes (%d free)' % (n, tiles, len(data), 0x4000 - len(data)))
