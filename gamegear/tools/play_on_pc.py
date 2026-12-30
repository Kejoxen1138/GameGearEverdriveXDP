"""Try the menu on the PC with your own games: starts an emulator that has an EverDrive cartridge in it.

usage: python play_on_pc.py [GAMES_FOLDER] [--from "My card ..."] [--no-start]

The SD card is put together from folders: the newest card files made by make_card.py, and the folder with the games. Both
are only read. What the menu and the games save goes to the folder "PC card". Delete that folder to start afresh.
This shows how the menu works. It does not prove how a real cartridge behaves.
"""
import argparse, json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_card import BLANK
from make_card import MENU_ROM, SYSTEMS, cartao, choose_folder, wide

EMULATOR = Path(__file__).resolve().parents[2] / 'emulator' / 'gearsystem-everdrive.exe'


def newest():
    return max((p for p in Path('.').glob('My card *') if (p / 'details.json').exists()), default=None)


def has(folders, name):
    return any((f / name).exists() for f in folders)


def setup(games_folder, made, pc, menu):
    """Makes the folder that the emulator starts from."""
    changes = wide(pc) / 'changes'; changes.mkdir(parents=True, exist_ok=True)
    folders = ([made / 'card files'] if made else []) + [games_folder]
    (pc / 'ggedxdp.gg').write_bytes(menu.read_bytes())
    if made:                                             # the menu can only write to files that exist, as on the real card
        layers = [changes] + folders
        if not has(layers, 'GEARMENU/saves.gmc'): (changes / 'GEARMENU').mkdir(exist_ok=True); (changes / 'GEARMENU/saves.gmc').write_bytes(cartao.saves_container())
        (changes / 'SAVE').mkdir(exist_ok=True)
        have = {p.name.lower() for f in layers if (f / 'SAVE').is_dir() for p in (f / 'SAVE').iterdir()}
        for g in json.loads((wide(made) / 'details.json').read_text(encoding='utf-8'))['games']:
            name = g['file'].rsplit('/', 1)[-1].rsplit('.', 1)[0] + '.srm'
            if g['saves'] and name.lower() not in have: have.add(name.lower()); (changes / 'SAVE' / name).write_bytes(BLANK)
    lines = ['changes=changes', 'memory=cartridge memory.bin'] + ['folder=%s' % f.resolve() for f in folders]
    (pc / 'ggedxdp.card').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return pc / 'ggedxdp.gg'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('games', type=Path, nargs='?'); ap.add_argument('--from', dest='made', type=Path)
    ap.add_argument('--pc', type=Path, default=Path('PC card')); ap.add_argument('--no-start', action='store_true', help='only make the folder')
    a = ap.parse_args(argv)
    menu = next((p for p in MENU_ROM if p.exists()), None)
    if not menu: print('ggedxdp.gg is missing. Extract the whole ZIP again.'); return 1
    made, kept = a.made or newest(), a.pc / 'games folder.txt'
    folder = a.games
    if not folder and kept.exists():
        folder = Path(kept.read_text(encoding='utf-8').strip())
        if folder.is_dir(): print('Using the games in %s\nTo choose another folder, delete "%s" and start this again.' % (folder, kept))
        else: folder = None
    folder = folder or choose_folder('Choose the folder with your games, or your SD card')
    if not folder or not folder.is_dir(): print('Nothing was chosen, so nothing was started.'); return 1
    folder = folder.resolve()
    if a.pc.resolve() in [folder, *folder.parents] or folder in a.pc.resolve().parents: print('Choose a folder that is not around or inside "%s".' % a.pc); return 1
    if made: print('Using the cheats and pictures in "%s".' % made)
    elif (folder / 'GEARMENU').is_dir(): print('Using the cheats and pictures that are on this card.')
    else: print('There are no cheats or pictures yet. Run "1 Make my card" first to have them.')
    if not made and not any(p.suffix[1:].lower() in SYSTEMS for p in folder.rglob('*')):
        print('There are no .gg, .sms or .sg games in there. If they are in .zip files, run "1 Make my card" first; it unpacks them.'); return 1
    rom = setup(folder, made, a.pc, menu); kept.write_text(str(folder) + '\n', encoding='utf-8')
    print('\nKeys: arrows, A = button 1, S = button 2, Enter = Start.\nCtrl+R goes back to the menu, like turning the console off and on. Ctrl+F speeds up loading.\n'
          'This is an emulated EverDrive. It does not prove how a real cartridge behaves.')
    if a.no_start: return 0
    if not EMULATOR.exists(): print('The emulator is missing (%s). Extract the whole ZIP again.' % EMULATOR); return 1
    subprocess.Popen([str(EMULATOR), '--portable', str(rom.resolve())], cwd=str(EMULATOR.parent))
    return 0


if __name__ == '__main__':
    sys.exit(main())
