# Cheat lists

- `xdp-cheats.json`: the ready-to-use list, 201 games and 360 cheats. Each entry holds the ROM's SHA-256, the bytes to change and the source. `python tools/make_card.py ROM_FOLDER` turns it into a `CHEATS.DAT` for your ROMs.
- `ram-codes.txt`: the RAM codes from Libretro that `tools/ramhook.py` converted for that list. Libretro's database is under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); its codes here, and the ROM patches made from them, stay under that license.
- `kyle-pce-cheats.json` and `expanded.json`: source catalogs for the import tools described below.

## External PC Engine cheat catalog

`kyle-pce-cheats.json` contains the **normalized numeric ROM offset/replacement data** extracted from Kyle's original PC Engine IPS cheat collection. It is not executable firmware or a game ROM. The collection has 154 selectable IPS groups across 125 source ROM names (180 changed bytes in total, one to three bytes per group). The original ZIP is not redistributed here. The catalog retains original patch filenames and attribution; the upstream archive did not include a license, so the repository's software license should not be read as a license to redistribute the original IPS archive.

Source and attribution: [Kyle, PC Engine Cheat Codes](https://www.pcengine-fx.com/forums/index.php?topic=15701.0). [Archived original IPS collection](https://web.archive.org/web/20160314023349id_/http://srktt.com/files/pcecheat.zip), captured 14 March 2016, SHA-256 `0e9c1a63f68348aa33b8276a6bbef29d6864017f5331a601f54a296dfae878fa`.

The catalog is editable and independent of the firmware. It is **not directly installed on the cartridge** because the original IPS files have no intended-ROM hashes. Before building a card database, bind each catalog entry to a local ROM using the host tools, review the revisions and then compile. No game images are fetched or required for importing the catalog itself.

```sh
python tools/cheatcatalog.py bind --catalog cheats/kyle-pce-cheats.json \
    --rom-dir /path/to/SD --out cheats-local.json --report unmatched.json
# Review cheats-local.json and unmatched.json; confirm actual ROM revisions.
python tools/cheatpack.py build --manifest cheats-local.json \
    --rom-dir /path/to/SD --out CHEATS.DAT --accept-unverified-ips
```

The `bind` step recursively scans ROM filenames, matching exact case-insensitive names or spelling out the original region marker `(J)` → `(Japan)`, `(U)` → `(USA)`, `(E)` → `(Europe)`, `(W)` → `(World)`. It never removes hack, translation, or revision tags or guess-matches similar titles. Ambiguous, unmatched or unsupported games are explicitly reported. A generated SHA-256 binds the selected local ROM, not the original patch author's intended ROM. The `source_revision_verified` flag on a draft is false until you review the source revision; the packer cannot independently establish the author's intended revision. A few labels fall back to the original archive's filename when the gameplay description could not be independently matched to the numerical patch. Six archive suffixes conflict with the author's thread description; those labels are explicitly marked `(verify)`. The build command requires `--accept-unverified-ips` after reviewing imported manifests, unless individually reviewed flags have been changed.

For renamed ROMs or old header conventions, use a reviewed explicit mapping (JSON object keyed by exact `source_rom` from the catalog):

```json
{
  "Example (J) [h1]": {
    "rom": "Japan/Example (Japan).pce",
    "sha256": "REPLACE_WITH_EXACT_SHA256_OF_LOCAL_ROM",
    "offset_adjustment": 0
  }
}
```

Add `--mapping mapping.json` to the bind command. A signed `offset_adjustment` of `-512`, `0` or `512` is supported **only** via explicit mapping; verify the patch author's header convention and instructions before using it. The on-cart loader currently expects unheadered ROMs and verifies the original bytes at each selected edit. Longer than 51 ASCII character filenames, files larger than 1 MiB, and unsupported or already-applied groups are rejected; rename a file or review the mapping where appropriate.

To regenerate the catalog from the source rather than use the checked-in JSON:

```sh
python tools/cheatcatalog.py extract --download --out kyle-pce-cheats.json
# Or use an already downloaded archive, optionally the saved author thread for labels:
python tools/cheatcatalog.py extract --archive pcecheat.zip --out kyle-pce-cheats.json
```

The importer verifies the archive SHA-256. It does not execute any upstream code. Copy the generated `CHEATS.DAT` to the root of the SD card **after physical cartridge validation of this experimental branch**. `TOS.PCE` remains unchanged on subsequent database updates; `RGPOA.DAT` remains a separate settings/artwork file. An existing legacy embedded cheat database is read only if a standalone file cannot be found.
