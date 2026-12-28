"""RAM codes -> ROM patches, run from the game's own per-frame interrupt.

The IRQ1 vector ($FFF8) is pointed at a stub in unused space of bank 0. The stub writes the
value(s) to RAM and jumps to the game's handler. Only one such cheat per game can be on at a
time (all of them change the vector; the cheat menu refuses overlapping edits).

usage: python ramhook.py CODES.txt BASE_MANIFEST.json ROM_DIR OUT_DIR
CODES.txt: "# source|url" lines set the source of what follows; "Game name prefix" on its own
line starts a game; "  Name = 0123:FF+0124:FF" adds a cheat (RAM offset 0000-1FFF : value).
"""
import csv, hashlib, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cheatpack import MAX_GROUPS, MAX_PATCHES, compile_database
from machine import Machine

VEC = 0x1ff8


def stub(pokes, handler):
    """65C02-style code: STZ for zeros, one LDA per other value; A and flags are safe (RTI restores P)."""
    def op(absolute, zp, a): return bytes([zp, a]) if a < 256 else bytes([absolute, a & 255, 0x20 + (a >> 8)])
    code, rest = b''.join(op(0x9c, 0x64, a) for a, v in pokes if v == 0), {}
    for a, v in pokes:
        if v: rest.setdefault(v, []).append(a)
    if rest:
        code += b'\x48' + b''.join(bytes([0xa9, v]) + b''.join(op(0x8d, 0x85, a) for a in al) for v, al in rest.items()) + b'\x68'
    return code + b'\x4c' + handler


def place(rom, n):
    """Offset in bank 0 for n bytes: the longest $FF run, else the longest $00 run; one byte spare at the end if possible."""
    runs = [m for m in re.finditer(rb'\xff+|\x00+', rom[:0x1ff6]) if len(m.group()) >= max(n, 9)]
    if not runs: raise ValueError('no free space in bank 0 for %d bytes' % n)
    m = min(runs, key=lambda m: (m.group()[0] != 255, -len(m.group())))
    return m.end() - n - (len(m.group()) > n + 1)


def patches(rom, pokes):
    code = stub(pokes, rom[VEC:VEC + 2]); at = place(rom, len(code)); v = 0xe000 + at
    edits = {at + i: c for i, c in enumerate(code)}; edits.update({VEC: v & 255, VEC + 1: v >> 8})
    edits = {o: c for o, c in edits.items() if rom[o] != c}
    if len(edits) > MAX_PATCHES: raise ValueError('%d bytes changed, limit %d' % (len(edits), MAX_PATCHES))
    return [dict(offset=o, value=c, expected=rom[o]) for o, c in sorted(edits.items())]


def prove(rom, pokes, edits):
    """Run the stub alone: it must write only the pokes, keep A/X/Y/S and end at the game's handler."""
    b = bytearray(rom)
    for e in edits:
        assert b[e['offset']] == e['expected']; b[e['offset']] = e['value']
    m = Machine(b[:0x20000]); m.mpr[7] = 0; m.cpu.irq_pending = None
    c = m.cpu; c.a, c.x, c.y, c.s = 0x5a, 0x12, 0x34, 0xf0; m.ram[:] = b'\xee' * 0x2000
    c.pc = b[VEC] | b[VEC + 1] << 8; end = rom[VEC] | rom[VEC + 1] << 8
    for _ in range(20):
        if c.pc == end: break
        c.step()
    assert c.pc == end and (c.a, c.x, c.y, c.s) == (0x5a, 0x12, 0x34, 0xf0)
    diff = {i: v for i, v in enumerate(m.ram) if v != 0xee and i != 0x1f0}     # $21F0: saved A
    assert diff == dict(pokes), (diff, pokes)


def main(codes, base, roms, out):
    base, roms, out = Path(base), Path(roms), Path(out)
    man = json.loads(base.read_text(encoding='utf-8')); games = {g['rom']: g for g in man['games']}
    files = sorted(p for p in roms.rglob('*') if p.suffix.lower() == '.pce'); src = ('', ''); game = None; log = []
    for line in Path(codes).read_text(encoding='utf-8').splitlines():
        if not line.strip(): continue
        if line.startswith('# '): src = tuple(line[2:].split('|')); continue
        if not line.startswith(' '):
            hit = [p for p in files if p.name.startswith(line.strip())]
            if len(hit) != 1: raise ValueError('%s: %d ROMs' % (line, len(hit)))
            rom = hit[0].read_bytes(); key = str(hit[0].relative_to(roms)); game = games.get(key)
            if game is None:
                game = games[key] = dict(rom=key, sha256=hashlib.sha256(rom).hexdigest(), source_rom=hit[0].stem,
                                         source_revision_verified=False, cheats=[])
                man['games'].append(game)
            continue
        name, code = (x.strip() for x in line.rsplit('=', 1))
        pokes = [(int(a, 16), int(v, 16)) for a, v in (x.split(':') for x in code.split('+'))]
        assert all(0 <= a < 0x2000 and 0 <= v < 256 for a, v in pokes) and len(name) <= 23 and len(game['cheats']) < MAX_GROUPS, line
        assert name not in [c['name'] for c in game['cheats']], line
        edits = patches(rom, pokes); prove(rom, pokes, edits)
        game['cheats'].append(dict(name=name, patches=edits, standalone_test='experimental', menu_v21='untested',
            provenance=dict(author=src[0], url=src[1], runtime_code=code, method='IRQ1 hook')))
        log.append([key, name, code, len(edits), 'filler %02x' % rom[edits[0]['offset']], src[0]])
    data = compile_database(man, roms, out, allow_unverified=True)
    out.mkdir(); (out / 'CHEATS.DAT').write_bytes(data)
    (out / 'manifest.json').write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding='utf-8')
    with open(out / 'added-ram-codes.csv', 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows([['ROM', 'Cheat', 'RAM code', 'Bytes changed', 'Space', 'Source']] + log)
    print(len({l[0] for l in log}), 'games', len(log), 'cheats added; total', len(man['games']), 'games', sum(len(g['cheats']) for g in man['games']), 'cheats;', len(data), 'bytes')
    print('zero-filled space used by:', sorted({l[0] for l in log if l[4] == 'filler 00'}))


if __name__ == '__main__':
    main(*sys.argv[1:])