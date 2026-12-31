"""Refreshes docs/screenshots from the built menu, in the repository's own simulator.
The "games" are files of made-up bytes with the names of real games, so no ROM is needed. The card maker finds their covers and
details by name; the pictures are downloaded once to the folder given. usage: screenshots.py PICTURE_FOLDER"""
import json, os, random, shutil, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parent.parent; OUT = REPO / 'docs/screenshots'
sys.path[:0] = [str(HERE), str(REPO / 'gearmenu/tools')]
import make_card, sim

GAMES = {'Game Gear': ('Baku Baku (USA).gg', 'Columns (USA, Europe).gg', 'Crystal Warriors (USA, Europe).gg', 'Defenders of Oasis (USA, Europe).gg', 'Galaga 2 (Europe).gg',
                       'GG Aleste (Japan).gg', 'GG Shinobi, The (Europe).gg', 'Gunstar Heroes (Japan).gg', 'Shining Force - The Sword of Hajya (USA).gg',
                       'Sonic The Hedgehog 2 (Europe).gg', 'Streets of Rage 2 (World).gg', "Tails Adventure (World) (En,Ja).gg"),
         'Master System': ('Golden Axe Warrior (USA, Europe).sms', 'Phantasy Star (USA, Europe).sms', 'Wonder Boy III - The Dragon\'s Trap (USA, Europe).sms'),
         'SG-1000': ("Girl's Garden (Japan).sg",)}
PICK = 'Galaga 2 (Europe).gg'


def card(folder, pictures):
    r = random.Random(1)
    for d, names in GAMES.items():
        (folder / d).mkdir(parents=True)
        for n in names: (folder / d / n).write_bytes(r.randbytes(128 * 1024))
    lists = [json.loads((make_card.LISTS / n).read_text(encoding='utf-8'))['games'] for n in ('games.json', 'cheats.json')]
    games, _ = make_card.scan(folder, *lists, {}, progress=lambda *a: None)
    for g in games:
        if g['file'].endswith(PICK):              # its own cheats, shown as they look with the real game
            own = next(x for x in lists[1] if x['system'] == 'gg' and x['name'] == PICK[:-3])
            g['cheats'] = [dict(c, unsure=c['match'] == 'title', ram=[]) for c in own['cheats']][:8]
    make_card.add_pictures(games, make_card.Pictures(pictures))
    for g in games: print('%-60s %s' % (g['file'], ', '.join(g['got']) or 'NO PICTURES'))
    made = folder.parent / 'made'; make_card.write_card(made, games, None); shutil.copytree(made, folder, dirs_exist_ok=True)


def main():
    rom = (REPO / 'gearmenu/build/gearmenu.gg').read_bytes(); OUT.mkdir(parents=True, exist_ok=True); t = Path(tempfile.mkdtemp())
    try:
        card(t / 'card', Path(sys.argv[1])); img = str(t / 'card.img')
        subprocess.run([sys.executable, '-I', str(REPO / 'gearmenu/tools/fatimg.py'), str(t / 'card'), img], check=True, stdout=subprocess.DEVNULL)
        s = sim.Sim(rom, img); s.skip_splash = False
        def fr(n):
            for _ in range(n): s.frame()
        def tap(k, n=1, rest=12):
            for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(rest)
        def snap(name): s.shot(scale=3).save(OUT / (name + '.png'), optimize=True)
        while s.bank[2] != 3: s.frame()
        film = []
        for i in range(150):
            if i % 3 == 0 and i >= 21: film.append(s.shot(scale=2).quantize(32))
            if i == 34: snap('blur')
            s.frame()
        snap('start')
        film[0].save(OUT / 'start.gif', save_all=True, append_images=film[1:], duration=[50] * (len(film) - 1) + [2500], loop=0, optimize=True)
        tap('1'); fr(260); snap('folders'); tap('1'); fr(120)
        tap('D', GAMES['Game Gear'].index(PICK)); fr(60); snap('list'); tap('1'); fr(90); snap('game')
        tap('R'); fr(90); snap('pictures'); tap('2'); fr(60)
        tap('D'); fr(60); tap('D', 3); tap('1'); fr(20); snap('cheats'); tap('2'); fr(60); tap('2'); fr(90)
        tap('S'); fr(40); snap('menu')
        tap('D', 2); tap('1'); fr(40); snap('cartridge')
        assert not s.fatal, s.fatal
    finally: shutil.rmtree(t)
    print('%d files in %s' % (len(list(OUT.iterdir())), OUT))


if __name__ == '__main__': main()
