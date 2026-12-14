#!/usr/bin/env python3
"""Run Altered Beast's own C64 game program (translated by pds2ca65) headless in sim6502 and drive it like the hardware would: one raster IRQ
(sprite multiplexer, scroll tick) and one main-loop update (UPDATETOTAL: player/enemy movement) per 50 Hz frame, with scripted joystick input.
The C64 hardware registers are plain RAM here; only JOYGET (input) and the frame-sync wait are replaced.
usage: logic_sim.py [frames]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logicsim
import build_logic
R = build_logic.R; O = build_logic.O
SENT = 0xFFEF
class Game(logicsim.Game):                     # (rad-tools c64-on-bbc/sim/logicsim.py: symbols, loading the unit, v / set / word / call / run_until, start_level)
    SENT = 0xFFEF
    ZERO_REGS = True                                   # (a routine starts with A = X = Y = 0, as before)
    OUT = O
    NAME = 'ablogic'
    START_CALLS = ('NEWGAME', 'SETGAME', 'FIRSTLEVEL', 'LEVELSET')
    def build(self, level): return build_logic.build(level=level)
    def __init__(self, level=1, build=True):
        if build:
            r = self.build(level); assert r.returncode == 0, r.stderr[-1500:]
        super().__init__(self.OUT, self.NAME); c = self.cpu; self.joy = {}
        def joyget(cpu):                                   # JOYGET: arrays UP DOWN LEFT RIGHT FIRE for both ports from the script
            for i in (0, 1):
                for name in ('UP', 'DOWN', 'LEFT', 'RIGHT', 'FIRE'): self.m[self.S[name] + i] = 1 if self.joy.get((name, i)) else 0
        def sync(cpu): cpu.c = 0                           # FIFTY: wait for the frame flyback -> done
        c.traps[self.S['JOYGET']] = joyget
        if 'INTSFX' in self.S and self.S['INTSFX'] < 0x1000: c.traps[self.S['INTSFX']] = lambda cpu: None     # the C64 sound driver lives at $0478 (loaded from disc); without it that address holds other code
        if 'IRQ' in self.S: c.traps[self.S['FIFTY']] = sync
    def start_level(self, level=1):
        """what STARTGAME / PLAY do before the first frame (no title, no disc load, no intro)"""
        super().start_level(level, calls=self.START_CALLS, sets={'PLAYERS': 0}, after=lambda g: g.set('SCROLL', 1))
    def frame(self):
        """one 50 Hz frame: the raster IRQ (sprite multiplexer, scroll tick), then the main loop's UPDATETOTAL + CHECKFORSCROLL"""
        a = self.call('IRQ', irq=True) if 'IRQ' in self.S else self.call('frame_irq')
        b = self.call('UPDATETOTAL'); self.call('CHECKFORSCROLL')
        self.set('SYNC', (self.v('SYNC') + 1) & 255)
        return a + b
class BbcGame(Game):
    """the same game built from pieces + our layer (build_bbc_logic.py): no C64 hardware code"""
    OUT = os.environ.get('AB_OUT') or f'{R}/build/bbc'
    NAME = 'bbclogic'
    def build(self, level):
        import build_bbc_logic; return build_bbc_logic.build(level=level)
    def start_level(self, level=1):
        import bbc_data
        def load(g):
            for addr, data in bbc_data.level_files(level): g.m[addr:addr + len(data)] = data       # (bank 7 on the machine)
        logicsim.Game.start_level(self, level, calls=('NEWGAME', 'FIRSTLEVEL', 'LEVELSET', 'hal_setgame', 'screen_init'), sets={'PLAYERS': 0}, before=load, after=lambda g: g.set('SCROLL', 1))
def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    g = Game(); g.start_level(1); g.joy[('RIGHT', 0)] = 1
    print('symbols', {k: hex(g.S[k]) for k in ('IRQ', 'UPDATETOTAL', 'COUNTER', 'ROUND', 'SCROLL', 'XSCROLL', 'STRIP', '_X')})
    for f in range(n):
        cyc = g.frame()
        if f % 25 == 0:
            print(f'f{f:4d} cyc {cyc:6d} | man X={g.v("_X"):3d} Y={g.v("_Y"):3d} act={g.v("ACTION")} fr={g.v("FRAME")} | scroll={g.v("SCROLL")} xs={g.v("XSCROLL")} strip={g.v("STRIP")} counter={g.v("COUNTER")} round={g.v("ROUND")} | enemies {[(g.v("ENEMY",i), g.v("_X",i)) for i in (2,3,4)]}')
if __name__ == '__main__': main()
