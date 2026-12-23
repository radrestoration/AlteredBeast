#!/usr/bin/env python3
"""Run the real !BOOT (loader + 6502 LZ4 unpacker) headless against the compressed disc files, on the Master model with empty RAM, and check that LOW, MID and the four
sideways banks come out byte-for-byte equal to the build, and that the loading picture is on the shadow screen (MODE 5 at $5800).  OSCLI '*LOAD name addr' is the only OS command it needs (served from the disc image's files)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bbc_sim as B, make_game_disc as D, build_bbc
from util import symbols
O = build_bbc.O
def main():
    z, st, start = D.build(); pic = D.loading_picture(); z = dict(z, LPIC=pic)
    low = symbols(f'{O}/low.dbg')
    M = B.Master(start, low); c = M.cpu; m = M.m
    ref = {'LOW': bytes(m[0x0E00:0x0E00 + len(open(f'{O}/LOW.bin', 'rb').read())]), 'MID': open(f'{O}/MID.bin', 'rb').read(), 'banks': {b: open(f'{O}/bank{b}.bin', 'rb').read() for b in range(4, 8)}}
    m[0x0E00:0x8000] = b'\xA5' * 0x7200; [M.banks[b].__setitem__(slice(0, 0x4000), b'\xA5' * 0x4000) for b in M.banks]; m[0x8000:0xC000] = M.banks[M.rom]       # a used machine: junk everywhere
    boot = open(f'{O}/BOOT.bin', 'rb').read(); m[D.BOOT_ORG:D.BOOT_ORG + len(boot)] = boot
    log = []
    def oscli(cpu):
        a = cpu.x | (cpu.y << 8); s = ''
        while m[a] != 13: s += chr(m[a]); a += 1
        w = s.split(); assert w[0].upper() == '*LOAD', s
        data = z[w[1]]; addr = int(w[2], 16); m[addr:addr + len(data)] = data; log.append(s)
    c.traps[0xFFF7] = oscli; c.traps[0xFFE3] = lambda cpu: None
    orig = M._osbyte
    def osbyte(cpu):
        if cpu.a == 0: cpu.x = 3
        else: orig(cpu)
    c.traps[0xFFF4] = osbyte
    c.pc = D.BOOT_ORG; c.sp = 0xFF
    while c.pc != start:
        c.step()
        assert c.cycles < 400_000_000, 'loader runaway'
    M.banks[M.rom][:] = m[0x8000:0xC000]
    ok = True
    for name, got, want in (('LOW', bytes(m[0x0E00:0x0E00 + len(ref['LOW'])]), ref['LOW']), ('MID', bytes(m[0x3000:0x3000 + len(ref['MID'])]), ref['MID'])) + tuple((f'bank{b}', bytes(M.banks[b]), ref['banks'][b]) for b in range(4, 8)):
        same = got[:len(want)] == want                                     # every byte, zeros too
        print(f'{name:6s} {"identical" if same else "DIFFERS"}'); ok &= same
    want = D.lz4pack.decompress(pic)[0]
    shown = bytes(M.shadow[0x2800:0x5000]) if M.x == 0 else bytes(m[0x5800:0x8000])
    same = shown == bytes(want[:0x2800]); print(f'{"LPIC":6s} {"on the screen" if same else "NOT ON THE SCREEN"}'); ok &= same
    print(f'{len(log)} files loaded, unpacking took {c.cycles:,} cycles of CPU (~{c.cycles/2e6:.1f} s at 2 MHz, on top of the disc reads)')
    return 0 if ok else 1
sys.exit(main())
