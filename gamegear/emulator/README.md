# The EverDrive emulator

`gearsystem-everdrive.exe` is [Gearsystem](https://github.com/drhelius/Gearsystem) by Ignacio Sánchez with an EverDrive GG cartridge added, so that the menu can read a card, change saves and start games on a PC. It is a separate program under the GNU GPL version 3 (`LICENSE`); the menu and the card tools keep their own licence. Please do not report its problems to the Gearsystem project.

It copies the cartridge as the menu uses it: registers, 1 MB of game flash, two save pages, and an SDHC card in FAT32 made from ordinary folders. **It proves nothing about a real cartridge.** It was written from the same notes as the menu, so a mistake in those notes would be in both. It is also kinder than the hardware: the card and the flash are never busy, and nothing is ever unplugged or slow. No part of Krikzz's OS is in it; a reset simply puts the menu back.

## How it finds the card
A text file next to `ggedxdp.gg`, called `ggedxdp.card`, which `gamegear/tools/play_on_pc.py` makes:

```
changes=changes
memory=cartridge memory.bin
folder=C:\...\My card 2026-12-30 21.00.00\card files
folder=D:\
```

Folders are only read. When the console writes to a file, a copy goes to `changes`. Without a `.card` file the menu runs in its demo mode.

## Build it
From Gearsystem commit `5df4bb34d4ff665960cc7a824ec2de55c13089ee` and `SDL3-devel-3.4.22-mingw.tar.gz` from the SDL releases, on Linux with mingw-w64:

```
git -C gearsystem apply .../gearsystem.patch
cp Everdrive*.cpp Everdrive*.h gearsystem/src/
sh build_windows.sh gearsystem SDL3-3.4.22/x86_64-w64-mingw32 ../build/emulator
```

## Test
`python3 test/test_everdrive.py GEARSYSTEM_FOLDER` builds the emulator core without its window, makes five small games, and checks browsing, cheats, a Codemasters and a 1 MB game, Master System and SG-1000 mode, saves going back to the card, and that the card folders are never changed. It needs g++ and SDCC.
