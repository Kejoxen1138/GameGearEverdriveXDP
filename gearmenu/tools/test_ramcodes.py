"""RAM codes in the simulator: a made-up game counts frames and lowers its "lives" in its own interrupt; the menu's
routine must hold the lives while that interrupt goes on working. Also: a cheat in the 4th sector, a ROM code together
with a RAM code, a file that was swapped after the cheat file was made, and a game with too little room.
usage: test_ramcodes.py GEARMENU.gg WORK_FOLDER"""
import os, shutil, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent / 'gamegear' / 'tools')]
import cartao, fatimg, ramhook, sim

LIVES, COUNT, ALIVE = 0xC100, 0xC101, 0xC102


def game(head=b'\xF5\xE5\xDB\xBF', kb=64, fill=0xFF, room=300):
    """head: the first instructions at 0038h. They must be push af / push hl / in a,(BF), in some form."""
    r = bytearray(bytes((i * 7 + 1) % 251 + 1 for i in range(kb * 1024)))
    r[0:4] = b'\xF3\xC3\x00\x02'
    body = head + bytes.fromhex('21 00C1 35 21 01C1 34 E1 F1 FB C9'.replace(' ', ''))      # dec (lives) / inc (count) / pop / ei / ret
    r[0x38:0x38 + len(body)] = body
    main = bytes.fromhex('31 F0DF ED56 3E03 32 00C1 3EE0 D3BF 3E81 D3BF FB 21 02C1 34 3E05 32 03C1 18F5'.replace(' ', ''))
    r[0x200:0x200 + len(main)] = main
    r[0x3000:0x3000 + room] = bytes([fill]) * room
    return bytes(r)


def run(menu, work, rom, packed, cheats, on, name='Made Up.gg'):
    """Puts `rom` on a card whose cheat file was made for `packed`, turns on the cheats in `on`, loads the game."""
    shutil.rmtree(work, ignore_errors=True); (work / 'card/Game Gear').mkdir(parents=True); (work / 'card/SAVE').mkdir()
    (work / 'card/Game Gear' / name).write_bytes(rom)
    rec = bytearray(cartao.cheat_record(cheats)); hook = ramhook.record(ramhook.find(packed)); rec[497:497 + len(hook)] = hook
    cartao.write_packs(work / 'card/GEARMENU', {}, {cartao.name_hash(name): bytes(rec)}, {})
    img = str(work / 'card.img'); fatimg.build(str(work / 'card'), img)
    s = sim.Sim(menu, img)
    def fr(n):
        for _ in range(n): s.frame()
    def tap(k, n=1):
        for _ in range(n): s.buttons(k); fr(4); s.buttons(''); fr(10)
    fr(220); tap('1'); fr(90); tap('1'); fr(60); tap('D'); fr(40)
    at = 0
    for i in on: tap('D', i - at); at = i; tap('1'); fr(20)
    tap('2'); fr(60); tap('1'); told = False
    while s.frames < 6000 and not (s.programmed and not s.regs_on and s.cfg & 0x20 and s.m.pc < 0x4000):
        fr(5); told |= 'left out' in ' '.join(s.text(base=0))
    fr(100)
    return s, told


if __name__ == '__main__':
    menu = open(sys.argv[1], 'rb').read(); work = Path(sys.argv[2]); ok = True
    def check(what, t, extra=''):
        global ok
        print('%s: %s %s' % (what, 'OK' if t else 'FAILED', extra if not t else '')); ok &= bool(t)
    def ram(s, a): return s.mem[a]
    def alive(s):                                        # its interrupt and its main loop both go on
        a = ram(s, COUNT)
        for _ in range(7): s.frame()
        return (ram(s, COUNT) - a) & 255 == 7 and ram(s, ALIVE + 1) == 5 and not s.fatal
    lives = [('Lives', [(LIVES, 9, 0, 0)])]
    r = game()
    s, told = run(menu, work, r, r, lives, []); check('no cheat: file loaded as it is', bytes(s.flash[:len(r)]) == r and alive(s) and not told)
    s, told = run(menu, work, r, r, lives, [0]); seen = set()
    for _ in range(20): s.frame(); seen.add(ram(s, LIVES))
    check('lives held, game goes on', seen == {8} and alive(s) and not told, seen)      # the game takes one after each write
    h = ramhook.find(r); want = bytearray(r); want[0x38:0x3B] = b'\xC3' + h.offset.to_bytes(2, 'little')
    b = ramhook.routine(h, {LIVES: 9}); want[h.offset:h.offset + len(b)] = b
    check('  only the jump and the routine differ in flash', bytes(s.flash[:len(r)]) == bytes(want))
    many = [('N%d' % i, [(0xC200 + i, 100 + i, 0, 0)]) for i in range(31)] + [('Both', [(LIVES, 9, 0, 0), (0x1800, 0x77, r[0x1800], 1)])]
    s, told = run(menu, work, r, r, many, [1, 9, 31])
    check('cheats 2, 10 and 32 together, one with a ROM code', [ram(s, a) for a in (0xC201, 0xC209, LIVES)] == [101, 109, 8]
          and s.flash[0x1800] == 0x77 and alive(s) and not told, [ram(s, a) for a in (0xC201, 0xC209, LIVES)])
    for what, head in (('jr', b'\x18\x20'), ('jp', b'\xC3\x5A\x00')):
        q = bytearray(game(head)); q[0x5A:0x5A + 16] = game()[0x38:0x48]; q = bytes(q)
        s, told = run(menu, work, q, q, lives, [0]); check('interrupt that starts with %s' % what, ram(s, LIVES) == 8 and alive(s) and not told)
    z = game(fill=0, room=100); s, told = run(menu, work, z, z, lives, [0]); check('unused space of zeros', ram(s, LIVES) == 8 and alive(s))
    far = bytearray(game(kb=128, room=0)); far[0x7E00:0x7FE0] = b'\xFF' * 0x1E0; far = bytes(far)
    s, told = run(menu, work, far, far, lives, [0]); check('routine in the second bank', ramhook.find(far).second and ram(s, LIVES) == 8 and alive(s) and not told)
    other = game(b'\xE5\xF5\xDB\xBF'); both = [lives[0], ('Rom', [(0x1800, 0x77, 0, 0)])]
    s, told = run(menu, work, other, r, both, [0, 1]); want = bytearray(other); want[0x1800] = 0x77
    check('other version of the file: RAM code left out and said so', told and bytes(s.flash[:len(other)]) == bytes(want))
    tight = game(room=2 + 2 + 5 * 2 + 5 + 2 + 3); room = ramhook.find(tight).room
    s, told = run(menu, work, tight, tight, many, [1, 2, 3, 4])
    n = sum(ram(s, 0xC200 + i) == 100 + i for i in (1, 2, 3, 4)); check('too little room: some held, the rest said to be left out', told and 0 < n < 4 and alive(s), (room, n))
    s, told = run(menu, work, b'\xFF' * 512 + r, r, lives, [0]); check('file with a copier header', ram(s, LIVES) == 8 and alive(s) and not told)
    shutil.rmtree(work)
    print('RESULT:', 'OK' if ok else 'FAILED'); sys.exit(0 if ok else 1)
