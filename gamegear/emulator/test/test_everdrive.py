"""The emulated EverDrive, with the real menu and made-up games, without a window.  usage: test_everdrive.py GEARSYSTEM_FOLDER"""
import concurrent.futures, contextlib, io, os, re, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent; GG = HERE.parent.parent; REPO = GG.parent
sys.path.insert(0, str(GG / 'tools'))
import make_card, play_on_pc


def build(source, work):
    files = sorted((source / 'src').glob('*.cpp')) + sorted((source / 'src/audio').glob('*.cpp')) + [source / 'src/audio/emu2413/emu2413.c', source / 'platforms/shared/dependencies/miniz/miniz.c', HERE / 'harness.cpp']
    flags = ['-O2', '-w', '-DEMULATOR_BUILD="test"', '-I%s' % (source / 'src'), '-I%s' % (source / 'platforms/shared/dependencies/miniz')]
    def one(f):
        o = work / (f.stem + '.o')
        subprocess.run((['gcc'] if f.suffix == '.c' else ['g++', '-std=c++11']) + flags + ['-c', str(f), '-o', str(o)], check=True); return str(o)
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as x: objects = list(x.map(one, files))
    subprocess.run(['g++', *objects, '-o', str(work / 'harness')], check=True)


def game(work, kb, tms=0, gg=0, codemasters=0):
    """Counts the times it started in save memory, checks every 16 KB page, and loses a "life" at C100 every frame."""
    values = dict(PAGES=kb // 16, TMS=tms, BANKREG='0x8000' if codemasters else '0xffff', R1='0xe0', PAL0='0x00', PAL1='0x0f' if gg else '0x3f')
    (work / 't.s').write_text('.module t\n' + ''.join('        %s = %s\n' % x for x in values.items()) + (HERE / 'game.s').read_text())
    for c in ('sdasz80 -g -o t.rel t.s', 'sdldz80 -i t.ihx t.rel', 'sdobjcopy -I ihex -O binary t.ihx t.bin'): subprocess.run(c.split(), cwd=work, check=True, capture_output=True)
    r = bytearray(b'\xff' * kb * 1024); code = (work / 't.bin').read_bytes(); r[:len(code)] = code
    for n in range(1, kb // 16): r[n * 0x4000] = n
    for i in range(1, 1024): r[0x4000 + i] = 0x18 if tms else (0xFF if i // 32 >> i % 4 & 1 else 0)
    r[0x7ff0:0x8000] = b'TMR SEGA' + bytes(6) + (b'\0\x7c' if gg else b'\0\x4c')
    if codemasters: r[0x7FE6:0x7FF0] = bytes([0x34, 0x12, 0xCC, 0xED]) + bytes(6)
    return bytes(r)


OPEN = ['press 1', 'frames 90']
PLAY = ['press 1', 'until C106 05 8000', 'frames 60', 'peek C100 7']
RESET = ['reset', 'frames 200', 'press 1', 'frames 250']      # the press closes the start screen


def main(source):
    ok = True
    def check(what, good, extra=''):
        nonlocal ok
        print('%s: %s' % (what, 'OK' if good else 'FAILED %s' % (extra,))); ok &= bool(good)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); build(source, t); card = t / 'card \u00e9'; games = {
            'Game Gear/Aaa (USA).gg': game(t, 128, gg=1), 'Game Gear/Aab (USA).gg': game(t, 1024, gg=1), 'Game Gear/Aac (Europe).gg': game(t, 256, gg=1, codemasters=1),
            'Master System/Bbb (Europe).sms': game(t, 256), 'SG 1000/Ccc (Japan).sg': game(t, 48, tms=1), 'SG 1000/Ddd (Japan).sms': game(t, 48, tms=1)}
        for n, b in games.items(): (card / n).parent.mkdir(parents=True, exist_ok=True); (card / n).write_bytes(b)
        (t / 'my.txt').write_text('[Aaa (USA)]\nHold = 00C1-0009\n')
        with contextlib.redirect_stdout(io.StringIO()):
            make_card.main([str(card), '--no-pictures', '--out', str(t / 'made'), '--my-cheats', str(t / 'my.txt')])
            play_on_pc.main([str(card), '--from', str(t / 'made'), '--pc', str(t / 'pc'), '--no-start'])
        inputs = lambda: {p: p.read_bytes() for d in (card, t / 'made') for p in d.rglob('*') if p.is_file()}
        before = inputs()
        def run(*parts):
            (t / 's').write_text('\n'.join(['frames 200', 'press 1', 'frames 250'] + [x for p in parts for x in p]) + '\n')
            out = subprocess.run([str(t / 'harness'), str(t / 'pc/ggedxdp.gg'), str(t / 's'), str(t)], capture_output=True, text=True, check=True).stdout
            return [[int(x, 16) for x in m.split()] for m in re.findall(r'^peek C100: (.*)$', out, re.M)], re.findall(r'^shot \S+ (\d+x\d+) frame \d+ sms=(\d)', out, re.M)
        flash = lambda n: (t / 'flash').read_bytes()[:len(games[n])] == games[n]
        got, _ = run(OPEN, OPEN, ['press D', 'frames 40', 'press 1', 'press 2', 'frames 60'], PLAY, RESET, ['press D'], OPEN, OPEN, PLAY, RESET, OPEN, OPEN, PLAY)
        check('cheat holds the lives, every page is right, first start', len(got) == 3 and got[0][0] == 8 and got[0][2:4] == [1, 0], got)
        check('the save comes back after another game was played', len(got) == 3 and got[1][2] == 1 and got[2][2] == 2, got)
        check('the save went to the changes folder', (t / 'pc/changes/SAVE/Aaa (USA).srm').read_bytes()[0] == 1)
        got, _ = run(OPEN, OPEN, PLAY); check('save and cheat are remembered after the program was closed', got and got[0][2] == 3 and got[0][0] == 8, got)
        got, _ = run(OPEN, ['press D'], OPEN, PLAY, ['flash flash']); check('1 MB game', got and got[0][3] == 0 and got[0][6] == 5 and flash('Game Gear/Aab (USA).gg'), got)
        got, _ = run(OPEN, ['press D', 'press D'], OPEN, PLAY, ['flash flash']); check('Codemasters game', got and got[0][3] == 0 and got[0][6] == 5 and flash('Game Gear/Aac (Europe).gg'), got)
        got, size = run(['press D'], OPEN, OPEN, PLAY, ['shot a', 'press S'], ['peek C100 7'], RESET, ['shot b']); check('Master System mode, with the pause button', size == [('256x192', '1'), ('160x144', '0')] and got[0][3] == 0 and got[1][5] > got[0][5], (got, size))
        got, size = run(['press D', 'press D'], OPEN, OPEN, PLAY, ['shot a']); check('SG-1000 game', size == [('256x192', '1')] and got[0][3] == 0, (got, size))
        colours = lambda: {bytes(d[i:i + 3]) for d in [(t / 'a.ppm').read_bytes()[-256 * 192 * 3:]] for i in range(0, len(d), 3)}
        rgb = lambda table: {bytes((v >> s & 3) * 85 for s in (0, 2, 4)) for v in bytes.fromhex(table)}
        seen = colours(); check('  colours close to an SG-1000, all different', seen == rgb('00181D3435163D172B1A2F08262A3F') and len(seen) == 15, sorted(x.hex() for x in seen))
        got, size = run(['press D', 'press D'], OPEN, ['press D'], OPEN, PLAY, ['shot a']); seen = colours()
        check('  Master System game in an old graphics mode: Master System colours', got[0][3] == 0 and seen == rgb('00080C1030013C0203050F0433153F'), (got, sorted(x.hex() for x in seen)))
        check('games and card files unchanged', inputs() == before)
        (t / 'pc/ggedxdp.card').unlink(); subprocess.run([str(t / 'harness'), str(t / 'pc/ggedxdp.gg'), str(t / 's'), str(t)], capture_output=True, check=True)
        check('no .card file: nothing is written', inputs() == before)
    print('RESULT:', 'OK' if ok else 'FAILED'); return 0 if ok else 1


if __name__ == '__main__': sys.exit(main(Path(sys.argv[1]).resolve()))
