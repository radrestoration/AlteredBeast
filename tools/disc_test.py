#!/usr/bin/env python3
"""The double-sided disc (build/AB-GAME.dsd), headless: for every level run its REAL loaders (first stage, then second) against the files read back from the disc image, on the
Master model with junk in all memory, and compare LOW, MID, the sideways banks and the frame tables byte for byte with what the build made (build/L<n>).  Also: !BOOT clears
LOSTFLAG, RESTART leaves it.   usage: disc_test.py [file.dsd]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbc_sim as B, dfs, disctest, util, pickle, bbc_data
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); TL = bbc_data.TABLEN
img = disctest.Image(sys.argv[1] if len(sys.argv) > 1 else f'{R}/build/AB-GAME.dsd'); fs = img.files
print(disctest.check_catalogue(img, boot_option=2, sides=2, title='ALTERED'))        # DFS limits, catalogue order, boot option
for (side, name), (load, ex, data) in fs.items(): assert (load, ex) == ((0x2C00, 0x2C00) if name in ('!BOOT', 'RESTART') else (0x2D00, 0x2D00) if name == 'BOOTB' or name[0] == 'L' and name[-1] in 'XY' and len(name) == 3 else (0, 0)), (name, hex(load), hex(ex))      # (make_game_disc.BOOT_ORG / LOADER)
assert all((side == 0) == (n <= 2) for n in range(1, 6) for side in (0, 1) if (side, f'L{n}X') in fs or (side, f'L{n}A') in fs) and all((1, f'L{n}X') in fs for n in (3, 4, 5)), 'levels 1-2 on side 0, 3-5 on drive 2'
def run_loader(M, data, entry, name):
    c = M.cpu; m = M.m; log = []
    def oscli(cpu):
        a = cpu.x | (cpu.y << 8); s = ''
        while m[a] != 13: s += chr(m[a]); a += 1
        w = s.split(); assert w[0].upper() == '*LOAD', s
        d = dfs.lookup(fs, w[1])[2]; addr = int(w[2], 16); m[addr:addr + len(d)] = d; log.append(s)
    c.traps[0xFFF7] = oscli; c.traps[0xFFE3] = lambda cpu: None
    orig = M._osbyte
    def osbyte(cpu):
        if cpu.a == 0: cpu.x = 3
        else: orig(cpu)
    c.traps[0xFFF4] = osbyte
    org = 0x2C00 if name in ('level 1 A', 'restart') else 0x2D00          # (!BOOT, RESTART: make_game_disc.BOOT_ORG)
    m[org:org + len(data)] = data; c.pc = org; c.sp = 0xFF; c.cycles = 0
    while c.pc != entry:
        c.step(); assert c.cycles < 400_000_000, f'{name}: loader runaway'
    M.banks[M.rom][:] = m[0x8000:0xC000]
    return len(log), c.cycles
def same(name, got, want):
    ok = bytes(got[:len(want)]) == bytes(want); print(f'  {name:10s} {"identical" if ok else "DIFFERS"}'); return ok
ok = True
for n in range(1, 6):
    d = f'{R}/build/L{n}'; B.O = d; bl = pickle.load(open(f'{d}/blobs.pkl', 'rb')); low = util.symbols(f'{d}/low.dbg')
    M = B.Master(bl['start'], low); m = M.m; c = M.cpu
    junk = lambda: (m.__setitem__(slice(0x0E00, 0x8000), b'\xA5' * 0x7200), [M.banks[b].__setitem__(slice(0, 0x4000), b'\xA5' * 0x4000) for b in M.banks], m.__setitem__(slice(0x8000, 0xC000), M.banks[M.rom]))
    junk(); m[0x0A02] = 7
    ra = {'LOW': open(f'{d}/LOW.bin', 'rb').read(), 'MID': open(f'{d}/MID.bin', 'rb').read(), **{b: open(f'{d}/bank{b}.bin', 'rb').read() for b in range(4, 8)}}
    import make_disc, re                      # the commands the game issues are the ones this level's cmds.inc names (ca65 once picked bbc/'s default over it)
    for cmd in re.findall(r'"(RUN [^"]+)"', make_disc.cmds(n)): ok &= (cmd.encode() + b'\r') in ra['LOW'] + open(f'{d}/LOW.bin.tit6', 'rb').read() or print(f'  LOW lacks {cmd!r}') or False
    import re                                  # the commands the game issues are the ones this level's cmds.inc names (ca65 once picked bbc/'s default over it)
    for cmd in re.findall(r'"(RUN [^"]+)"', open(f'{d}/cmds.inc').read()):
        if (cmd.encode() + b'\r') not in ra['LOW'] + open(f'{d}/LOW.bin.tit6', 'rb').read(): print(f'  LOW lacks {cmd!r}'); ok = False
    first = dfs.lookup(fs, ':0.!BOOT' if n == 1 else f'{":0." if n <= 2 else ":2."}L{n}X')[2]
    files, cyc = run_loader(M, first, bl['start'] if n == 1 else bl['newlevel'], f'level {n} A')
    print(f'level {n}: first stage: {files} files, {cyc / 2e6:.1f} s of CPU'); ok &= same('LOW', m[0x0E00:0x0E00 + len(ra['LOW'])], ra['LOW']) & same('MID', m[0x3000:0x3000 + len(ra['MID'])], ra['MID'])
    for b in range(4, 8): ok &= same(f'bank{b}', M.banks[b], ra[b])
    if n == 1: ok &= (m[0x0A02] == 0) or print('  !BOOT left LOSTFLAG') or False
    if n == 1:                                      # RESTART: the same load, the flag kept
        junk(); m[0x0A02] = 1; run_loader(M, dfs.lookup(fs, ':0.RESTART')[2], bl['start'], 'restart'); ok &= same('RESTART LOW', m[0x0E00:0x0E00 + len(ra['LOW'])], ra['LOW']); ok &= m[0x0A02] == 1
        print('  RESTART keeps LOSTFLAG:', m[0x0A02] == 1)
    ob = f'{d}B'; rb = {'LOW': open(f'{ob}/LOW.bin', 'rb').read(), 'tab7': open(f'{ob}/LOW.bin.tab7', 'rb').read(), **{b: open(f'{ob}/bank{b}.bin', 'rb').read() for b in (4, 5, 6)}}
    second = dfs.lookup(fs, ':0.BOOTB' if n == 1 else f'{":0." if n <= 2 else ":2."}L{n}Y')[2]
    files, cyc = run_loader(M, second, bl['resume'], f'level {n} B')
    print(f'level {n}: second stage: {files} files, {cyc / 2e6:.1f} s of CPU'); ok &= same('LOWB', m[0x0E00:0x0E00 + len(rb['LOW'])], rb['LOW']) & same('MID', m[0x3000:0x3000 + len(ra['MID'])], ra['MID'])
    ok &= same('tab7', M.banks[7][0x3C80:0x3C80 + len(rb['tab7'])], rb['tab7'])
    for b in (4, 5, 6): ok &= same(f'bank{b}', M.banks[b][TL:], rb[b][TL:])
print('ALL IDENTICAL' if ok else 'FAILED'); sys.exit(0 if ok else 1)
