"""Build gamegear/cheats/gg-cheats.json from a copy of the Libretro database.

usage: python gamegear/tools/import_libretro.py LIBRETRO_DATABASE_FOLDER [--out FILE]

Only Game Genie codes are taken: they are ROM patches. "match" says how a cheat is tied to a release in the
No-Intro list: "exact" when the file names that release, "title" when it is for another release of the same game.
Nothing is checked against a ROM here; make_gg_card.py does that with yours.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gamegenie import decode

SYSTEM = 'Sega - Game Gear'
OUT = Path(__file__).resolve().parent.parent / 'cheats' / 'gg-cheats.json'
DEVICE = {'Game Genie', 'Action Replay'}
REGIONS = {'USA', 'Europe', 'Japan', 'Brazil', 'World', 'Korea', 'Taiwan', 'Australia'}


def split_name(name):
    """'Hook (USA, Europe) (Rev 1)' -> ({'hook'}, {regions}, {other tags}). ' _ ' separates alternative titles."""
    title = re.split(r' \(', name, maxsplit=1)[0].lower()
    regions, tags = set(), set()
    for tag in re.findall(r'[(\[]([^)\]]*)[)\]]', name):
        parts = {p.strip() for p in tag.split(',')}
        if tag in DEVICE: continue
        if parts <= REGIONS: regions |= parts
        elif all(re.fullmatch(r'[A-Z][a-z](-[A-Za-z]+)?', p) for p in parts): continue      # languages
        else: tags.add({'rev 1': 'rev a', 'rev 2': 'rev b'}.get(tag.lower(), tag.lower()))
    return {title.replace('&', '_')} | set(title.split(' _ ')), regions, tags


def read_releases(text):
    """No-Intro .dat -> [{name, size, crc32, sha1}]"""
    out = []
    for m in re.finditer(r'^game \(\n(.*?)^\)', text, re.S | re.M):
        name = re.search(r'^\s*name "([^"]+)"', m[1], re.M)[1]
        for rom in re.finditer(r'size (\d+) crc (\w+) md5 \w+ sha1 (\w+)', m[1]):
            out.append({'name': name, 'size': int(rom[1]), 'crc32': rom[2].lower(), 'sha1': rom[3].lower()})
    return out


def read_cheats(text):
    """.cht -> ([(name, [codes])], number of entries that are not Game Genie ROM codes)"""
    desc = dict(re.findall(r'^cheat(\d+)_desc\s*=\s*"([^"]*)"', text, re.M))
    code = dict(re.findall(r'^cheat(\d+)_code\s*=\s*"([^"]*)"', text, re.M))
    out, other = [], 0
    for i in sorted(code, key=int):
        parts = [p.upper() for p in re.split(r'[+;\s]+', code[i]) if p]
        try: ok = bool(parts) and all(decode(p).address < 0xC000 for p in parts)
        except ValueError: ok = False
        if ok: out.append((' '.join(desc.get(i, '').split()) or 'Unnamed cheat', parts))
        else: other += 1
    return out, other


def match(source, release):
    """'exact': the file names this release. 'title': same game, but maybe another release. None: not this game."""
    (st, sr, sx), (rt, rr, rx) = split_name(source), split_name(release)
    if not st & rt: return None
    if sx == rx and sr and sr <= rr: return 'exact'
    # never carry codes to or from betas, translations and the like; a revision alone may differ
    if any(not t.startswith('rev ') for t in sx | rx): return None
    return 'title'


def build(database):
    releases = read_releases((database / 'metadat/no-intro' / (SYSTEM + '.dat')).read_text(encoding='utf-8'))
    games, unmatched, other, used = {}, [], 0, 0
    for f in sorted((database / 'cht' / SYSTEM).glob('*.cht')):
        cheats, skipped = read_cheats(f.read_text(encoding='utf-8', errors='replace')); other += skipped
        if not cheats: continue
        hits = [(r, m) for r in releases for m in [match(f.stem, r['name'])] if m]
        if not hits: unmatched.append(f.stem); continue
        used += 1
        for r, how in hits:
            g = games.setdefault(r['sha1'], dict(r, cheats=[]))
            for name, codes in cheats:
                # without an expected byte in every code, nothing would show that another release differs
                if how == 'title' and any(decode(c).expected is None for c in codes): continue
                key = tuple(sorted(codes))
                old = next((c for c in g['cheats'] if tuple(sorted(c['codes'])) == key), None)
                if old is None: g['cheats'].append({'name': name, 'codes': codes, 'source': f.stem, 'match': how})
                elif how == 'exact' and old['match'] == 'title': old.update(name=name, source=f.stem, match=how)
    games = {k: g for k, g in games.items() if g['cheats']}
    return sorted(games.values(), key=lambda g: g['name'].lower()), unmatched, other, used


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('database', type=Path); ap.add_argument('--out', type=Path, default=OUT)
    a = ap.parse_args(argv)
    games, unmatched, other, used = build(a.database)
    r = subprocess.run(['git', '-C', str(a.database), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    data = {'format': 'GGEDXDP cheats 1', 'status': 'untested in play', 'license': 'CC BY-SA 4.0',
            'source': 'https://github.com/libretro/libretro-database', 'source_commit': r.stdout.strip() or None,
            'games': games}
    a.out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    print('%d releases, %d cheats from %d files' % (len(games), sum(len(g['cheats']) for g in games), used))
    print('%d entries skipped (RAM or other codes), %d files match no known release' % (other, len(unmatched)))
    for n in unmatched: print('  ' + n)


if __name__ == '__main__':
    main()
