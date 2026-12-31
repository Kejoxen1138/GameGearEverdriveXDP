"""Adds the sound and writes splash.mp4 and splash.png in the current folder (run anim.py there first)."""
import os, sys, wave, subprocess, numpy as np
GM = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'gearmenu')
sys.path.insert(0, GM + '/tools'); import sim
from PIL import Image
R = np.load('frames.npy'); D1, D2, SONG = np.load('marks.npy') if os.path.exists('marks.npy') else (24, 59, 130); N = len(R); SR = 44100; T = lambda f: int(f * SR / 60)
import vgm; sig = vgm.render(GM + '/song/Brightwork-Junction.vgm', 10)
print('peak', sig.max(), sig.min())
VOL = np.array([10 ** (-a / 10) for a in range(15)] + [0.])
out = np.zeros((T(N) + 10, 2))
def noise(per, vol):                         # white noise as the sound chip makes it: 16-bit shift register, pitch from tone 3, one volume a frame
    o = []; lf = 0x8000; ph = 0.
    for p, v in zip(per, vol):
        rate = 3579545 / 32 / p
        for _ in range(SR // 60):
            ph += rate / SR
            while ph >= 1: ph -= 1; b = (lf ^ lf >> 3) & 1; lf = lf >> 1 | b << 15
            o.append((lf & 1) * VOL[v])
    return np.array(o)
def tone(per, vol):
    o = []; ph = 0.
    for p, v in zip(per, vol):
        for _ in range(SR // 60): ph += 3579545 / 32 / p / SR; o.append((ph % 1 < .5) * VOL[v])
    return np.array(o)
def put(a, f, l=1, r=1):
    i = T(f); l = np.repeat(np.broadcast_to(l, (len(a) // 735,)) if np.ndim(l) else [l] * (len(a) // 735), 735); r = np.repeat(np.broadcast_to(r, (len(a) // 735,)) if np.ndim(r) else [r] * (len(a) // 735), 735)
    out[i:i + len(a), 0] += a * l; out[i:i + len(a), 1] += a * r
n = 28; x = np.abs(np.arange(n) - 11) ; vol = np.clip((x * .9).astype(int) + 4, 0, 15); per = np.clip(3 + x * 1.3, 3, 40)
L = (np.arange(n) < 16).astype(float); Rr = (np.arange(n) > 7).astype(float)
put(noise(per, vol), D1 - 1, L, Rr); put(noise(per, vol), D2 - 1, Rr, L)
if SONG == 130: put(noise([14 + k for k in range(24)], [min(15, k // 2 + 5) for k in range(24)]), 130)
if SONG == 130: put(tone([300 + 60 * k for k in range(12)], [min(15, 4 + k) for k in range(12)]), 130)
i = T(SONG); m = sig[:len(out) - i]; out[i:i + len(m)] += (m - 0)[:, None]
from numpy import convolve
dc = np.cumsum(out, 0); k = 2205; low = np.zeros_like(out); low[k:] = (dc[k:] - dc[:-k]) / k; low[:k] = dc[:k] / np.arange(1, k + 1)[:, None]
a = out - low; a[-T(40):] *= np.linspace(1, 0, T(40))[:, None]; a = (a / np.abs(a).max() * 28000).astype('<i2')
w = wave.open('a.wav', 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(a.tobytes()); w.close()
p = subprocess.Popen('ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s 160x144 -r 60 -i - -i a.wav -vf scale=960:864:flags=neighbor -c:v libx264 -crf 16 -preset slow -pix_fmt yuv420p -c:a aac -b:a 160k -shortest -movflags +faststart splash.mp4'.split(), stdin=subprocess.PIPE); p.communicate(R.tobytes()); print(p.returncode)
Image.fromarray(R[300]).resize((960, 864), 0).save('splash.png')
b = [Image.fromarray(R[q]).resize((320, 288), 0) for q in (28, 31, 34, 60, 64, 86)]; o = Image.new('RGB', (970, 584))
for i, q in enumerate(b): o.paste(q, (i % 3 * 324, i // 3 * 292))
o.save('c.png')
