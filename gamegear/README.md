# Game Gear work

The card maker and its lists of cheats and games. The menu itself is in [`gearmenu`](../gearmenu/README.md).

## Use it

The ZIP for users has three files to double-click and [plain steps](package/START%20HERE.txt). To run it from this folder instead, you need Python 3.9 or later and Pillow (`pip install pillow`). On Windows, type `py` instead of `python` if `python` is not found.

```sh
python gamegear/tools/make_card.py "path/to/your/SD card"
python gamegear/tools/copy_card.py "path/to/your/SD card"
```

`make_card.py` only reads the card. It makes a `My card <date>` folder with the menu's files and a report of every game. `copy_card.py` shows what it will add and replace, asks, backs up what it replaces, and never replaces a save.

Games inside `.zip` files are unpacked into the card files, because the cartridge cannot open a ZIP. Two unpacked games with one name get different names, because the menu knows a game by its file name.

Games are recognised by their contents, also with the other system's extension, so your file names do not matter. The menu finds a game's cheats and pictures by its file name, so make the card files again after renaming a game.

## Try it on a PC

```sh
python gamegear/tools/play_on_pc.py "path/to/your/games"
```

This starts the menu in [Gearsystem with an EverDrive cartridge added](emulator/README.md), a Windows program that comes in the ZIP. It reads the newest `My card` folder and your games, and keeps saves in `PC card`. It shows how the menu works. It does not prove how a real cartridge behaves.

## SG-1000 colours

A Game Gear can run SG-1000 games, but it has no colours of its own for their graphics, so they stay black until something sets them. The menu does that before the game starts. In this mode the Game Gear has [64 colours to choose from](https://www.smspower.org/Development/Palette), so they are close to an SG-1000's, not exact. Master System games that use the same graphics, such as F-16 Fighting Falcon, get exactly what a Master System shows. On a real console, only one SG-1000 game has been checked.

## Cheats

`cheats/cheats.json` has 8,603 different cheats: 5,133 for Game Gear, 3,402 for Master System and 68 for SG-1000. **Almost none have been tried in play.** Invincibility in Galaga 2 (Europe) worked in the emulator and on a real cartridge. The rest are untested. The menu holds 32 per game, with up to 8 codes in each.

- **Game Genie** codes change the ROM. One is used only if your ROM holds the byte that the code expects. A six-digit code has no expected byte, so it is used only in the first 16 KB of the release it was written for.
- **Action Replay** codes hold a value in RAM. The card maker looks for unused space in the game, and the menu puts a small routine there that runs from the game's own per-frame interrupt. If there is no room in the first 16 KB, it can use the second 16 KB of a game that never seems to switch it; those names also end in ` ?`. Some games have no such space or no such interrupt; the report says so.
- Cheats made for another release of the same game are included and marked. A Game Genie code can still be checked against your ROM. A RAM code cannot, so the menu shows ` ?` after its name.

Your own codes go in `my cheats.txt`, beside where you run the tool:

```ini
[Sonic The Hedgehog 2 (World)]
My cheat = 00C1-2309
Two codes = 3A4-D1F-2A2 + 00C1-2309
```

## Pictures

Covers, title screens and in-game pictures come from [libretro-thumbnails](https://github.com/libretro-thumbnails). They are downloaded to your PC when you run the card maker and are not stored here. A library of 1,870 games took 413 MB. A game without its own picture gets one from another release, and the report says so.

## Lists

The cheats and game details come from the [Libretro database](https://github.com/libretro/libretro-database) and stay under its [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) license. Another 63 Game Gear codes come from [Ridwan Hughes' Action Replay list](cheats/parcodes.txt), which may be distributed freely with its header. `tools/build_lists.py` rebuilds both files.

## Tests

```sh
python gamegear/tools/test_card.py
python gearmenu/tools/test_ramcodes.py gearmenu/build/gearmenu.gg gearmenu/build/ramtest
python gamegear/emulator/test/test_everdrive.py path/to/gearsystem
```

`python gamegear/tools/package.py` makes the ZIP for users. Build the menu and the [emulator](emulator/README.md) first.
