"""Import the original Kyle PC Engine IPS collection as external JSON data.

No ROMs or cheat tables are embedded in firmware. This tool downloads the
original archived IPS collection only on explicit request, or reads a local
copy. It does not redistribute the upstream archive in this repository.
'bind' drafts a SHA-256-bound manifest from a user's local ROMs; review before
compiling CHEATS.DAT with cheatpack.py. No source-ROM hashes exist in IPS.
"""
import argparse
import hashlib
import html
import io
import json
from pathlib import Path
import re
import sys
import urllib.request
import zipfile

from cheatpack import reviewed_profile, MAX_ROM, MAX_PATCHES, MAX_GROUPS, compile_game, ips_changes

ARCHIVE_URL = 'https://web.archive.org/web/20160314023349id_/http://srktt.com/files/pcecheat.zip'
SOURCE_URL = 'https://www.pcengine-fx.com/forums/index.php?topic=15701.0'
ARCHIVE_SHA256 = '0e9c1a63f68348aa33b8276a6bbef29d6864017f5331a601f54a296dfae878fa'
REGION_ALIASES = {'J':'Japan','U':'USA','E':'Europe','W':'World'}


def fetch(url, limit):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent':'PC Engine cheat catalog importer'}), timeout=30) as f:
        data = f.read(limit+1)
    if len(data)>limit:
        raise ValueError('download exceeds expected size')
    return data


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def labels_from_html(source):
    # The author's optional public list names the gameplay effect. Only use
    # a label if the associated numeric edits agree with the archived IPS.
    raw=html.unescape(source)
    labels={}
    for name, description in re.findall(r'hexalter -i\s+"([^"\n]+?\.ips)"\s*([^<\n]+)',raw,re.I):
        if '&::' not in description:
            continue
        edits, label = description.split('&::',1)
        mapping={int(off,16):int(val,16) for off,val in re.findall(r'0x([\da-f]+)\s*=\s*0x([\da-f]+)',edits,re.I)}
        label=re.sub(r'\s*\([^)]*\)\s*$','',label).strip()
        labels[name.casefold()]=(mapping,label)
    return labels


def extract_catalog(archive, source_html=''):
    labels=labels_from_html(source_html)
    games={}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for entry in sorted(z.infolist(),key=lambda x:x.filename.casefold()):
            name=Path(entry.filename).name
            if entry.is_dir() or Path(name).suffix.lower()!='.ips':
                continue
            if name!=entry.filename or entry.file_size>8192:
                raise ValueError(f'unexpected IPS member: {entry.filename}')
            edits=ips_changes(z.read(entry),MAX_ROM)
            if not 1<=len(edits)<=MAX_PATCHES:
                raise ValueError(f'unsupported IPS size: {name}')
            stem=Path(name).stem
            match=re.search(r' (Energy|Invincible)$',stem,re.I)
            base=stem[:match.start()] if match else stem
            fallback={'energy':'Infinite Energy','invincible':'Invincible'}.get(match[1].lower(),'Original IPS cheat') if match else 'Original IPS cheat'
            listed=labels.get(name.casefold())
            label=listed[1] if listed and listed[0]==edits and listed[1] else fallback
            # Preserve discrepancies between the public label and filename.
            # Never present a known ambiguous effect as confirmed.
            conflict = bool(match and listed and listed[0]==edits and match[1].casefold() not in label.casefold())
            source_label = label
            if conflict:
                label = match[1].capitalize() + ' (verify)'
            label = {'Infinite Energy, Keep Weapon':'Energy + keep weapon',
                     'Infinite Lives Old and New':'Lives (old/new)'}.get(label,label)
            # On-cart labels are limited to 23 printable ASCII characters.
            label=label.encode('ascii','replace').decode('ascii')[:23].rstrip()
            groups=games.setdefault(base,[])
            if any(g['name']==label for g in groups):
                label=(label[:19]+' '+str(len(groups)+1))[:23]
            group={'name':label,'source_patch':name,'patches':[{'offset':off,'value':value} for off,value in sorted(edits.items())]}
            if conflict:
                group['label_note']='Archive suffix conflicts with author list; verify effect'
                group['source_label']=source_label
            groups.append(group)
    for base, groups in games.items():
        groups.sort(key=lambda g:(g['source_patch'].casefold()!=(base+'.ips').casefold(),g['source_patch'].casefold()))
    if not games or any(len(groups)>MAX_GROUPS for groups in games.values()):
        raise ValueError('empty catalog or too many groups per title')
    return {'format':'pce-rom-cheat-catalog-v1','author':'Kyle','source_url':SOURCE_URL,
            'archive_url':ARCHIVE_URL,'archive_sha256':sha256(archive),
            'source_rom_hashes_available':False,
            'games':[{'source_rom':base,'cheats':groups} for base,groups in sorted(games.items(),key=lambda x:x[0].casefold())]}


def region_alias(stem):
    # Only spelling changes to region designations; preserve every revision,
    # hack, translation and header tag. No fuzzy matching or dropping tags.
    return re.sub(r'\(([JUEW])\)',lambda m:'('+REGION_ALIASES[m[1]]+')',stem)


def bind_catalog(catalog,rom_dir,mapping=None):
    if catalog.get('format')!='pce-rom-cheat-catalog-v1':
        raise ValueError('unsupported catalog format')
    rom_dir=rom_dir.resolve(); mapping=mapping or {}
    roms={}
    for path in sorted(rom_dir.rglob('*')):
        if path.is_file() and path.suffix.lower() in ('.pce','.sgx') and path.name.upper()!='TOS.PCE':
            roms.setdefault(path.stem.casefold(),[]).append(path)
    games=[]; skipped=[]; used=set()
    known={g['source_rom'] for g in catalog['games']}
    if set(mapping)-known:
        raise ValueError('mapping includes unknown source_rom: '+', '.join(sorted(set(mapping)-known)))
    for source in catalog['games']:
        stem=source['source_rom']; mapping_entry=mapping.get(stem)
        try:
            adjustment=0
            if mapping_entry is not None:
                if not isinstance(mapping_entry,dict) or 'rom' not in mapping_entry or 'sha256' not in mapping_entry:
                    raise ValueError('explicit mapping requires rom and sha256')
                path=(rom_dir/mapping_entry['rom']).resolve()
                if not path.is_relative_to(rom_dir) or not path.is_file():
                    raise ValueError('mapped ROM not found inside ROM directory')
                adjustment=int(mapping_entry.get('offset_adjustment',0))
                if adjustment not in (-512,0,512):
                    raise ValueError('only explicit +/-512-byte header adjustment is supported')
            else:
                candidates=set(roms.get(stem.casefold(),[])+roms.get(region_alias(stem).casefold(),[]))
                if len(candidates)!=1:
                    raise ValueError(f'{len(candidates)} exact or region-alias matches')
                path=candidates.pop()
            if path in used:
                raise ValueError('another catalog title already binds to this ROM; resolve explicitly')
            digest=sha256(path.read_bytes())
            if mapping_entry is not None and digest!=mapping_entry['sha256'].lower():
                raise ValueError('explicit ROM SHA-256 mismatch')
            profile=reviewed_profile(stem,digest)
            if profile:
                if mapping_entry and 'offset_adjustment' in mapping_entry and adjustment!=profile['offset_adjustment']:
                    raise ValueError('explicit adjustment conflicts with reviewed profile')
                adjustment=profile['offset_adjustment']
            cheats=[{'name':g['name'],'patches':[{'offset':e['offset']+adjustment,'value':e['value']} for e in g['patches']]} for g in source['cheats']]
            game={'rom':str(path.relative_to(rom_dir)),'sha256':digest,'source_rom':stem,
                  'source_revision_verified':False,'cheats':cheats}
            game['offset_adjustment']=adjustment
            game['compatibility']='reviewed' if profile else 'unverified'
            if profile:
                # A hardware pass covers one group, not every patch for this ROM.
                game['unreviewed_groups']=[c['name'] for c in cheats if c['name'] not in profile['groups']]
                cheats[:]=[c for c in cheats if c['name'] in profile['groups']]
                if {c['name'] for c in cheats} != set(profile['groups']):
                    raise ValueError('reviewed group missing from catalogue')
                for group in cheats:
                    approved=profile['groups'].get(group['name'],[])
                    if group['patches']!=[dict(offset=e['offset'],value=e['value']) for e in approved]:
                        raise ValueError('catalogue differs from reviewed profile')
                    for patch,reference in zip(group['patches'],approved):
                        patch['expected']=reference['expected']
            compile_game(game,rom_dir,rom_dir)
        except (ValueError,OSError) as exc:
            skipped.append({'source_rom':stem,'reason':str(exc)})
            continue
        used.add(path); games.append(game)
    return {'games':games,'review_note':'The IPS archive contains no intended-ROM hashes. Review region, revision, offsets and header convention before building.'},skipped


def write_json(path,value):
    # Exclusive creation prevents accidentally replacing a user's edits.
    with path.open('x',encoding='utf-8') as f:
        json.dump(value,f,indent=2,ensure_ascii=True); f.write('\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    extract=sub.add_parser('extract',help='create editable external catalog from the original IPS archive')
    choice=extract.add_mutually_exclusive_group(required=True)
    choice.add_argument('--archive',type=Path); choice.add_argument('--download',action='store_true')
    extract.add_argument('--labels-html',type=Path,help='optional saved author thread for gameplay labels')
    extract.add_argument('--out',required=True,type=Path)
    bind=sub.add_parser('bind',help='draft a manifest for local ROMs from the catalog')
    bind.add_argument('--catalog',required=True,type=Path); bind.add_argument('--rom-dir',required=True,type=Path)
    bind.add_argument('--mapping',type=Path,help='optional explicit source title to ROM path and SHA-256 mappings')
    bind.add_argument('--out',required=True,type=Path)
    bind.add_argument('--report',type=Path,help='optional unmatched title report')
    args=parser.parse_args()
    try:
        if args.command=='extract':
            archive=fetch(ARCHIVE_URL,1024*1024) if args.download else args.archive.read_bytes()
            if sha256(archive)!=ARCHIVE_SHA256:
                raise ValueError('not the known archived Kyle collection (SHA-256 differs)')
            labels=args.labels_html.read_text(encoding='utf-8',errors='replace') if args.labels_html else ''
            if args.download and not labels:
                try:
                    labels=fetch(SOURCE_URL,2*1024*1024).decode('utf-8',errors='replace')
                except (OSError,ValueError) as exc:
                    print(f'Optional label lookup failed: {exc}; using archive-derived labels',file=sys.stderr)
            value=extract_catalog(archive,labels)
            write_json(args.out,value)
            print(f"Imported {sum(len(g['cheats']) for g in value['games'])} patches across {len(value['games'])} source ROM names to {args.out}")
        else:
            catalog=json.loads(args.catalog.read_text()); mapping=json.loads(args.mapping.read_text()) if args.mapping else None
            manifest,skipped=bind_catalog(catalog,args.rom_dir,mapping)
            if args.report:
                write_json(args.report,skipped)
            for item in skipped:
                print(f"Skipped {item['source_rom']}: {item['reason']}")
            if not manifest['games']:
                raise ValueError('no supported ROMs found; check names or provide explicit mappings')
            write_json(args.out,manifest)
            print(f"Drafted {len(manifest['games'])} game entries, skipped {len(skipped)}; REVIEW source revisions before building")
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:
        parser.error(str(exc))


if __name__=='__main__':
    main()
