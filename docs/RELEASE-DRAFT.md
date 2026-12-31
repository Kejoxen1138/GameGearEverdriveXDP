# Release draft

Not published. `main` and the release wait until the first test on a real cartridge has passed. Delete this file when the release is out.

## After the test

1. Write down the cartridge, its OS version, CPLD and STATUS, and which of the 12 steps passed.
2. If something needs a fix, make a new test version and repeat the steps it affects.
3. Set the version to `1.0` in `gearmenu/src/menu.h`, `gamegear/tools/make_card.py` and the two texts in `gamegear/package`. Build, run all tests and refresh the screenshots.
4. Change every "not run on a real cartridge" text to what was really tested: `README.md` (status), `docs/INSTALL.md` (top), `CHANGELOG.md`, `gearmenu/README.md`, `gamegear/README.md` (SG-1000 colours), `gamegear/package/START HERE.txt` (title and top) and `FIRST TEST ON THE CARTRIDGE.txt`.
5. Try the final ZIP on the console once more: open the menu, start a game, switch off and on.
6. Merge to `main`, make the repository public, and publish `v1.0` with `GGEDXDP-1.0.zip` and the notes below.

## Before making the repository public

- Only the branches that should be seen are left. `gg-cheats-dev`, `gg-splash-dev` and `claude/project-thread-doodnf` (an old copy of the Lynx menu, which has its own repository) are not needed.
- Issues are switched on, because the guide asks testers to open one.

## Release notes

Title: **GGEDXDP 1.0: a game menu for EverDrive GG clones**

> The first release of GameGearEverdrive XDP, a game menu for EverDrive GG-compatible clone cartridges on the Game Gear.
>
> **Tested on:** [cartridge, OS version, CPLD: fill in after the test]. Other cartridges are untested.
>
> **What it does**
> - Covers in the game list, and title and in-game pictures for Game Gear, Master System and SG-1000 games
> - 8,603 cheats, matched to your own games by their contents. Up to 32 per game, Game Genie and Action Replay, and you can add your own
> - Search, favourites, recent games, collections by genre, year and company, and a random game
> - Saves go back to the SD card, with extra copies if you want them
> - An animated start screen and its own menu music, *Dash Uppercut*
> - PC tools that make everything for your card, show what they will change and back up what they replace
> - An emulated cartridge, to try it on a Windows PC first
>
> **It does not replace the cartridge's OS.** It runs like a game. Switch off and on, and the cartridge's own menu is back.
>
> **Install:** back up your SD card, download `GGEDXDP-1.0.zip` below, extract it and follow `START HERE.txt` or the [install guide](https://github.com/Kejoxen1138/GameGearEverdriveXDP/blob/main/docs/INSTALL.md).
>
> **Good to know**
> - Almost no cheats have been tried in play. If a game acts strangely, switch its cheats off first.
> - The menu stops with NOT SUPPORTED, before saving anything, on a cartridge with other save memory than it needs.
> - Windows may warn about the emulator, because it is not signed. Its source changes and checksum are in the ZIP. You don't need it to use the menu.
> - No games and no part of Krikzz's OS are included.
>
> Based on Gear Menu by Hudson Brendon. Thanks to the Libretro database, Ridwan Hughes, libretro-thumbnails, Gearsystem by Ignacio Sánchez, SMS Power!, Retrogamer POA and Krikzz.
