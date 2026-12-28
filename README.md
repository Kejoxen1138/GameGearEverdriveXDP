> **v26-dev** — [SELECT menu, Back after jumps, pad turbo filter and new music](docs/V26.md) · [Card layout](docs/V25.md) · [Controls, expanded database and test limits](docs/V22.md).

# TurboEverdriveXDP

Firmware (OS) for **EverDrive / Turbo EverDrive / Turbo ED / FlashMaster / Turbo FlashMaster v1**, originals and compatible clones, for PC Engine / TurboGrafx-16. This is a fork of the Retrogamer POA mod of Krikzz's **Turbo EverDrive v1 OS**.

Original project: https://pcengine.antonioscartezzini.com.br/  
Stock OS v4: https://krikzz.com/pub/support/turbo-everdrive/v1/os/v4/

**TurboEverdriveXDP v26-dev by Matt Pearson** · English by default, Portuguese optional (Menu > Language) · Original mod: **Retrogamer POA**, by **Antonio & The Nobre**.

> **Development firmware — emulator-tested and reported working on one physical v1 cartridge setup.** Other cartridges and clones are untested, and the cheat loader changes flash-programming timing. Keep your working firmware and SD card backed up.

![TurboEverdriveXDP splash](docs/screenshots/XDP-splash.png)

![TurboEverdriveXDP About](docs/screenshots/XDP-about.png)

## Features


| | |
|---|---|
| ![English browser](docs/screenshots/browser_en_current.png) | **English interface**, using the original PC Engine font and Retrogamer POA banner and button hints. Portuguese is still available, including the accented glyphs. |
| ![Game cover](docs/screenshots/capa.png) | **Game cover artwork** appears when the cursor pauses. The upstream artwork database covers 2,372 PC Engine and SuperGrafx filenames, including hacks, translations and Sounds. |
| ![Game actions](docs/screenshots/game_actions_en.png) | **Game action screen** (RUN or II): Load, Add to favorites / Remove favorite, Back. Left/right moves to the previous/next game in the folder. Loaded games appear in Recent. SELECT opens Cheats. |
| ![Cheats](docs/screenshots/cheats_en.png) | **Selectable ROM cheats and IPS patches**: choose a group per game, then load with that patch. Original ROM files remain unchanged. The standalone `CHEATS.DAT` is separate from the firmware and settings. The included Kyle catalog has 154 patch groups for 125 source ROM names; the extended import manifest covers 165 games and 288 cheats. |
| ![Main menu](docs/screenshots/menu_en_current.png) | **Menu** (SELECT in any folder, or I at the root): Favorites, Recent, Search, About, Language and Music. |
| | **Menu music**: *Neon Last Call*, a 34-second PSG loop, plays from startup through the OS screens, and stops automatically before loading a game. Toggle Menu > Music: On / Off; the choice is stored in `RGPOA.DAT`. [Preview](docs/musica.wav). |
| ![Language menu](docs/screenshots/menu_en.png) | **Two languages**: English is the default even on older cards. Menu > Language switches immediately between English and Portuguese, and the choice is saved in `RGPOA.DAT` for next boot, including the splash screen. |
| | **Favorites and recent games**: choose an entry to jump to the folder, highlight the game and open its action screen. Stored in `RGPOA.DAT`. |
| ![Search keyboard](docs/screenshots/search_en_current.png) | **Whole-card search**: type part of a name with the on-screen keyboard (D-pad + II; I deletes; RUN searches). All folders are scanned read-only. |
| | **Search results**: up to 64 case-insensitive matches. Choosing one jumps to that game, as with favorites. |
| ![About](docs/screenshots/about_en_current.png) | **About screen**: mod version, build date/time and original credits. |
| | **Loading progress bar** uses the XDP palette, with translated loading and update messages. |

### Personal artwork

TurboEverdriveXDP ships with one built-in splash. The optional cover database stores covers, preferences, favourites and recents. To replace just the boot artwork, use [the personal artwork tool](docs/V22.md#personal-artwork). No theme selector is present.

## Controls

| Context | Button | Action |
|---|---|---|
| Browser | **II / RUN** | Open a folder (II); open a game's action screen (II or RUN). |
| Browser | **I** | Parent folder; at the root, open Menu. |
| Browser | **SELECT** | Open Menu from any folder. I or SELECT closes it and returns to the same place. |
| Browser | **D-pad** | Navigate; left/right change page. |
| Game actions | **RUN / II** | Confirm highlighted action. Load starts the game without cheats. |
| Game actions | **SELECT** | Open the cheat chooser for the selected game. |
| Game actions | **Left / Right** | Previous / next game in the folder. |
| Cheat chooser | **Up / Down** | Highlight a group. |
| Cheat chooser | **SELECT** | Toggle a group. |
| Cheat chooser | **RUN / II** | Load the marked groups or the highlighted group if none are marked. |
| Cheat chooser | **I** | Cancel and return to normal game actions. |

## ROM cheats and IPS patches

The cheat data is **not hardcoded** in the firmware. The original source ROM stays on the SD card; selected, verified replacement bytes are substituted as the game is transferred into cartridge flash. This is Game Genie-style ROM patching, not runtime RAM freezing.

The [external Kyle PC Engine catalog](cheats/kyle-pce-cheats.json) has **125 source ROM names, 154 patch groups and 180 replacement bytes** from the original IPS archive. All groups change only one to three bytes. It is editable JSON; it is not itself the on-cart binary.

1. Bind catalog entries to the ROM collection on your own SD card:

   ```sh
   python tools/cheatcatalog.py bind --catalog cheats/kyle-pce-cheats.json \
       --rom-dir /path/to/SD --out cheats-local.json --report unmatched.json
   ```

2. Review exact matches, game region, revision and header convention. The archive has no source ROM checksums, so the generated local SHA-256 cannot prove the patch author's intended revision. Unmatched, ambiguous, hacked, translated or unsupported filenames are reported rather than silently guessed. See the [catalog guide](cheats/README.md) for explicit mappings.
3. Build the card database after review:

   ```sh
   python tools/cheatpack.py build --manifest cheats-local.json \
       --rom-dir /path/to/SD --out CHEATS.DAT --accept-unverified-ips
   ```

4. Put `CHEATS.DAT` in the `XDP` folder (or the SD root). Open a game and press SELECT. RUN/II loads the highlighted group; I cancels. Normal Load remains cheat-free. Future edits only require replacing `CHEATS.DAT`, **not** `TOS.PCE` or `RGPOA.DAT`.

### Cheat limits and compatibility

- 1–4 named groups per game, up to 16 non-overlapping replacement bytes per launch, up to 1,023 game records.
- Unheadered, 8 KiB-aligned `.pce`/`.sgx` ROM files up to 1 MiB; ASCII filename up to 51 characters. No SF2 special mapper, RAM pokes, IPS expansion/truncation or large translation patches.
- Fixed-size IPS files and direct offset/value edits are supported. Each original byte affected by the group is checked before programming; the normal flash-loading path is retained if no cheat is selected.
- Standalone `CHEATS.DAT` follows FAT cluster chains even if fragmented. A legacy embedded `RGPOA.DAT` cheat extension is used only if the standalone file is not found.
- Emulator tests pass and v25 is reported working on hardware (v26 is awaiting its hardware test), but most individual cheats have not been tried in play and exact ROM revision compatibility is unverified. A rejected patch, absent database or unavailable cheat returns to the game actions without enabling cheats.

Read [ROM cheat implementation and file format](docs/ROM_CHEATS.md) for details, custom entries and the external importer.

## Installation and SD card structure

Build `TOS.PCE` (see below), copy it to the SD root, select it in the browser and press RUN. The card layout is:

```text
SD root/
  TOS.PCE       # OS update image
  XDP/
    RGPOA.DAT   # artwork and saved settings (optional)
    CHEATS.DAT  # separate optional ROM cheat database
  Roms/         # your own ROMs, organised into folders; opened at startup
```

Back up the entire SD card first. Never power off during the OS update. Each data file is looked up in `XDP` first and then in the SD root, so cards made for v24 and earlier keep working; v24 and earlier only look in the root. Without it, the firmware retains its built-in artwork and the independent cheat database but does not have stored artwork, favorites, recents or settings. The v3 `RGPOA.DAT` format is required; earlier v2 files are ignored. Legacy language byte `0` now defaults to English; select Portuguese explicitly in Menu > Language to preserve that preference. Byte `1` remains English, and `2` is explicit Portuguese.

To restore the stock OS, use the matching original `tos.pce` from Krikzz, copied as `TOS.PCE` to the SD root, and select RUN. This is the upstream recovery procedure, not a guarantee of recovery from all flash failures.

### Original OS limitations

- The stock OS displays a maximum of **224 entries per folder**. Split large collections into subfolders; search may find an item beyond the limit but cannot navigate to it.
- Global search scans all folders each time: roughly 1.5 s for 1,000 files, 8–10 s for 6,000 (upstream measurements).
- Holding I keeps going up: it reaches the root and then opens Menu.
- Up to 56 favorites and 14 recent games.

## Safety

Krikzz's OS programs the cartridge's resident OS flash when `TOS.PCE` is run. The stock update path is retained, although shared loader and presentation routines have changed. The emulator records identical stock and mod update command sequences for a valid 128 KiB image; real flash timing and power-loss recovery are not verified. The cartridge and host packer both refuse cheat entries targeting `TOS.PCE`. See the [safe hardware testing plan](docs/HARDWARE_TESTING.md) and its standalone passive diagnostic before attempting any update.

The mod's only SD writes are within the first eleven sectors of `RGPOA.DAT`: sector 0 (settings), 1–8 (favorites), 9–10 (recents). Before a write it rereads the sector and verifies its signature (`RGPOA-DAT-v3` at sector 0, `RGPOA-SLOT` plus type and sector number elsewhere); it refuses sectors outside those eleven or outside FAT32 data. The legacy `RGPOA.DAT` expects contiguous sectors; a wrong signature prevents writes. The standalone cheat database and game ROMs are read-only to the mod. FAT and directories are never written. Nonetheless, always back up the card before installation.

## Cover artwork: generate `RGPOA.DAT` for your games

The upstream pack supports its `GAMES_PCENGINE` collection. To generate one for your own games:

```sh
pip install pillow
python tools/scrape.py <rom_folder> [another_folder ...]  # Match ROMs to covers
python tools/artpack.py                                   # out/RGPOA.DAT
python tools/artpack.py --keep /path/to/SD/RGPOA.DAT       # Keep saved settings and lists
```

The scraper first matches ROM CRC32 (No-Intro from libretro-database), then approximate titles if needed. Covers come from [libretro-thumbnails](https://github.com/libretro-thumbnails) (PC Engine and SuperGrafx); downloaded images are in `art_cache/img/`. The cartridge identifies games by filename, so games with identical filenames in different folders use the same cover. Regenerate after adding or renaming ROMs; use `--keep` to preserve settings and lists. If the cover is already in the pack under another filename, `python tools/artlink.py IN.DAT artwork/links.json OUT.DAT` adds the new name to the index without rebuilding. Cheat matching is deliberately more conservative than artwork matching.

## Build and test

Requires Python 3 and Pillow. The matching original OS is downloaded automatically from Krikzz and checked against its MD5.

```sh
python tools/build.py         # out/TOS.PCE
python tools/test_cheats.py    # Self-contained synthetic FAT32/ROM tests
python tools/test_flash_paths.py  # Compare OS update and game-load command traces
python tools/test_probe.py     # Passive diagnostic tests (two mapper scenarios)
python tools/build_probe.py    # Standalone ordinary diagnostic HuCard, out/PROBE.PCE
python tools/cheat_screenshots.py  # Current English UI previews, no game ROMs
python tools/run_tests.py      # Upstream regression tests, in parallel
```

The historical integration suite and `tools/screenshots.py` require the upstream local `sdcard_dump` fixture (not distributed here); `test_v12.py` also needs a previous-release image. Those tests cannot be claimed as passed without those inputs. The self-contained cheat/UI tests cover standalone and legacy databases, corrupted source bytes, direct and IPS edits, fragmented cheat data, no settings file, cancellation, clean loads, large synthetic ROMs, imported catalog structure, English default and Portuguese persistence, theme and cursor consistency. They do not model physical flash timing.

For upstream test details see `tools/test_v3.py` (covers/theme), `test_v7.py` (game actions/lists), `test_v8.py` (menu/navigation), `test_v9.py` (buttons/splash), `test_v10.py` (external themes/banners), `test_v11.py` (search), `test_v12.py` (progress), `test_v14.py` (theme splash), `test_v15.py` (previous/next), `test_v18.py` (languages), `test_v19.py` (theme panel), `test_v20.py` (music behavior). `MOD_VERSION` in `tools/build.py` identifies the fork build. The original graphics and optional bilingual theme assets are retained.

See the [technical documentation](docs/TECNICO.md) (English translation, original filename retained), [cheat formats and implementation](docs/ROM_CHEATS.md), and [changelog](CHANGELOG.md).

## Credits and notices

- Original mod: **Retrogamer POA**, by Antonio & The Nobre. The splash and About screens credit the original authors.
- Original OS, Turbo EverDrive hardware and firmware: **Krikzz** (krikzz.com). Unofficial fork; not affiliated with Krikzz.
- Cover artwork: [libretro-thumbnails](https://github.com/libretro-thumbnails); artwork belongs to its respective owners.
- Cheat catalog: Kyle's [PC Engine Cheat Codes](https://www.pcengine-fx.com/forums/index.php?topic=15701.0). See [catalog provenance](cheats/README.md); the original IPS ZIP is not redistributed.
- No game ROMs or stock OS binaries are distributed in this source branch.
- Tools source code is MIT-licensed ([LICENSE](LICENSE)).
