#!/usr/bin/env python3
"""Run the real BBC build (LOW.bin + MID.bin + sideways banks, as the disc loads them) headless on sim6502 with a model of the Master: sideways RAM banks (ROMSEL),
shadow screen RAM (ACCCON.X), the CRTC start address, and the few OS calls it uses (OSWRCH, OSBYTE &81 INKEY, OSWORD 1 clock) stubbed.  The screen is decoded
through the CRTC start address and the 20 KB wrap and compared with an independent picture of the same game state (background from the level data, actors from the
game's own variables drawn straight from the C64 sprite data with the same rules).
usage: bbc_sim.py [seconds]
Test knobs (environment): KEYS=RIGHT,DOWN... keys held; PUNCH=1 hold KEYS (default DOWN) and tap fire; POKEX=1 park player 1 at the screen edges, facing both ways;
DIE=1 take the last life at picture 40 (game over and restart); OVERLAP=1 move player 1 on and around the enemies; DUMPDIR=dir write PNGs (expected | got | differences) of the first failing pictures; RS0 / TX0 (see build_bbc) start the ring / the map further round."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim6502 import CPU
import build_bbc, bbc_data, level, ab_frames, logic_sim
from util import symbols, write_png
R = build_bbc.R; O = build_bbc.O
KEYS = {'UP': 0x39, 'DOWN': 0x29, 'LEFT': 0x19, 'RIGHT': 0x79, 'FIRE': 0x62, 'COLON': 0x48, 'SLASH': 0x68, 'Z': 0x61, 'X': 0x42, 'RETURN': 0x49}   # internal key numbers
class Master:
    def __init__(self, start, syms):
        self.cpu = CPU(); self.m = self.cpu.m; self.S = syms; self.shadow = bytearray(0x5000); self.x = 0
        self.banks = {b: bytearray(open(f'{O}/bank{b}.bin', 'rb').read()) for b in range(4, 8)}; self.rom = 4
        low = open(f'{O}/LOW.bin', 'rb').read(); self.m[0x0E00:0x0E00 + len(low)] = low
        mid = open(f'{O}/MID.bin', 'rb').read(); self.m[0x3000:0x3000 + len(mid)] = mid
        self.m[0x8000:0xC000] = self.banks[4]
        self.crtc = {12: 0, 13: 0}; self.sel = 0; self.vdu = []; self.keys = set(); self.start = start; self.oslog = []
        c = self.cpu; c.write_hooks.append(self._hook)
        c.traps[0xFFEE] = lambda cpu: self.vdu.append(cpu.a)
        c.traps[0xFFF4] = self._osbyte; c.traps[0xFFF1] = self._osword
        if 'title' in syms: c.traps[syms['title']] = lambda cpu: None          # nobody at the keyboard: the title screen is passed straight through (tools/attract_test.py tests it)
    def _hook(self, a, v):
        m = self.m
        if a == 0xFE65:                                  # user VIA timer 1 (the beam-position timer): the model has no beam, so it always reads 'in the blank'
            m[0xFE65] = 5
        elif a == 0xFE30:
            self.banks[self.rom][:] = m[0x8000:0xC000]; self.rom = v & 15; m[0x8000:0xC000] = self.banks[self.rom]
        elif a == 0xFE34:
            x = (v >> 2) & 1
            if x != self.x:
                main = bytes(m[0x3000:0x8000]); m[0x3000:0x8000] = self.shadow; self.shadow[:] = main; self.x = x
        elif a == 0xFE00: self.sel = v
        elif a == 0xFE01: self.crtc[self.sel] = v
    def _osbyte(self, cpu):
        if cpu.a == 0x81:
            key = cpu.x ^ 0xFF; pressed = any(KEYS[k] == key for k in self.keys); cpu.x = 0xFF if pressed else 0; cpu.y = 0xFF if pressed else 0
    def _osword(self, cpu):
        if cpu.a == 1:                                   # read system clock (centiseconds), 5 bytes
            cs = cpu.cycles // 20000; p = cpu.x | (cpu.y << 8)
            for i in range(5): self.m[p + i] = (cs >> (8 * i)) & 255
    def screen(self):
        """160 x 160 logical colours through the CRTC start address (the shadow array holds the screen while ACCCON.X = 0)"""
        mem = self.shadow if self.x == 0 else None
        assert mem is not None
        S = ((self.crtc[12] << 8) | self.crtc[13]) << 3; img = np.zeros((200, 160), np.uint8)
        for r in range(25):
            for c in range(80):
                for line in range(8):
                    a = 0x3000 + ((S - 0x3000 + 640*r + 8*c + line) % 0x5000)
                    l, rr = level.unpack(mem[a - 0x3000]); y = r*8 + line; img[y, 2*c], img[y, 2*c+1] = l, rr
        return img
PCHR = open(f'{R}/upstream/GAME/GRAPHICS/PANNEL.CHR', 'rb').read()
def panel_expected(m):
    img = np.zeros((40, 160), np.uint8)
    for idx in range(200):
        pr, pc = divmod(idx, 40); ch = m[0x2E00 + idx]; co = m[0x2F00 + idx] & 7; pal = [0, level.C2B[11], level.C2B[12], level.C2B[co]]
        for line in range(8):
            b = PCHR[ch*8 + line]
            for x in range(4): img[pr*8 + line, pc*4 + x] = pal[(b >> (6 - 2*x)) & 3]
    return img
def graves(img, M, L, h, scb):
    """over the background: the cells where the logic's character screen has a grave character the map does not have"""
    bank = M.m[0x8000:0xC000] if M.rom == 7 else M.banks[7]
    gd = bbc_data.glyph_dict(int(os.environ.get('LEVEL', 1)))
    for r in range(20):
        for n in range(39):
            c = bank[0x1C00 + r*40 + n]
            if c == bank[0x2800 + r*40 + n] or c not in gd: continue
            for half in range(2):
                u = (2 * ((n + scb) % (L['w'] * 4)) + half - h) % (L['w'] * 8)
                if u < 80: img[r*8:r*8 + 8, 2*u:2*u + 2] = gd[c][:, half*2:half*2 + 2]
MISSING = set()                 # frames the game asked for that are not on the disc (or are blank on the C64 too)
def expected(g, L, frames_lg, h, M, scb):
    """independent picture: background at ring column h, then the actors drawn from the game's variables (enemies first, then player 1)"""
    img = level.reference(L, h)
    graves(img, M, L, h, scb)
    def put(lg, X, Y):
        px = 2 * ((X - 16) >> 1); py = Y - 50
        for y in range(lg.shape[0]):
            for x in range(lg.shape[1]):
                if lg[y, x] != 255 and 0 <= py + y < 160 and 0 <= px + x < 160: img[py + y, px + x] = lg[y, x]
    for a in (2, 3, 4, 0):
        X = g('GX', a); Y = g('GY', a)
        if X >= 168: continue
        X += (g('OFF', a) + 128) % 256 - 128                  # scroll movement the screen does not show yet
        if a < 2:
            if not g('LIVES', a): continue
            key = ('m', g('GFRAME', a), 1 if g('GDIR', a) else 0)
        else:
            if not g('ENEMY', a): continue
            key = ('e', g('GFRAME', a))
        if key in frames_lg: put(frames_lg[key], X, Y)
        else: MISSING.add(key[:2])
    return img
def sprite_pictures(frames):
    """the expected pixels of every converted frame, composed again from the C64 program's memory"""
    S = logic_sim.Game(build=False).S; m = ab_frames.pristine(); out = {}
    for key in frames:
        if key[0] == 'm':
            out[key] = ab_frames.to_logical(ab_frames.man_image(m, S, key[1]), bbc_data.MAN_COLOUR)
            out[('m', key[1], 1)] = out[key][:, ::-1]                 # left-facing = the mirror image (the game draws it mirrored)
        else:
            out[key] = bbc_data.enemy_logical(m, S, key[1])
    return out
def dump(path, exp, got):
    pal = np.concatenate([level.RGB[:8], [(40, 40, 40)]]).astype(np.uint8)
    gap = np.full((exp.shape[0], 4, 3), 128, np.uint8)
    mark = np.where((exp != got)[..., None], np.array((255, 128, 0), np.uint8), pal[np.minimum(got, 8)])
    write_png(path, np.concatenate([pal[np.minimum(exp, 8)], gap, pal[np.minimum(got, 8)], gap, mark], axis=1).repeat(3, 0).repeat(3, 1))
EDGE_X = [4, 8, 12, 16, 17, 18, 20, 24, 30, 40, 150, 156, 160, 164, 167, 100]
def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 6
    start, D = build_bbc.main(); L = D['L']
    low = symbols(f'{O}/low.dbg'); mid = symbols(f'{O}/bbclogic.dbg')
    M = Master(start, low); c = M.cpu; m = M.m
    frames_lg = sprite_pictures(D['frames'])
    names = {'GX': '_X', 'GY': '_Y', 'GFRAME': 'FRAME', 'GDIR': 'DIR', 'ENEMY': 'ENEMY', 'LIVES': 'LIVES', 'OFF': 'SCRXOFF'}
    def g(name, i=0): return m[mid[names[name]] + i]
    env = os.environ; M.keys = set(env.get('KEYS', 'RIGHT').split(',')); c.pc = start
    carried = {'ALTERED': [0, 0], 'BALLS': [1, 0], 'HITS': [5, 0], 'LIVES': [2, 0], 'SCORELO': [0x12, 0], 'SCOREMI': [0x34, 0], 'SCOREHI': [0x05, 0]}
    if env.get('NEWLEVEL'):                         # entered as the next level's loader does: no title, what the player earned in the level before is in PERSIST
        for k, (name, v) in enumerate(carried.items()):
            for i in range(2): m[0x0A40 + 2 * k + i] = v[i]
        m[0x0A4E] = 0; c.pc = low['newlevel']
    last_done = -1; count = 0; bad = 0; first_bad = None; dumped = 0; prev_pc = None
    while c.cycles < int(secs * 2_000_000):
        c.step()
        if c.pc == low['main'] and prev_pc != low['main'] and M.x == 0 and m[low['done']] != last_done:       # a picture is complete
            last_done = m[low['done']]; count += 1
            h = (m[low['txl']] * 8 + m[low['k0']]) % (L['w'] * 8)
            exp = np.concatenate([expected(g, L, frames_lg, h, M, m[mid['SC_BASE']]), panel_expected(m)]); got = M.screen(); diff = int((exp != got).sum())
            if env.get('TRACE') and abs(count - int(env['TRACE'])) < 5: print(f'  trace {count}: diff {diff} man (x, y, frame, dir) ' + str((g('GX'), g('GY'), g('GFRAME'), g('GDIR'))))
            if diff:
                bad += 1
                if first_bad is None: first_bad = (count, diff, h)
                if count > 1 and dumped < 6: print(f'  picture {count}: actors (x, y, frame, dir, enemy) ' + str([(g('GX', a), g('GY', a), g('GFRAME', a), g('GDIR', a), g('ENEMY', a)) for a in (0, 2, 3, 4)]))
                if env.get('DUMPDIR') and count > 1 and dumped < 6: dump(f"{env['DUMPDIR']}/diff{count}.png", exp, got); dumped += 1
            if env.get('DIE') and count == 40: m[mid['LIVES']] = 0     # game over: a new game follows
            if env.get('BEAST'): m[mid['ALTERED']] = 255            # player 1 as the altered beast
            if env.get('POKEX'):                                    # (poked after the comparison: it shows in the next picture)
                m[mid['_X']] = EDGE_X[count % len(EDGE_X)]; m[mid['DIR']] = 255 if (count // len(EDGE_X)) & 1 else 0
            if env.get('OVERLAP'):                                  # park player 1 on and around an enemy, so the boxes overlap
                on = [a for a in (2, 3, 4) if g('ENEMY', a) and 30 < g('GX', a) < 160]
                if on: m[mid['_X']] = g('GX', on[count // 20 % len(on)]) + (count % 13) - 6; m[mid['DIR']] = 255 if count & 16 else 0
            if env.get('PUNCH'):
                M.keys = set(env.get('KEYS', 'DOWN').split(',')) | ({'FIRE'} if count % 8 < 4 else set())
        prev_pc = c.pc
    if env.get('NEWLEVEL'):
        got = {n: [m[mid[n] + i] for i in range(2)] for n in carried}; ok = got == carried and m[mid['LEVEL']] == int(env.get('LEVEL', 1))
        print('carried over to level', m[mid['LEVEL']], ':', 'ok' if ok else f'WRONG {got}')
        if not ok: return 1
    print(f'{count / secs:.1f} pictures/s')
    print(f'{count} pictures checked, {bad} with differences' + (f' (first: render {first_bad[0]}, {first_bad[1]} px, h={first_bad[2]})' if first_bad else ''))
    print('frames asked for but not converted:', sorted(MISSING) or 'none')
    return 1 if bad > 1 else 0                                      # (the first picture is taken part-way through start-up)
if __name__ == '__main__': sys.exit(main())
