#!/usr/bin/env python3
"""Variable layout shared by all five levels: a level change keeps the variables (score, lives, ...) in place, so every level must put each variable at the
same address.  The BBC build moves variables to zero page per level (see remap_vars); this takes the union of what each level needs and writes build/layout.json,
which build_bbc_logic reads.   usage: layout.py"""
import os, sys, json
here = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(here)
os.environ['AB_LAYOUT'] = '/nonexistent'; os.environ['AB_OUT'] = '/tmp/ab_layout'
sys.path.insert(0, here)
import build_bbc_logic as BL
extra = set(); ptr = set(); names = set()
for lv in range(1, 6):
    BL.build.relax = set(); r = BL.build(level=lv); assert r.returncode == 0, (lv, r.stdout, r.stderr)
    x0 = open(f'{BL.O}/X0DEFS.PDS', encoding='latin1').read() if False else ''
    extra |= {x.upper() for x in BL.build.extra}; ptr |= BL.remap_vars.ptrs
    print(lv, len(BL.build.extra), len(BL.remap_vars.ptrs), BL.remap_vars.moved)
os.makedirs(f'{R}/build', exist_ok=True)
json.dump({'extra': sorted(extra), 'ptr': sorted(ptr)}, open(f'{R}/build/layout.json', 'w'))
print('union:', len(extra), len(ptr))
