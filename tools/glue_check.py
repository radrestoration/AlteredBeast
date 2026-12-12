#!/usr/bin/env python3
"""Does a man who is standing still stay put on the ground while the screen scrolls?  Runs the game with no keys held and notes, after each picture, his column on
screen plus the columns scrolled so far (= his place in the world).  Every change is a visible slide against the background.  usage: glue_check.py [seconds]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbc_sim, build_bbc
from util import symbols
def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 4
    start = build_bbc.main()[0]; O = bbc_sim.O
    low = symbols(f'{O}/low.dbg'); mid = symbols(f'{O}/bbclogic.dbg')
    M = bbc_sim.Master(start, low); c = M.cpu; m = M.m; c.pc = start
    last = -1; prev = None; places = []
    while c.cycles < int(secs * 2_000_000):
        c.step()
        if c.pc == low['main'] and prev != low['main'] and m[low['done']] != last:
            last = m[low['done']]
            if m[low['have']] and m[mid['_X']] > 24: places.append(m[low['ox']] + m[low['txl']] * 8 + m[low['k0']])
        prev = c.pc
    moves = sum(a != b for a, b in zip(places, places[1:]))
    print(f'{len(places)} pictures, man standing: his place in the world changed {moves} times, between columns {min(places)} and {max(places)}')
if __name__ == '__main__': main()
