"""Altered Beast's C64 level data in BBC terms: the MODE 2 byte format, the colour mapping, the level's chars / tiles / map as logical colours, and an independent
picture of the background (what bbc_sim compares the game's screen against).
MODE 2 byte = 2 pixels: left pixel colour bits (b7,b5,b3,b1) MSB first, right pixel (b6,b4,b2,b0).  Colours: logical 0-7 = the 8 BBC colours; logical 8 = solid black
via a programmed palette entry (opaque black in sprites)."""
import numpy as np
from util import R
U = f'{R}/upstream'
RGB = np.array([(0,0,0),(255,0,0),(0,255,0),(255,255,0),(0,0,255),(255,0,255),(0,255,255),(255,255,255),(0,0,0)], np.uint8)   # logical 0-8
BG = [11,0,0,0,0]; M1 = [12,9,11,6,2]; M2 = [15,5,8,14,8]; WID = [56,63,63,60,63]
# C64 colour -> BBC logical colour (0 blk 1 red 2 grn 3 yel 4 blu 5 mag 6 cyn 7 wht): the hand-tuned MODE 2 mapping from the mock-ups
C2B = {0:0, 1:7, 2:1, 3:6, 4:5, 5:2, 6:4, 7:3, 8:1, 9:1, 10:1, 11:4, 12:6, 13:2, 14:4, 15:7}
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
                chars[ch, y, x] = C2B[c64]
    chars[255] = C2B[BG[lvl-1]]
    tiles = np.zeros((16, 256), np.uint8)               # [colchar*4+row][tile] -> char
    for t in range(len(blk)//16): tiles[:, t] = list(blk[t*16:t*16+16])
    return dict(w=w, map=np.frombuffer(mp, np.uint8).reshape(5, w), chars=chars, tiles=tiles, bg=C2B[BG[lvl-1]])
def char_pixels(lvl, code, colour):
    """8 x 4 logical colours of character `code` drawn with colour-RAM value `colour` (as level() does for the map's characters)"""
    n = f'{U}/GAME/LEVEL{lvl}/LEVEL{lvl}'
    d = open(n + '.CHR', 'rb').read()[code*8:code*8 + 8]; c = colour & 15; out = np.zeros((8, 4), np.uint8)
    for y in range(8):
        for x in range(4):
            v = (d[y] >> (6 - 2*x)) & 3
            c64 = [BG[lvl-1], M1[lvl-1], M2[lvl-1], c & 7][v] if c & 8 else (c if (d[y] >> (7-2*x)) & 1 else BG[lvl-1])
            out[y, x] = C2B[c64]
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
