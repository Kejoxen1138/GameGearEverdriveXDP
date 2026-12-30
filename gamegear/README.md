# Game Gear work

There is no Game Gear menu here yet. This folder has the parts that do not need the console: a cheat list and the tool that matches it to your ROMs.

## Try it

You need Python 3.10 or later. On Windows, type `py` instead of `python` if `python` is not found.

```sh
python gamegear/tools/make_gg_card.py "path/to/your/Game Gear ROMs"
```

It makes a folder called `gg-card`. Open `report.txt` in it to see which cheats fit your ROMs and why others were left out. Your ROMs are only read. Do not copy the folder to an SD card yet, because no menu uses it.

## Cheat list

`cheats/gg-cheats.json` has 2,783 different Game Genie cheats for 295 games (356 releases). **None has been tried in play.**

- A cheat is used only if your ROM holds the byte its code expects. Six-digit codes have no expected byte, so they are used only in the first 16 KB of the release they were written for.
- Cheats written for another release of the same game are included when every code has an expected byte. The report marks them.
- RAM codes (Action Replay) are not included.

The codes come from the [Libretro database](https://github.com/libretro/libretro-database), and the list stays under its [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) license. `tools/import_libretro.py` rebuilds it.

## Tests

```sh
python gamegear/tools/test_gg_cheats.py
```
