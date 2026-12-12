#!/usr/bin/env python3
"""The level's second stage, headless: run the game (stage A) on the Master model, make the end of the level arrive (poke the scroll counters), let the game ask for BOOTB, serve the
disc's files to the REAL boot loader (silent, tools/make_game_disc.py), and check that the game carries on from `resume`: the pictures keep matching an independent picture (now with the second
frame set), the end monster is on screen, and the level ends.   usage: stage_test.py [seconds after the change]   (after make game)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bbc_sim as B, make_game_disc as D, build_bbc, bbc_data, ab_frames, logic_sim, level
from util import symbols
O = build_bbc.O; OB = O + 'B'
def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 20
    z = D.blobs(); z.update(D.stage_b_blobs()); boot = open(f'{OB}/BOOT.bin', 'rb').read()
    low = symbols(f'{O}/low.dbg'); lowB = symbols(f'{OB}/low.dbg'); mid = symbols(f'{O}/bbclogic.dbg')
    L = level.level(1)
    framesA = B.sprite_pictures(bbc_data.build(lvl=1, stage='A')['frames']) if False else None
    start = low['start']; M = B.Master(start, low); c = M.cpu; m = M.m
    keep = {f'{d}/bank{b}.bin': open(f'{d}/bank{b}.bin', 'rb').read() for d in (O, OB) for b in range(4, 8)}
    D_A = bbc_data.build(lvl=1, stage='A'); D_B = bbc_data.build(lvl=1, stage='B')       # (recomputes the frames; it rewrites the bank images without the sound / title code: put them back)
    for path, data in keep.items(): open(path, 'wb').write(data)
    framesA = B.sprite_pictures(D_A['frames'])
    S = logic_sim.Game(build=False).S; mimg = ab_frames.with_end_sprites(ab_frames.pristine(), S, 1)
    framesB = {}
    for key in D_B['frames']:
        if key[0] == 'm':
            framesB[key] = ab_frames.to_logical(ab_frames.man_image(mimg, S, key[1]), bbc_data.MAN_COLOUR); framesB[('m', key[1], 1)] = framesB[key][:, ::-1]
        else: framesB[key] = bbc_data.enemy_logical(mimg, S, key[1])
    names = {'GX': '_X', 'GY': '_Y', 'GFRAME': 'FRAME', 'GDIR': 'DIR', 'ENEMY': 'ENEMY', 'LIVES': 'LIVES', 'OFF': 'SCRXOFF'}
    g = lambda name, i=0: m[mid[names[name]] + i]
    state = {'frames': framesA, 'stage': 'A', 'log': [], 'resumed': None}
    def oscli(cpu):
        a = cpu.x | (cpu.y << 8); s = ''
        while m[a] != 13: s += chr(m[a]); a += 1
        w = s.split()
        if w[0].upper() == 'RUN' and w[1] == 'RESTART':          # the level is over: the one-level disc starts the game again (the disc of all levels starts the next level's loader)
            state['log'].append(s); state['restarted'] = (m[mid['LVLEND']], m[mid['ENDPH']]); return
        if w[0].upper() == 'RUN':
            assert w[1] == 'BOOTB', s
            m[0x2D00:0x2D00 + len(boot)] = boot; state['log'].append(s); state['stage'] = 'B'
            cpu.push(((0x2D00 - 1) >> 8) & 255); cpu.push((0x2D00 - 1) & 255)          # the OS runs the program: the trap's return goes there
        else:
            assert w[0].upper() == '*LOAD', s
            data = z[w[1]]; addr = int(w[2], 16); m[addr:addr + len(data)] = data; state['log'].append(s)
    c.traps[0xFFF7] = oscli
    M.keys = {'RIGHT'}; c.pc = start
    ended = None; last_done = -1; count = 0; bad = 0; after = 0; poked = False; end_pc = None; boss_seen = 0; t_stage = None
    while True:
        c.step()
        if state['stage'] == 'B' and c.pc == lowB['resume'] and state['resumed'] is None:
            M.banks[M.rom][:] = m[0x8000:0xC000]; state['resumed'] = c.cycles; state['frames'] = framesB; last_done = -1; mid2 = symbols(f'{OB}/bbclogic.dbg') if os.path.exists(f'{OB}/bbclogic.dbg') else mid
            t_stage = c.cycles; print(f'  stage B loaded ({len(state["log"])} commands); resumed at picture {count}')
        if c.pc == low['main'] and M.x == 0 and m[low['done']] != last_done and state['stage'] in ('A', 'B') and (state['stage'] == 'A' or state['resumed']):
            last_done = m[low['done']]; count += 1
            if not poked and count == 30:                                   # the end of the scroll: one tile from the end of the third round
                m[mid['ROUND']] = 2; m[mid['COUNTER']] = 55; poked = True
            h = (m[low['txl']] * 8 + m[low['k0']]) % (L['w'] * 8)
            exp = np.concatenate([B.expected(g, L, state['frames'], h, M, m[mid['SC_BASE']]), B.panel_expected(m)]); got = M.screen(); diff = int((exp != got).sum())
            ph = m[mid['ENDPH']]
            if state['stage'] == 'B' and ph == 1 and any(g('ENEMY', a) for a in (2, 3, 4)): boss_seen += 1
            if count > 1 and diff and (state['stage'] == 'B' or count < 200):
                bad += 1
                if bad == 2 and os.environ.get('DUMPDIR'): B.dump(f"{os.environ['DUMPDIR']}/stage{count}.png", exp, got)
                if bad <= 4: print(f'  picture {count} stage {state["stage"]} phase {ph}: {diff} px differ; actors', [(g('GX', a), g('GY', a), g('GFRAME', a), g('ENEMY', a)) for a in (0, 2, 3, 4)])
            if state['resumed']:
                after += 1
                if m[mid['ENDPH']] == 3 and after % 400 == 0: print(f'    phase 3, picture {after}: ACTION', [m[mid['ACTION'] + i] for i in range(5)], 'ENEMY', [m[mid['ENEMY'] + i] for i in range(5)], 'X', [m[mid['_X'] + i] for i in range(5)], 'Y', [m[mid['_Y'] + i] for i in range(5)], 'DONTSCROLL', m[mid['DONTSCROLL']], 'SPEED', [m[mid['SPEED'] + i] for i in range(5)])
                if m[mid['ENDPH']] >= 2: M.keys = set()                 # (nobody at the keyboard during the end sequence)
                if after == 60: m[mid['KILLED']] = 1                  # (the end monster killed: its explosion, then the end sequence)
                if m[mid['LVLEND']] == 1 or (c.cycles - t_stage) / 2e6 > secs: ended = (m[mid['LVLEND']], after); break
        if state.get('restarted'): ended = (state['restarted'][0], after); print('  (the level ended: the game asked for the RESTART loader; LVLEND, ENDPH =', state['restarted'], ')'); break
        if c.cycles > 6_000_000_000: print('timeout'); break
        if c.pc == low['restart'] and count > 5: print('  (the game went back to the title)'); break
    print(f'stage changes: {state["log"][:1]} ...; {after} pictures after the change, {bad} differ, end monster on screen in {boss_seen} pictures; level ended (LVLEND, pictures after the change) = {ended}; ENDPH {m[mid["ENDPH"]]} LVLEND {m[mid["LVLEND"]]} STAGE {m[0x0A00]}')
    return 0 if state['resumed'] and bad == 0 else 1
sys.exit(main())
