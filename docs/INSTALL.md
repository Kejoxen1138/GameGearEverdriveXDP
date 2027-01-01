# Install guide

> This menu has been tested on **one cartridge**, a clone whose board is marked V1.3, 30.08.2014 (CPLD version 3, OS version 8). On any other, use a spare SD card for the first time and follow [the first test](#first-test-on-a-cartridge).

GGEDXDP runs like a game. It does not replace the cartridge's own OS, so there is nothing to flash and nothing to undo in the cartridge. Only the optional [start at power-on](START-AT-POWER-ON.md) does, so leave that until the menu works well on your cartridge.

## Before you start

You need:

- an EverDrive GG-compatible clone cartridge that starts games from its own menu
- an SD card formatted as FAT32, with your own `.gg`, `.sms` or `.sg` games, or `.zip` files with those inside
- a Windows PC, an internet connection and about 500 MB of free space ([Mac and Linux](#mac-and-linux) work too)

**Save what is in the cartridge first.** The last game's save can still be in the cartridge and not on the card. Start another game once from the cartridge's own menu, so that the save is written to the card. Then switch off and copy the whole card to a folder on your PC.

## Windows

1. Download `GGEDXDP-<version>.zip` from [Releases](https://github.com/Kejoxen1138/GameGearEverdriveXDP/releases). Right-click it, choose **Extract All** and open the new folder. Do not run anything from inside the ZIP.
2. Put the SD card in the PC and double-click **1 Make my card**.
   - If Windows warns about a file from the internet, choose **More info**, then **Run anyway**.
   - If it needs Python, install it from the page that opens, then double-click **1 Make my card** again.
   - Choose the whole card, not a folder in it.

   Nothing on the card changes. The first run downloads the pictures, up to about 400 MB for a complete library. If you stop it, the next run goes on where it was.
3. Check the report that opens: the number of games, the covers, and **Things to look at**.
4. Optional: double-click **Try it on this PC** to use the menu with your own games in an emulator.
5. Double-click **2 Copy to SD card** and choose the same card. It shows what it will add and replace, and asks before it does anything. What it replaces is kept in `Card backups`.

The card then has:

```text
SD card/
  ggedxdp.gg       the menu
  GEARMENU/        covers, pictures, cheats and game details
  SAVE/            your saves
  your games, in any folders you like
```

## Mac and Linux

The emulator is only for Windows. Everything else needs Python 3.9 or later. In the extracted folder:

```sh
python3 -m pip install pillow
python3 app/gamegear/tools/make_card.py "/path/to/your/SD card"
python3 app/gamegear/tools/copy_card.py "/path/to/your/SD card"
```

## On the console

1. Switch on and open `ggedxdp.gg` from the cartridge's own menu.
2. A blue blur draws the logo. Press any button.
3. Choose a game with **1**. On its screen, **1** starts it and **Down** shows its cheats.

![Start screen](screenshots/start.png) ![Game list](screenshots/list.png) ![Game screen](screenshots/game.png)

To choose another game, switch off and on, and open `ggedxdp.gg` again.

When everything works, you can make the console [start GGEDXDP at power-on](START-AT-POWER-ON.md). That is an optional firmware upgrade with a real risk, so read the whole guide first.

## First test on a cartridge

Use a spare card with about five games: a small Game Gear game with a cheat, one that saves, a large one, a Master System game and an SG-1000 game. Use fresh batteries or a power adapter. Do the steps in this order.

1. Start a game from the cartridge's own menu. It must run.
2. Switch off and on. Open `ggedxdp.gg`. The start screen shows the version.
3. Press **Start**, choose **Cartridge info** and take a photo.
4. Browse the folders. There are no garbled letters, and the covers are on the right games.
5. Start the small game with no cheats on.
6. Switch off and on. The cartridge's own menu must be back.
7. Open `ggedxdp.gg`, start the game that saves, and save. Switch off and on, open `ggedxdp.gg` and start another game. Switch off and on again and go back to the first game. The save must be there.
8. Start the small game with a cheat on.
9. Start the large game.
10. Start the Master System game, first without cheats, then with one.
11. Start the SG-1000 game. It should have colours. A black picture is worth reporting, but no reason to stop.
12. Start a game from the cartridge's own menu again. It must still work.

**Stop** if step 1 fails, the menu says **NOT SUPPORTED**, a game ends in **ERROR** and a number, the same game fails twice, a save is lost, or the cartridge's own menu does not come back.

Please [open an issue](https://github.com/Kejoxen1138/GameGearEverdriveXDP/issues) with the photo of **Cartridge info**, the version of the cartridge's own OS, the last step that worked and a photo of anything that looked wrong.

![Cartridge info](screenshots/cartridge.png)

## Update or add games

Run **1 Make my card** and **2 Copy to SD card** again after you add or rename games, because the menu finds covers and cheats by file name. For a new version of the menu, extract the new ZIP and do the same, also if you use the start at power-on. Copy `my cheats.txt` over from the old folder if you added codes. Your settings and favourites are kept in the cartridge.

## Remove it

If you installed the optional start at power-on, [put the original menu back](START-AT-POWER-ON.md#going-back) first.

Delete `ggedxdp.gg` and the `GEARMENU` folder from the card. Keep `SAVE`, which holds your saves. The menu's settings, favourites and play counts stay in a part of the save memory that Krikzz's OS v9 does not use.

## Something is wrong

See [Error messages](../README.md#error-messages). For a problem with the PC tools, open an issue with a picture of the window and the file `report.txt` from the `My card` folder. The report has the names of your game files, but not the games.
