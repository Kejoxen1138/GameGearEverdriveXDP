# Starting GGEDXDP at power-on

Status: works on one cartridge, the one described below. On 2027-01-01 Matt installed Krikzz's v9 and then our starter with **Update OS**, and
confirmed the start at power-on, a save kept over a power cycle, and Right+2 opening the spare v8. The installed file was `gearmenu.mso`,
SHA-256 `55c905a215abf09a08de9ef61017ea80aeb3071ee82bd87af617ef768ca0d20f`, loading the menu of release 1.0. No other cartridge has been
tried. A starter with any other checksum is untested. Guide for users: `docs/START-AT-POWER-ON.md` in the top level of the repository.

## How the cartridge starts

The system area of the cartridge's flash is separate from the 1 MB that holds the game:

| 16 KB pages | Content | Changed by "Update OS" |
|---|---|---|
| 0-1 | start program | no |
| 2-3 | spare menu, started by holding Right and 2 at power-on | no |
| 4-5 | the menu that normally starts (32 KB, a `.mso` file) | yes, erased and rewritten |

Sources: `boot_entry.s` of Krikzz's OS v6 (github.com/smspower/sms-everdrive-os) has the start program and the Right+2 test,
`bios_msed.s` of v9 has the update routine, and the README of github.com/sveggeth/ggflashcart reports Right+2 working on a Flash Gear
Pro. Clones may differ. The stock menu's Device Info
reads its "Asm date" from page 3, so a readable date there means the spare pages are not empty. Forum users report 1+2+Right, and one 1+2+Up (smspower.org/forums/18245).

The cartridge never looks for a system file on the card, unlike the Turbo EverDrive with `TOS.PCE`. Starting another menu at power-on
therefore means replacing pages 4-5. The cartridge's own **Update OS** does that, so this project needs no flash routine for it.

## What would be installed

`gearmenu.mso` (`make mso`), our own code, 32 KB. At power-on it puts the last game's save back on the card, copies `/ggedxdp.gg` into
the game area as if it were a game, and starts it. The full menu stays a file on the card, so later versions need only a new file there,
not another install.

A small built-in menu opens instead when START is held, when there is no card or no `ggedxdp.gg`, or when the last game left a save
that has no file on the card. In that last case starting anything would erase the save.

## Risks and the way back

- Power lost during the update (flat batteries, a loose cartridge) leaves pages 4-5 broken. So would a fault in our file.
- The way back is the spare menu: hold Right and 2 while switching on, choose an original `.mso` file, **Update OS**.
- If a cartridge has no working spare menu, there is no way back without soldering. Do not install on it.

## The first cartridge that was checked

Board V1.3, 30.08.2014, CPLD 3, on 2027-01-01. Its own menu is byte for byte Krikzz's `os-v8.mso`. The spare menu is the same v8, apart
from 52 bytes in an unused part with Krikzz's name, address and the date. The start program tests Right and 2 (`and 28h`, `cp 28h` on port
DCh) and then starts pages 2-3. `make test-rescue` installs, loses power at several points and recovers with that cartridge's own code.

With v8 in both places the two menus look the same on screen. Installing Krikzz's v9 first makes the spare one recognisable (Device
Info says 8 instead of 9) and proves the way back before anything of ours is installed.

## Before the first install

1. Right+2 at power-on opens a menu.
2. The cartridge check (`make check`: `ggcheck.gg` and `ggcheck.bin` in the root of the card, opened like a game) finds the spare menu.
   It only reads the flash, and does not touch the save memory. It saves the system area to `ggcheck.bin`.
3. That file, which then holds the cartridge's own start program, spare menu and update routine, goes through the install and the way
   back in the simulator.
4. The original menu is on the card as a `.mso` file, also taken from pages 4-5 of that copy.

`ggcheck.bin` contains Krikzz's OS after the check. Never publish it.

## Tests

`tools/test_boot.py` (power-on, saves, START held, missing file or card), `tools/test_check.py` (the check), `tools/test_os.py` (the small
menu) and `tools/test_install.py` (the install by the original's own update routine; needs the original `.mso` files in `ref/`, from
krikzz.com/pub/support/master-everdrive/v1/os-bin/). On 2027-01-01 the install from v8 and v9, and putting v9 back with v8, passed.

## Time from power-on (simulator, 1,048 files in SAVE, without the time the flash needs to erase)

| Step | Seconds |
|---|---|
| Start the card, find `ggedxdp.gg` | 1.2 |
| Put the last save back: search the SAVE folder | 0 (no game played), 1.4 (file near the start), 5.4 (game without a file) |
| Write 64 KB to the game area | 2.8 |
| Read it back to check | 0.9 |
| The menu's own start, until its first picture | 0.4 |

Those are the times of the first starter. On the real console the whole took about 14 seconds on 2027-01-01, about 9 of them a blank
white screen before the loading. The simulator's SD card answers at once, a real one doesn't. `ggslots.gg` (`make build/ggslots.gg`, read-only) measures the card on the console.

## The kept menu (starter 1.2-dev, menu 1.2-dev; simulator only so far)

The starter shows its logo before it touches the card. It keeps the menu in the last 64 KB of the game area, pages 60-63, which only
games over 960 KB erase. When the copy there is the file on the card, it jumps to page 60 and writes nothing. In the simulator that is
44 frames after power-on, against 271 when the copy has to be written first (without the time the flash needs to erase).

- `ggedxdp.gg` carries `GGR1` at 0x7FD0 when it can run from page 60. `crt0.s` sees 60, 61, 62 in the slots and sets `IO_BASE`; started any
  other way, the menu runs from page 0. An older menu without that mark is loaded to page 0 as before, with the save put back first.
- The last 32 bytes of page 63 hold the starter's own mark, written last and cleared first: `GGR1`, twelve bytes of the file's directory
  entry (cluster, date and time of change, size), its checksum from 0x7FFA, and a sum of one byte in 32 of the copy. Any difference means
  "write it again", so an interrupted write or a large game that erased the copy, whole or in part, is noticed.
- On this way the save memory is not touched at all. The last save stays there, with its record, and the full menu puts it on the card
  when the next game starts. Until then the card does not have the newest save.
- START held, no card or no file: the small menu, as before.

`tools/test_boot.py` and `tools/test_big.py` cover this, with power lost at several points, a 1 MB game and the older starter.
