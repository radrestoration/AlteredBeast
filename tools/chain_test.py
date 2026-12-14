#!/usr/bin/env python3
"""The whole game chained, headless: level 1's files (from build/L1) start the real game on the Master model; the end of each level is brought forward (the map counter is advanced
while the scroll runs), the player cannot be killed, the end monster is killed a moment after it comes, and every disc command the game issues is served from build/AB-GAME.dsd
by the REAL loaders (stage B: RUN BOOTB / L<n>Y; next level: RUN L<n+1>X).  Checks, level by level: the second stage loads and the game resumes in it, the boss and end sequence
run to LVLEND = 1, the next level's loader starts the game at `newlevel` with score / lives / balls / hits / beast kept, no run-away (picture budgets per phase), and after
level 5 the game asks for the RESTART loader.   usage: chain_test.py [first level [last level]]   (after make disc)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbc_sim as B, dfs, util, pickle
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fs = dfs.read_image(f'{R}/build/AB-GAME.dsd')
first, last = (int(sys.argv[1]) if len(sys.argv) > 1 else 1), (int(sys.argv[2]) if len(sys.argv) > 2 else 5)
CARRY = ['ALTERED', 'BALLS', 'HITS', 'LIVES', 'SCORELO', 'SCOREMI', 'SCOREHI']
PICTURE_BUDGET = {'A': 5000, 'B': 4000}                  # pictures a stage may take (after the end has been brought forward)

def tables(n):
    d = f'{R}/build/L{n}'
    return {'dir': d, 'low': util.symbols(f'{d}/low.dbg'), 'mid': util.symbols(f'{d}/bbclogic.dbg'), 'bl': pickle.load(open(f'{d}/blobs.pkl', 'rb')),
            'lowB': util.symbols(f'{d}B/low.dbg')}
T = {n: tables(n) for n in range(first, last + 1)}
n = first
B.O = T[n]['dir']
M = B.Master(T[n]['bl']['start'] if n == 1 else T[n]['bl']['newlevel'], T[n]['low']); c = M.cpu; m = M.m
cur = {'n': n}
S = lambda: {**T[cur['n']]['mid'], **T[cur['n']]['low']}
def var(name, i=0): return m[S()[name] + i]
state = {'stage': 'A', 'log': [], 'carry': None, 'done': False, 'ok': True}
def fail(msg): print('  FAIL:', msg); state['ok'] = False

def oscli(cpu):
    a = cpu.x | (cpu.y << 8); s = ''
    while m[a] != 13: s += chr(m[a]); a += 1
    w = s.split(); state['log'].append(s)
    if w[0].upper() == '*LOAD':
        data = dfs.lookup(fs, w[1])[2]; addr = int(w[2], 16); m[addr:addr + len(data)] = data; return
    assert w[0].upper() == 'RUN', s
    load, ex, data = dfs.lookup(fs, w[1])
    base = w[1].split('.')[-1]
    if base.endswith('X') and cur['n'] == last and last < 5:
        state['done'] = 'next'; return                                     # (a partial run stops at the next level's loader)
    if base == 'RESTART':
        state['done'] = 'restart'; return
    m[load:load + len(data)] = data
    cpu.push(((ex - 1) >> 8) & 255); cpu.push((ex - 1) & 255)             # the OS runs the program: the trap's return goes there
    if base.endswith('Y') or base == 'BOOTB': state['stage'] = 'loadingB'
    else:
        state['stage'] = 'loadingNext'; state['carry'] = [(k, var(k), var(k, 1)) for k in CARRY]
        state['carry_score'] = state['carry']
c.traps[0xFFF7] = oscli

M.keys = {'RIGHT'}; c.pc = T[n]['bl']['start'] if n == 1 else T[n]['bl']['newlevel']
if n != 1:                                                                  # entered as the loader does (no carried state to check)
    for i, k in enumerate(CARRY): pass
last_done = -1; pic = {'A': 0, 'B': 0}; total = 0; after_b = 0; t0 = c.cycles
print(f'level {n}: start')
while not state['done'] and state['ok']:
    c.step()
    pc = c.pc; t = T[cur['n']]
    if state['stage'] == 'loadingB' and pc == t['bl']['resume']:
        M.banks[M.rom][:] = m[0x8000:0xC000]; state['stage'] = 'B'; last_done = -1; after_b = 0
        print(f'  level {cur["n"]}: stage B loaded ({len(state["log"])} commands so far), resumed after {pic["A"]} pictures')
    elif state['stage'] == 'loadingNext' and pc == T.get(cur['n'] + 1, {'bl': {'newlevel': -1}})['bl']['newlevel']:
        M.banks[M.rom][:] = m[0x8000:0xC000]; cur['n'] += 1; t = T[cur['n']]; B.O = t['dir']; M.S = t['low']
        for addr in [a for a in list(c.traps) if a not in (0xFFF7, 0xFFF4, 0xFFF1, 0xFFEE, 0xFFE3)]: del c.traps[addr]
        if 'title' in t['low']: c.traps[t['low']['title']] = lambda cpu: None
        state['stage'] = 'A'; last_done = -1; pic = {'A': 0, 'B': 0}; state['entered'] = True; M.keys = {'RIGHT'}
        print(f'level {cur["n"]}: entered at newlevel')
    elif state['stage'] in ('A', 'B') and pc == t['low']['main'] and M.x == 0 and m[t['low']['done']] != last_done:
        last_done = m[t['low']['done']]; pic[state['stage']] += 1; total += 1; sv = S()
        if state.pop('entered', False):                                        # the first picture of the new level: the carried state is there
            for k, a, b in state['carry']:
                if (var(k), var(k, 1)) != (a, b): fail(f'{k} was {a},{b} before the level change, {var(k)},{var(k, 1)} after')
            print(f'  carried over: ' + ', '.join(f'{k}={a:02x}' for k, a, b in state['carry']) + f'; LEVEL = {var("LEVEL")}')
            if var('LEVEL') != cur['n']: fail(f'LEVEL = {var("LEVEL")}')
        if pic[state['stage']] > PICTURE_BUDGET[state['stage']]: fail(f'level {cur["n"]} stage {state["stage"]}: no end after {pic[state["stage"]]} pictures (ENDPH {var("ENDPH")}, ENDSCROLL {var("ENDSCROLL")}, ROUND {var("ROUND")}, COUNTER {var("COUNTER")})'); break
        if pic[state['stage']] % 8 == 0:
            m[sv['LIVES']] = max(m[sv['LIVES']], 3); m[sv['HITS']] = 0              # cannot be killed
        if state['stage'] == 'A' and not var('ENDSCROLL') and var('ENDPH') == 0:
            w = m[sv['SIZE1TABLE'] + var('LEVEL') - 1]
            if 2 <= var('COUNTER') < w - 3 and var('STRIP') == 0 and pic['A'] % 4 == 0: m[sv['COUNTER']] = w - 3          # the next rounds and the end come quickly
        if state['stage'] == 'B':
            after_b += 1
            if var('ENDPH') >= 2: M.keys = set()
            if after_b == 60 and var('ENDPH') == 1: m[sv['KILLED']] = 1
            if var('ENDPH') == 1 and after_b > 90 and not var('KILLED'): m[sv['KILLED']] = 1
        if var('LVLEND') == 1: state['lvlend'] = (cur['n'], pic['A'], pic['B'])
    if c.cycles > 40_000_000_000: fail('timeout'); break
    if state['done'] == 'restart' and cur['n'] != last: fail(f'RESTART before the last level ({cur["n"]})')
print('\ncommands:', state['log'])
want = 'restart' if last == 5 else 'next'
print(f'level reached {cur["n"]}, {total} pictures; end: {state["done"]}; ' + ('OK' if state['ok'] and state['done'] == want and cur['n'] == last else 'NOT OK'))
sys.exit(0 if state['ok'] and state['done'] == want and cur['n'] == last else 1)
