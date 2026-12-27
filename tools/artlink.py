"""Point extra ROM filenames at covers already stored in RGPOA.DAT (no image is added or changed).

usage: python artlink.py IN.DAT links.json OUT.DAT
links.json: {"ROM filename": "filename already in the index", ...}
Settings, favourites, recents and every existing index entry are preserved.
"""
import json
import struct
import sys
from pathlib import Path
from artpack import name_hash

INDEX, SLOTS = 11, 64


def slots(dat):
    if dat[:12] != b'RGPOA-DAT-v3' or len(dat) % 512:
        raise ValueError('not a v3 RGPOA.DAT')
    for b in range(dat[17]):
        for i in range(SLOTS):
            pos = (INDEX + b) * 512 + i * 8
            yield b, i, pos, struct.unpack_from('<HHI', dat, pos)


def index(dat):
    return {(a, h): sec for _, _, _, (a, h, sec) in slots(dat) if sec}


def link(dat, links):
    dat = bytearray(dat)
    known = index(dat)
    for name, source in links.items():
        key, sec = name_hash(name), known.get(name_hash(source))
        if sec is None or dat[sec * 512:sec * 512 + 4] != b'RGA1':
            raise ValueError('no cover stored for ' + source)
        if key in known:
            if known[key] != sec:
                raise ValueError('hash already used by another cover: ' + name)
            continue
        bucket = (key[0] ^ key[1]) & (dat[17] - 1)
        base = (INDEX + bucket) * 512
        used = 0
        while struct.unpack_from('<I', dat, base + used * 8 + 4)[0]:
            used += 1
            if used >= SLOTS - 1:       # the last slot stays 0: it ends the list
                raise ValueError('index bucket full: ' + name)
        struct.pack_into('<HHI', dat, base + used * 8, *key, sec)
        known[key] = sec
    return bytes(dat)


if __name__ == '__main__':
    src, links, out = map(Path, sys.argv[1:4])
    if out.exists():
        raise FileExistsError(out)
    old = src.read_bytes()
    new = link(old, json.loads(links.read_text(encoding='utf-8')))
    out.write_bytes(new)
    print('covers in index: %d -> %d' % (len(index(old)), len(index(new))))
