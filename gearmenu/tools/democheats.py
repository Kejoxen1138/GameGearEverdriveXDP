"""Cheat names for the menu's demo mode, written as C: up to 6 real names for each made-up game in src/fs.c.
usage: democheats.py CHEATS.json FS.c OUT.c"""
import json, re, sys
from pathlib import Path

MAX, WIDTH = 6, 20

def names(cheats):
    """Names that fit the menu's line whole, one of each."""
    out = []
    for c in cheats:
        n = ''.join(ch for ch in c['name'] if ' ' <= ch <= '~').strip()
        if n and len(n) <= WIDTH and '?' not in n and n.lower() not in [x.lower() for x in out]: out.append(n)
    return out[:MAX]

def title(name): return name.split(' (')[0].lower()

def main(cheats, fs, out):
    lists = {}
    for g in json.loads(Path(cheats).read_text(encoding='utf-8'))['games']:
        for key in (g['name'], title(g['name'])):            # any release of the game will do for a demo; the longest list wins
            if len(g['cheats']) > len(lists.get((g['system'], key), [])): lists[(g['system'], key)] = g['cheats']
    src = Path(fs).read_text(encoding='utf-8')
    c = ['/* Made by tools/democheats.py from gamegear/cheats/cheats.json (CC BY-SA 4.0, Libretro database). Do not edit. */',
         '#include "hw.h"', '#ifdef FULL']
    for var, system in (('gg', 'gg'), ('sms', 'sms'), ('sg', 'sg')):
        body = re.search(r'demo_%s\[\] = \{(.*?)\};' % var, src, re.S).group(1)
        table = []
        for file in re.findall(r'"([^"]+)"', body):
            name = file.rsplit('.', 1)[0]
            found = names(lists.get((system, name)) or lists.get((system, title(name)), []))
            print('%-55s %s' % (file, found))
            table.append(''.join(json.dumps(n)[:-1] + '\\0"' for n in found) or '""')
        c.append('const char *const demo_cheats_%s[] = {\n    %s};' % (var, ',\n    '.join(table)))
    c.append('#endif')
    Path(out).write_text('\n'.join(c) + '\n', encoding='utf-8')

if __name__ == '__main__': main(*sys.argv[1:4])
