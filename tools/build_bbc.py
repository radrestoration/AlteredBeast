#!/usr/bin/env python3
"""Build the BBC Master version's binaries into build/bbc: MID.bin (logic, load $3000), LOW.bin (renderer + main loop, load $0E00), bank4..7.bin (sideways RAM at $8000).
usage: build_bbc.py"""
import os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_bbc_logic as BL, bbc_data, sfx_build, toolcfg, radtools
from util import symbols
R = BL.R; O = BL.O
CA65, LD65 = toolcfg.tool('CA65'), toolcfg.tool('LD65')           # (CC65_HOME / tools.cfg, else PATH)
SYMS = {'NEWGAME': 'NEWGAME', 'FIRSTLEVEL': 'FIRSTLEVEL', 'LEVELSET': 'LEVELSET', 'hal_setgame': 'HAL_SETGAME', 'frame_irq': 'FRAME_IRQ', 'UPDATETOTAL': 'UPDATETOTAL',
        'CHECKFORSCROLL': 'CHECKFORSCROLL', 'TICKCNT': 'TICKCNT', 'EXPOK': 'EXPOK', 'GRDIRTY': 'GRDIRTY', 'ALTERED': 'ALTERED', 'BALLS': 'BALLS', 'HITS': 'HITS', 'SCORELO': 'SCORELO', 'SCOREMI': 'SCOREMI', 'SCOREHI': 'SCOREHI', 'LEVEL': 'LEVEL', 'PLAYERS': 'PLAYERS', 'SCROLL': 'SCROLL', 'SYNC': 'SYNC',
        'SETPANC': 'SETPANC', 'HAL_FRAME': 'HAL_FRAME', 'PRINTSCORES': 'PRINTSCORES', 'ENDON': 'ENDON', 'LVLEND': 'LVLEND', 'ENDPH': 'ENDPH', 'GX': '_X', 'GY': '_Y', 'GFRAME': 'FRAME', 'GDIR': 'DIR', 'ENEMY': 'ENEMY', 'LIVES': 'LIVES', 'BLANKING': 'BLANKING',
        'SCRXOFF': 'SCRXOFF', 'screen_init': 'SCREEN_INIT', 'sc_base': 'SC_BASE'}
def main():
    LVL = int(os.environ.get('LEVEL', 1))
    r = BL.build(level=LVL, hal=[f'{R}/bbc/hal_game.s', f'{R}/bbc/hal_tick.s']); assert r.returncode == 0, r.stderr[-1500:]
    sym = symbols(f'{O}/bbclogic.dbg')
    # MID.bin: the logic blocks at $3000..; they must be contiguous and fit below $8000
    segs = sorted((v, k[4:]) for k, v in sym.items() if k.startswith('ORG_') and 0x3000 <= v < 0x8000)
    mid = bytearray(); pos = 0x3000
    for addr, name in segs:
        b = open(next(os.path.join(O, e) for e in os.listdir(O) if e.lower() == name.lower() + '.bin'), 'rb').read()
        assert addr == pos, f'MID blocks not contiguous: {name} at ${addr:04X}, expected ${pos:04X}'
        mid += b; pos += len(b)
    assert pos <= 0x8000, f'MID overflows: ends at ${pos:04X}'
    open(f'{O}/MID.bin', 'wb').write(mid)
    with open(f'{O}/logic_syms.inc', 'w') as f:
        for ours, theirs in SYMS.items(): f.write(f'{ours} = ${sym[theirs.upper()]:04X}\n')
        f.write(f'START_ACT = {sym["START_ACT"]}\n' if 'START_ACT' in sym else '')
    if not os.path.exists(f'{O}/cmds.inc'): shutil.copy(f'{R}/bbc/cmds_default.inc', f'{O}/cmds.inc')      # (a level of the double-sided disc has its own, written by make_disc.py; NOT in bbc/: ca65 looks beside the including file first)
    data = bbc_data.build(lvl=LVL)
    open(f'{O}/logic_syms.inc', 'a').write(open(f'{O}/mapw.inc').read())
    subprocess.check_call([CA65, '-g', '-I', O, '-I', f'{R}/bbc', '-I', radtools.path('bbc'), *[x for k in ('RS0', 'TX0', 'BEAST', 'LEVEL') if os.environ.get(k) for x in ('-D', f'{"LVL" if k == "LEVEL" else k}={os.environ[k]}')], '-o', f'{O}/low.o', f'{R}/bbc/low.s'], cwd=R)
    subprocess.check_call([LD65, '-C', f'{R}/bbc/low.cfg', '-o', f'{O}/LOW.bin', f'{O}/low.o', '-m', f'{O}/low.map', '--dbgfile', f'{O}/low.dbg'], cwd=R)
    for part, bank, at in (('tab7', 7, 0xBC80), ('tit6', 6, 0xBE00)):      # what low.s puts in sideways RAM (low.cfg) goes into the bank images
        b = open(f'{O}/LOW.bin.{part}', 'rb').read() if os.path.exists(f'{O}/LOW.bin.{part}') else b''
        img = bytearray(open(f'{O}/bank{bank}.bin', 'rb').read()); assert b and not any(img[at - 0x8000:at - 0x8000 + len(b)]), (part, len(b))
        img[at - 0x8000:at - 0x8000 + len(b)] = b; open(f'{O}/bank{bank}.bin', 'wb').write(img)
    sfx = sfx_build.build(); img = bytearray(open(f'{O}/bank6.bin', 'rb').read())                 # the sound effects: bank 6 at $B400, under the title's code
    assert not any(img[0x3400:0x3400 + len(sfx)]) and 0xB400 + len(sfx) <= 0xBE00, 'sound effects do not fit bank 6'
    img[0x3400:0x3400 + len(sfx)] = sfx; open(f'{O}/bank6.bin', 'wb').write(img)
    low = os.path.getsize(f'{O}/LOW.bin')
    print(f'MID {len(mid)} bytes (${0x3000:04X}-${pos:04X}), LOW {low} bytes (${0xE00:04X}-${0xE00 + low:04X}), banks:', [os.path.getsize(f'{O}/bank{b}.bin') for b in range(4, 8)])
    start = symbols(f'{O}/low.dbg')['start']
    print(f'start = ${start:04X}'); return start, data
def stage_b(lvl=None):
    """the second stage of the level, for the end of it (hal_tick.s HAL_FRAME asks for it): another frame set (the end monster, its explosion and the end sequence + all man frames) and its tables.
    Needs the first stage built (logic, MID, symbols).  -> build/bbcB: LOW.bin, LOW.bin.tab7 (the frame tables that live in bank 7), bank4..6.bin (frame regions)"""
    lvl = lvl or int(os.environ.get('LEVEL', 1)); OB = O + 'B'
    data = bbc_data.build(lvl=lvl, stage='B')
    subprocess.check_call([CA65, '-g', '-I', OB, '-I', O, '-I', f'{R}/bbc', '-I', radtools.path('bbc'), *[x for k in ('RS0', 'TX0', 'BEAST', 'LEVEL') if os.environ.get(k) for x in ('-D', f'{"LVL" if k == "LEVEL" else k}={os.environ[k]}')], '-o', f'{OB}/low.o', f'{R}/bbc/low.s'], cwd=R)
    subprocess.check_call([LD65, '-C', f'{R}/bbc/low.cfg', '-o', f'{OB}/LOW.bin', f'{OB}/low.o', '-m', f'{OB}/low.map', '--dbgfile', f'{OB}/low.dbg'], cwd=R)
    img = bytearray(open(f'{OB}/bank6.bin', 'rb').read())                                          # bank 6 as it is: the title (and the sound effects) share its frame region
    for b, at in ((open(f'{OB}/LOW.bin.tit6', 'rb').read(), 0xBE00), (sfx_build.build(), 0xB400)):
        assert not any(img[at - 0x8000:at - 0x8000 + len(b)]), 'bank 6 frames run into the title / sound effects'
        img[at - 0x8000:at - 0x8000 + len(b)] = b
    open(f'{OB}/bank6.bin', 'wb').write(img)
    print(f'stage B: LOW {os.path.getsize(f"{OB}/LOW.bin")} bytes, frame tables in bank 7 {os.path.getsize(f"{OB}/LOW.bin.tab7")} bytes (stage A: {os.path.getsize(f"{O}/LOW.bin.tab7")})')
    return data
if __name__ == '__main__': main()
