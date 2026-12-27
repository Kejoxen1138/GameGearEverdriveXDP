"""Compile verified HuCard ROM byte patches and fixed-size IPS files into standalone CHEATS.DAT (or legacy RGPOA.DAT).

No ROMs or copyrighted patch collections are bundled. The manifest binds each
patch group to a SHA-256 of a user's own unheadered ROM. The on-cart preflight
also verifies every original byte before enabling a patch group.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

SECTOR = 512
MAX_GAMES = 1023
MAX_GROUPS = 4
MAX_PATCHES = 16
MAX_ROM = 1024 * 1024
HEADER = 32
DB_MAGIC = b'CHDB'
GAME_MAGIC = b'CHT1'
STANDALONE_MAGIC = b'CHD2'


def number(v):
    return int(v, 0) if isinstance(v, str) else int(v)


def ips_changes(data, rom_size):
    """Standard IPS records and RLE. Reject truncation, expansion, ambiguous EOF."""
    if not data.startswith(b'PATCH'):
        raise ValueError('not an IPS file')
    pos, changes = 5, {}
    while True:
        if data[pos:pos+3] == b'EOF':
            if pos + 3 != len(data):
                raise ValueError('IPS truncation/extra data is unsupported')
            return changes
        if pos + 5 > len(data):
            raise ValueError('truncated IPS record')
        off = int.from_bytes(data[pos:pos+3], 'big')
        size = int.from_bytes(data[pos+3:pos+5], 'big')
        pos += 5
        if size:
            if pos + size > len(data):
                raise ValueError('truncated IPS payload')
            payload = data[pos:pos+size]
            pos += size
        else:
            if pos + 3 > len(data):
                raise ValueError('truncated IPS RLE')
            size = int.from_bytes(data[pos:pos+2], 'big')
            if size == 0:
                raise ValueError('empty IPS RLE')
            payload = data[pos+2:pos+3] * size
            pos += 3
        if off + size > rom_size:
            raise ValueError('IPS expands ROM or goes outside it')
        for i, v in enumerate(payload, off):
            changes[i] = v  # IPS records apply in file order


def bounded_path(root, filename):
    path = (root / filename).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f'file not found within {root}: {filename}')
    return path


def ascii_field(s, size):
    data = s.encode('ascii')
    if not data or len(data) >= size or any(c < 32 or c > 126 for c in data):
        raise ValueError(f'need 1..{size-1} printable ASCII characters: {s!r}')
    return data.ljust(size, b'\0')


def group_changes(group, rom, manifest_dir):
    edits = {}
    if 'ips' in group:
        p = bounded_path(manifest_dir, group['ips'])
        edits.update(ips_changes(p.read_bytes(), len(rom)))
    for edit in group.get('patches', []):
        off, new = number(edit['offset']), number(edit['value'])
        if not 0 <= off < len(rom) or not 0 <= new <= 255:
            raise ValueError('invalid ROM offset or value')
        if 'expected' in edit and rom[off] != number(edit['expected']):
            raise ValueError(f'original byte mismatch at {off:#x}')
        if off in edits and edits[off] != new:
            raise ValueError(f'conflicting edits at {off:#x}')
        edits[off] = new
    edits = {off: v for off, v in edits.items() if rom[off] != v}
    if not 1 <= len(edits) <= MAX_PATCHES:
        raise ValueError(f'cheat must change 1..{MAX_PATCHES} bytes, got {len(edits)}')
    return edits


PROFILES = json.loads((Path(__file__).resolve().parents[1] / 'cheats' / 'compatibility.json').read_text())


def reviewed_profile(stem, digest):
    profile = PROFILES.get(stem)
    if profile and profile['sha256'] != digest:
        raise ValueError(f'unsupported ROM revision for {stem}: {digest}')
    return profile


def compile_game(game, root, manifest_dir, *, allow_unverified=False):
    path = bounded_path(root, game['rom'])
    name = path.name.upper()
    if path.suffix.lower() not in ('.pce', '.sgx') or name == 'TOS.PCE':
        raise ValueError('only game .pce/.sgx files are allowed (not TOS.PCE)')
    rom = path.read_bytes()
    if not 0 < len(rom) <= MAX_ROM or len(rom) % 8192:
        raise ValueError(f'ROM must be unheadered, 8 KiB aligned and <= 1 MiB: {path.name}')
    digest = hashlib.sha256(rom).hexdigest()
    if digest != game['sha256'].lower():
        raise ValueError(f'SHA-256 mismatch: {path.name} ({digest})')
    groups = game['cheats']
    profile = reviewed_profile(game.get('source_rom'), digest)
    if profile:
        for group in groups:
            approved = profile['groups'].get(group['name'])
            if (approved is None and allow_unverified and group.get('standalone_test') == 'experimental'
                    and 'ips' not in group and group.get('patches')
                    and all('expected' in edit for edit in group['patches'])):
                continue
            if not approved or 'ips' in group or group.get('patches') != approved:
                raise ValueError('patch differs from reviewed profile; rebind the catalogue')
    if not 1 <= len(groups) <= MAX_GROUPS:
        raise ValueError(f'provide 1..{MAX_GROUPS} selectable groups per ROM')
    out = bytearray(SECTOR)
    out[:4] = GAME_MAGIC
    struct.pack_into('<I', out, 4, len(rom))
    out[8] = len(groups)
    out[12:64] = ascii_field(name, 52)
    for i, group in enumerate(groups):
        off = 64 + i * 112
        out[off:off+24] = ascii_field(group['name'], 24)
        edits = group_changes(group, rom, manifest_dir)
        out[off+24] = len(edits)
        for j, (pos, value) in enumerate(sorted(edits.items())):
            bank, addr = 0x40 + pos // 8192, 0x6000 + pos % 8192
            struct.pack_into('<BHBB', out, off+32+j*5, bank, addr, rom[pos], value)
    return (name, len(rom)), bytes(out)


def game_blocks(manifest, root, manifest_dir, allow_unverified=False):
    games = manifest['games']
    if not 1 <= len(games) <= MAX_GAMES:
        raise ValueError(f'provide 1..{MAX_GAMES} games')
    blocks = {}
    for game in games:
        imported = ('source_rom' in game or game.get('source_revision_verified') is False
                    or any('ips' in c for c in game['cheats']))
        if imported and not reviewed_profile(game.get('source_rom'), game['sha256'].lower()) and not allow_unverified:
            raise ValueError(f"unreviewed IPS for {game['rom']}; use --accept-unverified-ips only for trials")
        key, block = compile_game(game, root, manifest_dir, allow_unverified=allow_unverified)
        if key in blocks:
            raise ValueError(f'duplicate filename and size: {key[0]}')
        blocks[key] = block
    return [blocks[key] for key in sorted(blocks)]


def compile_database(manifest, root, manifest_dir, *, allow_unverified=False):
    blocks = game_blocks(manifest, root, manifest_dir, allow_unverified)
    header = bytearray(SECTOR)
    header[:4] = STANDALONE_MAGIC
    struct.pack_into('<H', header, 4, len(blocks))
    return bytes(header) + b''.join(blocks)


def compile_pack(base, manifest, root, manifest_dir, *, allow_unverified=False):
    if len(base) % SECTOR or not base.startswith(b'RGPOA-DAT-v3\0\0\0\0'):
        raise ValueError('base must be aligned RGPOA.DAT v3')
    if base[HEADER:HEADER+4] == DB_MAGIC:
        start, count = struct.unpack_from('<IH', base, HEADER+4)
        if not (start >= 11 and count > 0 and (start+count)*SECTOR == len(base)):
            raise ValueError('invalid existing cheat section')
        base = base[:start*SECTOR]
    elif any(base[HEADER:HEADER+10]):
        raise ValueError('RGPOA header extension already in use')
    blocks = game_blocks(manifest, root, manifest_dir, allow_unverified)
    out = bytearray(base)
    out[HEADER:HEADER+4] = DB_MAGIC
    struct.pack_into('<IH', out, HEADER+4, len(base)//SECTOR, len(blocks))
    for block in blocks:
        out.extend(block)
    return bytes(out)


def import_ips(rom_dir, ips_dir, manifest_dir):
    """Draft a manifest from locally supplied, exact-name ROM/IPS pairs.

    IPS has no source hash. The resulting SHA-256 binds the selected local
    ROM, not the patch author's intended revision; review before building.
    Ambiguous names, unsupported patches and unmatched files are reported.
    """
    rom_dir, ips_dir = rom_dir.resolve(), ips_dir.resolve()
    roms = {}
    for path in sorted(rom_dir.rglob('*')):
        if path.is_file() and path.suffix.lower() in ('.pce', '.sgx') and path.name.upper() != 'TOS.PCE':
            roms.setdefault(path.stem.casefold(), []).append(path)
    games, skipped, seen = [], [], set()
    for ips in sorted(ips_dir.rglob('*')):
        if not ips.is_file() or ips.suffix.lower() != '.ips':
            continue
        matches = roms.get(ips.stem.casefold(), [])
        if len(matches) != 1:
            skipped.append(f'{ips.name}: {len(matches)} exact ROM matches')
            continue
        path = matches[0]
        if path in seen:
            skipped.append(f'{ips.name}: duplicate patch stem; add another named group manually')
            continue
        try:
            game = {'rom': str(path.relative_to(rom_dir)),
                    'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                    'source_revision_verified': False,
                    'cheats': [{'name': 'IPS cheat', 'ips': str(ips.resolve().relative_to(manifest_dir.resolve()))}]}
            compile_game(game, rom_dir, manifest_dir)
        except (ValueError, OSError) as exc:
            skipped.append(f'{ips.name}: {exc}')
            continue
        seen.add(path)
        games.append(game)
    return {'games': games}, skipped


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    h = sub.add_parser('hash', help='print SHA-256 of a user-owned ROM')
    h.add_argument('rom', type=Path)
    i = sub.add_parser('import-ips', help='draft manifest from exact-name local IPS / ROM pairs')
    i.add_argument('--rom-dir', required=True, type=Path)
    i.add_argument('--ips-dir', required=True, type=Path)
    i.add_argument('--out', required=True, type=Path)
    c = sub.add_parser('build')
    c.add_argument('--base', type=Path, help='optional legacy RGPOA.DAT; omit for standalone CHEATS.DAT')
    c.add_argument('--manifest', required=True, type=Path)
    c.add_argument('--rom-dir', required=True, type=Path)
    c.add_argument('--out', required=True, type=Path)
    c.add_argument('--accept-unverified-ips',action='store_true',help='confirm review of imported IPS candidates without source hashes')
    args = p.parse_args()
    if args.command == 'hash':
        print(hashlib.sha256(args.rom.read_bytes()).hexdigest())
        return
    if args.command == 'import-ips':
        if args.out.exists():
            p.error('refusing to overwrite an existing manifest')
        try:
            manifest, skipped = import_ips(args.rom_dir, args.ips_dir, args.out.parent)
            for message in skipped:
                print('Skipped:', message)
            if not manifest['games']:
                p.error('no supported exact-name ROM/IPS pairs')
            args.out.write_text(json.dumps(manifest, indent=2) + '\n')
        except (ValueError, OSError) as exc:
            p.error(str(exc))
        print(f"Drafted {len(manifest['games'])} game entries; review ROM revisions and labels before building.")
        return
    if args.base is not None and args.base.resolve() == args.out.resolve():
        p.error('write a separate output file; never overwrite the existing RGPOA.DAT')
    try:
        manifest = json.loads(args.manifest.read_text())
        options = dict(allow_unverified=args.accept_unverified_ips)
        if args.base is None:
            data = compile_database(manifest, args.rom_dir, args.manifest.resolve().parent, **options)
        else:
            data = compile_pack(args.base.read_bytes(), manifest, args.rom_dir, args.manifest.resolve().parent, **options)
        args.out.write_bytes(data)
    except (ValueError, KeyError, OSError) as exc:
        p.error(str(exc))
    print(f'Wrote {args.out} ({len(data):,} bytes); original SD data unchanged.')


if __name__ == '__main__':
    main()
