# Changelog

## GameGearEverdrive XDP — project started
- New repository, started from TurboEverdriveXDP v28 with its history.
- 0.10-dev, emulators only:
  - New start screen: a blue blur shoots across and leaves GGED, then shoots back and leaves XDP. Each pass has a whoosh, and a light runs over the letters as the music starts. Any button ends it at any moment. With the menu's Music setting off, it is silent.
  - New menu music: *Dash Uppercut*, in place of *Brightwork Junction*.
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
- The entries below are for the PC Engine firmware.

## EN v28 — longer startup screen, reported working on hardware
- The README and `make_card.py` explain that the console must be reset after an update.
- The startup screen stays for about 30 seconds instead of two, and says "Press any button".
- New `tools/test_splash.py`: the time limit, and that the button press does nothing on the next screen.

## EN v27 — one-command setup, louder music and RAM codes, reported working on hardware
- New `tools/make_card.py` prepares the firmware, cheats and covers for your own ROMs. Cheats are matched by ROM contents.
- `cheats/xdp-cheats.json` replaces `cheats/import-04.json`: 201 games, 360 cheats.
- `tools/run_tests.py` runs the self-contained tests one at a time and skips those that need the undistributed card image.
- The About and splash screens show the project address.
- Menu music is 6 dB louder with the same mix.
- The English button line at the top is centred.
- New `tools/ramhook.py` converts RAM codes into ROM patches that run from the game's own per-frame interrupt. Firmware and `CHEATS.DAT` format are unchanged.

## EN v26-dev — SELECT menu
- SELECT opens the menu from any folder; I or SELECT closes it and returns to the same folder and game. The top line shows it. I at the root still opens the menu, and SELECT on a game's screen still opens Cheats.
- Back after a jump from Favorites, Recent or Search goes to the game's parent folder with the cursor on the folder just left. It used to go straight to the SD root.
- Pad turbo switches no longer cause repeated presses: a turbo I or II counts as held.
- The menu and game screens wait for the button to be released before closing, so a longer press no longer reopens the menu or climbs an extra folder.
- New menu music: *Neon Last Call*.
- Documentation, screenshots and music preview updated.

## EN v25-dev — start folder and tidy card, reported working on hardware
- The browser opens the `Roms` folder once at startup if the card has one. Back still returns to the SD root and stays there. Without a `Roms` folder it starts at the root as before.
- `CHEATS.DAT` and `RGPOA.DAT` are looked up in the `XDP` folder first, then in the SD root. `TOS.PCE` stays in the root.
- Fixed Favorites and Recent for a game that is alone in its folder: the wrong folder was saved, so choosing it went to the SD root. Entries saved wrongly by older versions must be added again.
- `tools/artlink.py` adds filenames to the cover index for artwork already in the pack; `artwork/links.json` lists the 64 names used on the test card.

## EN v21-dev — fork development, not a hardware-validated release
- Reject the reserved OS-update filename in the on-cartridge cheat chooser. Added stock/mod flash command trace tests, a standalone passive mapper diagnostic and a staged hardware validation/recovery guide.
- English is the default on fresh and legacy cards, while Portuguese remains selectable and persistent. `RGPOA.DAT` byte 24: 0 (legacy default) or 1 = English, 2 = explicitly selected Portuguese.
- Game actions now offer SELECT to open a themed cheat chooser. The game name, original font/banner, existing menu palettes, visible `>` cursor and button footer are retained. The chooser also has Portuguese interface strings.
- Checked ROM byte replacement during game loading, selectable fixed-size IPS groups, standalone read-only `CHEATS.DAT` and a compatible legacy DAT extension. Up to four groups per game, one enabled per launch, 16 changed bytes per group.
- Imported Kyle's 154 IPS groups (125 source ROM names) into an external, editable JSON catalog; local ROM matching and SHA-256 binding tools build the card database, without adding game-specific data to firmware code.
- English project documentation, cheat installation guide and current emulator screenshots. Self-contained emulator tests cover clean loading, cheat selection, source-byte rejection, FAT fragmentation, no settings file, and language/theme behavior. Real hardware timing remains unverified.

## PT-BR v20 (upstream)
- **Menu music** plays from startup on all OS screens and stops before game loading.
- Menu > Music: On / Off is saved in `RGPOA.DAT` byte 26. On by default.

## PT-BR v19
- **Browser theme panel**: a theme can include a 96×128 image in `RGPOA.DAT`, shown instead of a cover when the selected item has none (folders, root, games without artwork). Retrochimp Games shows the administrator's WhatsApp QR code and group text, in Portuguese or English.
- Changing the theme with SELECT reloads the cover or panel.

## PT-BR v18.1 (`RGPOA.DAT` only)
- Retrochimp Games splash: description of the group for importing inexpensive Japanese games, with the administrator's WhatsApp QR code (both languages).

## PT-BR v18
- **Portuguese and English in the same OS**: new Language option in the root Menu (I). RUN switches immediately; the choice is saved in `RGPOA.DAT` byte 24 and restored at startup.
- English updates all screens, including original OS text, menu, game actions, lists, search, About, loading, help line and standard/theme splashes. Theme splash data gained an English version.
- Tests approximately eight times faster: emulator skips the OS frame-wait loop; the upstream suite takes about 40 seconds.

## PT-BR v17.1 (`RGPOA.DAT` only)
- Retrochimp Games splash: group created by Arnaldo, low-priced Japanese items and WhatsApp information.

## PT-BR v17
- **Fixes game loading, which was broken in v15 and v16**. The loading screen malfunctioned and the game did not start. The original OS date-reading routine is also part of the launch sequence; both versions had modified it. It was restored.
- Build date and time now reside in the OS itself (bank 12); About reads them there.

## PT-BR v16
- **Build date/time** fixed again: v15 read flash bank `$00`, which is not the OS on the cartridge either (it displayed 09.12.2176 06:26:38). This version embedded the date/time directly in the code, without reading flash.

## PT-BR v15
- **Game actions: Left/Right** moves to the previous/next game in the folder, updating cover, favorite, Load and Back.
- **Build date/time** corrected on the console: the stock OS read bytes from the area containing the cartridge firmware, displaying 31.07.2012. This version read them from the OS.
- Two-second splash.

## PT-BR v14
- **Per-theme splash**: each theme can have its own 256×224 PNG startup screen in `RGPOA.DAT`. Splash assets were included for nine themes, including Retrochimp Games and Maddrugamers; Original retains the default splash.
- At boot, the mod reads `RGPOA.DAT` early so saved theme colors, banner and splash appear from startup.
- **Theme-colored progress bar**, with animation during flash erase (previously shown only during programming).
- Parallel tests and screenshots (`tools/run_tests.py`); suite takes about two minutes.

## PT-BR v13.1 (`RGPOA.DAT` only)
- Reordered themes: Original, Retrochimp Games, Maddrugamers, then Retrogamer POA variants.

## PT-BR v13
- About: build date/time show when the firmware was built (previously 31.15.2235 because the original OS does not fill these bytes).
- Removed the About line explaining SELECT changes themes.

## PT-BR v12
- **Loading progress bar** fills as each 8 KB game bank is programmed into flash.
- Same `RGPOA.DAT` as v10/v11.

## PT-BR v11
- **Global search** (Menu > Search): on-screen keyboard, read-only scan of all card folders, up to 64 results; selecting one jumps to the game.
- Removed letter jumping (SELECT + direction). SELECT changes themes only.
- Same `RGPOA.DAT` as v10.

## PT-BR v10
- **Themes and banners in `RGPOA.DAT`**: each theme has colors and optional custom 256×16 PNG banner, up to 15 colors. Edit themes through `themes/themes.json` without reflashing.
- Ten release themes, all with custom banners except Original, including Retrochimp Games and Maddrugamers.
- Compatible with v8/v9 DAT files in both directions; when no theme table exists, use eight built-in themes.

## PT-BR v9
- **II on a game** opens the game screen (previously only RUN).
- **Letter jump**: SELECT + Right/Down (next), SELECT + Left/Up (previous).
- Theme changes on SELECT release to avoid conflict with letter jumping.
- 1.5-second splash.
- Banner, icons and palettes moved from bank 13 to bank 15 to free space.
- `RGPOA.DAT` remains v3; favorites, recents and theme retained.

## PT-BR v8
- **Menu** using I at root: Favorites, Recent and About.
- **Favorites and recent lists** (newest recent first); selecting a game enters its folder, moves the cursor and opens its action screen.
- Favorites and recents also store file cluster; new DAT v3 format requires replacing the old file.

## PT-BR v7
- **Game screen** when pressing RUN on a file: name, cover, Load, Add to/Remove favorite, Back.
- Favorites (56) and recent games (14) stored in `RGPOA.DAT`.
- `RGPOA.DAT` v2 format adds list sectors and requires replacing the file.
- `artpack.py --keep` generates a new DAT preserving theme and lists.

## PT-BR v6
- Two-second splash (previously three).

## PT-BR v5
- Dark outlines on button-help icons so they are visible on the light Paper theme.

## PT-BR v4
- Three-second splash (previously four).
- `RGPOA.DAT` covers the `GAMES_PCENGINE` collection and SuperGrafx `.sgx` games: 2,372 filenames with artwork.
- Build automatically downloads Krikzz's stock OS.

## PT-BR v3
- Game cover: 96×128 sprite panel loaded from `RGPOA.DAT` at the SD root.
- SELECT theme saved to DAT and restored on boot.
- Help uses I Back rather than I Info.

## PT-BR v2
- Startup splash.
- Retrogamer POA banner at the top of every screen.
- Button-icon help line.

## PT-BR v1
- Portuguese translation with accented font.
- Eight color themes with SELECT.
- Mod credits and version on About screen.
