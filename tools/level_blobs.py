#!/usr/bin/env python3
"""Build one level's two stages (env LEVEL=n and AB_OUT=build/L<n>, which tools/make_disc.py sets) and keep what the disc needs in $AB_OUT/blobs.pkl: the compressed
files of the first stage (z), of the second (zb) and the entry points.   usage: level_blobs.py"""
import os, pickle, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_bbc, make_game_disc as D, util
O = build_bbc.O; OB = O + 'B'
start = build_bbc.main()[0]; z = D.blobs(); build_bbc.stage_b(); zb = D.stage_b_blobs()
pickle.dump({'z': z, 'zb': zb, 'start': start, 'newlevel': util.symbols(f'{O}/low.dbg')['newlevel'], 'resume': util.symbols(f'{OB}/low.dbg')['resume']}, open(f'{O}/blobs.pkl', 'wb'))
print(f'level {os.environ.get("LEVEL")}: stage A {sum(len(v) for v in z.values())} bytes, stage B {sum(len(v) for v in zb.values())} bytes')
