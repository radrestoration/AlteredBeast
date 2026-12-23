"""Altered Beast's C64 level data in BBC terms: the MODE 2 byte format, the colour mapping, the level's chars / tiles / map as logical colours, and an independent
picture of the background (what bbc_sim compares the game's screen against).
MODE 2 byte = 2 pixels: left pixel colour bits (b7,b5,b3,b1) MSB first, right pixel (b6,b4,b2,b0).  Colours: logical 0-7 = the 8 BBC colours; logical 8 = solid black
via a programmed palette entry (opaque black in sprites)."""
import os
import numpy as np
from util import R
U = f'{R}/upstream'
RGB = np.array([(0,0,0),(255,0,0),(0,255,0),(255,255,0),(0,0,255),(255,0,255),(0,255,255),(255,255,255),(0,0,0)], np.uint8)   # logical 0-8
BG = [11,0,0,0,0]; M1 = [12,9,11,6,2]; M2 = [15,5,8,14,8]; WID = [56,63,63,60,63]
# C64 colour -> BBC logical colour (0 blk 1 red 2 grn 3 yel 4 blu 5 mag 6 cyn 7 wht): the hand-tuned MODE 2 mapping from the mock-ups
C2B = {0:0, 1:7, 2:1, 3:6, 4:5, 5:2, 6:4, 7:3, 8:1, 9:1, 10:1, 11:4, 12:6, 13:2, 14:4, 15:7}     # (still the status panel's and the graves' mapping)
# The playfield's colours come from a palette table, chosen with PALETTE= on make (env AB_PALETTE): for each level, C64 colour -> (a, b), two BBC logical colours drawn as a
# checker (a where x + y is even, b where odd; a == b is a solid colour).  The checker keeps its phase on screen: characters sit on 4-pixel / 8-line boundaries and the
# screen scrolls a byte (2 pixels) at a time.  Sprites are solid: SPRITE[palette][level] gives each C64 sprite colour one logical colour, MAN the man's colour.
#   fixed  the original hand-tuned mapping (C2B) everywhere, yellow man
#   ab     per-level tables, checkers where two C64 colours would otherwise become one (level 1's greys, level 3/5 orange, level 4 light blue, level 2 brown)
#   cleo   most colours as hue-keeping checkers (in the style of the Cleo engine); sprites as ab
K, R_, G, Y_, B, M, C, W = range(8)
def _solid(t): return {c: (v, v) for c, v in t.items()}
_FIXED = _solid(C2B)
_AB = {**_FIXED, 8: (R_, Y_), 9: (R_, K), 10: (R_, R_), 11: (K, B), 12: (B, B), 13: (G, W), 14: (B, C), 15: (W, W)}
_CLEO = {**_FIXED, 2: (R_, K), 3: (C, W), 4: (M, K), 5: (G, K), 7: (Y_, W), 8: (R_, Y_), 9: (R_, K), 10: (R_, W), 11: (B, K), 12: (K, W), 13: (G, W), 14: (B, W), 15: (W, C)}
BGPAL = {'fixed': {n: _FIXED for n in range(1, 6)},
         'ab': {1: _AB, 2: _AB, 3: _AB, 4: _AB, 5: _AB},
         'cleo': {1: _CLEO, 2: _CLEO, 3: _CLEO, 4: {**_CLEO, 3: (C, C), 6: (B, K)}, 5: _CLEO}}
_SPR_AB = {**C2B, 10: R_, 14: C}
SPRITE = {'fixed': {n: C2B for n in range(1, 6)},
          'ab': {1: _SPR_AB, 2: {**_SPR_AB, 14: B}, 3: _SPR_AB, 4: _SPR_AB, 5: {**_SPR_AB, 10: M}},
          'cleo': None}
SPRITE['cleo'] = SPRITE['ab']
MAN = {'fixed': {n: Y_ for n in range(1, 6)}, 'ab': {1: R_, 2: R_, 3: Y_, 4: R_, 5: Y_}}
MAN['cleo'] = MAN['ab']
PALETTE = os.environ.get('AB_PALETTE') or 'ab'
assert PALETTE in BGPAL, f'AB_PALETTE={PALETTE}: one of {sorted(BGPAL)}'
def current_level(): return int(os.environ.get('LEVEL') or 1)
def bg_colour(lvl, c64, x, y):
    """logical colour of a background pixel of C64 colour c64 at pixel (x, y) of its character"""
    a, b = BGPAL[PALETTE][lvl][c64]; return a if (x + y) & 1 == 0 else b
def sprite_logical(lvl, c64): return SPRITE[PALETTE][lvl][int(c64) & 15]
def man_colour(lvl): return MAN[PALETTE][lvl]
def pack(p0, p1):
    v = 0
    for b in range(4):                       # colour bit b of left pixel -> byte bit 7,5,3,1 for b=3..0 ; right -> 6,4,2,0
        v |= ((p0 >> b) & 1) << (1 + 2*b)
        v |= ((p1 >> b) & 1) << (0 + 2*b)
    return v
def unpack(v):
    l = r = 0
    for b in range(4):
        l |= ((v >> (1 + 2*b)) & 1) << b; r |= ((v >> (0 + 2*b)) & 1) << b
    return l, r
def level(lvl=1):
    n = f'{U}/GAME/LEVEL{lvl}/LEVEL{lvl}'
    blk = open(n+'.BLK','rb').read(); chr_ = open(n+'.CHR','rb').read(); col = open(n+'.COL','rb').read(); mp = open(n+'.MAP','rb').read()
    w = WID[lvl-1]; assert len(mp) == 5*w
    chars = np.zeros((256, 8, 4), np.uint8)             # logical colour per pixel
    for ch in range(255):
        c = col[ch] & 15; d = chr_[ch*8:ch*8+8]
        for y in range(8):
            for x in range(4):
                v = (d[y] >> (6 - 2*x)) & 3
                c64 = [BG[lvl-1], M1[lvl-1], M2[lvl-1], c & 7][v] if c & 8 else (c if (d[y] >> (7-2*x)) & 1 else BG[lvl-1])
                chars[ch, y, x] = bg_colour(lvl, c64, x, y)
    for y in range(8):
        for x in range(4): chars[255, y, x] = bg_colour(lvl, BG[lvl-1], x, y)
    tiles = np.zeros((16, 256), np.uint8)               # [colchar*4+row][tile] -> char
    for t in range(len(blk)//16): tiles[:, t] = list(blk[t*16:t*16+16])
    return dict(w=w, map=np.frombuffer(mp, np.uint8).reshape(5, w), chars=chars, tiles=tiles, bg=bg_colour(lvl, BG[lvl-1], 0, 0))
def char_pixels(lvl, code, colour):
    """8 x 4 logical colours of character `code` drawn with colour-RAM value `colour` (as level() does for the map's characters)"""
    n = f'{U}/GAME/LEVEL{lvl}/LEVEL{lvl}'
    d = open(n + '.CHR', 'rb').read()[code*8:code*8 + 8]; c = colour & 15; out = np.zeros((8, 4), np.uint8)
    for y in range(8):
        for x in range(4):
            v = (d[y] >> (6 - 2*x)) & 3
            c64 = [BG[lvl-1], M1[lvl-1], M2[lvl-1], c & 7][v] if c & 8 else (c if (d[y] >> (7-2*x)) & 1 else BG[lvl-1])
            out[y, x] = bg_colour(lvl, c64, x, y)
    return out
def bbox(S):
    """(first byte column, byte columns, first line, lines) of the non-transparent pixels of a 24 x 63 sprite"""
    ys, xs = np.nonzero(S != 255)
    c0, c1 = int(xs.min()) // 2, int(xs.max()) // 2; r0, r1 = int(ys.min()), int(ys.max())
    return c0, c1 - c0 + 1, r0, r1 - r0 + 1
def reference(L, h):
    """the 160 x 160 background with the window's left edge at byte column h of the map"""
    img = np.zeros((160, 160), np.uint8)
    for y in range(160):
        r = y // 8
        for x in range(160):
            u = h + x // 2; tx = (u // 8) % L['w']; k = u % 8; half = k % 2; cc = k // 2
            tile = L['map'][r // 4][tx]; ch = L['tiles'][cc*4 + (r % 4)][tile]
            img[y, x] = L['chars'][ch, y % 8, half*2 + x % 2]
    return img
