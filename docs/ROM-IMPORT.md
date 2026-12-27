# Importing ROM cheats for a trial card

Run from the repository root with Python 3.10 or later. Supply a normalized
baseline manifest with relative ROM paths, SHA-256 values, explicit patches
and standalone_test statuses. Use a new local directory for each run.

    python tools/romimport.py --root ROMS --base baseline.json --out trial --cht cht-folder patterns.jsonl offsets.jsonl

The optional --cht directory contains Libretro PC Engine .cht files. The
importer indexes those records in runtime.csv for review. It never writes
RAM addresses into ROM. A conversion requires a separately reviewed ROM
instruction and a hash-bound offset record. Attribution and any supplied
runtime_code, source_file, source_index and context stay in the manifest.

Each UTF-8 JSON Lines record describes one complete selectable group.
Use the exact local filename with region and revision. Only map an alias
after reviewing the title and region. Example with synthetic bytes only

    {"title":"Example (USA)","rom":"Example (USA).pce","name":"Demo","author":"Test","url":"local","edits":[{"pattern":"AABBCC","at":1,"expected":"BB","value":"00"}]}

Patterns must match exactly once including overlapping occurrences. Positions
are zero-based byte indices. For direct edits replace pattern and at with
a numeric offset and supply a top-level sha256. Hex strings describe bytes
in file order. A nonempty hold field records an exclusion reason.
The importer checks hashes, original bytes, conflicts, firmware limits and
duplicate edits. Review alternate effects manually. See decisions.csv for
the disposition of each record. The original source revision may be unknown
even when a pattern is unique. All additions remain experimental.

The verifier decodes every compiled sector and compares it with the manifest
and ROM before publishing the local trial directory. A successful build
does not establish gameplay effects. Keep ROMs and external collections local.

    python -m unittest discover -s tools -p test_romimport.py
