# ROM cheats — development branch of Retrogamer POA v20

**Development firmware.** Cheat loading is reported working on one PC Engine GT with a V1 cartridge; other cartridges and consoles are untested, and most individual cheats have not been tried in play. Keep the original working OS and DAT. The fork modifies the existing OS4-based Retrogamer POA v20 loader, not the cartridge's FPGA firmware. No game ROMs or original third-party IPS archive is distributed here. A normalized, attributed external catalog of numeric offsets is provided in `cheats/`.

## What the cartridge supports

- On the game's action screen, SELECT opens a per-game cheat menu; Up/Down selects a group, RUN/II loads with it, I returns to the action screen. English is now the default language; Portuguese is optional. The chooser reuses the original font, active banner and menu palettes, displays the ROM name with the original two-line layout and uses a visible `>` cursor. System labels are localised; group names come from the SD database. The ordinary Load option loads without cheats. The cartridge refuses cheat selection for the reserved OS-update filename `TOS.PCE`, even if an external database has been manually modified.
- A group consists of replacement bytes at physical, zero-based ROM file offsets. This is equivalent to Game Genie ROM substitution for those offsets, not freezing RAM while the game runs. The original SD ROM remains untouched. Fixed-size IPS files are compiled into the same representation on a computer.
- First iteration limits: 1–4 named groups per game, one group selected per launch, 1–16 effective changed bytes per group, up to 1023 game entries. Supports ordinary unheadered `.pce`/`.sgx` files of at most 1 MiB, aligned to 8 KiB. No SF2 special mapper, direct RAM pokes (see [RAM codes](#ram-codes)), IPS expansion/truncation, full-size translation hacks, or automatic ROM revision conversion. Combine compatible byte edits into one group if wanted.
- ROM name (case-insensitive ASCII, maximum 51 characters) and size match the database. Short FAT filenames are normalized to `NAME.EXT`; use the actual filename seen by the OS. Ambiguous same-name, same-size ROMs are rejected by the packer. The packer checks SHA-256; the cartridge checks every original byte to be changed before flash programming. This is not a full-ROM hash check on the cartridge.
- An IPS generally has no checksum of the original ROM. A locally generated manifest hash confirms which local ROM was used, not which revision the patch author intended. Match region, revision and header convention to the original source before use. In particular, some old PC Engine patches refer to ROMs with a 512-byte header or to old GoodPCE dumps. Never blindly apply offsets from such files to No-Intro dumps.

## RAM codes

`tools/ramhook.py` converts codes that hold a value in RAM into ordinary groups. It points the game's IRQ1 vector (`$FFF8`) at a short routine in unused space of ROM bank 0. Every time the interrupt runs, the routine writes the values and continues to the game's own handler.

- One value takes 11 or 12 bytes and two addresses with the same value take up to 15, within the 16-byte limit.
- Every converted code changes the same vector, so only one per game can be on at a time. The cheat menu rejects overlapping edits.
- The game needs a few unused bytes in bank 0 and the interrupt enabled. The converter runs each routine on its own and checks that it writes only the intended addresses, keeps the registers and reaches the original handler. That does not show what the code does in play.

    python tools/ramhook.py codes.txt manifest.json ROMS out-folder

The header of the script describes `codes.txt`.

## Build and create a database

The preferred data file is now standalone **`CHEATS.DAT`**, in the SD card root. It is independent of the firmware binary and of `RGPOA.DAT` (artwork, settings, favourites and recents). The old embedded extension remains a compatibility fallback when `CHEATS.DAT` is absent. The standalone reader follows the FAT chain, including fragmented files. Updating cheats requires replacing only `CHEATS.DAT`, not rebuilding TOS.PCE.

For the imported 154-patch Kyle collection see [the external catalog instructions](../cheats/README.md).

Use the existing repo build procedure, with the original matching stock OS4 `tos.pce` as input:

```sh
python tools/build.py stock/tos.pce out/TOS.PCE
python tools/test_cheats.py -v
```

Create a manifest beside your local IPS folder. `cheatpack.py hash` can give the SHA-256 of your own ROM. Example schema (made-up offset/value, not a real game cheat; substitute the actual digest and confirmed codes):

```json
{
  "games": [
    {
      "rom": "Example.pce",
      "sha256": "REPLACE_WITH_EXACT_SHA256",
      "cheats": [
        {
          "name": "Infinite lives",
          "patches": [{"offset": "0x1234", "expected": "0xC6", "value": "0xA5"}]
        },
        {"name": "Trainer", "ips": "patches/Example.ips"}
      ]
    }
  ]
}
```

If you have a local collection of IPS files, draft matching entries for exact (case-insensitive) filename stems:

```sh
python tools/cheatpack.py import-ips --rom-dir ./roms --ips-dir ./patches --out ./cheats.json
```

Review every match and rename groups as appropriate; unmatched/ambiguous/unsupported patches are reported and skipped. IPS paths must be within the manifest directory. This does not fetch files, nor silently guess a match. If an IPS contains more than 16 changed bytes it is rejected, not truncated. Imported manifests mark source revision as unverified. Review the selected local ROMs and add `--accept-unverified-ips` to the build command to explicitly acknowledge that limitation.

Build the standalone database from the reviewed manifest:

```sh
python tools/cheatpack.py build --rom-dir ./roms --manifest ./cheats.json \
    --out ./CHEATS.DAT
```

Copy the standalone database as `CHEATS.DAT` in the SD root, once the firmware has been validated on hardware. `--base out/RGPOA.DAT` remains an optional legacy mode: it preserves existing DAT sections, replaces a well-formed cheat extension, and refuses to overwrite the input DAT. The legacy DAT reader expects contiguous sectors. Keep known-good OS/DAT backups offline. Do **not** install the development firmware before hardware validation.

## Candidate external collections

- Kyle's PC Engine cheat patches: https://www.pcengine-fx.com/forums/index.php?topic=15701.0 — includes ROM offsets and a link to the original IPS archive, intended for physical Turbo EverDrive use. The best starting point for local import, after checking the matching ROM revision and redistribution permission.
- Original Krikzz thread: https://krikzz.com/forum/index.php?topic=1004.0
- RetroArch NEC cheats / GameHacking.org: https://github.com/libretro/libretro-database/issues/1167 — broad RAM cheat coverage, **not** directly usable as ROM byte offsets. A RAM freeze would need a separate per-game code analysis or hardware capable of applying RAM writes during gameplay.

## Data layout and loading implementation

Standalone `CHEATS.DAT`: sector 0 starts with `CHD2` followed by a little-endian u16 game count; the rest of the 512-byte header is reserved. The file size must be exactly `(count + 1) * 512`. The root directory and file FAT chains are followed when looking up records; malformed header/length is rejected. Legacy `RGPOA.DAT` v3: bytes 32..41 are an optional `CHDB` extension, with a little-endian u32 start sector and u16 game count. Both formats use one 512-byte record per game (`CHT1`, u32 ROM size, u8 group count, reserved bytes, 52-byte ASCII filename field). Four 112-byte group slots at offset 64: 24-byte label, u8 count, seven reserved bytes, and up to sixteen 5-byte records (u8 flash bank, u16 CPU address, original byte, replacement byte). Records are stored in ascending ROM offset order.

Bank 4's previously unused area contains the menu and preflight code. It reads the original ROM through FAT and validates every old byte. Only a selected group arms the transient VRAM table. Four SD data-read instructions in the copied RAM loader are rewritten to call the RAM overlay helper; the 255-byte baseline RAM loader remains intact in ROM. Token/CRC reads and flash command sequence stay unchanged. Clean launches clear the arm marker. The flash-write loop is timing-sensitive: this implementation adds CPU cycles per byte when cheats are active. Emulator flash/SPI behavior is not a substitute for validating those timings on hardware.

## Test status

Synthetic FAT32 card / synthetic ROM tests cover pack layout, IPS normal and RLE records across sector and bank boundaries, selection, exact flash payload substitution, rejected old-byte mismatch before any writes, cancellation, clean launch after a cheat, and no-database normal loading. A 128 KiB fixture verifies first-bank, middle-bank and final-byte edits. A separate local comparison found the complete unpatched flash-write trace identical to the official v20 release on the 16 KiB fixture. Regression from the older upstream tests requires the external `sdcard_dump` fixture, not present in the checkout used for development. The standalone CHEATS.DAT reader was tested with a deliberately fragmented FAT chain and the matching entry in a later cluster, and without RGPOA.DAT. Physical cartridge timing, fragmented ROMs, and other hardware revisions remain unverified. No release binary is published by this branch.

See [hardware testing and recovery](HARDWARE_TESTING.md) for the emulator flash-path tests, passive diagnostic ROM and prerequisites for attempting a physical OS update.

## Reviewed ROM compatibility

The active tools use cheats/compatibility.json. New Adventure Island (U) was
tested on a PC Engine GT with standalone copies adjusted by -512 bytes.
This applies only to the listed SHA-256. The original IPS author's ROM hash
remains unknown. Loading cheats from the menu is reported working on that
console since v23.

Bind first, then filter the games array to compatibility == reviewed for a
normal build. The packer independently checks the profile, corrected edits,
expected bytes and ROM digest. Unknown catalogue entries require an explicit
trial override (--accept-unverified-ips or allow_unverified=True). This
cannot override a conflicting reviewed entry. Rebind old manifests.
Keep source_rom in catalogue manifests. Custom direct edits remain caller
supplied. On cartridge only the name, size and affected bytes are checked.
Use the active repository tools, not the archived handoff kit.
