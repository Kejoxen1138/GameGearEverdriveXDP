"""Find the Game Gear cheats that fit your own ROMs.

usage: python gamegear/tools/make_gg_card.py ROM_FOLDER [--out gg-card]

Makes a new folder with
  cheats.json   the cheats that fit, with the exact bytes each one changes
  report.txt    what was matched, what was left out and why
Your ROMs are only read and nothing is downloaded. Games are recognised by their contents (SHA-1), so the
file names do not matter. There is no Game Gear menu to load cheats.json yet: do not copy it to a card.
"""
import argparse, hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gamegenie import edits

DATABASE = Path(__file__).resolve().parent.parent / 'cheats' / 'gg-cheats.json'
MAX_ROM = 1024 * 1024                                    # what the cartridge can hold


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
        for c in g['cheats']:
            marks = (['made for another release'] if c['match'] == 'title' else []) + \
                    (['changes %d places' % len(c['edits'])] if len(c['edits']) > len(c['codes']) else [])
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
    a.out.mkdir(parents=True, exist_ok=True)
    data = {'format': 'GGEDXDP matched cheats 1', 'status': 'untested in play', 'games': games}
    (a.out / 'cheats.json').write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    (a.out / 'report.txt').write_text(report(games, notes), encoding='utf-8')
    print('%d games recognised, %d without cheats, %d cheats fit' % (len(games), len(notes), sum(len(g['cheats']) for g in games)))
    print('See %s' % (a.out / 'report.txt'))


if __name__ == '__main__':
    main()
