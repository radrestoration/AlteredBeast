#!/usr/bin/env python3
"""Run the music test disc's program headless: every byte it sends to the sound chip, frame by frame, must be what the
reference converter (tools/sidsn.py) makes from the ORIGINAL player's registers.  Also checks muting, fade and quit.
usage: music_test.py [frames]    (after music_build.py --disc)"""
import os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'tools'))
from sim6502 import CPU
import sidsn, music_build as mb

o = os.path.join(R, 'build', 'music')
nfr = int(sys.argv[1]) if len(sys.argv) > 1 else 14000
main, bank = open(f'{o}/test.main', 'rb').read(), open(f'{o}/test.bank', 'rb').read()
ref = CPU(); ref.m[mb.SRC:mb.END] = mb.DATA
off = [0, 0, 0]
def mark(a, v):
    if a in mb.CTRL and not v & 1: off[mb.CTRL.index(a)] = 1
ref.write_hooks.append(mark)
conv = sidsn.Conv()
mb.call(ref, mb.INIT, 0)

c = CPU()
c.m[0x2000:0x2000 + len(main)] = main; c.m[0x8000:0x8000 + len(bank)] = bank; c.m[0xF4] = 12
got = []; pending = []; frame = [0]; keys = {}; bad = [0]; cyc = []; last = [0]; log = []
def hook(a, v):
    if a == 0xFE40 and v == 0: got.append(c.m[0xFE4F])
c.write_hooks.append(hook)
def osbyte(c):
    if c.a == 19:
        if frame[0]:
            mb.call(ref, mb.PLAY)
            want = conv.frame(list(ref.m[0xD400:0xD419]), tuple(off))
            off[:] = [0, 0, 0]
            if got != want:
                bad[0] += 1
                if bad[0] <= 3: print('frame', frame[0], 'got', got, 'want', want)
            cyc.append(c.cycles - last[0]); log.extend(got)
        elif got != [0x9F, 0xBF, 0xDF, 0xFF]:
            bad[0] += 1; print('start: expected silence, got', got)
        for k in pending:
            if k in '123': conv.mute ^= 1 << int(k) - 1
            if k in '456': conv.mute = 7 ^ 1 << int(k) - 4
            if k == '0': conv.mute = 0
            if k == 'F': ref.m[mb.FADER] = 10
        pending.clear()
        got.clear(); last[0] = c.cycles
        frame[0] += 1
    elif c.a == 0x81:
        k = keys.get(frame[0] - 1)
        if k:
            c.x = ord(k); c.c = 0
            pending.append(k)      # it takes effect from the next frame
        else:
            c.c = 1
c.traps[0xFFF4] = osbyte
c.traps[0xFFF7] = lambda c: None
out = []
c.traps[0xFFEE] = lambda c: out.append(c.a)
keys.update({500: '1', 700: '1', 900: '2', 901: '3', 1100: '2', 1101: '3', 1300: '4', 1500: '5', 1700: '6', 1900: '0',
             nfr - 400: 'F', nfr - 1: 'Q'})
c.sp = 0xFF; c.push(0xFF); c.push(0xFD); c.pc = 0x2000
n = 0
while c.pc != 0xFFFE:
    c.step(); n += 1
    assert n < 100_000_000
cyc = cyc[1:]
rows = {}
for i in range(len(out) - 30):
    if out[i] == 31 and out[i + 1] == 0 and 10 <= out[i + 2] <= 12:
        rows.setdefault(bytes(out[i + 3:i + 12]).decode('latin1'), 0)
print('voice rows drawn:', sorted(rows))
print(f'{frame[0] - 1} frames, {bad[0]} differ; {len(log)} bytes to the sound chip;'
      f' cycles a frame avg {sum(cyc) // len(cyc)}, max {max(cyc)} (of 40000)')
sys.exit(1 if bad[0] else 0)
