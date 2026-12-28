"""Make one personal XDP splash without replacing game covers."""
import argparse
from pathlib import Path
import struct
import artpack

XDP_PALETTE = [(0, 0, 1), (7, 7, 7), (0, 0, 0), (4, 4, 4), (0, 0, 0), (6, 6, 0), (0, 0, 0), (7, 7, 7), (3, 3, 3)]


def customise(raw, splash=None, english=None):
    if raw[:16] != artpack.MAGIC or len(raw) % 512 or len(raw) < 11*512:
        raise ValueError('Expected an aligned RGPOA.DAT v3 file')
    if raw[32:36] == b'CHDB':
        raise ValueError('Use a standalone CHEATS.DAT first')
    data = bytearray(raw)
    if data[19]:
        start = struct.unpack_from('<I', data, 20)[0]
        if not 11 + data[17] <= start < len(data)//512:
            raise ValueError('Invalid artwork table')
        for sector in range(11, 11+data[17]):
            for _, _, block in struct.iter_unpack('<HHI', data[sector*512:(sector+1)*512]):
                if block and block + artpack.ART_SECTORS > start:
                    raise ValueError('Artwork overlaps the theme table')
        del data[start*512:]
    data[16] = 0
    data[19:24] = bytes(5)
    if not any((splash, english)):
        return data
    if english and not splash:
        raise ValueError('Supply --splash as well as --english')
    first = len(data)//512
    data[19] = 1
    struct.pack_into('<I', data, 20, first)
    data.extend(bytes(512))
    for i, rgb in enumerate(XDP_PALETTE):
        struct.pack_into('<H', data, first*512 + i*2, artpack.vce(rgb))
    for offset, path, convert in ((22,splash,artpack.splash_block),
                                  (26,english,artpack.splash_block)):
        if path:
            struct.pack_into('<I', data, first*512 + offset, len(data)//512)
            data.extend(convert(path))
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--splash', type=Path, help='256x224 PNG')
    parser.add_argument('--english', type=Path, help='optional English 256x224 PNG')
    args = parser.parse_args()
    result = customise(args.source.read_bytes(), args.splash, args.english)
    with args.output.open('xb') as f:
        f.write(result)
