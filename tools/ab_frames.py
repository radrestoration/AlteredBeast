#!/usr/bin/env python3
"""The sprite frames: which ones level 1 uses (found by playing the real game logic with random input) and how the C64 shows each as a 24 x 63 multicolour image."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logic_sim
R = logic_sim.R
def spr_px(m, addr):
    out = np.zeros((21, 12), np.uint8)
    for y in range(21):
        for x in range(12): out[y, x] = (m[addr + y*3 + x//4] >> (6 - 2*(x % 4))) & 3
    return out
CUTS = (18, 13, 9)   # rows of each 21-line band shown from its own sprite: the multiplexer's raster IRQs (FIRSTRAST Y+18, SECONDRAST Y+34, THIRDRAST Y+51 in X1) change
                     # the sprite pointer part-way down a band, so the rest of the band shows the NEXT sprite's rows; the last band's lower rows are cut off by the blank pointer.
                     # (an off-by-one here only matters if the two sprites differ on the seam row)
def compose(m, ptrs, base_of, cuts=CUTS):
    """ptrs = (TL, ML, BL, TR, MR, BR) sprite numbers -> 63 x 24 array of 2-bit values, as the VIC shows it with the multiplexer's pointer changes"""
    img = np.zeros((63, 24), np.uint8)
    for ci in range(2):
        col = list(ptrs[ci*3:ci*3 + 3]) + [0]
        for band in range(3):
            for r in range(21):
                p = col[band] if r < cuts[band] else col[band + 1]
                if p: img[band*21 + r, ci*12:ci*12 + 12] = spr_px(m, base_of(p))[r]
    return img
MEN_TABLES = ('TOPLEFT', 'MIDDLELEFT', 'BOTTOMLEFT', 'TOPRIGHT', 'MIDDLERIGHT', 'BOTTOMRIGHT')
ENEMY_TABLES = tuple('E' + n for n in MEN_TABLES)
ENEMY_BASE = 0xC000                     # enemy sprite pointers are VIC pointers (bank $C000); the men's index their own sprite memory
def man_image(m, S, frame):
    return compose(m, [m[S[n] + frame] for n in MEN_TABLES], lambda p: S['SPRITEMEM'] + p*64)
def enemy_image(m, S, frame):
    return compose(m, [m[S[n] + frame] for n in ENEMY_TABLES], lambda p: ENEMY_BASE + p*64)
def to_logical(img, colour, black=8, grey=7):
    out = np.full(img.shape, 255, np.uint8)
    out[img == 1] = black; out[img == 2] = colour; out[img == 3] = grey
    return out
def pristine():
    """the sprite memory as loaded, before the game runs: on the C64 colour RAM sits at $D800 *under the I/O*, but in the flat simulator the game's colour-RAM writes land on the
    zombie sprites that live at $D800-$DBFF (sprites 96-111), so frames must be read from the untouched image"""
    return bytes(logic_sim.Game(build=False).m)
EAMOUNT = (22, 20, 34, 56, 58)            # X1.DIS: end-of-level sprites copied in (64 bytes each) by PLOTENDSPRITES
def with_end_sprites(m, S, level, final=False):
    """the sprite memory as PLOTENDSPRITES leaves it at the end of the level: the boss's sprites at ENDLEVEL and the explosion sprites at EXPLMEM.  final: as SETUPSEQ leaves it for the
    last level's closing sequence (the wizard's 14 sprites from $ADC0 over the boss's)"""
    m = bytearray(m)
    n = 14 if final else EAMOUNT[level - 1]; src = 0xADC0 if final else S['ENDSPRITES']
    m[S['ENDLEVEL']:S['ENDLEVEL'] + n * 64] = m[src:src + n * 64]
    m[S['EXPLMEM']:S['EXPLMEM'] + 6 * 64] = m[S['BIGEXPLOSION']:S['BIGEXPLOSION'] + 6 * 64]
    return bytes(m)
def used_frames(frames=40000, seed=3, level=1):
    """play the level with seeded random input (walk both ways, punch, kick, jump, crouch), first as the man and then as the altered beast, and collect every
    (man frame, facing) and enemy frame that shows up"""
    import random
    men = set(); en = set()
    for beast, count, sd in ((False, frames, seed), (True, frames * 3 // 4, seed + 2)):
        rnd = random.Random(sd)
        g = logic_sim.Game(level=level); g.start_level(level); S = g.S; held = {}
        for f in range(count):
            if beast: g.m[S['ALTERED']] = 255
            if f % 25 == 0:
                held = {('RIGHT', 0): rnd.random() < .55, ('LEFT', 0): rnd.random() < .3, ('FIRE', 0): rnd.random() < .5, ('UP', 0): rnd.random() < .25, ('DOWN', 0): rnd.random() < .15}
            g.joy = {k: int(v) for k, v in held.items()}
            if f % 10 == 0: g.joy[('FIRE', 0)] = int(f % 20 == 0)
            g.frame()
            men.add((g.v('FRAME', 0), g.v('DIR', 0)))
            for i in (2, 3, 4):
                if g.v('ENEMY', i): en.add(g.v('FRAME', i))
    return g, sorted(men), sorted(en)
