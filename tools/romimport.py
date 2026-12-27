"""Merge attributed ROM patterns or hash-pinned offsets into a trial CHD2 database."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import struct
from collections import Counter, defaultdict

from cheatpack import compile_database, compile_game, MAX_GROUPS, group_changes


def resolve(entry, rom):
    patches = {}
    digest = hashlib.sha256(rom).hexdigest()
    if entry.get('sha256', digest) != digest:
        raise ValueError('revision mismatch')
    for edit in entry['edits']:
        original = bytes.fromhex(edit['expected'])
        replacement = bytes.fromhex(edit['value'])
        if not original or len(original) != len(replacement):
            raise ValueError('invalid replacement length')
        if 'pattern' in edit:
            pattern = bytes.fromhex(edit['pattern'])
            at = edit['at']
            if 'offset' in edit or len(pattern) < 3 or at < 0 or pattern[at:at+len(original)] != original:
                raise ValueError('invalid pattern or position')
            start = rom.find(pattern)
            if start < 0:
                raise ValueError('pattern absent')
            if rom.find(pattern, start+1) >= 0:
                raise ValueError('ambiguous pattern')
            pos = start + at
        else:
            if entry.get('sha256') != digest:
                raise ValueError('direct offsets require a ROM hash')
            pos = edit['offset']
        if pos < 0 or rom[pos:pos+len(original)] != original:
            raise ValueError('original byte mismatch')
        for i, value in enumerate(replacement, pos):
            if patches.setdefault(i, value) != value:
                raise ValueError('conflicting replacements')
    group = dict(name=entry['name'], standalone_test='experimental',
                 provenance={k: entry[k] for k in ('author','url','title')},
                 patches=[dict(offset=i, expected=rom[i], value=v)
                          for i,v in sorted(patches.items()) if rom[i] != v])
    for key in ('post','context','adjustment','runtime_code','source_file','source_index','source_patch','edits'):
        if key in entry:
            group['provenance'][key] = entry[key]
    group_changes(group, rom, None)
    return group


def index_cht(folder, names):
    # No runtime write, conditional or core-specific code is a raw ROM edit.
    for path in sorted(folder.glob('*.cht')):
        records = defaultdict(dict)
        for line in path.read_text(encoding='utf-8-sig', errors='replace').splitlines():
            match = re.fullmatch(r'cheat(\d+)_(\w+)\s*=\s*(.*)', line.strip())
            if match:
                key, field, value = match.groups()
                records[key][field] = value.strip('"')
        for number, item in records.items():
            code = item.get('code','')
            typ = 'runtime memory' if re.fullmatch(r'1[fF][0-9a-fA-F]{4}:\w+(?:\+1[fF][0-9a-fA-F]{4}:\w+)*',code) else 'requires review'
            if not code and 'address' in item:
                typ = 'emulator memory'
            yield [path.name, number, item.get('desc'), typ, code, item.get('address'),
                   item.get('value'), len(names[path.stem.casefold()+'.pce']) == 1]


def verify(db, games, root):
    assert db[:4] == b'CHD2' and len(db) == (len(games)+1)*512
    assert struct.unpack_from('<H',db,4)[0] == len(games)
    pending = {Path(g['rom']).name.upper():g for g in games}
    for base in range(512,len(db),512):
        block = db[base:base+512]
        g = pending.pop(block[12:64].rstrip(b'\0').decode('ascii'))
        rom = (root/g['rom']).read_bytes()
        assert hashlib.sha256(rom).hexdigest() == g['sha256']
        assert block[:4] == b'CHT1' and struct.unpack_from('<I',block,4)[0] == len(rom)
        assert block[8] == len(g['cheats'])
        for j,c in enumerate(g['cheats']):
            pos = 64+j*112
            assert block[pos:pos+24].rstrip(b'\0').decode() == c['name']
            edits = {}
            for k in range(block[pos+24]):
                bank,addr,old,new = struct.unpack_from('<BHBB',block,pos+32+k*5)
                offset = (bank-64)*8192 + addr-0x6000
                assert 0x6000 <= addr < 0x8000 and 0 <= offset < len(rom)
                assert rom[offset] == old != new and offset not in edits
                edits[offset] = new
            assert edits == group_changes(c,rom,root)
    assert not pending


def table(path, header, rows):
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header.split(','))
        writer.writerows(rows)


def run(root, base, sources, out, cht=None):
    if not __debug__:
        raise RuntimeError('Verification requires assertions enabled')
    if out.exists():
        raise FileExistsError(out)
    names = defaultdict(list)
    hashes = {}
    for p in sorted(root.rglob('*')):
        if p.suffix.lower() in ('.pce','.sgx') and p.name.upper() != 'TOS.PCE' and p.is_file():
            if not p.resolve().is_relative_to(root.resolve()):
                raise ValueError('ROM outside root')
            rel = str(p.relative_to(root))
            names[p.name.casefold()].append(rel)
            hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    manifest = json.loads(base.read_bytes())
    original = compile_database(manifest,root,base.parent,allow_unverified=True)
    games = {g['rom']:g for g in manifest['games']}
    before = {path:len(g['cheats']) for path,g in games.items()}
    for path,g in games.items():
        if hashes[path] != g['sha256'] or len(names[Path(path).name.casefold()]) != 1:
            raise ValueError('ambiguous baseline or changed ROM')
        for c in g['cheats']:
            if 'ips' in c:
                raise ValueError('use a normalized baseline')
            c.setdefault('provenance',dict(author='Kyle',url='https://www.pcengine-fx.com/forums/index.php?topic=15701.0'))
    results = []
    for src in sources:
        for line in src.read_text(encoding='utf-8-sig').splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            try:
                if e.get('hold'):
                    raise ValueError(e['hold'])
                if Path(e['rom']).name != e['rom'] or not e['author'] or not e['url']:
                    raise ValueError('missing attribution or invalid filename')
                matches = names[e['rom'].casefold()]
                if len(matches) != 1:
                    raise ValueError('missing or ambiguous filename')
                rel = matches[0]
                rom = (root/rel).read_bytes()
                c = resolve(e,rom)
                g = games.get(rel,dict(rom=rel,sha256=hashes[rel],cheats=[],
                    source_revision_verified=False,compatibility='experimental'))
                edits = group_changes(c,rom,root)
                for other in g['cheats']:
                    existing = group_changes(other,rom,root)
                    if edits == existing:
                        raise ValueError('duplicate edits')
                    if edits.keys() & existing.keys():
                        raise ValueError('overlaps existing patch')
                    if c['name'].casefold() == other['name'].casefold():
                        raise ValueError('duplicate label')
                if len(g['cheats']) >= MAX_GROUPS:
                    raise ValueError('full menu')
                candidate = dict(g,cheats=g['cheats']+[c])
                compile_game(candidate,root,root,allow_unverified=True)
                games[rel] = candidate
                reason = 'added'
            except ValueError as exc:
                reason = str(exc)
            results.append([e['rom'],e['name'],reason,e['author'],e['url'],e.get('post')])
    manifest['games'] = list(games.values())
    db = compile_database(manifest,root,root,allow_unverified=True)
    verify(db,manifest['games'],root)
    out.mkdir(parents=True)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    (out/'CHEATS.DAT').write_bytes(db)
    table(out/'decisions.csv','ROM,Cheat,Result,Author,URL,Post',results)
    table(out/'inventory.csv','Path,SHA256,Before,After',
          ([p,h,before.get(p,0),len(games.get(p,{}).get('cheats',[]))] for p,h in hashes.items()))
    table(out/'coverage.csv','ROM,Cheat,Status,Offset:Original>New,Author,URL,Post',
          ([p,c['name'],c['standalone_test'],' '.join('%06X:%02X>%02X'%(a['offset'],a['expected'],a['value']) for a in c['patches']),
            c['provenance']['author'],c['provenance']['url'],c['provenance'].get('post')]
           for p,g in sorted(games.items()) for c in g['cheats']))
    if cht:
        rows = list(index_cht(cht,names))
        table(out/'runtime.csv','File,Index,Description,Type,Code,Address,Value,Exact filename',rows)
        print(Counter(r[3] for r in rows),sum(r[-1] for r in rows))
    print(len(hashes),len(before),len(games),sum(before.values()),sum(len(g['cheats']) for g in games.values()))
    print(Counter(r[2] for r in results))
    print(hashlib.sha256(original).hexdigest(),hashlib.sha256(db).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root','base','out'):
        parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--cht',type=Path)
    parser.add_argument('sources',nargs='+',type=Path)
    run(**vars(parser.parse_args()))
