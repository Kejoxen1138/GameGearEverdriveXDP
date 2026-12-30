"""Put the newest card files on the SD card, keeping a backup of everything that is replaced.

usage: python copy_card.py [SD_CARD_FOLDER] [--from "My card ..."] [--yes]

Files that are the same are left alone. Saved games and saved copies on the card are never replaced. Every file is read
back after it is written.
"""
import argparse, json, shutil, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_card import cartao, choose_folder, plain, wide

GAMES = ('.gg', '.sms', '.sg')
BLANK = bytes(16384)                                     # the cartridge's save memory for one game


def file_system(card):
    """'FAT32', 'exFAT', ... on Windows; None elsewhere."""
    if sys.platform != 'win32': return None
    import ctypes
    name = ctypes.create_unicode_buffer(64)
    ok = ctypes.windll.kernel32.GetVolumeInformationW(str(Path(card.resolve().anchor)), None, 0, None, None, None, name, 64)
    return name.value if ok else None


def put(data, to):
    """Write next to the old file, check it, then swap."""
    to.parent.mkdir(parents=True, exist_ok=True); tmp = to.with_name(to.name + '.new')
    try:
        tmp.write_bytes(data)
        if tmp.read_bytes() != data: raise OSError('%s did not read back correctly' % to)
        tmp.replace(to)
    finally: tmp.unlink(missing_ok=True)


def plan(made, card, games):
    """-> ([(source or None for a blank save, target, new)], [saves to add], container missing, [other games with a name we need, left alone])"""
    files, kept = [], []
    for p in sorted((made / 'card files').rglob('*')):
        if p.is_file():
            to = card / p.relative_to(made / 'card files')
            if not to.exists(): files.append((p, to, True))
            elif p.suffix.lower() in GAMES and p.name.lower() != 'ggedxdp.gg': same = to.stat().st_size == p.stat().st_size and to.read_bytes() == p.read_bytes(); kept += [] if same else [to]
            elif to.stat().st_size != p.stat().st_size or to.read_bytes() != p.read_bytes(): files.append((p, to, False))
    have = {p.name.lower() for p in (card / 'SAVE').iterdir()} if (card / 'SAVE').is_dir() else set()
    saves = {}
    for g in games:
        name = g['file'].rsplit('/', 1)[-1].rsplit('.', 1)[0] + '.srm'
        if g['saves'] and name.lower() not in have: saves.setdefault(name.lower(), card / 'SAVE' / name)
    return files, list(saves.values()), not (card / 'GEARMENU' / 'saves.gmc').exists(), kept


def main(argv=None, ask=input):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('card', type=Path, nargs='?'); ap.add_argument('--from', dest='made', type=Path)
    ap.add_argument('--backups', type=Path, default=Path('Card backups')); ap.add_argument('--yes', action='store_true')
    a = ap.parse_args(argv)
    made = a.made or max((p for p in Path('.').glob('My card *') if (p / 'details.json').exists()), default=None)
    if not made: print('There are no card files yet. Run "1 Make my card" first.'); return 1
    games = json.loads((made / 'details.json').read_text(encoding='utf-8'))['games']
    print('Using "%s", made for %d games.' % (made, len(games)))
    card = a.card or choose_folder('Choose your SD card (the whole card, not a folder in it)')
    if not card or not card.is_dir(): print('Nothing was chosen, so nothing was done.'); return 1
    loose = [g for g in games if not g.get('unpacked')]  # games from .zip files are in the card files, so they may be missing
    there = sum((card / g['file']).exists() for g in loose)
    if there < len(loose) * 0.9:
        print('Stopped: only %d of the %d games are in %s, so these files were not made for it.\nChoose the whole card, or run "1 Make my card" again with this card.' % (there, len(loose), card)); return 1
    kind = file_system(card)
    if kind and kind != 'FAT32': print('Stopped: this card is formatted as %s and the menu can only read FAT32. Nothing was changed.' % kind); return 1
    shown, card, made, a.backups = card, wide(card), wide(made), wide(a.backups)      # Windows: also names over 260 letters
    files, saves, box, kept = plan(made, card, games)
    new, old = [f for f in files if f[2]], [f for f in files if not f[2]]
    need = sum(f[0].stat().st_size for f in files) + len(saves) * 32768 + (2 << 20)
    if shutil.disk_usage(card).free < need: print('Stopped: the card needs %d MB free. Nothing was changed.' % (need >> 20)); return 1
    if kept: print('Left alone: %d games on the card that have the name of an unpacked game but are different, such as %s' % (len(kept), kept[0].name))
    if not files and not saves and not box: print('The card already has all of these files.'); return 0
    backup = a.backups / time.strftime('%Y-%m-%d %H.%M.%S')
    print('\nOn %s this will:\n  add %d files\n  replace %d files, after copying the old ones to "%s"\n  add %d empty save files for games that have none' % (shown, len(new) + box, len(old), plain(backup), len(saves)))
    zipped = sum(f[1].suffix.lower() in GAMES and f[1].name.lower() != 'ggedxdp.gg' for f in new)
    if zipped: print('  (%d of the new files are games from .zip files, unpacked; the cartridge cannot open a .zip)' % zipped)
    print('Your games and existing saves are not touched.')
    if not a.yes and ask('\nType Y and press Enter to go on, or just Enter to stop: ').strip().lower() not in ('y', 'yes'): print('Stopped. Nothing was changed.'); return 1
    try:
        for _, to, _ in old:
            keep = backup / to.relative_to(card); keep.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(to, keep)
            if keep.read_bytes() != to.read_bytes(): raise OSError('the backup of %s is not right' % to)
        for p, to, _ in files: print('  %s' % to.relative_to(card)); put(p.read_bytes(), to)
        if box: put(cartao.saves_container(), card / 'GEARMENU' / 'saves.gmc')
        for to in saves:
            to.parent.mkdir(exist_ok=True)
            with open(to, 'xb') as f: f.write(BLANK)     # 'x': never over an existing save
    except OSError as e:
        print('\nStopped because of a problem: %s' % plain(e))
        if old: print('The files that were on the card are in "%s".' % plain(backup))
        return 1
    print('\nDone. Eject the card in Windows before you take it out.')
    if old: print('The old files are in "%s". To go back, copy what is in it onto the card.' % plain(backup))
    return 0


if __name__ == '__main__':
    sys.exit(main())
