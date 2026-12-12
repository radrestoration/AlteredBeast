#!/usr/bin/env python3
"""Build the BBC Master game disc: build/AB-GAME.ssd (!BOOT, LOW, MID, TAB, F4..F7), boot option 2, and TUNE (the title screen's music).  The files are LZ4-compressed (tools/lz4pack.py) and unpacked by the
loader (bbc/boot.s): the character set, identical in all four sideways banks, is stored once.  usage: make_game_disc.py [out.ssd]"""
import os, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_bbc, bbc_data, lz4pack, music_build, attract_data, util
from make_bbc_ssd import build_ssd
R = build_bbc.R; O = build_bbc.O; CC = build_bbc.CC
TABLEN = bbc_data.TABLEN                          # what every bank starts with
def blobs():
    rd = lambda n: open(f'{O}/{n}', 'rb').read()
    banks = {b: rd(f'bank{b}.bin') for b in range(4, 8)}
    assert all(banks[b][:TABLEN] == banks[4][:TABLEN] for b in banks), 'background tables differ between banks'
    z = {'LOW': lz4pack.compress(rd('LOW.bin')), 'MID': lz4pack.compress(rd('MID.bin')), 'TAB': lz4pack.compress(banks[4][:TABLEN])}
    # the whole of each bank, zeros included: a frame's transparent lines are zero bytes, and whatever sideways RAM held before must not show through them
    for b in range(4, 8): z[f'F{b}'] = lz4pack.compress(banks[b][TABLEN:])
    return z
def script(z, pre=''):
    """the loader's steps: (0, 'command') = OSCLI; (1, src, dst, bank) = unpack; (2,) = start.  Staging: $3000 for LOW and the tables, $4000 for the frames, MID last,
    loaded so that it ends at $8000 and unpacks forwards into $3000 (checked: the output never runs into what is still unread)."""
    st = []
    st += [(0, f'*LOAD {pre}LOW 3000'), (1, 0x3000, 0x0E00, 0), (0, f'*LOAD {pre}TAB 3000')] + [(1, 0x3000, 0x8000, b) for b in range(4, 8)]
    for b in range(4, 8): st += [(0, f'*LOAD {pre}F{b} 4000'), (1, 0x4000, 0x8000 + TABLEN, b)]
    a = 0x8000 - len(z['MID']); back, worst = lz4pack.decompress(z['MID'])
    assert 0x3000 + worst <= a + 2, f'MID would overwrite its own unread input ({worst} bytes ahead, room {a + 2 - 0x3000})'
    st += [(0, f'*LOAD {pre}MID {a:04X}'), (1, a, 0x3000, 0), (2,)]
    return st
def write_script(st):
    with open(f'{O}/bootscript.inc', 'w') as f:
        for s in st:
            if s[0] == 0: f.write(f'    .byte 0\n    .byte "{s[1]}",13\n')
            elif s[0] == 1: f.write(f'    .byte 1\n    .word ${s[1]:04X}, ${s[2]:04X}\n    .byte {s[3]}\n')
            else: f.write('    .byte 2\n')
def stage_b_blobs():
    """the second stage of the level (build_bbc.stage_b): LOWB, the frame tables of bank 7 (T7B), the frame regions of banks 4-6; the boot script for it"""
    OB = O + 'B'; rd = lambda n: open(f'{OB}/{n}', 'rb').read()
    z = {'LOWB': lz4pack.compress(rd('LOW.bin')), 'T7B': lz4pack.compress(rd('LOW.bin.tab7'))}
    for b in (4, 5, 6): z[f'F{b}B'] = lz4pack.compress(rd(f'bank{b}.bin')[TABLEN:])
    return z
def script_b(z, zmid, pre=''):
    st = [(0, f'*LOAD {pre}LOWB 3000'), (1, 0x3000, 0x0E00, 0), (0, f'*LOAD {pre}T7B 3000'), (1, 0x3000, 0xBC80, 7)]
    for b in (4, 5, 6): st += [(0, f'*LOAD {pre}F{b}B 4000'), (1, 0x4000, 0x8000 + TABLEN, b)]
    a = 0x8000 - len(zmid); back, worst = lz4pack.decompress(zmid)
    assert 0x3000 + worst <= a + 2, 'MID would overwrite its own unread input'
    st += [(0, f'*LOAD {pre}MID {a:04X}'), (1, a, 0x3000, 0), (2,)]
    return st
def write_steps(path, st):
    with open(path, 'w') as f:
        for x in st:
            if x[0] == 0: f.write(f'    .byte 0\n    .byte "{x[1]}",13\n')
            elif x[0] == 1: f.write(f'    .byte 1\n    .word ${x[1]:04X}, ${x[2]:04X}\n    .byte {x[3]}\n')
            else: f.write('    .byte 2\n')
def assemble_boot(d, st, start, silent=False, nocheck=False):
    """the loader program ($2D00) for the steps `st`, which ends at `start`; d = a scratch directory"""
    os.makedirs(d, exist_ok=True); write_steps(f'{d}/bootscript.inc', st)
    defs = ['-D', f'START=${start:04X}'] + (['-D', 'SILENT'] if silent else []) + (['-D', 'NOCHECK'] if nocheck else [])
    subprocess.check_call([f'{CC}/ca65', *defs, '-I', d, '-o', f'{d}/boot.o', f'{R}/bbc/boot.s'], cwd=R)
    subprocess.check_call([f'{CC}/ld65', '-C', f'{R}/bbc/boot.cfg', '-o', f'{d}/BOOT.bin', f'{d}/boot.o'], cwd=R)
    return open(f'{d}/BOOT.bin', 'rb').read()
def build(out=None):
    start = build_bbc.main()[0]; z = blobs(); st = script(z); write_script(st)
    build_bbc.stage_b(); zb = stage_b_blobs(); stb = script_b(zb, z['MID'])
    OB = O + 'B'
    with open(f'{OB}/bootscript.inc', 'w') as f:
        for x in stb:
            if x[0] == 0: f.write(f'    .byte 0\n    .byte "{x[1]}",13\n')
            elif x[0] == 1: f.write(f'    .byte 1\n    .word ${x[1]:04X}, ${x[2]:04X}\n    .byte {x[3]}\n')
            else: f.write('    .byte 2\n')
    resume = util.symbols(f'{OB}/low.dbg')['resume']
    subprocess.check_call([f'{CC}/ca65', '-D', f'START=${resume:04X}', '-D', 'SILENT', '-I', OB, '-o', f'{OB}/boot.o', f'{R}/bbc/boot.s'], cwd=R)
    subprocess.check_call([f'{CC}/ld65', '-C', f'{R}/bbc/boot.cfg', '-o', f'{OB}/BOOT.bin', f'{OB}/boot.o'], cwd=R)
    subprocess.check_call([f'{CC}/ca65', '-D', f'START=${start:04X}', '-I', O, '-o', f'{O}/boot.o', f'{R}/bbc/boot.s'], cwd=R)
    subprocess.check_call([f'{CC}/ld65', '-C', f'{R}/bbc/boot.cfg', '-o', f'{O}/BOOT.bin', f'{O}/boot.o'], cwd=R)
    restart = assemble_boot(f'{O}/restart', st, start, nocheck=True)                          # what the game starts when it is over: the same start, no check of the machine
    files = [('!BOOT', 0x2D00, 0x2D00, open(f'{O}/BOOT.bin', 'rb').read()), ('RESTART', 0x2D00, 0x2D00, restart)] + [(n, 0, 0, d) for n, d in z.items()]
    files += [(n, 0, 0, d) for n, d in zb.items()] + [('BOOTB', 0x2D00, 0x2D00, open(f'{OB}/BOOT.bin', 'rb').read())]       # the level's second stage (stage_change in bbc/low.s)
    files += [(n, 0, 0, d) for n, d in attract_data.build()[0].items()]       # the intro's two modules (bank 4, 5), loaded by the title screen
    files.append(('TUNE', 0, 0, music_build.tune()))      # not unpacked by the loader: the title screen reads it (bbc/title.s)
    out = out or f'{R}/build/AB-GAME.ssd'
    open(out, 'wb').write(build_ssd(files, title='ALTERED', boot_option=2))
    tot = sum(len(d) for _, _, _, d in files)
    print(f'wrote {out}: ' + ', '.join(f'{n} {len(d)}' for n, _, _, d in files) + f' = {tot} bytes')
    return z, st, start
if __name__ == '__main__': build(sys.argv[1] if len(sys.argv) > 1 else None)
