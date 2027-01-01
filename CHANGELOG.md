# Changelog

## 1.2

The first public release. Tested on one cartridge: a clone whose board is marked V1.3, 30.08.2014 (CPLD version 3, OS version 8).

- The optional [start at power-on](docs/START-AT-POWER-ON.md) is faster. The starter keeps the menu in the cartridge instead of reading it from the card each time, and no longer searches `SAVE` at power-on. The first starter took about 14 seconds on the console. The new one has not been timed there. In the simulator it is ready in 1 to 2 seconds, or about 6 the first time, without the time the cartridge needs to erase its memory.
- The last game's save now goes to the SD card when the next game starts, not at power-on.
- Games start sooner: the last game's save and the new game's are found in one search of the `SAVE` folder.
- Games that can't save start at once: the card tool marks them, and the menu no longer looks for their saves. In the simulator, with 1,054 files in `SAVE`, the wait before loading went from 10 seconds to less than 1.
- The card tool adds an empty save file only for games that save, or may save. Before, it added one for most games, and a full `SAVE` folder slows the menu down.
- Fixed: a game with an accent or another special letter in its file name did not find its save.

## 1.1

Never published.

- Games start sooner, above all when the `SAVE` folder holds hundreds of files. With 1,054 saves, the slowest start took 28 seconds in the simulator with 1.0 and takes 13 now. With one save it takes 8.
- Optional: the cartridge can [start GGEDXDP at power-on](docs/START-AT-POWER-ON.md), with a small starter in place of its own menu. A check that only reads the cartridge comes first. Tested on one cartridge.

## 1.0

Never published. The menu is the same as 0.10-dev, apart from the version number.

- 0.10-dev passed all 12 steps of the cartridge test on a Game Gear, with a clone whose board is marked V1.3, 30.08.2014 (CPLD version 3, OS version 8): starting games, saves, a cheat, a 1 MB game, Master System and SG-1000 games, and going back to the cartridge's own menu. Other cartridges are untested.
- The guides now say what was tested.

## Test versions

Of these, only 0.10-dev has run on a real cartridge.

- 0.10-dev, emulators and one real cartridge:
  - New start screen: a blue blur shoots across and leaves GGED, then shoots back and leaves XDP. Each pass has a whoosh, and a light runs over the letters as the music starts. Any button ends it at any moment. With the menu's Music setting off, it is silent.
  - New menu music: *Dash Uppercut*, in place of *Brightwork Junction*.
  - A new README and install guide with screenshots. The PC Engine files that came with the starting copy are gone.
- 0.9-dev, the first build meant for a real cartridge, so far emulators only:
  - New menu music: *Brightwork Junction*, in place of *Lanterns at the Depot*.
  - Instructions for a careful first test on a cartridge, `FIRST TEST ON THE CARTRIDGE.txt`.
  - The message when a game fails to load says "ERROR", in English.
- 0.8-dev, emulators only:
  - SG-1000 games have better colours. A Game Gear has none of its own for them, so the menu sets them. They are now close to the real ones, and all 15 are different; before, two pairs were the same.
  - Master System games that use the same old graphics, such as F-16 Fighting Falcon and Loretta no Shouzou, get the colours of a Master System.
  - The emulator shows the colours that the menu sets, instead of its own fixed ones.
- 0.7-dev, emulators only:
  - The card maker leaves out zipped files that are named only with a number and are copies of another game in the library, also when they are filled up to a larger size.
- 0.6-dev, emulators only. Fixes from a test with a real library of 881 games:
  - Games saved under the other system's extension are recognised, such as Game Gear games named `.sms`.
  - Unpacked games with the same name, such as `1.sms`, get different names, so they keep their cheats and their own saves. Before, only the first of them was unpacked when their `.zip` files were in one folder.
  - Running the card maker again on a card that already has the unpacked games no longer unpacks them a second time. The copy step never replaces a game that is already on the card.
  - The start screen stays for 30 seconds and says "Press any button", like the Turbo EverDrive firmware. Any button closes it, and that press does nothing on the next screen.
  - First cheat tried in play: Invincibility in Galaga 2 (Europe) worked in the emulator.
  - The report shows one line for each kind of problem, with the list behind it.
  - RAM codes for more games: the routine can also go in the second bank, if the game never seems to switch it. Those cheats show ` ?`.
  - The PC tools and the emulator's card cope with Windows paths longer than 260 letters.
  - The emulator's build can be repeated byte for byte, and its checksum is included.
- 0.5-dev, emulators only:
  - The menu's demo mode shows real cheat names, and cheats can be switched on and off there.
  - Try it on a PC: Gearsystem with an EverDrive GG cartridge added. It browses your own card folder, applies cheats, starts games and keeps saves. It does not prove how a real cartridge behaves.
  - The card maker reads games inside `.zip` files and unpacks them into the card files.
- 0.4-dev, simulator only:
  - New menu music: *Lanterns at the Depot*, in place of *Toward the Unknown*.
  - The button beeps and the Sound setting are gone, so menu music can use all four voices.
  - Music can have an intro that plays once before the loop.
- 0.3-dev, simulator only:
  - New menu music: *Toward the Unknown*.
  - 63 more Game Gear cheats, from Ridwan Hughes' Action Replay list: 8,603 in all.
- 0.2-dev, simulator only:
  - Card maker for Windows: two files to double-click, a report of every game, and a copy step that backs up what it replaces and never replaces a save.
  - Artwork: covers, title screens and in-game pictures for Game Gear, Master System and SG-1000, downloaded to your PC.
  - 8,540 cheats for the three systems, up from 2,783 for Game Gear. Action Replay (RAM) codes now work in the menu, with up to 32 cheats per game.
  - Your own codes in `my cheats.txt`.
  - `cheats.gmc` has a new layout, so make the card files again. Cheats switched on in 0.1-dev are forgotten once.
- 0.1-dev: Game Gear menu based on Gear Menu 0.5, in English, with cartridge info and a save-memory check. Simulator only.

The repository started from TurboEverdriveXDP v28. Its history before that is in the [TurboEverdriveXDP changelog](https://github.com/Kejoxen1138/TurboEverdriveXDP/blob/main/CHANGELOG.md).
