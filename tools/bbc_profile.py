#!/usr/bin/env python3
"""Where the 2 MHz CPU time goes in the BBC build (headless Master model, same run as bbc_sim, RIGHT held): cycles per routine as a share of the time spent
working (waiting for the clock or the beam is counted apart), and how long the work for one picture takes.  usage: bbc_profile.py [seconds]"""
import os, sys, collections, bisect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbc_sim as B, build_bbc
from util import symbols
O = build_bbc.O
low = symbols(f'{O}/low.dbg', 'lab'); mid = symbols(f'{O}/bbclogic.dbg', 'lab')
names = sorted([(v, k) for k, v in low.items() if not k.startswith('@') and v < 0x2F00] + [(v, 'MID:' + k) for k, v in mid.items() if 0x3000 <= v < 0x8000 and not k.startswith('@')])
addrs = [a for a, _ in names]
def owner(pc):
    if not (pc < 0x8000): return 'OS / ROM'
    i = bisect.bisect_right(addrs, pc) - 1
    return names[i][1] if i >= 0 else '?'
def group(k):
    if k == 'CPL' or k[:3] in ('CPS', 'CPD') or k == 'copy_t': return 'panel copy'
    if k.startswith('MID:'): return 'logic (MID)'
    return {'plot_column': 'plot/compose', 'compose_cell': 'plot/compose', 'mirror_cell': 'plot/compose'}.get(k, k)
secs = float(sys.argv[1]) if len(sys.argv) > 1 else 12; limit = int(secs * 2_000_000)
M = B.Master(low['start'], low); c = M.cpu; M.keys = {'RIGHT'}; c.pc = low['start']
cnt = collections.Counter(); pictures = []; busy = None; idle = False; waiting = 0; frames = 0; drawn = False
while c.cycles < limit:
    pc = c.pc
    if pc == low['main']:                                       # (the top of the wait for the clock: passed again and again while nothing is due)
        if busy is None: busy = 0
        elif drawn: pictures.append(busy); busy = 0
        drawn = False; idle = True
    elif pc == low['logic_frame']: idle = False; frames += 1
    elif pc == low['render']: drawn = True
    before = c.cycles; c.step(); d = c.cycles - before
    if busy is None: continue                                   # still setting up
    name = owner(pc)
    if idle or name in ('wait_win', 'timer_sync'): waiting += d
    else: cnt[group(name)] += d; busy += d
work = sum(cnt.values()); total = work + waiting
print(f'working {100 * work / total:.1f}% of the time, waiting {100 * waiting / total:.1f}%')
for k, v in cnt.most_common(14): print(f'  {k:16s} {100 * v / work:5.1f}%')
pictures.sort(); n = len(pictures)
print(f'{n} pictures, {n / (total / 2e6):.1f} per second; logic frames per second {frames / (total / 2e6):.1f} (50 = original speed)')
print('work for one picture, ms: ' + ', '.join(f'{label} {pictures[min(n - 1, int(n * q))] / 2000:.1f}' for label, q in (('median', .5), ('9 in 10 under', .9), ('99 in 100 under', .99), ('worst', 1))))
