#!/usr/bin/env python3
"""Which characters (and colours) a level's code puts on the character screen that the map does not have (level 1: the graves and their pieces; level 2: the snake...).
Found by playing the level with seeded random input on the headless BBC logic build (tools/logic_sim.BbcGame) and comparing the logic's screen with the map's after every frame.
The result is cached in build/glyphs<level>.json; the renderer draws exactly these (bbc_data.glyph_files).   usage: glyph_scan.py level"""
import json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
R = os.path.dirname(HERE)
SCRC, SCRS, SCRM = 0x9800, 0x9C00, 0xA800

def scan(level, frames=12000, seeds=(5, 6, 7)):
    import logic_sim
    pairs = {}; rows = set(); cols = set()
    for k, sd in enumerate(seeds):
        g = logic_sim.BbcGame(level=level, build=(k == 0)); g.start_level(level)      # (a fresh machine for each seed)
        rnd = random.Random(sd); held = {}
        for f in range(frames):
            if f % 25 == 0:
                held = {('RIGHT', 0): rnd.random() < .7, ('LEFT', 0): rnd.random() < .2, ('FIRE', 0): rnd.random() < .5, ('UP', 0): rnd.random() < .25, ('DOWN', 0): rnd.random() < .15}
            g.joy = {k: int(v) for k, v in held.items()}
            g.frame(); m = g.m
            for i in range(800):
                c = m[SCRS + i]
                if c != m[SCRM + i]:
                    pairs[(c, m[SCRC + i] & 15)] = pairs.get((c, m[SCRC + i] & 15), 0) + 1; rows.add(i // 40); cols.add(i % 40)
    return dict(pairs=sorted(pairs), rows=[min(rows), max(rows)] if rows else [0, 0])

def play(level, frames=60000, seeds=(5, 6, 7)):
    """play the whole level with an auto-player that cannot be hurt, through the end of the level (hal_tick.s HAL_FRAME: the end monster, its explosion, the end sequence), and record:
    the man frames (frame, facing) and enemy frames shown, per phase of HAL_FRAME (ENDPH), and the characters the level code puts on the screen"""
    import logic_sim
    pairs = {}; rows = set(); men = {}; en = {}; done = []
    for k, sd in enumerate(seeds):
        g = logic_sim.BbcGame(level=level, build=(k == 0)); g.start_level(level); S = g.S; g.m[S['ENDON']] = 1; g.m[0x0A00] = 1          # (STAGE: as if the second stage had been loaded)
        rnd = random.Random(sd); held = {}; m = g.m; endf = 0; fin = None
        for f in range(frames):
            if f % 25 == 0:
                held = {('RIGHT', 0): rnd.random() < .75, ('LEFT', 0): rnd.random() < .1, ('FIRE', 0): rnd.random() < .6, ('UP', 0): rnd.random() < .25, ('DOWN', 0): rnd.random() < .1}
            g.joy = {kk: int(v) for kk, v in held.items()}
            if f % 10 == 0: g.joy[('FIRE', 0)] = int(f % 20 == 0)
            m[S['BLANKING']] = 255                                      # cannot be hurt
            m[S['LIVES']] = 3
            if k % 2 and m[S['ENDPH']] == 3 and sd % 2: m[S['ALTERED']] = 255
            g.call('frame_irq'); g.call('HAL_FRAME'); g.set('SYNC', (g.v('SYNC') + 1) & 255)
            ph = m[S['ENDPH']]
            if ph == 1:
                endf += 1
                if endf > 3000: m[S['KILLED']] = 1                      # (the end monster has had its chance: killed)
            if f % 2 == 0 or ph:
                men.setdefault(ph, set()).add((g.v('FRAME', 0), g.v('DIR', 0)))
                for i in (2, 3, 4):
                    if g.v('ENEMY', i): en.setdefault(ph, set()).add(g.v('FRAME', i))
            for i in range(800):
                c = m[SCRS + i]
                if c != m[SCRM + i]: pairs[(c, m[SCRC + i] & 15)] = 1; rows.add(i // 40)
            if m[S['LVLEND']]: fin = (f, m[S['LVLEND']]); break
        done.append(fin)
    return dict(pairs=sorted(pairs), rows=[min(rows), max(rows)] if rows else [0, 0], men={str(p): sorted(v) for p, v in men.items()}, enemy={str(p): sorted(v) for p, v in en.items()}, done=done)

def cached(level):
    """the play() result, run in a subprocess with its own build directory (AB_OUT) so it cannot disturb the real build"""
    import subprocess
    p = f'{R}/build/glyphs{level}.json'
    srcs = [f'{R}/upstream/GAME/LEVEL{level}.PDS', __file__]
    if os.path.exists(p) and os.path.getmtime(p) > max(map(os.path.getmtime, srcs)): return json.load(open(p))
    env = dict(os.environ, AB_OUT=f'{R}/build/scan{level}')
    subprocess.check_call([sys.executable, '-I', __file__, str(level)], env=env)
    return json.load(open(p))

if __name__ == '__main__':
    level = int(sys.argv[1]); d = play(level)
    os.makedirs(f'{R}/build', exist_ok=True); json.dump(d, open(f'{R}/build/glyphs{level}.json', 'w'))
    print(len(d['pairs']), 'pairs, rows', d['rows'], 'finished', d['done']); print({k: len(v) for k, v in d['men'].items()}, {k: len(v) for k, v in d['enemy'].items()})
