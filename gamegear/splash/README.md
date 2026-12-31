# Splash mock-up

Animations for a new start screen. They are mock-ups: neither is in the menu yet.

- `blur.py`: mock-up 2, the present white start screen, where a blue blur leaves the logo. This is the one in use.
- `anim.py` (with `art.py` and `runner.py`): mock-up 1 with a cheetah, turned down.

`python3 blur.py` (or `anim.py`) draws every frame from 8x8 tiles, two 16-colour palettes and sprites, and prints how much video memory and copying it needs.
`python3 snd.py` then adds the sound and writes `splash.mp4`. Both need a built menu in `gearmenu/build`, and write to the current folder.
