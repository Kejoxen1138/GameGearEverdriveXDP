"""Turns the menu song's VGM into src/music.c, as the exact sound chip writes and the frames between them.
usage: song.py SONG.vgm OUT.c
The song must loop, run at 60 Hz, use only the Game Gear's own chip, and leave its first voice to the button beeps."""
import struct, sys
from pathlib import Path

LIMIT = 6 * 1024                                         # room in the menu's second page


def read(path):
    """-> ([(frame, bytes written)], loop start frame, end frame)"""
    v = Path(path).read_bytes(); u = lambda o: struct.unpack_from('<I', v, o)[0]
    if v[:4] != b'Vgm ' or u(8) < 0x150: sys.exit('not an uncompressed VGM file')
    if not u(0x0C) or u(0x10): sys.exit('uses another sound chip')
    at, loop_at = 0x34 + u(0x34), 0x1C + u(0x1C) if u(0x1C) else None
    t, loop, out = 0, None, {}
    while at < len(v) and v[at] != 0x66:
        if at == loop_at: loop = t
        op = v[at]
        if op == 0x50: out.setdefault(t, bytearray()).append(v[at + 1]); at += 2
        elif op == 0x4F: at += 2                         # stereo: the menu leaves both sides on
        elif op == 0x61: t += struct.unpack_from('<H', v, at + 1)[0]; at += 3
        elif op == 0x62: t += 735; at += 1
        elif 0x70 <= op <= 0x7F: t += (op & 15) + 1; at += 1
        else: sys.exit('command %02X is for another sound chip' % op)
    if loop is None: sys.exit('the song does not loop')
    if any(x % 735 for x in [*out, t, loop]): sys.exit('the song does not run in steps of 1/60 second')
    return sorted((k // 735, bytes(b)) for k, b in out.items()), loop // 735, t // 735


def state(events, until):
    """What the chip is playing after every event up to a frame."""
    reg = [0] * 8; reg[1] = reg[3] = reg[5] = reg[7] = 15; last = 0
    for f, data in events:
        if f > until: break
        for b in data:
            if b & 0x80: last = b >> 4 & 7; reg[last] = reg[last] & 0x3F0 | b & 15
            elif last in (0, 2, 4): reg[last] = reg[last] & 15 | (b & 63) << 4
            else: reg[last] = b & 15
    return reg


def convert(path):
    """-> [(bytes, frames to wait after them)], played from the top again at the end"""
    events, loop, end = read(path); length = end - loop
    first = events[0][0]
    if state(events, first) != state(events, first + length) or loop > first + 1: sys.exit('only a song that loops back to its first note is supported')
    body = [(f, b) for f, b in events if f < first + length]; out = []
    for i, (f, data) in enumerate(body):
        keep, voice = bytearray(), 0
        for b in data:
            if b & 0x80: voice = b >> 5 & 3
            if voice: keep.append(b)
            elif b != 0x9F: sys.exit('the song uses the first voice, which the beeps need')
        wait = (body[i + 1][0] if i + 1 < len(body) else first + length) - f
        if out and not keep: out[-1] = (out[-1][0], out[-1][1] + wait)
        else: out.append((bytes(keep), wait))
    split = []
    for data, wait in out:
        while wait > 255: split.append((data, 255)); data = b''; wait -= 255
        split.append((data, wait))
    return split, length


def main(src, dst):
    steps, length = convert(src)
    flat = b''.join(bytes([len(d)]) + d + bytes([w]) for d, w in steps) + b'\xFF'
    if len(flat) > LIMIT: sys.exit('the song takes %d bytes and only %d fit' % (len(flat), LIMIT))
    rows = '\n'.join('    ' + ', '.join('0x%02X' % b for b in flat[i:i + 16]) + ',' for i in range(0, len(flat), 16))
    Path(dst).write_text('''/* Menu music: "Toward the Unknown". Made by tools/song.py from %s; do not edit.
   Each step: number of bytes, the bytes for the sound chip, frames to wait. 0xFF = back to the start. */
#include "hw.h"
#ifdef FULL
const u8 music_score[] = {
%s
};
#endif
''' % (Path(src).as_posix(), rows))
    print('%s: %d steps, %.1f s, %d bytes' % (dst, len(steps), length / 60, len(flat)))


if __name__ == '__main__': main(*sys.argv[1:])
