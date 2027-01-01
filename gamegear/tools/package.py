"""Make the ZIP for users: gamegear/build/GGEDXDP-<version>.zip. Build the menu first (make in gearmenu)."""
import hashlib, sys, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_card import REPO, VERSION

HERE = REPO / 'gamegear'
FILES = {p.name: p for p in sorted((HERE / 'package').iterdir()) if p.is_file()}
FILES.update({'app/ggedxdp.gg': REPO / 'gearmenu/build/ggedxdp.gg', 'app/gearmenu/tools/cartao.py': REPO / 'gearmenu/tools/cartao.py',
              'app/gearmenu/LICENSE': REPO / 'gearmenu/LICENSE', 'app/LICENSE': REPO / 'LICENSE', 'app/gamegear/README.md': HERE / 'README.md'})
FILES.update({'app/gamegear/tools/' + n: HERE / 'tools' / n for n in ('make_card.py', 'copy_card.py', 'play_on_pc.py', 'gamegenie.py', 'ramhook.py', 'build_lists.py')})
FILES.update({'app/gamegear/cheats/' + n: HERE / 'cheats' / n for n in ('cheats.json', 'games.json', 'parcodes.txt')})
STARTER = HERE / 'build/starter'                         # start at power-on: the files that were tested on a real cartridge, not a new build
TESTED = {'ggstart.mso': '55c905a215abf09a08de9ef61017ea80aeb3071ee82bd87af617ef768ca0d20f',
          'ggcheck.gg': '4f4d75732c3fe2505f163b5ffad133c9fbd2f7c743b36ef8576d346e3709da42'}
EXTRA = 'Optional - start at power-on/'
FILES.update({EXTRA + n: STARTER / n for n in TESTED}); FILES[EXTRA + 'START AT POWER-ON.txt'] = REPO / 'docs/START-AT-POWER-ON.md'
EMULATOR = HERE / 'build/emulator'                       # made by emulator/build_windows.sh
FILES.update({'app/emulator/' + n: EMULATOR / n for n in ('gearsystem-everdrive.exe', 'SDL3.dll', 'gamecontrollerdb.txt', 'SDL3 LICENSE.txt')})
FILES.update({'app/emulator/' + n: HERE / 'emulator' / n for n in ('LICENSE', 'THIRD_PARTY.md', 'README.md', 'SHA256SUMS')})
FILES.update({'app/emulator/source/' + p.name: p for p in sorted((HERE / 'emulator').iterdir()) if p.suffix in ('.cpp', '.h', '.patch', '.sh')})


def main():
    lost = [str(p) for p in FILES.values() if not p.exists()]
    if lost: sys.exit('missing: ' + ', '.join(lost))
    if VERSION.encode() not in FILES['app/ggedxdp.gg'].read_bytes(): sys.exit('ggedxdp.gg is not version %s; run make first' % VERSION)
    if VERSION not in FILES['START HERE.txt'].read_text(encoding='utf-8'): sys.exit('START HERE.txt does not say %s' % VERSION)
    if VERSION not in FILES['FIRST TEST ON THE CARTRIDGE.txt'].read_text(encoding='utf-8'): sys.exit('FIRST TEST does not say %s' % VERSION)
    for line in FILES['app/emulator/SHA256SUMS'].read_text().splitlines():
        want, name = line.split('  ', 1)
        if hashlib.sha256((EMULATOR / name).read_bytes()).hexdigest() != want: sys.exit('%s is not the file in emulator/SHA256SUMS' % name)
    for n, want in TESTED.items():
        if hashlib.sha256((STARTER / n).read_bytes()).hexdigest() != want: sys.exit('%s is not the file that was tested' % n)
    top = 'GGEDXDP-' + VERSION; out = HERE / 'build' / (top + '.zip'); out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, p in FILES.items():
            data = p.read_bytes()
            if name.endswith(('.txt', '.bat')): data = data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            z.writestr('%s/%s' % (top, name), data)
        z.writestr('%s/%sggcheck.bin' % (top, EXTRA), b'\xff' * 0x20000)     # empty; the check fills it
    print('%s: %d files, %d KB' % (out, len(FILES), out.stat().st_size >> 10))


if __name__ == '__main__':
    main()
