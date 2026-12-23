# Altered Beast (C64) -> BBC Master port

Upstream source (Michael J Archer, PDS assembler): https://github.com/milkeybabes/Altered-Beast, cloned read-only into `upstream/`.
Chosen over Alien 3 (parked, `../alien3/NOTES.md`): see `COMPARE-alien3.md`. Not under git. Sega owns Altered Beast and upstream has no
licence file (the user intends to talk to Archer).

Level 1 is playable from `build/AB-GAME.ssd` (`make game`, `./run-bbc.sh`, b-em model 10). The user tests in b-em; never start an emulator unasked.

## Layout of the project
| | |
|---|---|
| `bbc/low.s` | start-up, main loop, equates, variables; includes `scroll.s`, `plot.s`, `actors.s`, `panel.s` |
| `bbc/hal_game.s`, `hal_tick.s` | input and stubs; the C64 raster IRQ reduced to its game-logic effects (`hal_sim.s`: for `make equiv`) |
| (rad-tools) `bbc/loader.s` | the !BOOT / level loader at $2D00 with the LZ4 unpacker, shared with the other BBC ports; `tools/make_game_disc.py` and `make_disc.py` give it its step lists (rad-tools `bbc/disc.py` assembles it) |
| `tools/build_logic.py`, `build_bbc_logic.py` | translate the C64 game with `~/retro/tools/pds2ca65`, build the BBC logic (all patches are here) |
| `tools/build_bbc.py`, `bbc_data.py`, `level.py`, `ab_frames.py` | build binaries; level data, sprite frames, sideways-RAM bank images |
| `tools/make_game_disc.py`, `make_disc.py` | the discs (descriptions: files, sides, loader steps); `disc.py`, `disctest.py`, `dfs.py`, `lz4pack.py` are stand-ins for rad-tools' modules |
| `tools/bbc_sim.py`, `beam_check.py`, `boot_test.py`, `bbc_profile.py`, `equiv_test.py`, `logic_sim.py`, `sim6502.py` | headless tests |

`make help` lists the targets; `make test` = sim + beam + boot-test.

## Controls
`Z` left, `X` right, `:` up, `/` down, RETURN fire; the cursor keys and SPACE work too (`bbc/hal_game.s`, JOYGET).

## Decisions
- MODE 130 (shadow MODE 2, 160 px wide), hand-tuned C64 -> BBC colour mapping (`level.C2B`). Master only (shadow + sideways RAM).
- Playfield 80 byte columns x 20 char rows (160 x 160, the C64's own resolution), status panel rows 20-24; CRTC R6=25, R7=31, interlace off.
- The original game logic is translated, not rewritten.

## Memory
- LOW $0E00-$2BFF: renderer and main loop (visible always). Buffers $2C00 PANCHB, $2D00 PANCOB, $2E00 SHCH, $2F00 SHCO (the loader at $2D00 is
  only used before the game starts).
- MID $3000-$7FFF: translated logic (main RAM, visible while ACCCON.X = 0). Screen in shadow RAM at the same addresses (X = 1): the panel at
  $3000-$3C7F, the 16 KB scroll ring at $4000-$7FFF (2026-12-23, the CRTC split).
- Banks 4-7 at $8000, identical tables then frames: CH $8000, BLKT $9000, MAP $9400 (56 x 5 = 280 bytes), MIRT $9600, frames $9700;
  bank 7's $B000-$BC7F, once the panel image, is free since the CRTC split.
- 2026-12-11: LOW has about 1.2 KB free (ends $2704, limit $2C00). MANTAB, ENTAB, PALTAB are at $BC80 in bank 7 (segment TAB7, 40 bytes
  left); the title screen code is at $BE00 in bank 6 (segment TITLE; restart pages it in; bank 6 frames must end below $BE00). build_bbc.py
  patches both into the bank images, so nothing may run bbc_data.build() after build_bbc.main(). MID has about 540 bytes free.
- Logic variables $0400+ (colour/screen stores relocated to $0500/$0580), renderer BSS $0600, tbuf in it. ZP: logic $20-$41, renderer $60+.

## How the renderer works
- Scroll: one byte column (2 px) per 4 scroll ticks, i.e. every 12 frames. The CRTC cannot step finer, so the C64's 1 hires px per 3 frames
  looks stepped; smoother would need a software pixel shift (too slow) or a faster game.
- The row pitch is exactly the window width, so the new right column is, in the frame still displayed, the left column of the row below. It is built
  in `tbuf`; after `wait_win` (beam below the panel) `step_commit` sets the start address and copies the column in.
- Beam position: user VIA timer 1, free running, latch 19966 (period = latch + 2 = 19968 us = 312 lines), started at a vsync, re-synced every 16
  steps. Needs interlace off (R8=0), else a field is 20000 us.
- CRTC split (bbc/split.s, 2026-12-23): the field is two CRTC frames. Part A, lines 0-159, is the playfield from the ring (R4=19, R6=20,
  R7=127); part B, lines 160-311, is the panel from $3000 then blank, vsync at line 248 as before (R4=18, R6=5, R7=11). User VIA timer 2
  (one shot) interrupts at about line 6 and line 164, each time timed from timer 1's count, so there is no drift; the deadlines are lines 40
  and 200. The handler is at $0790 (copied from LOW by `split_on`), so it keeps running through a stage change. The panel no longer moves:
  `panel_cell` draws straight to $3000 (`panel_sync`, every 4th picture), and the old per-step panel copy (`panel_blit`, about 5 ms a step)
  is gone. Drawing holds off the OS's interrupts by masking the system VIA (`OS_HOLD` / `OS_RELEASE`) instead of `sei`, so the split's
  interrupt is only ever delayed by the OS's own handler or a few short `sei` sections (69 cycles at most in the model).
- Actors: `actors_boxes` notes every changed box, `actors_draw` rebuilds each affected cell completely (background + all actors covering it, back to
  front; two or more are put together in `cbuf`) and writes it once, so overlapping characters do not blink. x in 2 px steps.
- Ground lock: the scroll moves actors 1 px per 2 ticks, the screen 2 px per 4; `SCRXOFF` (hal_tick) counts what the screen does not show yet and
  the actor is drawn at X + SCRXOFF, so it does not slide against the ground (`tools/glue_check.py`). Left-facing man frames are the
  right-facing data mirrored while drawing (bank byte bit 7, MIRT swaps the pixels of a byte).
- Logic runs from the 50 Hz clock (up to 11 logic frames per picture); about 31 pictures/s and 49 logic frames/s in the model.

## Facts about the original
- PDS dialect: see `~/retro/tools/pds2ca65`. Old PDS files: CR line ends, NUL padding, binary header.
- Hardware code: X0 (definitions), X1 (multiplexer), X2 (scroll/control); logic: X3-X5, ENEMY*, LEVEL*.
- Map 5 tiles high, 56/63/63/60/63 wide; tile 4x4 chars. Actors are 2 columns x 3 sprites (24 x 63), bands at Y, Y+21, Y+42; window line = Y-50.
- The multiplexer changes sprite POINTERS part-way down a band (raster Y+18, +34, +51), so lower rows show the next sprite and the last band is
  cut off by a blank pointer: `ab_frames.CUTS = (18, 13, 9)` (seam rows inferred from IRQ timing, could be one out).
- Level code reads and writes the C64 character screen (graves, snakes).  The BBC build keeps a copy in bank 7 (chars $9C00, colour $9800, one screen;
  `hal_tick.s` screen_init / screen_shift / screen_right), with the level's .COL/.BLK/.MAP at $A000/$A100/$A500; screen and colour tables are
  retargeted and the original's hidden-second-screen grave unplot is patched out (`build_bbc_logic.py`).  `make equiv`: 3000 frames identical to the
  C64 program.  Bank 7 is the one paged while the logic runs.
- Colour RAM at $D800 overlaps zombie sprites in a flat simulation: read sprites from the pristine image (`ab_frames.pristine`).

## Testing
- `bbc_sim.py`: every picture pixel-exact against an independent one (only the first, taken during start-up, differs). Knobs: `KEYS`, `PUNCH`,
  `POKEX` (screen edges), `OVERLAP` (man on top of enemies), `DUMPDIR` (PNGs of failures), `TX0` (start further along the map), `RS0` (start the ring part-way round; 20416 wraps
  after 8 steps). A 10 s run only covers about 40 scroll steps: use TX0/RS0 for the far map and the ring wrap.
- `beam_check.py`: scroll-step writes land between the old and new frame's scans. It assumes the timer and frame are as intended, so it cannot find
  set-up errors (the timer period and interlace bugs got past it).
- `make equiv`: BBC logic = C64 program frame by frame (3000 frames).

## State and open items
- Title screen (`bbc/title.s`, OS text in MODE 130 before the CRTC is set up): controls, RETURN/SPACE to start; after game over it says so and waits.
- Grave colours are remapped (`bbc_data.GRAVE_COLOURS`): the straight mapping was nearly all white.
- Graves are in and drawn: `graves_draw` (scroll.s) redraws cells whose character changed (SCRS vs SHOWN), and `plot_column` substitutes the grave
  glyph wherever SCRS differs from SCRM (map), so stones stay behind actors and survive restores.  Glyphs: `bbc_data.GRAVE_CHARS` (bank 7, GIDX).
- Fixed: BLANKING (invulnerability after losing a life) never counted down on the BBC (it was done by the C64 multiplexer).
- Game over: after the last life, 90 pictures later `low.s` goes back to the title screen (`restart`), which zeroes nothing until RETURN; then the
  logic's variables are zeroed and a new game starts.  No high-score
  table (`CHECKPLAYER` answers 'no'; it used to fall into name entry and hang). `DIE=1 tools/bbc_sim.py` tests it.
- Fixed: black/white stripes under the fist and beside enemies. The disc stripped trailing zero bytes of each bank (a frame's transparent lines), leaving old
  memory to show through. Whole banks are loaded now, and `boot_test` starts from junk-filled memory and compares every byte.
- The wolf (white sprite) has its light grey drawn red, or it is a shapeless white blob (`bbc_data.enemy_logical`).
- Awaiting the user's b-em check of: HUD tearing and the bottom-left glitch (interlace fix), the map corruption fix.
- Frames converted: those level 1 uses in random play, as the man and as the beast (frames never reached are blank).
- Not done (2026-12-12): the panel's face sprite, player 2, double-width actors, 1 px actor positioning, the wolf's flashing colour.  (Beast forms of levels 2-3 checked 2026-12-12: BEAST=1 picture check passes.)
- Not verified on real hardware.

## Intro tune (stand-alone test, 2026-12-10)
`make music` -> build/AB-MUSIC.ssd; `make music-test`; `make run-music`. Not part of the game disc yet.
- Source: upstream/INTRO/MUSIC.DAT (player + data, $E000; TRACKINIT $E000, INTMUSIC $E05A, FADER $E059). The intro
  credits the music to Martin Walker (rights not checked). In play the C64 game has effects only (GAME/MUSIC.DAT at $0200,
  INITSFX $0442, INTSFX $0478, channels $0400/$0407/$040E) - not ported yet.
- tools/music_build.py relocates the binary to $8000 (bank 4 in the test) by tracing which bytes become addresses; SID
  writes -> shadow $0900, zp $FE/$FF -> $70/$71, control register writes -> hook at $9800 (gate off/on inside one frame
  must retrigger: 1615 times in the tune). Verified identical to the original for 13451 frames (loops to 2698) + fade.
- rad-tools c64-on-bbc/hal/sidsn.s (model c64-on-bbc/sidsn.py, stand-in tools/sidsn.py; was bbc/sidsn.s), from the PETSCII Robots port: SID registers -> SN76489. About 2,900 cycles a frame.
- By ear, open: voice 3 (bass) is mostly under the SN's 122 Hz and is folded up an octave or more; voices 2 and 3 share
  the one noise channel; no pulse width or SID filter.

## Title music and grave explosions (2026-12-10)
- Title screen is shadow MODE 5 (133). The disc file TUNE (player + hooks + converter, bbc/tune.s) is read with
  OSFIND/OSBGET into shadow $3000-$4D8A each time the title appears and called with ACCCON.X=1 (entries $480C/$480F/$4812).
  Sideways RAM is short (about 2 KB free in bank 6), hence not resident.
- Grave explosions step every 3rd logic frame; pictures could not keep up (6 steps lost in 6 explosions). EXPOK gate
  (patched into CANUPD, set by the main loop after each picture) holds a step until the last one was drawn.
- Grave palette (0,4,0,7): black/white dither with blue, against the cyan/blue background.
- Open: DFS reload of TUNE after a game over is untested outside the model (which stubs the file calls).
- Run checks in a copy of the project if the user may be building: two builds share build/.

## Speed (2026-12-11)
- graves_draw searched 546 cells on every picture (43% of the working time). The level code's screen writes now go through PUTSCREEN
  (hal_tick.s, patched in by build_bbc_logic.py), which sets GRDIRTY; screen_shift sets it too (hidden column 39 comes into view).
- `make profile` (RIGHT held, 20 s): working 52% -> 30%; work per picture, median 7.1 -> 2.2 ms, 9 in 10 under 25.6 -> 20.8,
  99 in 100 under 62.7 -> 52.6. What is left at the top: plot/compose, the translated logic, cell_actors, panel copy, get_desc.

## Level 1 beast (2026-12-11)
- Three balls from the white wolf set ALTERED (translated X5); the beast is man frames 23-32 (+35), no new renderer code. The fireball is the
  player himself. `make run-beast` (build/AB-BEAST.ssd) starts as the beast; `BEAST=1 PUNCH=1 python3 -I tools/bbc_sim.py` checks it.
- Room for it: sprite columns share their 8 blank lines (stride = rows + 8), identical frames stored once, and only bank 7 keeps BLKT/MAP
  (banks 4-6: CH $8000, MIRT $9000, frames $9100; MANTAB back in LOW). Bank 6 has about 2.8 KB free, LOW about 770 bytes.
- NOW (= BIT abs opcode) skips a 2-byte instruction; variables moved out of zero page broke two of them (fireball crashed at the screen edge).
  X and LIVES are forced into zero page, and build_bbc_logic.check_skips fails the build if any NOW skips something else.

## Title / intro sequence (2026-12-11)
- The original has no menu: an attract loop (upstream/INTRO X0-X5.DIS, read with tools/intro_data.py): the beast's eyes scroll over the Japanese logo, the two
  full pictures (ALTERED.PIC, STONE.PIC) roll down with SEGA's name marching past the first and Activision's under the second, then the copyright / credits
  page; fire starts the game.  The original's loading screen (LOADSC) is not in the source release.  We add a controls page and a GAME OVER page.
- Loading screen (2026-12-23): !BOOT and RESTART select MODE 133, set the intro's palette (a `vdu` step of rad-tools' loader) and put the intro's ALTERED BEAST
  picture (LPIC, `make_game_disc.loading_picture`) on the shadow screen before anything else loads; no text.  The title then leaves it up (`lpic`, set by `start`)
  while it loads the intro: ATT4 is staged at $A000 in bank 4, ATT6 and ATT5 at the end of their own banks and unpacked forwards (`load_top`, checked in
  attract_data.py), so nothing goes through the shown screen until the eyes clear it.
- All C64 multicolour: pictures are 160 x 160 in 4 colours = BBC MODE 5 pixel for pixel, the same byte layout as the C64 bitmap (tools/attract_data.py).
  Eyes: 80 x 18 chars in three character sets (rows 0-7, 8-15, 16-17), scrolled by the CRTC start address (one C64 char = one CRTC step = 1 byte), logo redrawn each step.
  Text pages are MODE 4 (the original's PANNEL.CHR font) under a MODE 5 logo: ULA mode and palette change at a timed line (user VIA T1).
- Two modules, bbc/attract_a.s (bank 4: eyes, text, first picture compressed) and attract_b.s (bank 5: pictures, logos, picture buffer), run with interrupts off and
  ACCCON.X = 1, no OS calls.  The title (bbc/title.s, bank 6 at $BA00) loads TUNE, ATT4+ATT6, ATT5 from disc each time, runs the loop (bbc/attract_low.s in LOW),
  then reloads TAB, F4, F5 into banks 4/5 (the game's sprites) -- about a second after pressing RETURN.  Disc files must be <= 10240 bytes (staged in the screen).
- BUG FIXED: the old title passed the file name TUNE from bank 6 to the OS, which cannot read sideways RAM (screenshot: "Bad name"): names are in LOW now.
  tools/attract_test.py models that (it refuses a name outside main RAM) and the OS calls, banks, shadow RAM, vsync, VIA timer, keys, ULA palette; renders PNGs.
- Not verified on hardware / b-em: timing of the logo redraw against the palette split, the tune during the picture unpack, key handling, the ~1 s reload.

## Sound effects (2026-12-11)
- The original effects engine (upstream/GAME/MUSIC.DAT, INITSFX $0442 / INTSFX $0478) is translated mechanically from its machine code by tools/sfx_build.py
  (build/sfx/engine.s) and runs with the SID -> SN converter (sidsn.s, as the title tune) in bank 6 at $B400 (bbc/sfx.s, entries $B400 init / $B403 frame), called once per
  logic frame by HAL_INITSFX / HAL_INTSFX (hal_game.s, MID) which page bank 6 and back to 7.  State SFV $0940-$0983 (the original's $0400 collides with logic variables:
  the channel EQUs FXCHAN1-3 are patched in build_bbc_logic.py), SID shadow $0900, gate-offs $0920, "oscillator 3" random value $0984.
- tools/sfx_test.py: original engine on the 6502 model -> tools/sidsn.py vs the port: 25 effects x 3 channels + a 3000-frame mix, 0 differ (pulse width ignored).
- Not heard on hardware / b-em.  Bank 6 layout: frames to $B400, sound effects $B400-$BE00, title $BE00.

## Levels 2-5 (2026-12-11)
- `LEVEL=n` (env) builds a disc that starts in level n: `make level N=2` -> build/AB-L2.ssd (`make run-level N=2`).  Level 4 uses level 1's enemy file (build_bbc_logic.ENEMY).
  Each level is a separate logic build (MID differs) + its own banks; all five link and run in tools/bbc_sim.py with the picture check (only the start-up picture differs).
- Level-specific work done: pds2ca65 takes a HEX run F0F1..F9 for the old editor's ruler (level 2's character table has one: split in build_bbc_logic.py); level 1's grave patches only for level 1;
  frame tables are indexed (MANIDX / ENIDX skip the frame numbers a level never uses: levels 3-5 number their frames sparsely up to 71 / 197);
  characters the level code puts on the screen (level 1 graves; level 2's snake: 85 character/colour pairs found by tools/glyph_scan.py) are drawn as glyphs found through GADLO/GADHI
  (bbc_data.GLYPH_HOLES: free pockets of bank 7), graves_draw starts at row GRROW0 (6 for level 1, 0 otherwise).
- NOT DONE, found on the way: the original's PLAY (X2.DIS) also runs the END OF LEVEL: ENDSCROLL -> PLOTENDSPRITES (copies the boss's sprite data in), ENDSTART, the boss / wizard,
  ENDSEQUENC, bonus, then NEXTLEVEL (intermission screen, LOAD next level, SETGAME, LEVELSET, STARTSEQ) and after level 5 the ending.  Our main loop has none of it, so no level can be
  finished (not even level 1) and boss frames are never converted (frames are those random play reaches).  Next: port PLAY's end phase, convert the boss frames (run PLOTENDSPRITES in
  logic_sim first), then level changes: a separate full set of files per level (LOWn, MIDn, TABn, F4..F7), variables kept in place (use the union of forced-zero-page variables in every
  level so layouts match), disc likely double-sided (.dsd).  The INTERn / ENDn files of the original are not in the source release.

## End of the level (2026-12-11): ported, switched off
- hal_tick.s HAL_FRAME replaces UPDATETOTAL + CHECKFORSCROLL in the main loop: the original's PLAY after ENDSCROLL as a state machine (ENDPH: 0 playing, 1 end monster until KILLED,
  2 explosion / players free, 3 end sequence, 4 done; LVLEND 1 = level complete, 2 = game over).  low.s: LVLEND = 1 -> level_done (for now back to the title).
- ENDON (byte in hal_tick.s; the game sets it at start and in `resume`): see the next section, the boss is started once stage B has been loaded.  (Earlier: 0 = off.)  tools/glyph_scan.py (play(): the whole level played to its end by an
  auto-player that cannot be hurt, on the port's own logic, in its own build dir AB_OUT) sets it: all three seeds finish level 1 (frames 26-34 k), so the logic works.
  It records the man / enemy frames per phase and the screen characters (level 1's equal the graves; level 2 has 85).
- ENDFRAMES=1 (env) converts those frames too, with the end sprites copied in as PLOTENDSPRITES does (ab_frames.with_end_sprites; EAMOUNT 22,20,34,56,58 sprites to $E000, explosion to EXPLMEM).
  They do NOT FIT: level 1 needs 36.5 KB of frames, the three sprite banks hold about 33 KB (bank 6 stops at $B400 for sfx.s; each bank starts with the 4 KB character set).
  Boss 2.0 KB, explosion variants +1.2 KB, end sequence 0.6 KB + 0.5 KB of man frames.  Options: (1) a second frame set per level loaded when the end monster comes (a "stage" boot:
  LOW + frames + tables, MID reloaded too, variables kept; also the machinery level changes need), (2) drop the character set copy from bank 6 and copy the background cell to main RAM
  for actors drawn from bank 6 (+4 KB, costs CPU), (3) leave the end sequence out.  Mirror pairs among enemy frames: only 2 (600 bytes).
- Per-level files for level changes (double-sided disc, user agreed): MIDn, TABn shared by a level's stages; LOWnA/LOWnB, F4..F7 per stage; variables must have the same addresses in every
  level (use the union of forced zero page variables); bank 7's buffers survive a stage change if only TAB7 (frame tables) is patched.

## Stage B: the end of a level has its own frame set (2026-12-11)
- Level 1 works from the boss to the end of the level in the model (tools/stage_test.py): HAL_FRAME asks for the second stage when the scroll ends (STAGE / STAGEREQ at $0A00/$0A01),
  low.s `stage_change` saves zero page $60-$8F ($0A10) and runs BOOTB, a silent copy of the boot loader (rad-tools bbc/loader.s with `check=False`, no mode, no hello: no mode change, no text) that loads LOWB, T7B (the frame tables
  that live in bank 7), F4B-F6B (stage B's frames: all man frames + the end monster, explosion and end sequence) and MID, then jumps to `resume` (LOW): zero page back, panel rebuilt
  (the loader sits on the panel buffers $2D00-$2F26), ENDON = 1, on into `main`.  Bank 7's buffers, the ring and the CRTC split stay as they were.  About 5 s of loading on hardware.
- Build: build_bbc.stage_b() -> build/bbcB; bbc_data.build(stage='B'); disc files LOWB T7B F4B F5B F6B BOOTB.  MID is shared by the stages.
- Found on the way: the original's DONTSCROLL is the opcode of `JSR JOYGET`; $2C switches the keyboard read off during the end sequence (hal_tick.s now does the same), or the sequence's own
  walk commands are overwritten by the keyboard.  The boot loader needs $2D00-$2F26: it overwrites PANCOB/SHCH/SHCO.
- tools/stage_test.py: pokes ROUND/COUNTER so the end arrives, serves the files to the real boot code, kills the boss (KILLED poke), runs on to LVLEND = 1.  All pictures match except the first
  after the reload (one normal enemy that stage B does not have).  Level 1 only so far; the game then goes back to the title (level_done).
- STILL TO DO: level changes (next level's files: a double-sided disc, per-level LOW/MID/TAB/F4-F7 sets, variable layouts the same in every level), stage B for levels 2-5 (frame sets must fit: check
  with LEVEL=n make), level 5's closing sequence image (ab_frames.with_end_sprites(final=True)), the intermission / ending screens (not in the source release).

## Level changes: step 1 (2026-12-12)
- tools/layout.py -> build/layout.json: union over levels 1-5 of the variables moved to zero page (extra + pointer names); build_bbc_logic reads it (AB_LAYOUT env overrides the path).  Verified: remap_vars.moved is identical for all five levels, so score/lives/etc. sit at the same addresses in every level.  Rerun layout.py if the level code changes.  (Not yet a Makefile dependency of `game`.)
- STILL TO DO: per-level file sets on a double-sided disc (.dsd), new-level entry that skips NEWGAME and keeps score/lives, stage B for levels 2-5.

## Level changes: the whole game on one double-sided disc (2026-12-12)
- `make disc` -> build/AB-GAME.dsd (tools/make_disc.py): each level is built in build/L<n> (tools/level_blobs.py, in parallel, env AB_OUT=build/L<n> LEVEL=n; build_logic/bbc_data/sfx_build honour AB_OUT).  Side 0 (drive 0): !BOOT, RESTART, intro files, TUNE, level 1 (plain names LOW MID TAB F4-F7 LOWB T7B F4B-F6B BOOTB) and level 2; side 1 (drive 2, `:2.`): levels 3-5.  Levels 2-5 are packed to save directory entries: L<n>A = LOW+TAB, L<n>B = F4+F5, L<n>C = F6+F7, L<n>M = MID, L<n>S = whole second stage, L<n>X / L<n>Y = silent loaders of stage A / B.  Every name in a command carries its drive (`:0.`, `:2.`): do not rely on the OS keeping the default drive.  Sectors used (of 798): side 0 610, side 1 708.
- Level change: HAL_FRAME sets LVLEND -> low.s main -> `leave` (bank 6, in the TITLE segment: LOW had 6 bytes to spare in level 3) -> persist_save (score, lives, altered, balls, hits: PERSIST $0A40) -> OSCLI `RUN :n.L<k>X` (CMD_NEXT in build/L<n>/cmds.inc, written by make_disc.py; bbc/cmds.inc is the one-level default) -> the next level's LOW starts at `newlevel` (no title; persist_load replaces NEWGAME; PRINTSCORES).  Same variable addresses in every level: tools/layout.py -> build/layout.json (read by build_bbc_logic).
- Game over / end of the game from any level or stage 2: LOSTFLAG ($0A02) = 1 / 0, then `RUN :0.RESTART` (= !BOOT without the machine check, which clears LOSTFLAG) reloads level 1 and shows the title (only level 1 stage A restarts in place).  The title only ever runs in level 1's state, so its reload names (:0.TAB :0.F4 :0.F5) are level 1's.
- Tests: `make disc-test` (tools/disc_test.py: every loader of every level vs the build, all identical), `NEWLEVEL=1 LEVEL=n AB_OUT=build/L<n> python3 -I tools/bbc_sim.py 3` (entered as the loader does; checks the carried state).  tools/dsd.py reads the image.
- Needs a double-sided 80-track drive (side 1 = drive 2).  Nothing run in b-em / on hardware.
- STILL TO DO: running a whole chain level 1 -> 2 in the simulator (stage_test stops at LVLEND), end-of-level frame sets of levels 2-5 are built but only loader-checked (no boss-fight run), intermission/ending screens (not in the source), a stage-B scan check for 2-5.

## High score table (2026-12-12)
- Original: upstream/GAME/X0.DIS "high score table stuff" (CHECKPLAYER insertion, DISPLAYHIGH page, 7 entries ordered by OFFSET, name entry in X4 by joystick).  Ported as bbc/attract_hs.s (part of module A, bank 4: no LOW cost).  Name is TYPED here (A-Z, SPACE, DELETE, RETURN), a deliberate change (user chose it).
- Table in main RAM $0A50-$0A8B (marker A5 5A 3C C3 = valid, else reset to the original's start table); lasts until power-off.  Game score arrives in PERSIST ($0A48/4A/4C = lo/mid/hi, round at $0A4E): low.s `gosave` (TITLE segment) is called by `leave` (game lost in a later level / stage B, then LOSTFLAG = 2) and by `title` when lost = 1 (lost in place in level 1).  lost = 2 means "already saved".
- Flow: gameover scene = hs_insert (score then zeroed) -> name entry first (a start key on the GAME OVER page would lose it) -> GAME OVER page -> table; the table also follows the controls page in the title loop.  nokeys (attract_common.s) switches the start-key check off during name entry; `armed` is cleared afterwards.
- Test: `PRESS=1000 SCORE=00123401 KEYSCRIPT=80:90:61,100:110:41,120:130:37 HSDUMP=1 python3 -I tools/attract_test.py <dir> 2` (SCORE = hi mid lo round in hex; KEYSCRIPT = frame:until:key hex; lost must be 2, 1 would overwrite the preset).  Verified: rank 1 insert, name ZAP, delete + early RETURN, non-qualifying score, banks identical.  `make disc` + `make disc-test`: ALL IDENTICAL.  TITLE segment 0x1A7 of 0x200.
- Not run in b-em / on hardware.  pds2ca65 moved to ~/retro/tools/rad-tools/pds2ca65 (paths in tools/build_logic.py and build_bbc_logic.py updated).

## Shared disc builder and loader (2026-12-14)
`bbc/boot.s`, `make_bbc_ssd.py` and `dsd.py` are gone: the loaders are rad-tools' `bbc/loader.s` (assembled by `bbc/disc.py` from the step lists in `make_game_disc.py` / `make_disc.py`), the images are written by `dfs.py`, the catalogue is checked by `disctest.py` (`disc_test.py`). All data files on both discs (36 of 47 on the .dsd, 16 of 19 on the one-level .ssd) are byte-identical to the build before; only the loader files differ (the silent stage loaders are ~67 bytes smaller: the old one always carried the Master-check and hello texts). Before this the tree did not build: `BLANKING` (actors.s) was missing from `SYMS` in `tools/build_bbc.py`; added.

## Shared C64-on-BBC layer (2026-12-14)
The zero-page remap (`ZpRemap`: variables to zero page / $0400, discovery by trial assembly, `lb*` long branches, the `NOW`-skip check, `layout.json`) moved to `~/retro/tools/rad-tools/c64-on-bbc/zpmap.py` (`build_bbc_logic.ZP`; `layout.py` reads `BL.ZP`); the PDS source cutting stays here. `TESTKEY` / `KEYS` are `hal/input_os.inc`; `bbc_sim.Master` is `bbcos.LightMaster` plus this game's title trap and beam-timer hack; `logic_sim.Game` is `logicsim.Game` (`start_level` is data-driven); `equiv_test` uses `equiv.run`; `chain_test` uses `chain.py` (`os_run`, `Disc.serve`, `Carry`). `tools/sim6502.py` is now the stand-in for rad-tools' (the old copy lacked `PlatformCPU`). Checked: for all five levels the BBC logic build's `.bin` files are identical to before (`bbclogic.s` / `.dbg` / `.lst` differ only by the added include line and macro listing), `layout.json` identical; `make test equiv disc-test music-test` pass, `chain_test 1 2` = 3592 pictures as before. `make sim` reports "421 pictures checked, 1 with differences (first: render 1, 333 px)" both before and after. This port's SID -> SN converter (with the gate-off hooks the effects engine needs) is now in rad-tools beside Alien 3's lighter `hal/sid2sn.s`, as `c64-on-bbc/hal/sidsn.s` and its model `c64-on-bbc/sidsn.py` (`tools/sidsn.py` is the stand-in); the LZ4 decompressor the attract sequence includes is rad-tools `bbc/lz4unpack.inc` (the loader's own, now one file; was `bbc/unpack.s`). `bbc/hal_tick.s` stays: it is this game's raster-IRQ logic (scroll, strips, end of level), not a clock, and the game times itself from the OS clock, so `hal/tick.inc` does not apply.

## Shared code, second round (2026-12-14)
Finding rad-tools: `tools/radtools.py` is the generated bootstrap (`make_shim.py --bootstrap`), the Makefile has the standard snippet and the release block of `mk/port.mk` (`make zip`, `make release`, `make publish`, `make check-release`; no README or CHANGELOG yet). cc65 comes from `toolcfg` (CC65_HOME / tools.cfg, else PATH), not a path in the code; the stand-ins `sim6502`, `bbcos`, `toolcfg` point at rad-tools `common/`, `util.write_png` is `common/shot.py`'s. Built: the BBC logic of all five levels, `make game` (`AB-GAME.ssd`), `make_disc.py --reuse` (`AB-GAME.dsd`) and `AB-MUSIC.ssd` are byte-identical to before.
