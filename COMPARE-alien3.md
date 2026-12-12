# Alien 3 vs Altered Beast (C64 sources by the same author) - which is the more credible BBC port?

Surveyed 2026-12-09. Altered Beast cloned to `~/retro/ports/altered-beast-upstream` (not touched). Facts below were read from the repos;
anything marked **unverified** was not checked.

| | Alien 3 | Altered Beast |
|---|---|---|
| Genre / scroll | 8-way scrolling platformer, maps up to ~127x60 tiles (1A: 103x43) | side-on beat-'em-up, **horizontal scroll only**, fixed ground line (Y 138), map is tiny (280-315 B per level) and is looped ("SCREENS = 3 times round the map") |
| Levels | 17 map files (1A..5, ROOMs, ENDSEQ) | 5 levels |
| On-screen actors | Ripley (2 sprites) + several aliens/bullets, multiplexed | 2 players + up to 3 enemies, each a stacked pair of 24x21 sprites (48 px tall), some double width (`EXPAND`) |
| Source size | ~23,300 lines, clean text (CRLF) | ~18,400 lines of text across GAME/ + INTRO/ (about 9,900 instruction lines), **needs extraction** |
| Source format | plain PDS text | older PDS version: CR-only lines, NUL padding, binary header per file (README says so). I stripped NULs and CR->LF; text reads cleanly. Integrity vs the original not checkable (no binaries). |
| Prebuilt binaries to check against | **yes** (DEMO.BIN, MAKEUP/TC.BIN, TCP1/2.BIN, *.DAT) | **no** |
| Logic vs hardware split | player/weapons/AI files have ~0 hardware refs | same: X3-X5 + ENEMY1-5 have ~0-18 hardware refs; X0/X1/X2 (zero page, multiplexer, scroll/NMI) hold the VIC code |
| Art | 255-char tilesets, 2x2-char tiles, per-char colour; sprites 24x21 mc | 255-char tilesets + 2-3 KB per level char data, mc sprites; character sprites 6-7 KB each |
| Music | SID player (MUSIC.PDS) | `MUSIC.DAT` (3 KB game, 6 KB intro) + a SID player (**not examined**) |
| Missing | sprite editor, level designer (data present) | not stated beyond the header note; build scripts absent |

## Altered Beast data formats (verified by rendering; 2026-12-09)

- Screen: char mode, **38 x 20 chars visible** (VICCR2 = %00010000, bit 3 clear = 38 columns) = 152 x 160 multicolour px, panel below (5 rows).
  Double-buffered screens, NMI/IRQ-driven strip plotting at the right edge, scroll 1 px every `SSPEED` (3) frames, map looped `SCREENS` times.
- Map `LEVELn.MAP`: **5 tiles tall x 56/63/63/60/63 wide** (X2.DIS `SIZE1TABLE`), row-major. Tile = 4x4 chars = 16 bytes in `LEVELn.BLK`,
  **column-major** (the plotter writes a 4-row column per strip). `.CHR` 255 chars x 8 B multicolour, `.COL` per-char colour nybble.
  Level colours (bg, MC1, MC2) from `COLOURT0-2`: L1 11/12/15, L2 0/9/5, L3 0/11/8, L4 0/6/14, L5 0/2/8.
- Sprites: a man/enemy frame is up to **6 hardware sprites, 2 columns x 3** (top/middle/bottom; the multiplexer reuses 2 sprites per
  character at 3 raster bands), so a figure is **24 mc px (48 hires) wide x 63 tall**. Frame -> sprite numbers come from per-frame tables
  `TOPLEFT..BOTTOMRIGHT` in X3.DIS; sprites are copied into the live buffers by `SPRITECOPY` (SCOPY2.PDS). Man: MULTI0 black, MULTI1 light grey, sprite colour 10.
- 5 actors on screen: 2 players (2 sprites wide each, optionally X-expanded) and 3 enemies.
- INCLUDEs all resolve inside the repo (SCOPY2.PDS, LOADER.PDS). Music is `MUSIC.DAT` (player not examined).

Mock-ups (same tool/conversion as Alien 3, hand-mapped MODE 2 palette): `build/preview/ab_compare.png` (C64 original left, MODE 2 mapped right,
levels 1-5, man standing in each), full 5-way versions `ab_l1..5.png`. Tools: `tools/ab_mockup.py` (uses `tools/mockup.py`).

## Direct comparison, MODE 2 mapped

| | Alien 3 | Altered Beast |
|---|---|---|
| Look in MODE 2 | levels 1-2 are grey/black: mapped greys read OK but dull; levels 3-4 better | **good in all five levels**: saturated blues, greens, magentas map cleanly; the man (white) reads clearly |
| Window | 38 x 15 chars (152 x 120 px) | 38 x 20 chars (152 x 160 px); full width of MODE 2, 160 of 256 lines |
| Scroll | 8-way over 1648x688 px maps | **horizontal only**, fixed ground, 5 x ~60 tile map looped |
| Sprites | Ripley 24x42 hires-ish, aliens small | 5 actors, each up to 24 x 63 mc px (6 hardware sprites) |
| Source verifiability | prebuilt binaries to diff against | none |
| Source recovery | clean | NUL/CR clean-up needed (done, trivial) |

## Reading

- **Visually Altered Beast is the clear winner in MODE 2**; Alien 3's grey levels are its weak point.
- **Scroll:** a one-axis scroll fits the BBC's CRTC start-address scroll (2 px per step in MODE 2): each step shifts the display and only a new
  20-row column (about 160 bytes) is written into the ring. That is **my reasoning, not yet tested** - needs a prototype. Alien 3's vertical
  scroll cannot do that (CRTC steps are 8 scanlines vertically), so it needs software shifting or redraw.
- **Sprites are the cost for Altered Beast:** 5 figures up to 24 x 63 mc px; each frame needs background restore + masked draw. Rough
  estimate (not measured): ~700-750 bytes per figure per pass, a few figures at 15-25 fps on a 2 MHz 6502. Sprite memory also grows (MODE 2 is
  4 bits/px, twice the C64's 2 bits, plus masks) - the C64 sets are ~15 KB per level in sprites.
- **Risk for Altered Beast:** no binaries to verify the translation; thin logic split (X0-X2 are hardware-heavy but X3-X5 and ENEMY1-5 are not).
- **Alien 3 still has:** binaries as an oracle, more levels, richer mechanics (ladders, ducts), but the harder renderer and the weaker MODE 2 look.
- Shared work either way: PDS->ca65 translator, SID->SN76489 music, sprite/tile converters.

## Distribution

Neither repo contains a licence file; both are commercial titles. Your call.

## MODE 5 vs MODE 2 (user, 2026-12-09: MODE 1 only makes sense with dithering; MODE 5 saves memory; still leaning MODE 2 for Altered Beast)

Agreed: MODE 1 "plain" is just MODE 5 at double pixel width, so it is dropped unless dither is wanted. `tools/mode5_compare.py` ->
`build/preview/mode5_compare.png`: C64 | MODE 2 mapped | MODE 5 (best 4 of 8 colours chosen per screen), Altered Beast levels 1-5 + Alien 3 1A/3A.

- Original scroll speed (verified, X1.DIS): `XSCROLL` drops 1 hires px every `SSPEED`=3 frames = 16.7 hires = ~8.3 multicolour px/s.
- MODE 5 halves the screen (10 KB, window ~6 KB), sprite data and blit work (2 bpp = the C64's own format, no expansion).
- Colour in 4: Altered Beast levels 2-5 hold up well; level 1 (grey/sky/green) is the worst and the man merges into the background
  (man colours must come from the same 4). Alien 3 loses more.
- **Scroll granularity (general BBC knowledge, not yet tested):** CRTC start-address step is one byte column: MODE 2 = 2 px, MODE 5 = 4 px.
  At ~8 px/s that is ~4 steps/s in MODE 2 and ~2 steps/s in MODE 5 (original: smooth half-pixel steps). MODE 5 would likely look jerky.
- Memory: on a Master the screen can live in shadow RAM, so MODE 2's 20 KB may not cost main RAM at all (to verify for this project).
  The real cost is CPU (blit size) and sprite data size, not the screen.
