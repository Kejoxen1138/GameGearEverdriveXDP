# GameGearEverdrive XDP

Menu firmware project for **EverDrive GG-compatible clones** (Flash Gear, FlashMaster and similar) on the Sega Game Gear. Also called **GGEverdrive XDP**, or **GGEDXDP** for short.

By **Matt Pearson**. It starts from [TurboEverdriveXDP](https://github.com/Kejoxen1138/TurboEverdriveXDP), the PC Engine / TurboGrafx-16 menu firmware. This is an unofficial project, not affiliated with Krikzz.

> **Status: in development, tested in emulators only.** No version has run on a real Game Gear cartridge yet, and there is no release.

## What is here

- [`gearmenu`](gearmenu/README.md): the Game Gear menu, based on Gear Menu. It runs like a game and leaves the cartridge's own OS alone.
- [`gamegear`](gamegear/README.md): the card maker for your PC, which adds covers, screenshots, game details and cheats for your own games, and an emulated cartridge to try the menu on a Windows PC.
- Everything else comes from TurboEverdriveXDP v28 and is kept as a reference. It is for the PC Engine and does not run on a Game Gear.

For the PC Engine firmware and its instructions, use [TurboEverdriveXDP](https://github.com/Kejoxen1138/TurboEverdriveXDP).

## Credits

- **[Gear Menu](https://github.com/hudsonbrendon/gearmenu)**, the base of the Game Gear menu: Hudson Brendon
- **Menu music**: [*Brightwork Junction*](gearmenu/song/Brightwork-Junction.md) by ChatGPT, made for this project with Furnace
- **Cheats and game details** (Game Gear, Master System, SG-1000): the [Libretro database](https://github.com/libretro/libretro-database), under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), and Ridwan Hughes' [Action Replay list](gamegear/cheats/parcodes.txt)
- **[Gearsystem](https://github.com/drhelius/Gearsystem)**, the emulator for trying the menu on a PC: Ignacio Sánchez, under the [GNU GPL 3](gamegear/emulator/LICENSE), with an EverDrive cartridge added here
- **Retrogamer POA**, the original PC Engine mod that TurboEverdriveXDP was forked from: Antonio & The Nobre ([project site](https://pcengine.antonioscartezzini.com.br/))
- **EverDrive** hardware and original OS: [Krikzz](https://krikzz.com)
- **Cheats** (PC Engine): Kyle's [PC Engine Cheat Codes](https://www.pcengine-fx.com/forums/index.php?topic=15701.0), Mezmorize, and conversions from the [Libretro database](https://github.com/libretro/libretro-database) and GameHacking.org. Each entry in the list names its source. The Libretro entries were converted from RAM codes to ROM patches and stay under Libretro's [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) license.
- **Covers and screenshots**: [libretro-thumbnails](https://github.com/libretro-thumbnails); the artwork belongs to its owners.

`gamegear/emulator` is under the GNU GPL 3. The code in `tools/` is under the [MIT license](LICENSE). That does not cover Krikzz's OS, the cover artwork or third-party cheat collections. No games and no copy of the original OS are included.
