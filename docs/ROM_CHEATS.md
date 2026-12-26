# ROM cheats — development branch of Retrogamer POA v20

**Experimental: emulator-tested, not verified on real Turbo EverDrive / Flashmaster V1 hardware. Do not treat this as a ready-to-flash release.** Keep the original working OS and DAT. The fork modifies the existing OS4-based Retrogamer POA v20 loader, not the cartridge's FPGA firmware. No game ROMs or third-party cheat collection is distributed here.

## What the cartridge supports

- On the game's action screen, SELECT opens a per-game cheat menu; Up/Down selects a group, RUN/II loads with it, I returns to the action screen. The ordinary Load option loads without cheats.
- A group consists of replacement bytes at physical, zero-based ROM file offsets. This is equivalent to Game Genie ROM substitution for those offsets, not freezing RAM while the game runs. The original SD ROM remains untouched. Fixed-size IPS files are compiled into the same representation on a computer.
- First iteration limits: 1–4 named groups per game, one group selected per launch, 1–16 effective changed bytes per group, up to 1023 game entries. Supports ordinary unheadered `.pce`/`.sgx` files of at most 1 MiB, aligned to 8 KiB. No SF2 special mapper, RAM pokes, IPS expansion/truncation, full-size translation hacks, or automatic ROM revision conversion. Combine compatible byte edits into one group if wanted.
- ROM name (case-insensitive ASCII, maximum 51 characters) and size match the database. Short FAT filenames are normalized to `NAME.EXT`; use the actual filename seen by the OS. Ambiguous same-name, same-size ROMs are rejected by the packer. The packer checks SHA-256; the cartridge checks every original byte to be changed before flash programming. This is not a full-ROM hash check on the cartridge.
- An IPS generally has no checksum of the original ROM. A locally generated manifest hash confirms which local ROM was used, not which revision the patch author intended. Match region, revision and header convention to the original source before use. In particular, some old PC Engine patches refer to ROMs with a 512-byte header or to old GoodPCE dumps. Never blindly apply offsets from such files to No-Intro dumps.

## Build and create a database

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

Review every match and rename groups as appropriate; unmatched/ambiguous/unsupported patches are reported and skipped. IPS paths must be within the manifest directory. This does not fetch files, nor silently guess a match. If an IPS contains more than 16 changed bytes it is rejected, not truncated.

Build a separate DAT file using a copy of the v20 DAT with any themes/artwork you want:

```sh
python tools/cheatpack.py build --rom-dir ./roms --manifest ./cheats.json \
    --base out/RGPOA.DAT --out ./RGPOA-cheats.DAT
```

The builder preserves existing DAT sections, replaces an existing well-formed cheat extension, and refuses to overwrite the input DAT. On a test SD card, the output would eventually need to be named `RGPOA.DAT` and copied as a fresh contiguous file (the existing DAT reader expects contiguous sectors). Keep known-good OS/DAT backups offline. Do **not** install the development firmware before hardware validation.

## Candidate external collections

- Kyle's PC Engine cheat patches: https://www.pcengine-fx.com/forums/index.php?topic=15701.0 — includes ROM offsets and a link to the original IPS archive, intended for physical Turbo EverDrive use. The best starting point for local import, after checking the matching ROM revision and redistribution permission.
- Original Krikzz thread: https://krikzz.com/forum/index.php?topic=1004.0
- RetroArch NEC cheats / GameHacking.org: https://github.com/libretro/libretro-database/issues/1167 — broad RAM cheat coverage, **not** directly usable as ROM byte offsets. A RAM freeze would need a separate per-game code analysis or hardware capable of applying RAM writes during gameplay.

## Data layout and loading implementation

`RGPOA.DAT` v3: bytes 32..41 are an optional `CHDB` extension, with a little-endian u32 start sector and u16 game count. One 512-byte record per game (`CHT1`, u32 ROM size, u8 group count, reserved bytes, 52-byte ASCII filename field). Four 112-byte group slots at offset 64: 24-byte label, u8 count, seven reserved bytes, and up to sixteen 5-byte records (u8 flash bank, u16 CPU address, original byte, replacement byte). Records are stored in ascending ROM offset order.

Bank 4's previously unused area contains the menu and preflight code. It reads the original ROM through FAT and validates every old byte. Only a selected group arms the transient VRAM table. Four SD data-read instructions in the copied RAM loader are rewritten to call the RAM overlay helper; the 255-byte baseline RAM loader remains intact in ROM. Token/CRC reads and flash command sequence stay unchanged. Clean launches clear the arm marker. The flash-write loop is timing-sensitive: this implementation adds CPU cycles per byte when cheats are active. Emulator flash/SPI behavior is not a substitute for validating those timings on hardware.

## Test status

Synthetic FAT32 card / synthetic ROM tests cover pack layout, IPS normal and RLE records across sector and bank boundaries, selection, exact flash payload substitution, rejected old-byte mismatch before any writes, cancellation, clean launch after a cheat, and no-database normal loading. A 128 KiB fixture verifies first-bank, middle-bank and final-byte edits. A separate local comparison found the complete unpatched flash-write trace identical to the official v20 release on the 16 KiB fixture. Regression from the older upstream tests requires the external `sdcard_dump` fixture, not present in the checkout used for development. Physical cartridge timing, fragmented ROMs, and other hardware revisions remain unverified. No release binary is published by this branch.
