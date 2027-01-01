# GGEDXDP menu

This folder is [Gear Menu](https://github.com/hudsonbrendon/gearmenu) 0.5 by **Hudson Brendon** (MIT, see [LICENSE](LICENSE)), changed for GameGearEverdrive XDP:

- English on first start, with the GGEDXDP name and logo.
- **Cartridge info** in the menu shows the CPLD version, status byte and SD card type, for reports from testers.
- It stops before saving anything if the cartridge does not have the two save-memory pages it needs.
- Up to 32 cheats per game instead of 16, and **Action Replay** codes, held in RAM by a small routine placed in unused space in the game. A cheat that does not fit is skipped as a whole, and the menu says so before loading.
- Cheats and pictures belong to the full file name, so a `.gg` and a `.sms` with the same name no longer mix.
- Its own menu music, *Dash Uppercut* by Claude (`song/`). `tools/song.py` converts the VGM; the menu plays the same sound chip writes, on up to four voices. The button beeps and their Sound setting are gone.
- Its own start screen, made by `tools/splash.py`: a blur that crosses twice and leaves the logo.
- The intro was removed. The file is 64 KB instead of 128 KB, so the stock menu has less to load.

It has been tested on one real cartridge, a clone whose board is marked V1.3, 30.08.2014 (CPLD version 3, OS version 8). `make` builds `build/ggedxdp.gg`. It runs like a game and does not replace the cartridge's OS. The 32 KB `gearmenu.mso` variant does replace it: do not install that one.

Do not run `tools/cartao.py` on a card you care about: by default it moves other versions of your games off the card. Use the [card maker](../gamegear/README.md) instead. Cheat files made for 0.1-dev or by Gear Menu's own tool do not work with this version.

Gear Menu's own README is in [GEAR-MENU.md](GEAR-MENU.md). It also explains the simulator and the tests in `tools/`.
