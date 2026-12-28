# Hardware validation plan — Turbo Flashmaster v1 / Turbo EverDrive v1

The target is the ED V1 Turbo Flashmaster, reporting OS 4 / firmware 1.
The fork replaces the menu OS, not the FPGA configuration. An OS update is
persistent; removing the SD card does not roll it back.

## What the stock loader does

The stock OS4 disassembly compares the FAT short filename against
`TOS     PCE` at $A96A. The OS-update and game-load paths diverge at bank 6,
$8120 and $8132 respectively. The former stages the update in flash and
copies it into the resident OS area. The ordinary game loader programs the
game area, configures the mapper and transfers execution to the game's
reset vector ($FE61 contains the RAM-copied stock launch routine). The
same bank numbers can refer to different physical flash locations after
mapper changes.

Do not simply rename the experimental OS to another .PCE name and run it
on real hardware: the menu OS expects the cartridge register overlay and
can issue flash commands if those registers are accessible. The emulator
does not model the post-launch cartridge mapping.

## Stage 1: emulator tests (no physical cartridge required)

```sh
python tools/build.py
python tools/test_cheats.py -v
python tools/test_flash_paths.py -v
python tools/test_probe.py -v
```

The self-contained flash-path tests compare the same 128 KiB update image
under stock and development resident OSes. The tested update produced
688,175 identical flash-bus writes and identical mapper-register sequences.
When renamed PREVIEW.PCE, the same payload followed the ordinary game path
instead. The runtime chooser also refuses TOS.PCE even if someone manually
inserts a prohibited entry into the external database. These are command
trace comparisons, not proof of actual successful programming or power-loss
recovery. Shared flash routines have different execution timing in the mod.

## Stage 2: passive mapper diagnostic (stock OS stays installed)

A standalone 16 KiB test HuCard can be built without the stock OS or any
game ROMs:

```sh
python tools/build_probe.py
```

1. Back up the SD card. Use a spare compatible SD card and stable, known-good
   console power. Do not copy any OS-update file to this test card.
2. Copy the generated `out/PROBE.PCE` onto it as an ordinary game. Keep
   that name; **never rename the diagnostic TOS.PCE**.
3. On the existing OS4, load PROBE.PCE exactly as a small game. The stock
   menu will perform its usual game-area flash programming. Do not interrupt
   power during loading. The diagnostic itself makes no flash, SD, or
   cartridge-register writes.
4. Photograph the screen showing the two hex bytes at $E004 and $E007.
   Press the cartridge reset button or power-cycle only once the diagnostic
   screen is visible to return to the original menu.

Interpretation:
- A5 / 5A: probe ROM bytes are visible at the two test addresses in game
  mode. There is no evidence of the menu register overlay at these addresses.
- Other values: a register overlay or other mapping may be exposed. This
  is **not** evidence that SPI/SD access is available or safe.
- No screen: stop; do not try the actual modified OS. Reset and verify the
  original menu still loads a known-good game.

The probe checks only two passive reads, not a mapper switch, SPI transaction,
or SD operation. Both displayed outcomes pass the simplified software model.
It has not yet been tested on the physical clone.

## Stage 3: recovery before installing an OS build

Photograph both sides of the cartridge PCB (power disconnected). Identify
the exact board revision, flash chip(s), programmable-logic device, programming
pads/connectors and their voltages from the markings and documentation. Do
not assume an original Krikzz recovery procedure applies to this clone.

A known-good OS file and SD backup are useful only if the cartridge can still
enter its updater. If the resident menu no longer boots, a working external
read/program/verify procedure for the specific flash device may be required.
A full verified readback of its original contents before writing would be
preferable; don't change the FPGA configuration. Without board-specific
recovery capability, a failed OS update may be unrecoverable at home.

## Stage 4: controlled hardware update, only after recovery is established

Prefer a spare identical cartridge. Validate boot, normal game load, settings
and reset first; then use a synthetic ROM plus one known-byte patch and verify
clean vs patched launches. Progress to small real games of known revisions,
then larger ROMs and fragmented databases. Test on reliable power and never
deliberately interrupt OS programming. The initial development build should
not be used on an irreplaceable working cartridge.

An alternative is a standalone preview shell with no SD/flash access, running
as an ordinary HuCard. That can validate the actual display and controls
without installing a menu OS, but cannot demonstrate cheat loading or SD
access. Whether a fuller game-mode test harness is viable depends on the
passive probe and board-specific mapper behaviour.

No experimental TOS.PCE is released by this testing branch.
