"""Find the Game Gear cheats that fit your own ROMs.

usage: python gamegear/tools/make_gg_card.py ROM_FOLDER [--out gg-card]

Makes a new folder with
  GEARMENU/cheats.gmc   the cheats that fit, for the GGEDXDP menu
  cheats.json           the same cheats, with the exact bytes each one changes
  report.txt            what was matched, what was left out and why
Your ROMs are only read and nothing is downloaded. Games are recognised by their contents (SHA-1). Run it again
after renaming a ROM: the menu finds the cheats by file name.
"""
import argparse, hashlib, json, struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gamegenie import decode, edits

DATABASE = Path(__file__).resolve().parent.parent / 'cheats' / 'gg-cheats.json'
MAX_ROM = 1024 * 1024                                    # what the cartridge can hold
MENU_CHEATS, MENU_CODES, MENU_NAME = 16, 8, 20           # per game, per cheat, letters in a name


def ascii_only(text): return ''.join(c if ' ' <= c <= '~' else '?' for c in text)


def name_hash(filename):
    """How the menu recognises a file: a djb2 hash of its name in lower case, without the extension."""
    h = 5381
    for c in ascii_only(filename)[:126].rsplit('.', 1)[0]:
        h = (h * 33 + ord(c.lower())) & 0xFFFFFFFF
    return h


def menu_cheats(cheats):
    """The cheats the menu can hold: those made for this very release first."""
    usable = [c for c in cheats if len(c['codes']) <= MENU_CODES]
    return sorted(usable, key=lambda c: c['match'] != 'exact')[:MENU_CHEATS]


def cheat_file(games):
    """-> cheats.gmc: a header, the sorted name hashes, then two sectors of eight cheats for each game."""
    records = {}
    for g in games:
        cheats = menu_cheats(g['cheats'])
        if not cheats: continue
        out = b''
        for s in range(2):
            sector = bytes([len(cheats) if s == 0 else 0])
            for c in cheats[s * 8:s * 8 + 8]:
                sector += ascii_only(c['name'])[:MENU_NAME].encode().ljust(MENU_NAME + 1, b'\0') + bytes([len(c['codes'])])
                codes = [decode(x) for x in c['codes']]
                sector += b''.join(struct.pack('<HBBB', x.address, x.value, x.expected or 0, x.expected is not None)
                                   for x in codes).ljust(5 * MENU_CODES, b'\0')
            out += sector.ljust(512, b'\0')
        h = name_hash(g['file'].rsplit('/', 1)[-1])
        if records.setdefault(h, out) != out: raise ValueError('two different ROMs share the name %s' % g['file'])
    index = b''.join(struct.pack('<I', h) for h in sorted(records))
    head = b'GMCH' + bytes([2, 0, 0, 0]) + struct.pack('<H', len(records))
    return head.ljust(512, b'\0') + index.ljust(-(-len(index) // 512) * 512, b'\0') + b''.join(records[h] for h in sorted(records))


def fit(game, rom):
    """-> ([cheat with its edits], [(cheat name, reason it was left out)])"""
    good, bad = [], []
    for c in game['cheats']:
        try: e = edits(c['codes'], rom)
        except ValueError as why: bad.append((c['name'], str(why))); continue
        good.append(dict(c, edits=[{'offset': o, 'old': old, 'new': new} for o, (old, new) in sorted(e.items())]))
    return good, bad


def scan(folder, database):
    known = {g['sha1']: g for g in database['games']}
    games, notes = [], []
    for p in sorted(folder.rglob('*')):
        if not p.is_file() or p.suffix.lower() != '.gg': continue
        rel, data = p.relative_to(folder).as_posix(), p.read_bytes()
        header = len(data) % 1024 == 512                 # added by old copiers; the cartridge skips it
        rom = data[512:] if header else data
        if len(rom) > MAX_ROM: notes.append('%s: larger than 1 MB, the cartridge cannot load it' % rel); continue
        sha1 = hashlib.sha1(rom).hexdigest()
        if sha1 not in known: notes.append('%s: no cheats for this exact ROM' % rel); continue
        good, bad = fit(known[sha1], rom)
        games.append({'file': rel, 'name': known[sha1]['name'], 'sha1': sha1, 'copier_header': header,
                      'cheats': good, 'left_out': bad})
    return games, notes


def report(games, notes):
    total = sum(len(g['cheats']) for g in games)
    out = ['Game Gear cheats that fit your ROMs: %d cheats, %d games' % (total, sum(bool(g['cheats']) for g in games)),
           'The bytes were checked against your ROMs. None of the cheats has been tried in play.', '']
    for g in games:
        out.append('%s  (%s)' % (g['file'], g['name']))
        shown = menu_cheats(g['cheats'])
        for c in g['cheats']:
            marks = (['made for another release'] if c['match'] == 'title' else []) + \
                    (['changes %d places' % len(c['edits'])] if len(c['edits']) > len(c['codes']) else []) + \
                    ([] if c in shown else ['not in the menu, which holds %d per game' % MENU_CHEATS])
            out.append('  + %s  [%s]%s' % (c['name'], ' + '.join(c['codes']), '  (%s)' % ', '.join(marks) if marks else ''))
        out += ['  - %s: %s' % b for b in g['left_out']] + ['']
    return '\n'.join(out + ['Without cheats: %d' % len(notes)] + ['  ' + n for n in notes]) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('roms', type=Path, help='folder with your .gg files (subfolders are included)')
    ap.add_argument('--out', type=Path, default=Path('gg-card'), help='new folder for the result (default: gg-card)')
    a = ap.parse_args(argv)
    if not a.roms.is_dir(): ap.error('no such folder: %s' % a.roms)
    if a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())):
        ap.error('%s already has something in it; choose a new folder with --out' % a.out)
    games, notes = scan(a.roms.resolve(), json.loads(DATABASE.read_text(encoding='utf-8')))
    if not games and not notes: ap.error('no .gg files in %s' % a.roms)
    try: pack = cheat_file(games)
    except ValueError as e: ap.error(str(e))
    (a.out / 'GEARMENU').mkdir(parents=True)
    if any(g['cheats'] for g in games): (a.out / 'GEARMENU' / 'cheats.gmc').write_bytes(pack)
    data = {'format': 'GGEDXDP matched cheats 1', 'status': 'untested in play', 'games': games}
    (a.out / 'cheats.json').write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    (a.out / 'report.txt').write_text(report(games, notes), encoding='utf-8')
    print('%d games recognised, %d without cheats, %d cheats fit' % (len(games), len(notes), sum(len(g['cheats']) for g in games)))
    print('See %s' % (a.out / 'report.txt'))


if __name__ == '__main__':
    main()
