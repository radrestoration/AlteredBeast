#!/usr/bin/env python3
"""The BBC logic build (pieces of the original + our scroll-tick layer) must behave exactly like the full C64 program: same inputs, same game state every frame.
usage: equiv_test.py [frames]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logic_sim
WATCH = {'_X': 5, '_Y': 5, 'FRAME': 5, 'ACTION': 5, 'DIR': 5, 'ENEMY': 5, 'HITS': 5, 'EXPAND': 5, 'COUNT': 5, 'SPEED': 5,      # per-actor arrays, with their
         'LIVES': 2, 'ADD': 2, 'SEE': 2, 'BLANKING': 2}                                                                                    # declared sizes (X0)
SCAL = ['COUNTER', 'ROUND', 'SCROLL', 'XSCROLL', 'STRIP', 'ENDSCROLL', 'SCROLL2', 'TIMEING', 'LEVEL', 'KILLED']
def snap(g): return {n: [g.v(n, i) for i in range(k)] for n, k in WATCH.items()} | {n: g.v(n) for n in SCAL}
def script(f):                                                  # a deterministic pattern of input: walk right, stop, left, jump/punch taps
    r = {('RIGHT', 0): 1 if (f // 400) % 3 != 1 else 0, ('LEFT', 0): 1 if (f // 400) % 3 == 1 else 0, ('FIRE', 0): 1 if f % 90 < 8 else 0, ('UP', 0): 1 if f % 250 < 6 else 0}
    return r
def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    a = logic_sim.Game(); b = logic_sim.BbcGame(); a.start_level(1); b.start_level(1)
    bad = 0
    for f in range(n):
        for g in (a, b): g.joy = script(f); g.frame()
        sa, sb = snap(a), snap(b)
        if sa != sb:
            bad += 1
            if bad <= 5: print(f'frame {f}: differs:', {k: (sa[k], sb[k]) for k in sa if sa[k] != sb[k]})
    print(f'{n} frames, {bad} frames with a difference' + ('  <- EQUIVALENT' if not bad else ''))
    return 1 if bad else 0
sys.exit(main())
