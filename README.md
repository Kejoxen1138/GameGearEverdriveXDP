# GameGearEverdrive XDP

Menu firmware project for **EverDrive GG-compatible clones** (Flash Gear, FlashMaster and similar) on the Sega Game Gear. Also called **GGEverdrive XDP**, or **GGEDXDP** for short.

By **Matt Pearson**. It starts from [TurboEverdriveXDP](https://github.com/Kejoxen1138/TurboEverdriveXDP), the PC Engine / TurboGrafx-16 menu firmware. This is an unofficial project, not affiliated with Krikzz.

> **Status: just started. There is no Game Gear firmware here yet.** The code in this repository is still the PC Engine version, v28. It does not run on a Game Gear, so do not copy its output to a Game Gear cartridge.

## What is here

The files and history come from TurboEverdriveXDP v28. The Game Gear has a different processor, screen and cartridge interface, so the PC Engine menu code (`tools/*_asm.py`, `tools/build.py`) is kept as a reference. The cheat matching and card preparation tools are the main parts expected to be adapted.

For the PC Engine firmware and its instructions, use [TurboEverdriveXDP](https://github.com/Kejoxen1138/TurboEverdriveXDP).

## Credits

- **Retrogamer POA**, the original PC Engine mod that TurboEverdriveXDP was forked from: Antonio & The Nobre ([project site](https://pcengine.antonioscartezzini.com.br/))
- **EverDrive** hardware and original OS: [Krikzz](https://krikzz.com)
- **Cheats** (PC Engine): Kyle's [PC Engine Cheat Codes](https://www.pcengine-fx.com/forums/index.php?topic=15701.0), Mezmorize, and conversions from the [Libretro database](https://github.com/libretro/libretro-database) and GameHacking.org. Each entry in the list names its source. The Libretro entries were converted from RAM codes to ROM patches and stay under Libretro's [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) license.
- **Covers** (PC Engine): [libretro-thumbnails](https://github.com/libretro-thumbnails); the artwork belongs to its owners.

The code in `tools/` is under the [MIT license](LICENSE). That does not cover Krikzz's OS, the cover artwork or third-party cheat collections. No games and no copy of the original OS are included.
