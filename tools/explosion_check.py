#!/usr/bin/env python3
"""Does every step of an exploding grave reach the screen?  Walks right punching until graves break; at each finished picture notes each grave's step.
usage: explosion_check.py [seconds]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbc_sim as B, build_bbc
from util import symbols
start = build_bbc.main()[0]
low, mid = symbols(f'{B.O}/low.dbg'), symbols(f'{B.O}/bbclogic.dbg')
M = B.Master(start, low); c, m = M.cpu, M.m; c.pc = start
secs = float(sys.argv[1]) if len(sys.argv) > 1 else 20
seen = [[] for _ in range(4)]; last = -1; prev = None; n = grown = 0
def flying(x):
    bank = M.m if M.rom == 7 else None
    ys = [m[mid[f'EGRAVEY{i}'] + x] for i in range(1, 6)]
    return any(ys)
while c.cycles < int(secs * 2_000_000):
    c.step()
    if c.pc == low['main'] and prev != low['main'] and M.x == 0 and m[low['done']] != last:
        last = m[low['done']]; n += 1
        for x in range(4):
            if flying(x): seen[x].append(m[mid['EGRAVEOFF'] + x])
        up = [x for x in range(4) if m[mid['GRAVEB'] + x] and m[mid['GRAVEY'] + x] <= 11 and 6 < m[mid['GRAVEX'] + x] < 30]
        grown += bool(up)
        if up:                                            # stand left of the grave, facing it, and punch (trying a few distances)
            m[mid['_X']] = (m[mid['GRAVEX'] + up[0]] * 4 + 12 - 4 - n // 12 % 6 * 4) & 255; m[mid['DIR']] = 0
            M.keys = {'FIRE'} if n % 6 < 3 else set()
        else:
            M.keys = {'RIGHT'}
        m[mid['LIVES']] = 3
    prev = c.pc
runs = []
for s in seen:
    for v in s:
        if not runs or v < runs[-1][-1]: runs.append([v])
        elif v != runs[-1][-1]: runs[-1].append(v)
skipped = sum(b - a - 1 for r in runs for a, b in zip(r, r[1:]))
print(f'{n} pictures ({grown} with a grave up), {len(runs)} explosions seen, steps drawn: {runs}')
print(f'{skipped} steps never drawn')
sys.exit(1 if skipped or not runs else 0)
