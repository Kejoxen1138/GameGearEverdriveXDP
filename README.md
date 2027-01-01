# GameGearEverdrive XDP

A game menu for **EverDrive GG-compatible clone cartridges** (Flash Gear, FlashMaster and similar) on the Sega Game Gear. It adds cover artwork, selectable cheats, title and in-game pictures, search, favourites, collections, menu music and an animated start screen, in English. A PC tool makes the covers and cheats for your own games. Also called **GGEverdrive XDP**, or **GGEDXDP** for short.

By **Matt Pearson**. The menu is based on [Gear Menu](https://github.com/hudsonbrendon/gearmenu) by **Hudson Brendon**. The project follows [TurboEverdriveXDP](https://github.com/Kejoxen1138/TurboEverdriveXDP) for the PC Engine, which was forked from **Retrogamer POA** by **Antonio & The Nobre** and built on **Krikzz's** OS. This is an unofficial project, not affiliated with Krikzz or SEGA.

| | |
|---|---|
| ![The start screen: a blue blur crosses twice and leaves the logo](docs/screenshots/start.gif) | ![Game list with covers](docs/screenshots/list.png) |
| ![Game screen with cover and details](docs/screenshots/game.png) | ![Cheats, one switched on](docs/screenshots/cheats.png) |
| ![Title screen picture](docs/screenshots/pictures.png) | ![Menu](docs/screenshots/menu.png) |

> **Status: 1.2.** Tested on **one cartridge**: a clone whose board is marked V1.3, 30.08.2014 (CPLD version 3, OS version 8). It passed all 12 steps of the [cartridge test](docs/INSTALL.md#first-test-on-a-cartridge) with 0.10-dev. 1.2 and the start at power-on work on it with a library of 1,442 games. Other cartridges are untested, so use a spare SD card until you have seen it work on yours. You use it at your own risk.

There are two ways to use it:

- **From the SD card.** You open `ggedxdp.gg` from the cartridge's own menu, like a game. Nothing in the cartridge's OS changes. Switch the console off and on, and the cartridge's own menu is back. Start with this one.
- **At power-on, an optional firmware upgrade.** The console goes straight to GGEDXDP. This replaces the cartridge's own menu, and has a real risk. See [Start at power-on](#start-at-power-on-optional-firmware-upgrade).

## Quick start

You need a Windows PC, an internet connection, a FAT32 SD card with your own games (`.gg`, `.sms`, `.sg`, or `.zip` files with those inside), and about 500 MB of free space.

1. Back up your SD card.
2. Download the ZIP of the latest version from [Releases](https://github.com/Kejoxen1138/GameGearEverdriveXDP/releases) and extract it. **Code > Download ZIP** only gives you the source, without the menu file.
3. Double-click **1 Make my card** and choose your SD card. It makes the covers and cheats on your PC and shows a report. Nothing on the card changes yet.
4. Double-click **2 Copy to SD card**. It shows what it will add or replace, asks first, and backs up what it replaces. Your games and saves are never replaced.
5. Put the card in the cartridge and open `ggedxdp.gg` from its own menu.

You can also try the menu with your own games on the PC first: double-click **Try it on this PC**.

The [install guide](docs/INSTALL.md) has every step, Mac and Linux, updating, going back and a careful first test.

## Start at power-on (optional firmware upgrade)

With this upgrade, GGEDXDP opens by itself when you switch the console on, in place of the cartridge's own menu.

> **This writes to the cartridge. If it goes wrong and the cartridge has no working spare menu, it may never start again.** It has been tested on one cartridge only, the one named above. Others may differ, also when they look the same. GGEDXDP works without it.

The [full guide](docs/START-AT-POWER-ON.md) has every step, and says when to stop. Read all of it first. In short:

1. **Check the cartridge.** `ggcheck.gg` only reads it, and looks for the spare menu that you would need to go back.
2. **Prove the way back.** Install another version of Krikzz's own menu, then hold **Right and 2** while switching on. The spare menu must open and show a different version.
3. **Install the starter.** In the cartridge's own menu, highlight `ggstart.mso` and choose **Update OS**. Use fresh batteries or a mains adapter, and don't switch off before the console restarts.
4. **To go back,** hold **Right and 2** while switching on, highlight `os-v8.mso` or `os-v9.mso`, and choose **Update OS**.

`ggcheck.gg` and `ggstart.mso` are in the download, in `Optional - start at power-on`. Krikzz's two files are not ours to share; the guide links to them on Krikzz's site. You install the starter once. After that, a new version of the menu normally only needs a new `ggedxdp.gg` on the card.

## What works with what

| | |
|---|---|
| **Cartridges** | Clones of the EverDrive GG v1, which is a Master EverDrive v1 in a Game Gear shell. The menu needs two pages of save memory and stops with **NOT SUPPORTED**, before saving anything, if it doesn't find them. |
| **Games** | Game Gear, Master System and SG-1000, up to 1 MB each |
| **SD cards** | FAT32 |
| **PC tools** | Windows, by double-click. Mac and Linux from the command line, without the emulator |

If you try it on another cartridge, please open an issue with the **Cartridge info** screen from the menu, the version of the cartridge's own OS and what happened.

## Controls

| Where | Button | Action |
|---|---|---|
| Start screen | Any button | Skip it at any moment. It also closes by itself after 30 seconds |
| Game list | **Up / Down** | Move |
| Game list | **Left / Right** | Previous or next page |
| Game list | **2** + **Left / Right** | Jump to the previous or next letter |
| Game list | **1** | Open the folder or game |
| Game list | **2** | Go up a folder |
| Game list | **Start** | Open the menu |
| Game screen | **1** | Play, with the cheats that are switched on |
| Game screen | **Down** | Cheats. **1** switches one on or off |
| Game screen | **Right** | Title screen and in-game picture |
| Game screen | **Left** | Save copies, if the game has a save file on the card |
| Game screen | **Start** | Add to or remove from favourites |
| Game screen | **2** | Go back |

The menu has Theme (12 colour sets), Language, Cartridge info, Recent, Favourites, Search, Collections (by genre, year and company, and most played), Random game, Store save, Music and About.

## Cheats

The list has **8,603 cheats**: 5,133 for Game Gear, 3,402 for Master System and 68 for SG-1000. The card maker recognises your games by their contents and picks the cheats that fit.

- **Almost none have been tried in play.** Invincibility in Galaga 2 (Europe) works in the emulator and on a real cartridge. If a game acts strangely, switch its cheats off first.
- A name that ends in ` ?` is less certain: it was made for another release, or had to go in a less certain place in the game.
- The game file on the SD card is never changed. The menu applies cheats while it loads the game into the cartridge.
- Up to 32 cheats per game. Add your own Game Genie and Action Replay codes in `my cheats.txt`.

[How the cheats and the card maker work](gamegear/README.md)

## Limits

- The more files there are in `SAVE`, the longer a game that saves takes to start. Games that can't save skip that search.
- At most 512 items per folder. Split a larger collection, for example into A-M and N-Z.
- 22 favourites and 8 recent games.
- The menu finds covers and cheats by file name. Make the card files again after you add or rename games.
- The cartridge can't open `.zip` files. The card maker unpacks the games in them for you.
- SG-1000 games use the closest colours that a Game Gear can show. On a real console, only one game has been checked.
- Settings, favourites and play counts are kept in a part of the save memory that Krikzz's OS v9 does not use. Whether every clone's OS leaves it alone is not known.

## Error messages

| Message | Meaning |
|---|---|
| `NO SD CARD` | No card was found. Switch off, reseat it and try again. |
| `USE FAT32` | The card has another format. Formatting erases it, so back it up first. |
| `READ ERROR` | The card could not be read. Check it on a PC or try another card. |
| `NOT SUPPORTED` | The cartridge has other save memory than the menu needs. Nothing was changed. |
| `LARGER THAN 1 MB` | The game does not fit in the cartridge. |
| `TOO FRAGMENTED` | The file is in too many pieces. Copy the games to a freshly formatted card. |
| `ERROR 32` or `35` | The cartridge's game memory could not be erased or written. |
| `ERROR 34` | The SD card could not be read while the game was loading. |
| `ERROR 37` | The game in the cartridge does not match the file, so it was not started. |
| `ERROR 38` | A save could not be written. |

After an `ERROR`, switch off and on. The cartridge's own menu should come back, or GGEDXDP if you installed the start at power-on. If the same game fails twice, stop and open an issue.

## For developers

- [`gearmenu`](gearmenu/README.md): the menu, in C and Z80 assembly. It needs [SDCC](https://sdcc.sourceforge.net) 4.6.0 and Python with `pillow`, `numpy` and `z80`.
- [`gamegear`](gamegear/README.md): the card maker, the cheat lists and the package for users.
- [`gamegear/emulator`](gamegear/emulator/README.md): Gearsystem with an EverDrive cartridge added.

```sh
cd gearmenu
make                                        # build/ggedxdp.gg
make test                                   # tests in a simulator, with made-up games
cd ..
python gamegear/tools/test_card.py          # tests of the PC tools
python gamegear/tools/package.py            # the ZIP for users; needs the emulator built first
python gamegear/tools/screenshots.py pics   # refresh the pictures on this page
```

The simulator and the emulator were written from notes about the hardware. They do not prove how a real cartridge behaves.

[Changelog](CHANGELOG.md)

## Credits

- **[Gear Menu](https://github.com/hudsonbrendon/gearmenu)**, the base of the menu: Hudson Brendon
- **Menu music:** [*Dash Uppercut*](gearmenu/song/Dash-Uppercut.md) by Claude, made for this project
- **Cheats and game details:** the [Libretro database](https://github.com/libretro/libretro-database), and Ridwan Hughes' [Action Replay list](gamegear/cheats/parcodes.txt)
- **Covers and pictures:** [libretro-thumbnails](https://github.com/libretro-thumbnails); the artwork belongs to its owners
- **Emulator:** [Gearsystem](https://github.com/drhelius/Gearsystem) by Ignacio Sánchez
- **Hardware notes:** [SMS Power!](https://www.smspower.org/Development/MasterEverdrive), Gear Menu and [ggflashcart](https://github.com/sveggeth/ggflashcart)
- **Retrogamer POA**, the original PC Engine mod behind TurboEverdriveXDP: Antonio & The Nobre ([project site](https://pcengine.antonioscartezzini.com.br/))
- **EverDrive** hardware and original OS: [Krikzz](https://krikzz.com)

## Licences

| Part | Licence |
|---|---|
| Menu (`gearmenu`) | [MIT](gearmenu/LICENSE) |
| PC tools (`gamegear`, except the parts below) | [MIT](LICENSE) |
| Cheats and game lists from Libretro (`gamegear/cheats/*.json`) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Emulator (`gamegear/emulator`) | [GNU GPL 3](gamegear/emulator/LICENSE); one [sound component](gamegear/emulator/THIRD_PARTY.md) does not allow commercial use |
| *Dash Uppercut* | Free to use with this menu, [with credit](gearmenu/song/Dash-Uppercut.md) |

No games and no part of Krikzz's OS are included.
