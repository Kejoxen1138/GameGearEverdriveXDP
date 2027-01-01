"""Make the GGEDXDP files for your own Game Gear, Master System and SG-1000 games.

usage: python make_card.py [SD_CARD_FOLDER] [--out NEW_FOLDER] [--no-pictures]

Reads the games on the SD card (or a full copy of it), and makes a new folder on the PC with
  card files/     what goes on the card: the menu, cheats, covers, screenshots, game details and lists, and the games
                  that were inside .zip files, which the cartridge cannot open
  report.html     every game with its cover and what was found for it
  report.txt      the same as text, with everything that was left out and why
  details.json    the exact bytes that each cheat changes
Nothing on the card is changed; copy_card.py does that. Games are recognised by their contents (SHA-1), so file names
do not matter. Only pictures are downloaded, from github.com/libretro-thumbnails. Nothing about you or your games is sent
except the names of the pictures.
"""
import argparse, base64, concurrent.futures, configparser, hashlib, html, io, itertools, json, re, struct, sys, threading, time, warnings, zipfile, zlib
import urllib.error, urllib.parse, urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path[:0] = [str(HERE), str(REPO / 'gearmenu' / 'tools')]
import cartao, gamegenie as gg, ramhook
warnings.filterwarnings('ignore', module='PIL')          # about odd palettes in some pictures
from build_lists import KINDS, SYSTEMS, split_name

VERSION = '1.1'
LISTS = HERE.parent / 'cheats'
MENU_ROM = [REPO / 'ggedxdp.gg', REPO / 'gearmenu/build/ggedxdp.gg']
URL = 'https://raw.githubusercontent.com/libretro-thumbnails/%s/master/%s/%s'
MAX_ROM = 1024 * 1024                                    # what the cartridge can hold
FOLDER_LIMIT, NAME_LIMIT = 512, 126                      # what the menu can list
MENU_CHEATS, MENU_CODES, MENU_NAME = 32, 8, 20           # per game, per cheat, letters in a name
SKIP = {'save', 'gearmenu', 'system volume information', '$recycle.bin'}
SYSTEM_TEXT = {'gg': 'Game Gear', 'sms': 'Master System', 'sg': 'SG-1000'}
# Game Gear cartridges that run in Master System mode (CRC-32; from Gearsystem's list). The menu goes by the extension, so these must be .sms.
SMS_MODE = {0xC888222B, 0xAA140C9C, 0x76C5BDFB, 0x6F8E46CF, 0x59840FD6, 0x9942B69B, 0x44FBE8F6, 0xA2F9C7AF, 0x3382D73F, 0x1D93246E, 0xF037EC00,
            0x01EAB89D, 0xE5F789B9, 0x311D2863, 0x45F058D6, 0x56201996, 0x9C76FB3A, 0x10DBBEF4, 0x7BB81E3D, 0xC8381DEF, 0x0D87FB56, 0xDA8E95A9}
KIND_TEXT = {'box': 'cover', 'title': 'title screen', 'snap': 'in-game picture'}


# ---------------------------------------------------------------- cheats
def fit(cheats, rom):
    """-> ([cheats that can be used, best first], [(cheat name, why it was left out)], hook for RAM codes or None)"""
    good, bad = [], []
    try: hook = ramhook.find(rom)
    except (ValueError, IndexError) as why: hook = None; no_hook = str(why) or 'the file is too short'
    for c in cheats:
        try:
            if len(c['codes']) > MENU_CODES: raise ValueError('more than %d codes' % MENU_CODES)
            rom_edits, ram = gg.edits(c['codes'], rom)
            if ram:
                if hook is None: raise ValueError('RAM code: ' + no_hook)
                need = len(ramhook.routine(hook, ram))
                if need > hook.room: raise ValueError('RAM code: not enough unused space in the game')
            if hook and any(ramhook.VECTOR <= o < ramhook.VECTOR + 3 or hook.offset <= o < hook.offset + hook.room for o in rom_edits):
                raise ValueError('changes the place that RAM codes use')
        except ValueError as why: bad.append((c['name'], str(why))); continue
        good.append(dict(c, rom=[[o, old, new] for o, (old, new) in sorted(rom_edits.items())], ram=[[a, v] for a, v in sorted(ram.items())], unsure=bool(ram) and (c['match'] == 'title' or hook.second)))
    seen = Counter()
    def rank(c):                                         # the user's own, this release, checked, one of each name first
        seen[c['name'].lower()] += 1
        return (c['match'] != 'mine', seen[c['name'].lower()] > 1, c['match'] == 'title', c['unsure'])
    good.sort(key=rank)
    return good, bad, hook


def menu_name(c):
    """20 letters. '?' at the end: a RAM code that is less certain, which nothing can check."""
    unsure = c['unsure']
    return c['name'][:MENU_NAME - 2] + ' ?' if unsure else c['name'][:MENU_NAME]


def cheat_record(cheats, hook):
    rows = []
    for c in cheats[:MENU_CHEATS]:
        rows.append((menu_name(c), [(x.address, x.value, x.expected or 0, int(x.expected is not None)) for x in map(gg.decode, c['codes'])]))
    rec = bytearray(cartao.cheat_record(rows)); h = ramhook.record(hook if any(c['ram'] for c in cheats[:MENU_CHEATS]) else None)
    rec[497:497 + len(h)] = h
    return bytes(rec)


def own_cheats(path):
    """'my cheats.txt' -> ({file name without extension or game name, lower case: [cheats]}, [problems])"""
    if not path or not path.exists(): return {}, []
    cp = configparser.ConfigParser(delimiters=('=',), comment_prefixes=('#',), interpolation=None, strict=False); cp.optionxform = str
    out, bad = {}, []
    try: cp.read_string(path.read_text(encoding='utf-8-sig', errors='replace'))
    except configparser.Error as e: return {}, ['%s could not be read: %s' % (path.name, str(e).splitlines()[0])]
    for game in cp.sections():
        for name, value in cp[game].items():
            codes = [x.upper() for x in re.split(r'[+\s]+', value) if x]
            try:
                if not codes: raise ValueError('no code')
                for x in codes: gg.decode(x)
            except ValueError as why: bad.append('%s, [%s] %s: %s' % (path.name, game, name, why)); continue
            out.setdefault(game.strip().lower(), []).append({'name': name.strip(), 'codes': codes, 'source': path.name, 'match': 'mine'})
    return out, bad


# ---------------------------------------------------------------- pictures
class Pictures:
    """Downloads each picture once and keeps it, so a run that stopped goes on where it was."""
    def __init__(self, cache, offline=False, get=None):
        self.cache, self.offline, self.get = cache, offline, get or self.web
        self.lock = threading.Lock(); self.bytes = self.count = self.failed = self.row = 0

    @staticmethod
    def web(url):
        """-> bytes, or None if there is no such picture. OSError if the network fails."""
        for wait in (1, 3, None):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'ggedxdp-card-maker'}), timeout=30) as r: return r.read()
            except urllib.error.HTTPError as e:
                if e.code == 404: return None
                if wait is None: raise
            except OSError:
                if wait is None: raise
            time.sleep(wait)

    def path(self, system, kind, name): return self.cache / system / kind / (name + '.png')

    def fetch(self, system, kind, name):
        """-> path of the picture or None"""
        p = self.path(system, kind, name)
        if p.exists(): return p if p.stat().st_size else None      # an empty file: known not to exist
        if self.offline or self.row >= 20: self.failed += 1; return None     # the network is gone; do not wait for each one
        data, target = None, name + '.png'
        try:
            for _ in range(4):                           # some entries only hold the name of another one
                data = self.get(URL % (SYSTEMS[system].replace(' ', '_'), KINDS[kind], urllib.parse.quote(target)))
                if data is None or data.startswith(b'\x89PNG') or len(data) > 300: break
                target = data.decode('utf-8', 'replace').strip().rsplit('/', 1)[-1]
        except OSError:
            with self.lock: self.failed += 1; self.row += 1
            return None
        if not (data and data.startswith(b'\x89PNG')): data = b''
        p.parent.mkdir(parents=True, exist_ok=True); tmp = p.with_name('%s.%d.part' % (hashlib.sha1(p.name.encode()).hexdigest()[:12], threading.get_ident()))
        tmp.write_bytes(data); tmp.replace(p)
        with self.lock: self.bytes += len(data); self.count += 1; self.row = 0
        return p if data else None


def untile(rec, w, h):
    """A record as the menu will show it -> PNG bytes"""
    pal = [((rec[i * 2] & 15) * 17, (rec[i * 2] >> 4) * 17, (rec[i * 2 + 1] & 15) * 17) for i in range(12)]
    im = cartao.Image.new('RGB', (w, h)); px = im.load(); at = 32
    for ty in range(0, h, 8):
        for tx in range(0, w, 8):
            for y in range(8):
                row = rec[at:at + 4]; at += 4
                for x in range(8): px[tx + x, ty + y] = pal[sum((row[k] >> (7 - x) & 1) << k for k in range(4)) - 4]
    f = io.BytesIO(); im.save(f, 'PNG')
    return f.getvalue()


def add_pictures(games, pics, progress=print):
    """Fills g['cover'], g['shots'] (menu records) and g['got'] ({kind: True, 'other' or 'title'})."""
    want = {(g['library'], k, n.lstrip('~')) for g in games for k, n in g['pictures'].items()}
    todo = sorted(w for w in want if not pics.path(*w).exists())
    if todo and not pics.offline: progress('Downloading %d pictures. A large library can take several hundred MB. You can stop and run this again later.' % len(todo))
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        for n, _ in enumerate(ex.map(lambda w: pics.fetch(*w), todo), 1):
            if n % 50 == 0 or n == len(todo): progress('  %d of %d pictures, %d MB' % (n, len(todo), pics.bytes >> 20))
    if pics.failed: progress('  %d pictures could not be downloaded now. Run this again later to get them.' % pics.failed)
    progress('Converting pictures for the menu')
    pics_offline, pics.offline = pics.offline, True
    def one(g):
        got, recs = {}, {}
        def make(kind, convert):
            name = g['pictures'].get(kind)
            p = name and pics.fetch(g['library'], kind, name.lstrip('~'))
            if not p: return None
            try: rec = convert(p)
            except Exception: p.unlink(missing_ok=True); return None      # damaged; the next run gets it again
            got[kind] = 'other' if name[0] == '~' or g['guess'] else True
            return rec
        cover = make('box', cartao.record)
        title, snap = make('title', cartao.shot_record), make('snap', cartao.shot_record)
        if not cover and title:
            cover = cartao.record(pics.path(g['library'], 'title', g['pictures']['title'].lstrip('~'))); got['box'] = 'title'
        shots = (title or cartao.shot_record(None)) + (snap or cartao.shot_record(None)) if title or snap else None
        return cover, shots, got
    failed = pics.failed
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        for n, (g, r) in enumerate(zip(games, ex.map(one, games)), 1):
            g['cover'], g['shots'], g['got'] = r
            if n % 200 == 0: progress('  %d of %d games' % (n, len(games)))
    pics.offline, pics.failed = pics_offline, failed


# ---------------------------------------------------------------- the card
def fffc_writes(rom):
    """Every place that seems to write FFFCh: the value, or None if it can't be read."""
    for m in re.finditer(rb'\xFC\xFF', rom):
        i = m.start(); op = rom[i - 1] if i else 0; before = rom[max(0, i - 16):i - 1]; after = rom[i + 2:i + 18]
        def a():                                            # what is in A: LD A,n or XOR A, with only LD (nn),A, IM, DI and EI in between
            k = re.search(rb'(?:\x3E(.)|(\xAF|\x97)|\x3A\xFC\xFF\xE6.|\x3A\xFC\xFF\xF6(.))(?:\x32..|\xED[\x46\x56\x5E]|\xF3|\xFB)*$', before, re.S)
            return None if not k else k[1][0] if k[1] else k[3][0] if k[3] else 0    # AND n can't set a bit
        if op == 0x32 and before[-1:] == b'\xF1' and after[:8] == b'\xF1\x32\xFD\xFF\xF1\x32\xFE\xFF': continue      # POP AF three times: puts back what was there
        elif op == 0x32: v = a()                            # LD (FFFC),A
        elif op == 0x22 and before[-1:] not in (b'\xDD', b'\xFD'):                   # LD (FFFC),HL
            v = before[-2] if len(before) >= 3 and before[-3] == 0x21 else None
        elif op == 0x21 and before[-1:] in (b'\xDD', b'\xFD'):                       # LD IX,FFFC; LD (IX+0),n
            v = after[3] if re.match(rb'[\xDD\xFD]\x36\x00.', after, re.S) else None
        elif op == 0x21 and after[:1] in (b'\x19', b'\x09', b'\x39'): continue       # LD HL,-4; ADD HL,..
        elif op == 0x21 and re.match(rb'[\xDD\xFD]\x75.[\xDD\xFD]\x74|(?:\xDD\x7E.\xFD\xBE.)?[\x20\x28\x30\x38]\x03\x21\x04\x00', after, re.S): continue    # the number -4
        elif op == 0x21 and re.match(rb'\x11..\x01..\xED\xB0', after, re.S): continue       # LDIR copies from FFFC, not to it
        elif op == 0x21 and after[:1] == b'\x36': v = after[1]                       # LD HL,FFFC; LD (HL),n
        elif op == 0x21 and after[:1] == b'\x77': v = a()
        elif op == 0x21 and after[:2] == b'\xAF\x77': v = 0
        elif op == 0x21 and after[:1] == b'\x3E' and after[2:3] == b'\x77': v = after[1]
        elif op == 0x21 and after[:1] == b'\xCB': v = 8 if after[1:2] == b'\xDE' else 0     # SET 3,(HL), or another bit
        elif op == 0x21: v = None if re.search(rb'[\x70-\x75\x77\x36]|\xED\xA0|\xED\xB0|\xCB\xDE', after) else 0
        elif op == 0x11 and re.match(rb'.{0,3}\x19', after, re.S): continue          # LD DE,-4; ADD HL,DE
        elif op == 0x11:                                    # LD HL,table; LD DE,FFFC; LD BC,4; LDIR
            t = re.search(rb'\x21(..)(?:\x01..)?$', before, re.S); p = t and int.from_bytes(t[1], 'little')
            if t and p < min(len(rom), 0x8000) and re.match(rb'(?:\x01..)?\xED[\xB0\xA0]', after, re.S): v = rom[p]
            elif re.search(rb'\x12|\xED\xB0|\xED\xA0', after): v = None
            else: continue
        elif op == 0x01 and after[:1] == b'\x09': continue                           # LD BC,-4; ADD HL,BC
        elif op == 0x01:
            if b'\x02' not in after[:6]: continue           # LD BC,FFFC is an address only if LD (BC),A follows
            v = a() if after[:1] == b'\x02' else None
        elif op in (0x43, 0x53, 0x73) and before[-1:] == b'\xED': v = None
        else: continue                                      # reads, or bytes that only look like the address
        yield v


def save_use(rom):
    """Does the game switch save memory on (a value with bit 3 in FFFCh)? 'yes', 'no', or 'unclear' when the value can't be read from the code."""
    w = lambda p: int.from_bytes(rom[p:p + 2], 'little')
    if len(rom) >= 0x8000 and w(0x7FE6) and (w(0x7FE6) + w(0x7FE8)) & 0xFFFF == 0: return 'unclear'    # Codemasters' own cartridges work another way
    found = {'unclear' if v is None else 'yes' if v & 8 else 'no' for v in fffc_writes(rom)}
    return 'yes' if 'yes' in found else 'unclear' if 'unclear' in found else 'no'


# Games with a battery (or EEPROM) according to MAME's lists and two lists of save batteries; any version or translation counts.
BATTERY = re.compile('|'.join((
    'aerial assault', 'arliel', 'crystal warriors', 'daisenryaku', 'defenders of oasis', 'ernie els', 'eternal legend', 'godzilla', 'gojira', 'inu dai ?suki', 'neko dai ?suki',
    'pro striker', 'kinetic connection', 'last bible', 'lunar', 'madou monogatari', 'popils', 'majors pro baseball', 'moldorian', 'nazo puyo 2', 'gg league',
    'phantasy star', 'rayearth', 'royal stone', '4 in 1', 'shining force', 'sylvan tale', 'world series baseball', 'sonic drift', 'golden axe warrior', 'golfamania',
    'haja no fuuin', 'miracle warriors', 'monopoly', 'penguin land', 'pigarus', '11-in-1', 'the terminator', 'the flash', 'desert speedtrap', 'ultima iv',
    r'\bys\b', 'golvellius')), re.I)


def saves_something(rom, *names):
    """Whether the game gets a file for its saves. Most games can't save, and a SAVE folder with many files makes the menu slower; but a game
    that saves and has no file loses its saves, so only a clear no counts."""
    return save_use(rom) != 'no' or any(BATTERY.search(n or '') for n in names)


class Note(str):
    """One line for "Things to look at"; what it is about, line by line, is in .details"""
    details = ()


def note(text, details):
    n = Note(text); n.details = tuple(details); return n


def wide(p):
    """A path that Windows also takes when it is longer than 260 letters."""
    if sys.platform != 'win32': return p
    s = str(Path(p).resolve())
    return Path(s if s.startswith('\\\\?\\') else '\\\\?\\UNC' + s[1:] if s.startswith('\\\\') else '\\\\?\\' + s)


def plain(p): return str(p).replace('\\\\?\\UNC\\', '\\\\').replace('\\\\?\\', '')      # for people to read


def file_name(g): return g['file'].rsplit('/', 1)[-1]
def stem(g): return file_name(g).rsplit('.', 1)[0]


def name_unpacked(games):
    """The menu knows a game's cheats by its file name, and its save by the name without extension. Games from .zip files are
    ours to name, so give one that would clash another name: the official one, that of its .zip file, or with the system added."""
    names, saves, paths, contents = {}, {}, set(), {}
    for g in games: contents.setdefault(file_name(g).lower(), set()).add(g['sha1'])
    def take(g): names.setdefault(file_name(g).lower(), g['sha1']); paths.add(g['file'].lower()); g['saves'] and saves.setdefault(stem(g).lower(), g['sha1'])
    for g in games:
        if not g['zip']: take(g)
    for g in [g for g in games if g['zip']]:
        folder, dot = g['file'][:-len(file_name(g))], '.' + file_name(g).rsplit('.', 1)[1]; old = stem(g)
        better = [clean_name(g['name'])] if g['name'] and not g['guess'] else []
        better.append(g['zip'][0].stem)
        first = better + [old] if len(contents[file_name(g).lower()]) > 1 else [old] + better
        short = old[:NAME_LIMIT - 24].rstrip('. ')
        for s in itertools.chain(first, ['%s (%s)' % (short, SYSTEM_TEXT[g['system']])], ('%s (%d)' % (short, n) for n in itertools.count(2))):
            n = s + dot
            if s != old and len(n) > NAME_LIMIT or (folder + n).lower() in paths: continue
            if names.get(n.lower(), g['sha1']) == g['sha1'] and (not g['saves'] or saves.get(s.lower(), g['sha1']) == g['sha1']): break
        if s != old: g['was'] = g['file']; g['file'] = folder + n
        take(g)


def clean_name(s): return re.sub(r'[\x00-\x1f<>:"/\\|?*]', '_', s).rstrip('. ')


def zipped(path):
    """-> [(file name, size, name inside)] of the games in a .zip file"""
    out = []
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            name = re.split(r'[\\/]', i.filename)[-1]
            if i.is_dir() or name.startswith('.') or '__MACOSX' in i.filename or name.rsplit('.', 1)[-1].lower() not in SYSTEMS or '.' not in name: continue
            out.append((clean_name(name), i.file_size, i.filename))
    return out


def unzip(path, inside):
    with zipfile.ZipFile(path) as z: return z.read(inside)


def scan(root, games_list, cheat_list, mine, progress=print):
    """-> ([games], [notes for the user])"""
    known = {(g['system'], g['sha1']): g for g in games_list}
    anywhere = {g['sha1']: g for g in games_list}; by_title = {}
    for g in games_list:
        for t in split_name(g['name'])[0]: by_title.setdefault((g['system'], t), []).append(g)
    lists = {(g['system'], g['sha1']): g['cheats'] for g in cheat_list}
    games, notes, folders, packed, unpacked, used = [], [], Counter(), 0, 0, set()
    files, zips, wrong, seen, beside, numbered = [], [], [], set(), 0, {}
    for p in sorted(root.rglob('*'), key=lambda p: str(p).lower()):
        rel = p.relative_to(root)
        if any(x.startswith('.') or x.lower() in SKIP for x in rel.parts): continue
        if p.is_dir(): folders[rel.parent.as_posix()] += 1; continue
        if p.suffix.lower() == '.zip': zips.append(p); continue
        packed += p.suffix.lower() in ('.7z', '.rar')
        if p.suffix[1:].lower() not in SYSTEMS or rel.as_posix().lower() == 'ggedxdp.gg' or rel.name.lower() == 'gearmenu.gg': continue
        files.append((p, rel, None))
    for p in zips:
        where = p.relative_to(root).as_posix()
        try: inside = zipped(p)
        except (OSError, zipfile.BadZipFile, NotImplementedError, ValueError) as e: notes.append('%s: could not be opened (%s)' % (where, e)); continue
        for name, size, member in inside:
            rel = p.relative_to(root).parent / name
            if size > MAX_ROM + 512: notes.append('%s in %s: larger than 1 MB, the cartridge cannot load it' % (name, where)); continue
            files.append((p, rel, member))
    files.sort(key=lambda f: (f[2] is not None, f[1].as_posix().lower()))      # those from .zip files last
    progress('Found %d games' % len(files))
    for n, (p, path, member) in enumerate(files, 1):
        rel = path.as_posix(); system = path.suffix[1:].lower()
        if n % 100 == 0: progress('  %d of %d games read' % (n, len(files)))
        try: data = unzip(p, member) if member else p.read_bytes()
        except (OSError, zipfile.BadZipFile, zlib.error, NotImplementedError, RuntimeError, EOFError) as e:
            notes.append('%s: could not be read%s (%s)' % (rel, ' from ' + p.name if member else '', getattr(e, 'strerror', None) or e)); continue
        rom = data[512:] if len(data) % 1024 == 512 else data      # 512 bytes added by old copiers; the cartridge skips them
        if not rom: notes.append('%s: empty file' % rel); continue
        if len(rom) > MAX_ROM: notes.append('%s: larger than 1 MB, the cartridge cannot load it' % rel); continue
        if len(path.name) > NAME_LIMIT: notes.append('%s: the name is too long for the menu; shorten it to %d letters' % (rel, NAME_LIMIT))
        sha1 = hashlib.sha1(rom).hexdigest()
        if system == 'gg' and zlib.crc32(rom) in SMS_MODE:
            if member: path = path.with_suffix('.sms'); rel = path.as_posix(); system = 'sms'
            else: wrong.append(rel)
        place = (path.parent.as_posix().lower(), path.suffix.lower(), sha1)
        if member and (place in seen or (rel.lower(), sha1) in seen): beside += place in seen; continue      # counts once; also when unpacked by an earlier run
        seen.add((rel.lower(), sha1)); folders[path.parent.as_posix()] += 1
        entry = known.get((system, sha1)) or anywhere.get(sha1); guess = False       # some files have the other system's extension
        if entry is None:
            same = [g for t in split_name(path.stem)[0] for g in by_title.get((system, t), [])]
            if same: entry, guess = max(same, key=lambda g: len(g['pictures'])), True
        own = [k for k in (path.stem.lower(), entry['name'].lower() if entry and not guess else None) if k in mine]
        used.update(own); cheats = [c for k in dict.fromkeys(own) for c in mine[k]] + (lists.get((entry['system'] if entry else system, sha1), []))
        good, bad, hook = fit(cheats, rom) if cheats else ([], [], None)
        games.append({'file': rel, 'system': system, 'library': entry['system'] if entry else system, 'was': None, 'sha1': sha1, 'name': entry['name'] if entry else None, 'guess': guess,
                      'meta': entry['meta'] if entry else {}, 'pictures': entry['pictures'] if entry else {},
                      'cheats': good, 'left_out': bad, 'hook': hook, 'listed': len(cheats), 'saves': saves_something(rom, path.stem, entry['name'] if entry else None),
                      'zip': (p, member) if member else None}); unpacked += bool(member)
        if not member: seen.add(place)
        elif re.fullmatch(r'\d+', path.stem): numbered[rel, sha1] = {sha1} | {hashlib.sha1(rom[:n]).hexdigest() for n in (k << 13 for k in range(1, 128)) if n < len(rom)}
    # a file named only with a number that is, or starts with, another game here: a copy made to fill a chip, not a game of its own
    proper = {g['sha1'] for g in games if (g['file'], g['sha1']) not in numbered}
    copies = {k for k, v in numbered.items() if v & proper}
    left = [g['file'] for g in games if (g['file'], g['sha1']) in copies and g['zip']]; unpacked -= len(left)
    games = [g for g in games if not ((g['file'], g['sha1']) in copies and g['zip'])]
    if left: notes.append(note('Numbered copies of other games, not unpacked: %d.' % len(left), left))
    games.sort(key=lambda g: g['file'].lower())
    for f, n in sorted(folders.items()):
        if n > FOLDER_LIMIT:
            notes.insert(0, 'The folder "%s" has %d items and the menu lists only %d. Split it into smaller folders, for example A-M and N-Z, '
                         'then run this again.' % (f if f != '.' else 'top of the card', n, FOLDER_LIMIT))
    if packed: notes.append('%d .7z or .rar files were skipped. The cartridge cannot open them; extract the games first.' % packed)
    if unpacked: notes.append('%d games were inside .zip files, which the cartridge cannot open. They are unpacked in the card files.' % unpacked)
    if beside: notes.append('%d games in .zip files are already there unpacked, in the same folder, so they were not unpacked again.' % beside)
    if wrong: notes.append(note('Game Gear games that run in Master System mode and will look wrong as .gg files: %d. Rename them to .sms, then run this again.' % len(wrong), wrong))
    name_unpacked(games); new = [g for g in games if g['was']]
    if new: notes.append(note('Unpacked games that got a new file name, because another game had the same one: %d' % len(new), ['%s is now %s' % (g['was'], file_name(g)) for g in new]))
    names, clash = {}, []
    for g in games: names.setdefault(file_name(g).lower(), []).append(g)
    for same in names.values():                          # the menu knows a game by its file name alone
        if len({g['sha1'] for g in same}) > 1:
            clash.append(' and '.join(g['file'] for g in same))
            for g in same: g['left_out'] += [(c['name'], 'another game has the same file name') for c in g['cheats']]; g['cheats'] = []
    if clash: notes.append(note('File names used by different games: %d. Their cheats were left out. Rename one of each and run this again.' % len(clash), clash))
    stems, shared = {}, []
    for g in games:
        if g['saves']: stems.setdefault(stem(g).lower(), []).append(g)
    for same in stems.values():
        if len({g['sha1'] for g in same}) > 1 and len({file_name(g).lower() for g in same}) > 1: shared.append(' and '.join(g['file'] for g in same))
    if shared: notes.append(note('Games that would share one saved game: %d groups. If you save in more than one of a group, rename one first.' % len(shared), shared))
    notes += ['my cheats.txt: no game called [%s] was found' % k for k in sorted(set(mine) - used)]
    for g in games:                                     # a save with something in it counts for more than what the code looks like
        try: g['saves'] = g['saves'] or any((root / 'SAVE' / (stem(g) + '.srm')).read_bytes())
        except OSError: pass
    return games, notes


def write_card(out, games, menu):
    out.mkdir(parents=True); gm = out / 'GEARMENU'
    covers, chts, infos, shots = {}, {}, {}, {}
    may_save = {stem(g).lower() for g in games if g['saves']}      # the menu does not search for a save for the others
    for g in games:
        h = cartao.name_hash(g['file'].rsplit('/', 1)[-1])
        if g['cheats']: chts.setdefault(h, cheat_record(g['cheats'], g['hook']))
        infos.setdefault(h, cartao.info_record(g['meta'], g['name'] or '', nosave=stem(g).lower() not in may_save))
        if g.get('cover'): covers.setdefault(h, g['cover'])
        if g.get('shots'): shots.setdefault(h, g['shots'])
    cartao.write_packs(gm, covers, chts, infos, shots, cartao.colls_pack([(g['file'], g['meta']) for g in games]))
    if menu: (out / 'ggedxdp.gg').write_bytes(menu.read_bytes())
    for g in games:
        if g['zip']: to = out / g['file']; to.parent.mkdir(parents=True, exist_ok=True); to.write_bytes(unzip(*g['zip']))


def summary(games):
    n = len(games); c = sum(len(g['cheats']) for g in games)
    return [('Games', n), ('Recognised by contents', sum(bool(g['name']) and not g['guess'] for g in games)),
            ('With cheats', sum(bool(g['cheats']) for g in games)), ('Cheats that fit', c),
            ('   of these, RAM codes', sum(bool(x['ram']) for g in games for x in g['cheats'])),
            ('With a cover', sum('box' in g['got'] for g in games)), ('With a title screen', sum('title' in g['got'] for g in games)),
            ('With an in-game picture', sum('snap' in g['got'] for g in games)), ('With year, genre or maker', sum(bool(g['meta']) for g in games))]


def cheat_line(c, shown):
    marks = {'title': ['made for another release'], 'mine': ['your own'], 'exact': []}[c['match']]
    if c['ram']: marks.append('RAM code' + (', cannot be checked' if c['match'] == 'title' else ', less certain place in the game' if c['unsure'] else ''))
    if c.get('tested'): marks.append(c['tested'])
    if len(c['rom']) > len(c['codes']): marks.append('changes %d places' % len(c['rom']))
    if not shown: marks.append('not in the menu, which holds %d per game' % MENU_CHEATS)
    return '%s  [%s]%s' % (c['name'], ' + '.join(c['codes']), '  (%s)' % ', '.join(marks) if marks else '')


def missing(g):
    out = ['no ' + KIND_TEXT[k] for k in KINDS if k not in g['got']]
    if 'other' in g['got'].values(): out.append('some pictures are from another release')
    if g['got'].get('box') == 'title': out.append('the title screen is used as cover')
    return out


def report_text(games, notes, pics):
    out = ['GGEDXDP %s card report' % VERSION, ''] + ['%-28s %6d' % x for x in summary(games)]
    if pics and pics.failed: out.append('%-28s %6d   (run the card maker again to get them)' % ('Pictures not downloaded', pics.failed))
    out += ['', 'Hardly any cheat has been tried in play; the few that worked say so below. Game Genie codes were checked against your games. RAM codes cannot be checked',
            'that way; the menu shows " ?" after those that were made for another release or had to go in a less certain place.', '', 'THINGS TO LOOK AT: %d' % len(notes)] + ['  ' + n for n in notes]
    unknown = [g['file'] for g in games if not g['name'] or g['guess']]
    out += ['', 'GAMES NOT RECOGNISED BY THEIR CONTENTS: %d' % len(unknown), '  (changed, translated or unlisted versions; they still load, but get no cheats from the list)'] + ['  ' + n for n in unknown]
    for n in notes:
        if getattr(n, 'details', ()): out += ['', 'FULL LIST: ' + n] + ['  ' + x for x in n.details]
    out += ['', 'ALL GAMES']
    for g in games:
        out += ['', '%s%s' % (g['file'], '  (%s)' % g['name'] if g['name'] and not g['guess'] else '')]
        if pics: out += ['  ' + ', '.join(missing(g))] if missing(g) else []
        out += ['  + ' + cheat_line(c, i < MENU_CHEATS) for i, c in enumerate(g['cheats'])]
        out += ['  - %s: left out, %s' % b for b in g['left_out']]
    return '\n'.join(out) + '\n'


def report_html(games, notes, pics):
    e = html.escape; rows = []
    for g in games:
        img = '<img src="data:image/png;base64,%s" alt="">' % base64.b64encode(untile(g['cover'], cartao.W, cartao.H)).decode() if g.get('cover') else '<span class="none">no cover</span>'
        cheats = '<details><summary>%d cheats</summary>%s</details>' % (len(g['cheats']), ''.join('<div>%s</div>' % e(cheat_line(c, i < MENU_CHEATS)) for i, c in enumerate(g['cheats']))) if g['cheats'] else 'no cheats'
        m = g['meta']; facts = ', '.join(x for x in (m.get('releaseyear'), m.get('genre'), m.get('publisher') or m.get('developer')) if x)
        rows.append('<tr><td>%s</td><td><b>%s</b><br>%s<br><small>%s</small></td><td>%s</td></tr>'
                    % (img, e(g['file']), e(facts), e('; '.join((missing(g) if pics else []) + ([] if g['name'] and not g['guess'] else ['not recognised by its contents']))), cheats))
    return '''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>GGEDXDP card report</title>
<style>body{font:15px/1.45 system-ui,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#1b2430;background:#fff}
table{border-collapse:collapse;width:100%%}td{border-top:1px solid #d8dee6;padding:8px;vertical-align:top}img{image-rendering:pixelated;width:84px;height:108px}
.sum td{border:0;padding:2px 12px 2px 0}.sum{width:auto}small,.none{color:#5a6675}li{margin:4px 0}</style>
<h1>GGEDXDP card report</h1><p>Version %s. Hardly any cheat has been tried in play; the few that worked say so. A name ending in " ?" in the menu is a RAM code made for another release of the game, or one that had to go in a less certain place. Neither can be checked.</p>
<table class="sum">%s</table><h2>Things to look at: %d</h2><ul>%s</ul><h2>Games</h2><table>%s</table>
''' % (VERSION, ''.join('<tr><td>%s</td><td><b>%d</b></td></tr>' % (e(a), b) for a, b in summary(games) + ([('Pictures not downloaded; run again to get them', pics.failed)] if pics and pics.failed else [])),
       len(notes), ''.join('<li>%s%s</li>' % (e(n), '<details><summary>Show the list</summary>%s</details>' % ''.join('<div>%s</div>' % e(x) for x in n.details) if getattr(n, 'details', ()) else '') for n in notes), ''.join(rows))


def choose_folder(title):
    """Folder window, or a typed path where there is none."""
    try:
        import tkinter; from tkinter import filedialog
        root = tkinter.Tk(); root.withdraw(); root.attributes('-topmost', True)
        path = filedialog.askdirectory(title=title, mustexist=True); root.destroy()
    except Exception: path = input(title + '\nType or paste its path: ').strip().strip('"')
    return Path(path) if path else None


def main(argv=None, get=None, menu=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('card', type=Path, nargs='?', help='the SD card, or a full copy of it')
    ap.add_argument('--out', type=Path, help='new folder for the result (default: "My card <date>" here)')
    ap.add_argument('--cache', type=Path, default=Path('picture cache'), help='where downloaded pictures are kept')
    ap.add_argument('--my-cheats', type=Path, default=Path('my cheats.txt'), help='your own codes, if the file exists')
    ap.add_argument('--no-pictures', action='store_true'); ap.add_argument('--offline', action='store_true', help='use only pictures downloaded before')
    a = ap.parse_args(argv)
    card = a.card or choose_folder('Choose your SD card (the whole card, not a folder in it)')
    if not card: print('Nothing was chosen, so nothing was done.'); return 1
    if not card.is_dir(): ap.error('no such folder: %s' % card)
    out = a.out or Path('My card ' + time.strftime('%Y-%m-%d %H.%M.%S'))
    if out.exists(): ap.error('%s already exists; choose a new folder with --out' % out)
    if card.resolve() == out.resolve().parent and a.out is None or card.resolve() in out.resolve().parents:
        ap.error('the result cannot go inside the folder with the games')
    menu = menu or next((p for p in MENU_ROM if p.exists()), None)
    print('Reading %s. Nothing on it will be changed.' % card)
    mine, notes = own_cheats(a.my_cheats)
    load = lambda f: json.loads((LISTS / f).read_text(encoding='utf-8'))['games']
    games, more = scan(wide(card.resolve()), load('games.json'), load('cheats.json'), mine); notes = more + notes
    if not games: print('No .gg, .sms or .sg games were found there, so nothing was made.\n' + '\n'.join(notes)); return 1
    pics = None if a.no_pictures else Pictures(wide(a.cache), a.offline, get)
    if pics: add_pictures(games, pics)
    else:
        for g in games: g['got'] = {}
    if not menu: notes.append('ggedxdp.gg was not found, so the menu itself is not in the card files')
    print('Writing the card files and the report')
    folder, out = out, wide(out)
    write_card(out / 'card files', games, menu)
    (out / 'report.txt').write_text(report_text(games, notes, pics), encoding='utf-8-sig')
    (out / 'report.html').write_text(report_html(games, notes, pics), encoding='utf-8')
    data = {'format': 'GGEDXDP card 1', 'version': VERSION, 'status': 'cheats untested in play, except those with "tested"', 'notes': notes, 'games': [
        {k: g[k] for k in ('file', 'system', 'sha1', 'name', 'guess', 'got', 'saves', 'cheats', 'left_out', 'library', 'was')} | {'hook': g['hook'] and g['hook'].offset, 'unpacked': bool(g['zip'])} for g in games]}
    (out / 'details.json').write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('\n' + '\n'.join('%-28s %6d' % x for x in summary(games)))
    print('\nThings to look at: %d' % len(notes)); [print('  ' + n) for n in notes[:8]]
    if len(notes) > 8: print('  ... and %d more in the report' % (len(notes) - 8))
    print('\nDone. Everything is in the folder "%s".' % folder)
    if a.card is None and sys.platform == 'win32':
        import os; os.startfile(folder / 'report.html')
    return 0


if __name__ == '__main__':
    sys.exit(main())
