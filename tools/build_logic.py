#!/usr/bin/env python3
"""Translate Altered Beast's game files (the whole C64 program: hardware code only ever writes harmless RAM in the simulator) with pds2ca65 and link them with a HAL: build/logic/ablogic.{s,cfg,dbg} + one .bin per ORG block.
usage: build_logic.py [hal_file]   (default bbc/hal_sim.s)"""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import radtools
import translate as T
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); G = f'{R}/upstream/GAME'; O = (os.environ['AB_OUT'] + '_full') if os.environ.get('AB_OUT') else f'{R}/build/logic'
TOOLS = f'{radtools.RAD}/pds2ca65'            # (RAD_TOOLS in tools.cfg)
def build(hal=None, level=1, defs=()):
    os.makedirs(O, exist_ok=True)
    files = [f'{G}/{f}' for f in ('X0.DIS', 'X1.DIS', 'X2.DIS', 'X3.DIS', 'X4.DIS', 'X5.DIS', f'LEVEL{level}.PDS', f'ENEMY{ {1: 1, 2: 2, 3: 3, 4: 1, 5: 5}[level] }.PDS')]
    T.run_pds2ca65(radtools.RAD, G, O, 'ablogic', files)
    if hal:
        with open(f'{O}/ablogic.s', 'a') as f: f.write(f'.include "{hal}"\n')
    return T.link(radtools.RAD, f'{O}/ablogic.s', defs)
if __name__ == '__main__':
    r = build(sys.argv[1] if len(sys.argv) > 1 else None); print(r.stdout[-1500:]); print(r.stderr[-800:])
