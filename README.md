# Altered Beast

A **BBC Master 128 port** of **Altered Beast** for the Commodore 64 (the C64 version written by Michael J Archer in 1989).

Beta work in progress by Rad Restoration - contact@radrestoration.com.

This playable, but the graphics need work - they are somewhat naive 8 colour conversions from the Commodore 64
graphics, but is released for purposes of feedback. 

<p align="center">
  <img src="screenshots/boss.png" alt="Boss" width="30%">
  <img src="screenshots/play1.png" alt="Level 1" width="30%">
  <img src="screenshots/play3.png" alt="Level 5" width="30%">
</p>

## Copyright and Ownership

Altered Beast is Sega's game. The C64 version was written by Michael J Archer (the upstream readme gives "Code started on 25th July 1989, last edit on 11th September 1989"); this port is built from his source, which he published at <https://github.com/milkeybabes/Altered-Beast>. The C64 source is not part of this repository: it is fetched (the build expects it in `upstream/`), and the release zip contains only the BBC disc built from it. The upstream repository has no licence file, so nothing is said here about the terms of the original.

The title tune is credited in the source to Martin Walker.

## Download

`make zip` builds the release zip (see Building). Published releases are on [GitHub Releases](https://github.com/radrestoration/AlteredBeast/releases).

### Controls

| | keyboard (either set) |
|---|---|
| left / right | Z / X, or the cursor keys |
| up (jump) / down (crouch) | `:` / `/`, or the cursor keys |
| fire (punch) | RETURN, or SPACE |
| name entry (high score) | letters, DELETE, RETURN |

## BBC Micro Port Notes

The game logic is the original's, translated to 6502 assembler for the BBC; the screen drawing, the loaders and the title are new. Some concessions:

 - Machine - a **BBC Master 128** is needed (shadow screen RAM and sideways RAM). No joystick: keyboard only.
 - Graphics - MODE 2 (160 x 200 playfield in 8 colours; the C64's 16 colours are mapped by hand) with the status panel below. All five levels, their second stages and the end monsters are in.
 - Sound - the title tune and the original's sound effects, converted from the SID's three voices to the BBC's SN76489 (square waves only: no pulse width or filter).
 - Loading - a double-sided disc: each level loads in two stages (the second brings the end monster) and the next level's loader follows by itself. The score, lives, balls and beast form are carried from level to level.
 - Title - the original's loading screen is not in the source, so the title is our own: a controls page, then the high score table (7 entries, name typed on the keyboard, kept until the machine is switched off).
 - Not in this version: the panel's face portraits are fixed pictures (the original animates them with hardware sprites), player 2, 1-pixel positioning of the actors, the wolf's flashing colour and double-width actors.

## Running the BBC version

With b-em (Master 128, double-sided 80-track disc): `make run-disc` (`make run` starts the level 1 disc, `build/AB-GAME.ssd`). On a real Master 128: write `AlteredBeast-BBC.dsd` to a disc and SHIFT+BREAK. Press RETURN at the title.

You need cc65 (`ca65`, `ld65`), Python 3 (with numpy) and rad-tools (the shared loader and disc image writer). Copy `tools.cfg.tmpl` to `tools.cfg` if cc65 is not on your path, and point `RAD_TOOLS` at the rad-tools folder if it is not beside the ports. Clone the C64 source into `upstream/`.

    make            the level 1 game disc: build/AB-GAME.ssd (the default target, also `make game`)
    make disc       the whole game: build/AB-GAME.dsd (about 15 minutes: the five levels build in parallel)
    make zip        the release zip
    make test       the headless checks (see `make help`)
    make help

`NOTES.md` describes how the port works.
