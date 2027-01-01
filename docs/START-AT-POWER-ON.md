# Optional: start GGEDXDP when the console is switched on

Normally you open `ggedxdp.gg` from the cartridge's standard menu. With this optional firmware upgrade, the cartridge goes straight
to GGEDXDP.

**This replaces the cartridge's own menu in its memory. If it goes wrong and your cartridge has no working spare menu, the cartridge may
never start again.** You do this at your own risk. It has been tested on one cartridge only: a clone whose board is marked V1.3,
30.08.2014, with CPLD version 3 and OS version 8. Other cartridges may differ, also when they look the same. If any step below does not
give the result it describes, stop there. GGEDXDP works without this.

You need `ggcheck.gg`, `ggcheck.bin` and `ggstart.mso` from the folder `Optional - start at power-on` in the GGEDXDP download, and two versions of Krikzz's own menu, `os-v8.mso` and
`os-v9.mso`. Those two are not ours to share: get them from
[Krikzz's site](https://krikzz.com/pub/support/master-everdrive/v1/os-bin/). Put all five files and `ggedxdp.gg` in the top level of the
SD card, and keep a copy of your `SAVE` folder on the computer.

## 1. Check the cartridge

Open `ggcheck.gg` from the standard menu like a game and wait about 45 seconds. It only reads the cartridge's memory. Go on only if
**Own menu**, **Spare menu**, **Right+2** and **Saved to card** all say YES. "Same as own" may say NO.

Keep the `ggcheck.bin` that is now on the card. It holds a copy of your cartridge's original menus. They are Krikzz's, so do not publish it.

## 2. Prove the way back

Use fresh batteries or a mains adapter for every update, and never switch off or touch the cartridge while it runs.

1. In the standard menu, press 2 in the top level and open Device Info. Note the OS version.
2. If it says 8, highlight `os-v9.mso`. If it says 9, highlight `os-v8.mso`. Press 1, move down to **Update OS** and press 1. Wait until the
   menu comes back.
3. Switch off and on. Device Info shows the new version.
4. Switch off, hold **Right and 2**, and switch on while holding them. Device Info must now show a **different** version from step 3. That is the
   spare menu.

If both show the same version, the spare menu is not proven. If that is because the spare one happens to be the version you just
installed, install the other version and compare again. If they still never differ, stop.

## 3. Install the starter

Highlight `ggstart.mso`, press 1, move down to **Update OS** and press 1. Wait until the console restarts. A logo with a progress bar
appears, then GGEDXDP. Check that it also does so after switching off and on, and that Right and 2 still opens the spare menu.

From then on, a new version of GGEDXDP normally only needs a new `ggedxdp.gg` on the card.

- The starter keeps a copy of the menu in the cartridge. It is quickest when no game was loaded since the last start, and a little slower
  after a game. It takes longest the first time, after you put a new `ggedxdp.gg` on the card, and after a game larger than 960 KB.
- Your last save goes to the SD card when you start the next game, not at power-on. Until then it is only in the cartridge.
- Hold START while switching on for a small built-in menu. It also opens when the card or `ggedxdp.gg` is missing.

## Going back

Hold Right and 2 while switching on, highlight `os-v9.mso` or `os-v8.mso`, and choose **Update OS**.
