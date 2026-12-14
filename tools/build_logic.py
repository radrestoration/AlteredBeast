#!/usr/bin/env python3
"""Translate Altered Beast's game files (the whole C64 program: hardware code only ever writes harmless RAM in the simulator) with pds2ca65 and link them with a HAL: build/logic/ablogic.{s,cfg,dbg} + one .bin per ORG block.
usage: build_logic.py [hal_file]   (default bbc/hal_sim.s)"""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import radtools
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); G = f'{R}/upstream/GAME'; O = (os.environ['AB_OUT'] + '_full') if os.environ.get('AB_OUT') else f'{R}/build/logic'
TOOLS = f'{radtools.RAD}/pds2ca65'            # (RAD_TOOLS in tools.cfg)
def build(hal=None, level=1, defs=()):
    os.makedirs(O, exist_ok=True)
    subprocess.check_call([sys.executable, '-I', f'{TOOLS}/pds2ca65.py', '-I', G, '-o', O, '--unit', 'ablogic'] + [f'{G}/{f}' for f in ('X0.DIS', 'X1.DIS', 'X2.DIS', 'X3.DIS', 'X4.DIS', 'X5.DIS', f'LEVEL{level}.PDS', f'ENEMY{ {1: 1, 2: 2, 3: 3, 4: 1, 5: 5}[level] }.PDS')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if hal:
        with open(f'{O}/ablogic.s', 'a') as f: f.write(f'.include "{hal}"\n')
    return subprocess.run([sys.executable, '-I', f'{TOOLS}/pds_link.py', f'{O}/ablogic.s'] + [x for d in defs for x in ('-D', d)], capture_output=True, text=True)
if __name__ == '__main__':
    r = build(sys.argv[1] if len(sys.argv) > 1 else None); print(r.stdout[-1500:]); print(r.stderr[-800:])
