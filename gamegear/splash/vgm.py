"""Plays the menu song's VGM (SN76489 only) into samples."""
import numpy as np
def render(path, secs, SR=44100):
    d = open(path, 'rb').read(); i = 0x34 + int.from_bytes(d[0x34:0x38], 'little'); lp = 0x1c + int.from_bytes(d[0x1c:0x20], 'little')
    V = np.array([10 ** (-a / 10) for a in range(15)] + [0.]); per = [1, 1, 1]; vol = [15] * 4; nz = 0; lat = 0; ph = [0.] * 3; lf = [0x8000]; nph = [0.]; out = []; tot = 0
    def run(n):
        s = np.zeros(n)
        for c in range(3):
            x = ph[c] + np.arange(1, n + 1) * (3579545 / 32 / max(per[c], 1) / SR); ph[c] = x[-1] % 1; s += (x % 1 < .5) * V[vol[c]]
        r = 3579545 / 32 / [16, 32, 64, max(per[2], 1)][nz & 3] / SR
        if vol[3] < 15:
            for k in range(n):
                nph[0] += r
                while nph[0] >= 1: nph[0] -= 1; b = ((lf[0] ^ lf[0] >> 3) & 1) if nz & 4 else lf[0] & 1; lf[0] = lf[0] >> 1 | b << 15
                s[k] += (lf[0] & 1) * V[vol[3]]
        return s
    while tot < secs * SR:
        c = d[i]
        if c == 0x50:
            b = d[i + 1]; i += 2
            if b & 0x80:
                lat = b >> 4 & 7; ch = lat >> 1
                if lat & 1: vol[ch] = b & 15
                elif ch == 3: nz = b & 7; lf[0] = 0x8000
                else: per[ch] = per[ch] & 0x3F0 | b & 15
            else:
                ch = lat >> 1
                if lat & 1: vol[ch] = b & 15
                elif ch < 3: per[ch] = per[ch] & 15 | (b & 63) << 4
            continue
        if c == 0x4F: i += 2; continue
        n = 0
        if c == 0x61: n = d[i + 1] | d[i + 2] << 8; i += 3
        elif c == 0x62: n = 735; i += 1
        elif c == 0x63: n = 882; i += 1
        elif c >> 4 == 7: n = (c & 15) + 1; i += 1
        elif c == 0x66: i = lp; continue
        else: raise SystemExit('command %02x' % c)
        out.append(run(n)); tot += n
    return np.concatenate(out)
