"""Build gamegear/cheats/cheats.json and games.json from copies of the Libretro database and thumbnail lists.

usage: python gamegear/tools/build_lists.py LIBRETRO_DATABASE_FOLDER THUMBNAIL_LISTS_FOLDER

games.json    every known release: name, contents (SHA-1), year, genre, makers, players, and which pictures to use
cheats.json   Game Genie and Action Replay cheats for those releases, with those of cheats/parcodes.txt
THUMBNAIL_LISTS_FOLDER holds "git ls-tree -r HEAD" of each libretro-thumbnails repository, as <repository>.txt.

"match" says how a cheat is tied to a release: "exact" when its file names that release, "title" when it was made for
another release of the same game. Nothing is checked against a ROM here; make_card.py does that with yours.
"""
import argparse, functools, json, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gamegenie import decode, is_ram

SYSTEMS = {'gg': 'Sega - Game Gear', 'sms': 'Sega - Master System - Mark III', 'sg': 'Sega - SG-1000'}
OUT = Path(__file__).resolve().parent.parent / 'cheats'
DEVICE = {'Game Genie', 'Action Replay'}
REGIONS = {'USA', 'Europe', 'Japan', 'Brazil', 'World', 'Korea', 'Taiwan', 'Australia', 'Hong Kong', 'France', 'Germany',
           'Spain', 'Italy', 'UK', 'United Kingdom', 'Sweden', 'Canada', 'China', 'Netherlands', 'Portugal', 'New Zealand', 'Asia'}
# the cheat list's title -> the No-Intro title of the same game, both as plain() writes them
ALIASES = {
    'archrivals': 'archrivalsarcadegame', 'bakubakuanimal': 'bakubaku', 'bareknucklestreetsofrage': 'streetsofrage',
    'bareknuckleiistreetsofrage2streetsofrageii': 'streetsofrage2', 'bartmanmeetsradioactiveman': 'simpsonsbartmanmeetsradioactiveman',
    'battleship': 'battleshipclassicnavalcombatgame', 'cocacolakid': 'sassoushouneneiyuudencocacolakid',
    'eternallegendeiennodensetsu': 'eternallegend', 'ggalesteiipowerstrikeii': 'ggalesteii', 'ggdoraemonnoranosukenoyabou': 'doraemonnoranosukenoyabou',
    'mickmackasglobalgladiators': 'globalgladiators', 'ristarshootingstar': 'ristar', 'shiningforceiiswordofhajya': 'shiningforceswordofhajya',
    'sonichedgehogspinball': 'sonicspinball', 'superreturnofjedi': 'superstarwarsreturnofjedi', 'tailsadventures': 'tailsadventure',
    'tailsnoskypatrol': 'tailsskypatrol', 'tazmaniasearchforlostseabirds': 'tazmania', 'alexkiddbmxtrial': 'bmxtrialalexkidd',
    'aztecadventuregoldenroadtoparadise': 'aztecadventure', 'fantasyzoneiitearsofopaopa': 'fantasyzoneii', 'golvellius': 'golvelliusvalleyofdoom',
    'jogosdeverao2': 'jogosdeveraoii', 'rainbowislandsstoryofbubblebobble2': 'rainbowislands',
}
META = {'releaseyear': 'releaseyear', 'genre': 'genre', 'developer': 'developer', 'publisher': 'publisher', 'maxusers': 'users'}
KINDS = {'box': 'Named_Boxarts', 'title': 'Named_Titles', 'snap': 'Named_Snaps'}


@functools.lru_cache(None)
def split_name(name):
    """'Hook (USA, Europe) (Rev 1)' -> ({'hook'}, {parts}, {regions}, {other tags}).
    ' _ ' in a cheat file's name can separate two titles of one game, or stand for the & in a single title."""
    title = re.split(r' [(\[]', name, maxsplit=1)[0].lower().replace('&', '_')
    regions, tags = set(), set()
    for tag in re.findall(r'[(\[]([^)\]]*)[)\]]', name):
        parts = {p.strip() for p in tag.split(',')}
        if tag in DEVICE: continue
        if parts <= REGIONS: regions |= parts
        elif all(re.fullmatch(r'[A-Z][a-z](-[A-Za-z]+)?', p) for p in parts): continue      # languages
        else: tags.add({'rev 1': 'rev a', 'rev 2': 'rev b'}.get(tag.lower(), tag.lower()))
    known = lambda titles: {ALIASES.get(t, t) for t in map(plain, titles)}
    return known([title]), known(title.split(' _ ')), regions, tags


def plain(title):
    """'Jungle Book, The' and 'The Jungle Book', 'Out Run' and 'OutRun' are the same title."""
    m = re.fullmatch(r'(.*), (the|a|an)\b(.*)', title)
    if m: title = m[1] + m[3]
    title = re.sub(r'\b(the|a|an)\b ?', '', title)
    return re.sub(r'[^\w]|_', '', title) or title


def read_releases(text):
    """No-Intro .dat -> [{name, size, crc32, sha1}]"""
    out = []
    for m in re.finditer(r'^game \(\n(.*?)^\)', text, re.S | re.M):
        name = re.search(r'^\s*name "([^"]+)"', m[1], re.M)[1]
        for rom in re.finditer(r'size (\d+) crc (\w+) md5 \w+ sha1 (\w+)', m[1]):
            out.append({'name': name, 'size': int(rom[1]), 'crc32': rom[2].lower(), 'sha1': rom[3].lower()})
    return out


def read_meta(folder, title):
    """-> {crc32: {releaseyear, genre, developer, publisher, maxusers}}"""
    out = {}
    for kind, field in META.items():
        for m in re.finditer(r'^game \(\n(.*?)^\)', (folder / kind / (title + '.dat')).read_text(encoding='utf-8'), re.S | re.M):
            v = re.search(r'^\s*%s\s+"?([^"\n]+?)"?\s*$' % field, m[1], re.M)
            if v:
                for c in re.findall(r'crc ([0-9A-Fa-f]{8})', m[1]): out.setdefault(c.lower(), {})[kind] = v[1].strip()
    return out


def picture_names(listing):
    """git ls-tree text -> {kind: {names without .png}}"""
    out = {k: set() for k in KINDS}
    for line in listing.splitlines():
        path = line.split('\t', 1)[1]
        if path.startswith('"'): path = path[1:-1].encode().decode('unicode_escape').encode('latin1').decode('utf-8')
        folder, _, name = path.partition('/')
        for k, f in KINDS.items():
            if f == folder and name.endswith('.png'): out[k].add(name[:-4])
    return out


def picture_index(names):
    """-> {title: [names]}, the ordinary releases first"""
    idx = {}
    for n in names:
        titles, _, regions, tags = split_name(n)
        rank = (len({t for t in tags if not t.startswith('rev ')}), not regions & {'USA', 'World', 'Europe'}, n)
        for t in titles: idx.setdefault(t, []).append((rank, n))
    return {t: [n for _, n in sorted(v)] for t, v in idx.items()}


def pictures(name, have, index):
    """-> {kind: picture name}. '~' in front: from another release of the same game."""
    out = {}; own = re.sub(r'[&*/:`<>?\\|"]', '_', name); titles = split_name(name)[0]
    for k in KINDS:
        if own in have[k]: out[k] = own; continue
        other = [n for t in sorted(titles) for n in index[k].get(t, [])]
        if other: out[k] = '~' + other[0]
    return out


def read_cheats(text):
    """.cht -> ([(name, [codes])], number of entries that cannot be used)"""
    desc = dict(re.findall(r'^cheat(\d+)_desc\s*=\s*"([^"]*)"', text, re.M))
    code = dict(re.findall(r'^cheat(\d+)_code\s*=\s*"([^"]*)"', text, re.M))
    out, other = [], 0
    for i in sorted(code, key=int):
        parts = [p.upper() for p in re.split(r'[+;\s]+', code[i]) if p]
        if not parts: continue                           # an empty entry, or a rumble effect
        try:
            for p in parts: decode(p)
        except ValueError: other += 1; continue
        out.append((' '.join(desc.get(i, '').split()) or 'Unnamed cheat', parts))
    return out, other


def match(source, release, parts=False):
    """'exact': the file names this release. 'title': same game, but maybe another release. None: not this game.
    parts: take ' _ ' in the file's name as separating two titles of one game."""
    (full, both, sr, sx), (rt, _, rr, rx) = split_name(source), split_name(release)
    if not (both if parts else full) & rt: return None
    if sx == rx and sr and sr <= rr: return 'exact'
    # never carry codes to or from betas, translations and the like; a revision alone may differ.
    # "diff" marks a second list for the same game, made on an unnamed release.
    if any(not t.startswith('rev ') and t not in ('diff', 'diff2') for t in sx | rx): return None
    return 'title'


# parcodes.txt title -> No-Intro title, both as plain() writes them
PAR_TITLES = {
    'arenamazeofdeath': 'arena', 'axbattler': 'axbattlerlegendofgoldenaxe', 'bartvsspacemutants': 'simpsonsbartvsspacemutants',
    'bartvsworld': 'simpsonsbartvsworld', 'chuckrock2': 'chuckrockiisonofchuck', 'deepducktrouble': 'deepducktroublestarringdonaldduck',
    'desertspeedtrap': 'desertspeedtrapstarringroadrunnerandwileecoyote', 'georgeforemanboxingandheavyweightchamp': 'georgeforemanskoboxing',
    'gloc': 'glocairbattle', 'indianajoneslastcrusade': 'indianajonesandlastcrusade', 'jamespond2robocod': 'jamespondiicodenamerobocod',
    'krustyssuperfunhouse': 'krustysfunhouse', 'mickeymousecastleofillusion': 'castleofillusionstarringmickeymouse',
    'mickeymouselandofillusion': 'landofillusionstarringmickeymouse', 'popils': 'magicalpuzzlepopils', 'putandputter': 'puttputter',
    'renstimpyquestforshavenyak': 'questforshavenyakstarringrenhoekstimpy', 'spidermanvskingpin': 'spiderman', 'streetsofrageii': 'streetsofrage2',
    'terminator2': 'terminator2judgmentday', 'wonderboy3dragonstrap': 'wonderboydragonstrap', 'worldclassleaderboardgolf': 'worldclassleaderboard',
    'wwfsteelcagechallenge': 'wwfwrestlemaniasteelcagechallenge',
}


def read_parcodes(text):
    """Ridwan Hughes' Game Gear list -> [(title, [(name, [code])])]. Codes with a value to fill in, or that must be
    switched off during play, are left out: the menu cannot do either."""
    out, block = [], []
    for part in re.split(r'^-{20,}\s*$', text.replace('\r', ''), flags=re.M)[1:]:
        lines = [x for x in part.split('\n') if x.strip()]
        if not lines: continue
        found = []
        for line in lines[1:]:
            m = re.match(r'\s*(00[0-9A-Fa-f]{6})\s+(.+)', line)
            if m: found.append([m[2].strip(), m[1].upper()])
            elif re.match(r' ?00C', line): found.append(['switch', ''])           # has a value to fill in
            elif found and re.match(r' {8,}\S', line): found[-1][0] += ' ' + line.strip()
        clean = [(re.sub(r'\s*\(found by Rid\)', '', n), ['%s-%s' % (c[:4], c[4:])]) for n, c in found
                 if not re.search(r'\bswitch\b|disable', n, re.I)]
        if clean: out.append((lines[0].strip().rstrip(':'), clean))
    return out


def add_parcodes(text, releases, games):
    """The list does not say which release a code is for, so every code counts as made for another one. -> [unknown titles]"""
    unknown = []
    for title, found in read_parcodes(text):
        key = plain(title.lower().replace('&', '_')); key = PAR_TITLES.get(key, ALIASES.get(key, key))
        hits = [r for r in releases if key in split_name(r['name'])[0] and all(t.startswith('rev ') for t in split_name(r['name'])[3])]
        if not hits: unknown.append((title, key)); continue
        for r in hits:
            mine = games.setdefault(r['sha1'], [])
            for name, codes in found:
                if not any(list(map(decode, c['codes'])) == list(map(decode, codes)) for c in mine):
                    mine.append({'name': name, 'codes': codes, 'source': 'parcodes.txt', 'match': 'title'})
    return unknown


def cheats(folder, releases):
    """-> ({sha1: [cheats]}, [files for no known release], entries that cannot be used)"""
    games, unmatched, other = {}, [], 0
    for f in sorted(folder.glob('*.cht')):
        found, skipped = read_cheats(f.read_text(encoding='utf-8', errors='replace')); other += skipped
        if not found: continue
        hits = [(r, m) for r in releases for m in [match(f.stem, r['name'])] if m] or \
               [(r, m) for r in releases for m in [match(f.stem, r['name'], True)] if m]
        if not hits: unmatched.append(f.stem); continue
        for r, how in hits:
            mine = games.setdefault(r['sha1'], [])
            for name, codes in found:
                # without an expected byte in every ROM code, nothing would show that another release differs
                if how == 'title' and any(c.expected is None and not is_ram(c) for c in map(decode, codes)): continue
                key = sorted(codes); old = next((c for c in mine if sorted(c['codes']) == key), None)
                if old is None: mine.append({'name': name, 'codes': codes, 'source': f.stem, 'match': how})
                elif how == 'exact' and old['match'] == 'title': old.update(name=name, source=f.stem, match=how)
    return {k: v for k, v in games.items() if v}, unmatched, other


# (ROM, codes): what a person saw. Every other cheat is untested in play.
TESTED = {('33b552eb21ef4bf5cf10ab18afa9f2fbcd6635cd', 'C36-4DC-C41'): 'worked in the emulator'}      # Galaga 2 (Europe), Invincibility


def write(path, head, key, rows):
    """JSON with one row per line, so that changes can be read in a diff."""
    lines = ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows)
    path.write_text('%s,\n"%s":[\n%s\n]}\n' % (json.dumps(head, ensure_ascii=False)[:-1], key, lines), encoding='utf-8', newline='\n')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('database', type=Path); ap.add_argument('thumbnails', type=Path)
    a = ap.parse_args(argv)
    r = subprocess.run(['git', '-C', str(a.database), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    head = {'license': 'CC BY-SA 4.0', 'source': 'https://github.com/libretro/libretro-database', 'source_commit': r.stdout.strip() or None}
    all_games, all_cheats = [], []
    for key, title in SYSTEMS.items():
        releases = read_releases((a.database / 'metadat/no-intro' / (title + '.dat')).read_text(encoding='utf-8'))
        meta = read_meta(a.database / 'metadat', title)
        have = picture_names((a.thumbnails / (title.replace(' ', '_') + '.txt')).read_text(encoding='utf-8'))
        index = {k: picture_index(v) for k, v in have.items()}
        for g in releases:
            all_games.append(dict(g, system=key, meta=meta.get(g['crc32'], {}), pictures=pictures(g['name'], have, index)))
        found, unmatched, other = cheats(a.database / 'cht' / title, releases)
        if key == 'gg':
            print('parcodes.txt titles for no known release:', add_parcodes((OUT / 'parcodes.txt').read_text(encoding='ascii'), releases, found))
        for g in sorted(releases, key=lambda g: g['name'].lower()):
            if g['sha1'] in found: all_cheats.append({'system': key, 'name': g['name'], 'sha1': g['sha1'], 'cheats': found.pop(g['sha1'])})
        for g in all_cheats:
            for c in g['cheats']:
                if (g['sha1'], ' + '.join(c['codes'])) in TESTED: c['tested'] = TESTED[g['sha1'], ' + '.join(c['codes'])]
        mine = [c for g in all_cheats if g['system'] == key for c in g['cheats']]
        distinct = {(c['source'], tuple(c['codes'])) for c in mine}
        ram = sum(any(is_ram(decode(x)) for x in codes) for _, codes in distinct)
        got = [g for g in all_games if g['system'] == key]
        print('%s: %d releases, pictures %s' % (title, len(got), {k: sum(k in g['pictures'] for g in got) for k in KINDS}))
        print('   cheats: %d distinct (%d with RAM codes) for %d releases; %d unusable entries; files for no known release: %s'
              % (len(distinct), ram, sum(g['system'] == key for g in all_cheats), other, unmatched))
    write(OUT / 'games.json', dict(head, format='GGEDXDP games 1'), 'games', all_games)
    write(OUT / 'cheats.json', dict(head, more='source parcodes.txt: see parcodes.txt, Ridwan Hughes, freely distributable with its header', format='GGEDXDP cheats 2', status='untested in play, except those with "tested"'), 'games', all_cheats)


if __name__ == '__main__':
    main()
