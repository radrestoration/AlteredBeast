#!/usr/bin/env python3
"""Tearing check for the scroll step.  Models the 6845 beam (312 lines x 128 cycles per frame, playfield lines 0-159, vsync at line 248, start address latched at the frame
boundary), the OS vsync wait (OSBYTE 19) and the user VIA timer 1 that wait_win reads (started just after a vsync, period 19968 us), then checks that every ring write made
by a scroll step (the playfield: 20 rows of the 16 KB ring at $4000; the panel is not in the ring) (wait_win ... commit_done) lands after the old frame has scanned that byte and before the new frame scans it.  Margins are in microseconds.
usage: beam_check.py [seconds]   (env RS0 = ring start offset, as for bbc_sim)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbc_sim, build_bbc
from util import symbols
O = bbc_sim.O
F = 39936; LINE = 128; VSYNC_LINE = 248; DELTA = 60            # cycles per frame / line, vsync line, OSBYTE 19 return latency (cycles after the vsync)
def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 6
    start = build_bbc.main()[0]; low = symbols(f'{O}/low.dbg')
    M = bbc_sim.Master(start, low); c = M.cpu; c.pc = start; M.keys = {'RIGHT'}
    st = dict(B0=None, Tw=None, ep=False, writes=[], Tc=None, starts=[(0, 0x4000)], res=[])
    def vsync_wait(cpu):                                   # OSBYTE 19: advance to the next vsync (+ latency)
        if cpu.a == 19:
            if st['B0'] is None: st['B0'] = cpu.cycles - VSYNC_LINE * LINE - DELTA
            else:
                k = (cpu.cycles - st['B0'] - VSYNC_LINE * LINE - DELTA) // F + 1
                cpu.cycles = st['B0'] + k * F + VSYNC_LINE * LINE + DELTA
        else: M._osbyte(cpu)
    c.traps[0xFFF4] = vsync_wait
    def wait_win(cpu):                                     # the counter test of wait_win: spin until timer 1 shows the beam below the picture
        p = ((cpu.cycles - st['Tw']) % F) / 2              # microseconds into the timer period
        if p < 16894: cpu.cycles += int((16894 - p) * 2)
        elif p >= 18944: cpu.cycles += int((F / 2 - p + 16894) * 2)
        st['ep'] = True; st['writes'] = []; st['Tc'] = None
    c.traps[low['wait_win']] = wait_win
    def hook(a, v):
        if a == 0xFE65: st['Tw'] = c.cycles
        elif a == 0xFE01 and M.sel == 13:
            S = ((M.crtc[12] << 8) | v) << 3; st['starts'].append((c.cycles, S))
            if st['ep']: st['Tc'] = c.cycles
        elif st['ep'] and M.x == 1 and 0x4000 <= a < 0x8000: st['writes'].append((c.cycles, a))
    c.write_hooks.append(hook)
    def S_at(t):
        s = 0x4000
        for tw, S in st['starts']:
            if tw < t: s = S
        return s
    def scan(a, S, B):
        off = (a - S) % 0x4000
        if off >= 12800: return None
        row, r = divmod(off, 640); return B + (row * 8 + r % 8) * LINE + (r // 8)
    def check():
        B0 = st['B0']; Tc = st['Tc']; fnew = (Tc - B0) // F + 1
        Bold = B0 + (fnew - 1) * F; Bnew = B0 + fnew * F
        Sold = S_at(Bold); Snew = S_at(Bnew)
        vo = vn = 0; mo = mn = 1e9; rows = set()
        for t, a in st['writes']:
            so = scan(a, Sold, Bold); sn = scan(a, Snew, Bnew)
            if so is not None:
                m = (t - so) / 2; mo = min(mo, m)
                if m < 0: vo += 1; rows.add(((a - Sold) % 0x4000) // 640)
            if sn is not None:
                m = (sn - t) / 2; mn = min(mn, m)
                if m < 0: vn += 1; rows.add(((a - Snew) % 0x4000) // 640)
        st['res'].append((len(st['writes']), vo, vn, round(mo), round(mn), sorted(rows)))
    limit = int(secs * 2_000_000)
    while c.cycles < limit:
        c.step()
        if st['ep'] and c.pc == low['commit_done']:
            st['ep'] = False
            if st['Tc'] is not None: check()
    print('writes  written-before-old-scan  written-after-new-scan  min-slack-old(us)  min-slack-new(us)  rows')
    for r in st['res']: print(*r)
    bad = [r for r in st['res'] if r[1] or r[2]]
    print(f'{len(st["res"])} steps checked, {len(bad)} with a tear')
if __name__ == '__main__': main()
