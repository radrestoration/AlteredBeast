#!/usr/bin/env python3
"""Sound effects: the ported engine (bank 6 image, build/bbc/bank6.bin) against the ORIGINAL engine (upstream/GAME/MUSIC.DAT run on the 6502 model) through the reference
converter (tools/sidsn.py): every effect number on every channel, then random mixes; after every frame the bytes sent to the sound chip must match, and the SID shadow too.
usage: sfx_test.py [frames per effect]   (after make game)"""
import os, random, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'tools'))
from sim6502 import CPU
import sidsn, util

O = os.path.join(R, 'build', 'bbc')
N = int(sys.argv[1]) if len(sys.argv) > 1 else 150
dat = open(f'{R}/upstream/GAME/MUSIC.DAT', 'rb').read()
SIDSH, GOFF, SFV, SFRND = 0x900, 0x920, 0x940, 0x984
CH_REF = (0x400, 0x407, 0x40E); CH_NEW = (SFV, SFV + 7, SFV + 14)
syms = util.symbols(f'{R}/build/sfx/sfx.dbg') if False else None

ref = CPU(); ref.m[0x200:0x200 + len(dat)] = dat
off = [0, 0, 0]
def mark(a, v):
    if a in (0xD404, 0xD40B, 0xD412) and not v & 1: off[(a - 0xD404) // 7] = 1
ref.write_hooks.append(mark)
conv = sidsn.Conv()
def call(c, addr):
    c.sp = 0xFF; c.push(0xFF); c.push(0xFD); c.pc = addr
    n = 0
    while c.pc != 0xFFFE:
        c.step(); n += 1; assert n < 200000
call(ref, 0x442)

new = CPU(); new.m[0xB400:0xB400 + 0xA00] = open(f'{O}/bank6.bin', 'rb').read()[0x3400:0x3E00]
got = []
new.write_hooks.append(lambda a, v: got.append(new.m[0xFE4F]) if a == 0xFE40 and v == 0 else None)
call(new, 0xB400)
assert got[-4:] == [0x9F, 0xBF, 0xDF, 0xFF], got
got.clear()

rnd = 0xA5
def frame(trig):
    global rnd
    for ch, e in trig:
        ref.m[CH_REF[ch]] = e; new.m[CH_NEW[ch]] = e
    rnd = (rnd << 1) & 255 ^ (0x1D if rnd & 128 else 0)                 # (as the module does it: the xor only after a carry out)
    ref.m[0xD41B] = rnd
    call(ref, 0x478)
    want = conv.frame(list(ref.m[0xD400:0xD419]), tuple(off)); off[:] = [0, 0, 0]
    call(new, 0xB403)
    return want

PW = {2, 3, 9, 10, 16, 17}                  # pulse widths: the SN has none, and the original's start from stray bytes of its data file
regs = lambda m, a: [v for i, v in enumerate(m[a:a + 25]) if i not in PW]
bad = 0; total = 0; sent = 0
def run(sched, label):
    global bad, total, sent
    for f, trig in enumerate(sched):
        want = frame(trig); total += 1; sent += len(got)
        if got != want or regs(new.m, SIDSH) != regs(ref.m, 0xD400):
            bad += 1
            if bad <= 3: print(label, 'frame', f, 'got', got, 'want', want, '\n  regs new', regs(new.m, SIDSH), '\n  regs ref', regs(ref.m, 0xD400))
        got.clear()
used = [e for e in range(32) if any(dat[0x200 - 0x200 + e * 8:0x200 + e * 8 + 8 - 0x200 + 0]) or any(dat[0x100 + e * 8:0x108 + e * 8])]
for e in used:
    for ch in range(3):
        run([[(ch, e)]] + [[]] * N, f'effect {e} chan {ch}')
rng = random.Random(7)
run([[(rng.randrange(3), rng.choice(used)) for _ in range(rng.randrange(0, 3))] if rng.random() < 0.08 else [] for _ in range(3000)], 'mix')
print(f'{len(used)} effects x 3 channels + a 3000 frame mix: {total} frames, {bad} differ, {sent} bytes to the sound chip')
sys.exit(1 if bad else 0)
