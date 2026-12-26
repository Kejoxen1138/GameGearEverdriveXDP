# Turbo EverDrive / Turbo ED / FlashMaster / Turbo FlashMaster (v1) — Retrogamer POA

Firmware (OS) for **EverDrive / Turbo EverDrive / Turbo ED / FlashMaster / Turbo FlashMaster**, original cartridges and compatible clones (**v1 models**), for PC Engine / TurboGrafx-16. This unofficial fork builds on Retrogamer POA's mod of Krikzz's **Turbo EverDrive v1 OS**.

Original project: https://pcengine.antonioscartezzini.com.br/  
Stock OS v4: https://krikzz.com/pub/support/turbo-everdrive/v1/os/v4/

**Base version on main: PT-BR v20** · English and Portuguese (Menu > Language / Idioma) · Original mod: **Retrogamer POA**, by **Antonio & The Nobre**.

## English fork and ROM cheats — development

The [EN v21-dev development branch](../../tree/feature/rom-cheats) adds:

- English by default, with Portuguese still available.
- Selectable Game Genie-style ROM byte replacement and fixed-size IPS patches.
- A per-game cheat menu matching the original theme, font and graphics.
- An independent, editable SD-card cheat database (`CHEATS.DAT`).
- An imported catalog of 154 patch groups for 125 source ROM names.

[Development README](../../blob/feature/rom-cheats/README.md) · [Cheat documentation](../../blob/feature/rom-cheats/docs/ROM_CHEATS.md)

**Status:** the development firmware has passed its 10 self-contained regression tests in an emulator, but is not yet validated on physical v1 cartridges. The firmware on `main` remains the upstream v20 base and does not include these new features.

![English splash screens](docs/screenshots/splashes_en.png)

## Features of the original v20 mod

| | |
|---|---|
| ![Menu](docs/screenshots/menu_en.png) | **English and Portuguese interface** with accented Portuguese characters, including upper-case characters, ü, º and ª. Retrogamer POA banner and button hints. |
| ![Theme panel](docs/screenshots/painel.png) | **Theme panel** replaces cover artwork for folders, the root and games without a cover. The Retrochimp Games theme features the group's WhatsApp QR code and description, available in both languages. |
| ![Cover](docs/screenshots/capa.png) | **Game cover artwork** appears when the cursor pauses. The artwork index includes 2,372 PC Engine and SuperGrafx filenames, including hacks, translations and Sounds. |
| ![Game actions](docs/screenshots/acoes_en.png) | **Game action screen** (RUN or II): Load, Add to favorites / Remove favorite, Back. Left/right moves to the previous/next game in the folder. Loaded games appear in Recent. |
| ![Main menu](docs/screenshots/menu_principal.png) | **Menu** (I at the root): Favorites, Recent, Search, About, Language and Music. |
| | **Menu music** plays from startup through the OS screens, and stops automatically before loading a game. Toggle Menu > Music: On / Off with RUN; the choice is stored in `RGPOA.DAT`. [Original project preview](docs/musica.wav). |
| | **Two languages in the same OS**: in Menu > Language / Idioma, press RUN to switch between Portuguese and English. The choice is saved in `RGPOA.DAT` and applies at the next boot, including the splash screen. The browser, game action screen, menu, lists, search, About, loading messages and button hints all switch. |
| ![Favorites](docs/screenshots/favoritos.png) | **Favorites and recent games**: choosing an entry jumps to its folder, highlights the game and opens its action screen. Lists are saved in `RGPOA.DAT`. |
| ![Search](docs/screenshots/busca_teclado.png) | **Whole-card search**: type part of a name with the on-screen keyboard (D-pad + II; I deletes; RUN searches). All folders are scanned read-only. |
| ![Results](docs/screenshots/busca_resultados.png) | **Search results**: up to 64 case-insensitive matches. Choosing one jumps to that game, as with favorites. |
| ![About](docs/screenshots/sobre.png) | **About screen** with mod version, build date/time and credits. |
| ![Loading](docs/screenshots/carregando.png) | **Loading progress bar** and translated loading and update messages. |

Some historical screenshots show the Portuguese interface. Themes can be changed by tapping and releasing SELECT, and are saved on the SD card. Each theme has its own colors and may have its own banner and splash; the progress bar follows the theme. The upstream release has ten themes in this order: Original (Retrogamer POA), Retrochimp Games (Arnaldo's group), Maddrugamers (YouTube channel), and Retrogamer POA Green Phosphor, Amber, Blue, Brazil, Synthwave, Turbo and Paper.

![Themes](docs/screenshots/temas.png)

![Banners](docs/screenshots/banners.png)

![Portuguese splash screens](docs/screenshots/splashes.png)

### Create your own themes and banners

Themes live in `RGPOA.DAT`, so themes can be added, edited or removed without reflashing the OS:

1. Edit `themes/themes.json`. A theme has a name, colors in `[R, G, B]` (0–7), and an optional `"banner": "filename.png"`. The file order determines the SELECT order (maximum 32 themes).
2. Banners: **256×16 PNG**, up to **15 colors**, in `themes/banners/`. Splash: **256×224 PNG**, up to **15 colors** and 512 distinct 8×8 tiles, in `themes/splashes/` (the `splash` field). Colors are converted to the PC Engine palette (8 levels/channel). Example assets are generated by `python tools/theme_art.py` and `python tools/splash_art.py`.
3. Generate the DAT using `python tools/artpack.py --keep <SD-card RGPOA.DAT>` to retain the theme, favorites and recents, then copy it to the SD root.

Without `RGPOA.DAT` (or if it contains no themes), the firmware uses eight built-in themes and the default banner. At startup, a splash is shown for two seconds; any button skips it.

## Controls

| Button | Action |
|---|---|
| II | Open a folder, or open a game's action screen |
| RUN | Open a game's action screen (Load is selected; RUN again loads) |
| I | Go up one folder; at the root, open the main menu |
| SELECT (tap) | Change the theme (saved) |
| D-pad | Navigate; left/right change page |

## Installation — upstream v20 only

1. Download the matching upstream v20 release ZIP from the [original project](https://pcengine.antonioscartezzini.com.br/).
2. **Back up your SD card** (see [Safety](#safety)).
3. Copy `TOS.PCE` and `RGPOA.DAT` to the SD root.
4. Switch on the console, select `TOS.PCE` and press RUN. Do not power off during the OS update.

`RGPOA.DAT` may appear in the root browser; leave it there. It contains artwork, the selected theme, favorites and recents. Without it, the mod still runs, but those features are unavailable.

Version 8 introduced the v3 DAT format. Older DAT files are ignored and must be replaced with a compatible file. Experimental favorites and recent entries from v7 are not carried forward.

### Limitations

- Krikzz's stock OS displays a maximum of **224 entries per folder**. Split larger collections into subfolders; search may find entries beyond that limit but cannot navigate to them.
- Global search scans all folders each time: roughly 1.5 s for 1,000 files, and 8–10 s for 6,000 (upstream measurements).
- After jumping to a game from favorites or recents, I returns to the root, rather than its parent folder.
- Up to 56 favorites and 14 recent games.

### Return to the original OS

Use the matching original `tos.pce` from Krikzz (linked above), copy it to the SD root as `TOS.PCE`, select it and press RUN. This is the upstream procedure, not a guarantee of recovery from all flash failures.

## Safety

Krikzz's OS programs the cartridge's OS flash when `TOS.PCE` is run. The original mod does not change this process.

The mod writes only inside the first eleven sectors of `RGPOA.DAT`: sector 0 (settings), 1–8 (favorites), and 9–10 (recents). Before a write it rereads the sector and checks its signature and refuses sectors outside those eleven or outside FAT32 data. A fragmented DAT may fail this signature check and prevent writing. FAT and directories are never written. Always back up the SD card before installing firmware.

## Generate cover artwork for your games

The upstream release includes a DAT for the author's `GAMES_PCENGINE` collection. To generate one for your own games:

```sh
pip install pillow
python tools/scrape.py <rom_folder> [another_folder ...]  # Match ROMs to covers
python tools/artpack.py                                 # Generate out/RGPOA.DAT
python tools/artpack.py --keep /path/to/SD/RGPOA.DAT      # Preserve settings and lists
```

The scraper first matches ROM CRC32 (No-Intro from libretro-database), then approximate titles. Cover artwork comes from [libretro-thumbnails](https://github.com/libretro-thumbnails) (PC Engine and SuperGrafx); downloaded images are stored in `art_cache/img/`.

The cartridge identifies games by filename, so games with identical filenames in different folders display the same cover. Regenerate after adding or renaming ROMs; use `--keep` to preserve the saved theme, favorites and recents.

## Build the firmware

Requires Python 3 and Pillow. The matching original OS is downloaded automatically from Krikzz and checked against its MD5.

```sh
python tools/build.py         # out/TOS.PCE
python tools/run_tests.py     # All tests in parallel; or specify test names
python tools/test_mod.py      # Headless emulator: splash, menu, about, themes, loading
python tools/test_v3.py       # Artwork and theme persistence (needs sdcard_dump)
python tools/test_v7.py       # Game actions, favorites and recents
python tools/test_v8.py       # Menu, lists and game navigation
python tools/test_v9.py       # II, SELECT (theme), splash
python tools/test_v10.py      # Theme and banner data
python tools/test_v11.py      # Global search
python tools/test_v12.py      # Progress bar and flash-write regression
python tools/test_v14.py      # Themed splash and progress bar
python tools/test_v15.py      # Left/right in game actions
python tools/test_v18.py      # Languages and persistence
python tools/test_v19.py      # Theme panel
python tools/test_v20.py      # Music toggle, persistence and loading
python tools/screenshots.py   # Generate docs/screenshots/
```

For a new firmware version, increase `MOD_VERSION` in `tools/build.py`.

Technical details are in [docs/TECNICO.md](docs/TECNICO.md); release history is in [CHANGELOG.md](CHANGELOG.md). English translations of those documents are available in the [development branch](../../tree/feature/rom-cheats).

## Credits and notices

- Original mod: **Retrogamer POA**, by Antonio & The Nobre.
- Original Turbo EverDrive OS, hardware and firmware: **Krikzz** (krikzz.com). This project is unofficial.
- Covers: [libretro-thumbnails](https://github.com/libretro-thumbnails). Artwork belongs to its respective owners.
- No game ROMs are distributed here.
- The tools' source code (`tools/`) is under the MIT license ([LICENSE](LICENSE)).
