"""Plays the menu for more than two rounds of the song, pressing buttons, and compares every write to the sound chip and
the frame it falls in with the composer's VGM. usage: test_music.py GEARMENU.gg SONG.vgm"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim, song

if __name__ == '__main__':
    events, loop, end = song.read(sys.argv[2]); at = {f: list(b) for f, b in events}; first = min(events[0][0], loop)
    def want(f):
        if f < end: return at.get(f, [])
        f = loop + (f - loop) % (end - loop)
        return (at.get(end, []) if f == loop else []) + at.get(f, [])
    s = sim.Sim(open(sys.argv[1], 'rb').read(), None, 0, cart=False); cut = []
    s.on_frame = lambda s: cut.append(len(s.psg))
    for i in range(end + (end - loop) + 400): s.buttons('D' if i > 250 and i % 97 < 3 else ''); s.frame()
    got = [[v for _, v in s.psg[a:b]] for a, b in zip(cut, cut[1:] + [len(s.psg)])]
    def wrong(start): return [i for i in range(len(got) - start) if got[start + i] != want(first + i)]
    # the menu silences the chip once before the song, which can look like the song's own first writes
    start = min([i for i, r in enumerate(got[:400]) if r and r == want(first)], key=lambda i: len(wrong(i)))
    n = len(got) - start; bad = wrong(start)
    ok = not bad and n > end + (end - loop) and max(map(len, got)) < 60
    print('every write in its frame for %d frames, and no other sound: %s %s' % (n, 'OK' if ok else 'FAILED', bad[:5]))
    print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
