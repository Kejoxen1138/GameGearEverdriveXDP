"""Plays the menu for more than two rounds of the song, pressing buttons, and compares every write to the sound chip and
the frame it falls in with the composer's VGM. usage: test_music.py GEARMENU.gg SONG.vgm [OUT.wav]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim, song

if __name__ == '__main__':
    events, loop, end = song.read(sys.argv[2]); length = end - loop; first = events[0][0]; ok = True
    def check(what, t, extra=''):
        global ok
        print('%s: %s %s' % (what, 'OK' if t else 'FAILED', '' if t else extra)); ok &= bool(t)
    s = sim.Sim(open(sys.argv[1], 'rb').read(), None, 0, cart=False); at = []
    s.on_frame = lambda s: at.append(len(s.psg))
    for i in range(length * 2 + 400): s.buttons('D' if i > 250 and i % 97 < 3 else ''); s.frame()
    cut = at + [len(s.psg)]; frames = [[v for _, v in s.psg[a:b]] for a, b in zip(cut, cut[1:])]
    beeps, got, voice = 0, [], 0                         # voice 1 and its data bytes are the beeps
    for f in frames:
        row = []
        for b in f:
            if b & 0x80: voice = b >> 5 & 3
            if voice: row.append(b)
            else: beeps += 1
        got.append(row)
    start = next(i for i, r in enumerate(got) if len(r) > 4)
    want = [[] for _ in range(length)]
    for f, data in events:
        if f < first + length: want[f - first] = [b for b in data if b != 0x9F]
    n = len(got) - start; bad = [i for i in range(n) if got[start + i] != want[i % length]]
    check('every write in its frame for %d frames (%.1f rounds)' % (n, n / length), n > length * 2 and not bad, bad[:5])
    check('beeps sound over the music', beeps > 20, beeps)
    print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
