#!/usr/bin/env python3
"""The whole game: build/AB-GAME.dsd, a double-sided 80-track disc (side 0 = drive 0, side 1 = drive 2).
Side 0: !BOOT / RESTART (level 1 and the intro), the intro's files, levels 1 and 2; side 1: levels 3-5.   Each level is two stages (the second for the end of it, tools/build_bbc.py stage_b):
  level 1 keeps the names of the one-level disc (make game): LOW MID TAB F4-F7, LOWB T7B F4B-F6B, BOOTB;
  the others pack them to save directory entries (31 per side):  L<n>A = LOW+TAB, L<n>B = F4+F5, L<n>C = F6+F7, L<n>M = MID, L<n>S = the second stage, L<n>X / L<n>Y = loaders of the first / second stage.
Each level is built in build/L<n> (in parallel).   usage: make_disc.py [out.dsd] [--reuse]"""
import os, pickle, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIDE = {1: 0, 2: 0, 3: 1, 4: 1, 5: 1}
PRE = {0: ':0.', 1: ':2.'}
def cmds(n):
    """cmds.inc for level n's LOW: the commands it runs (bbc/low.s).  Every name carries its drive."""
    pre = lambda k: PRE[SIDE[k]]
    c = [f'HAVE_NEXT = {int(n < 5)}', 'CMD_STAGE: .byte "RUN %s", 13' % (':0.BOOTB' if n == 1 else f'{pre(n)}L{n}Y'), '.segment "TITLE"                   ; (only the level change uses these: bank 6 has the room)', 'CMD_RESTART: .byte "RUN :0.RESTART", 13']
    if n < 5: c.append(f'CMD_NEXT: .byte "RUN {pre(n + 1)}L{n + 1}X", 13')
    return '\n'.join(c) + '\n'
def build_levels(reuse):
    ps = []
    for n in range(1, 6):
        d = f'{R}/build/L{n}'; os.makedirs(d, exist_ok=True)
        if reuse and os.path.exists(f'{d}/blobs.pkl'): continue
        open(f'{d}/cmds.inc', 'w').write(cmds(n))
        ps.append((n, subprocess.Popen([sys.executable, '-I', f'{R}/tools/level_blobs.py'], env=dict(os.environ, LEVEL=str(n), AB_OUT=d), stdout=open(f'{d}.log', 'w'), stderr=subprocess.STDOUT, cwd=R)))
    bad = [n for n, p in ps if p.wait() != 0]
    assert not bad, f'levels {bad} did not build: see build/L<n>.log'
def main():
    import make_game_disc as D, music_build, attract_data
    from make_bbc_ssd import build_dsd
    args = [a for a in sys.argv[1:] if not a.startswith('--')]; out = args[0] if args else f'{R}/build/AB-GAME.dsd'
    build_levels('--reuse' in sys.argv)
    B = {n: pickle.load(open(f'{R}/build/L{n}/blobs.pkl', 'rb')) for n in range(1, 6)}
    TL = D.TABLEN; side = {0: [], 1: []}
    for n in range(1, 6):
        z, zb, pre = B[n]['z'], B[n]['zb'], PRE[SIDE[n]]; f = side[SIDE[n]]
        if n == 1:
            sa = D.script(z, pre); sb = D.script_b(zb, z['MID'], pre)
            bootb = D.assemble_boot(f'{R}/build/L1/bootb', sb, B[1]['resume'], silent=True)
            boot = D.assemble_boot(f'{R}/build/L1/boot', sa, B[1]['start']); restart = D.assemble_boot(f'{R}/build/L1/restart', sa, B[1]['start'], nocheck=True)
            f += [('!BOOT', 0x2D00, 0x2D00, boot), ('RESTART', 0x2D00, 0x2D00, restart)]
            f += [(k, 0, 0, v) for k, v in z.items()] + [(k, 0, 0, v) for k, v in zb.items()] + [('BOOTB', 0x2D00, 0x2D00, bootb)]
            continue
        # the packed levels: one file per stage-A staging, loaded where the one-level disc loads its pieces
        la, fb, fc = z['LOW'] + z['TAB'], z['F4'] + z['F5'], z['F6'] + z['F7']; sbp = b''.join(zb[k] for k in ('LOWB', 'T7B', 'F4B', 'F5B', 'F6B'))
        assert len(la) <= 0x5000 and len(fb) <= 0x4000 and len(fc) <= 0x4000 and len(sbp) <= 0x5000, (n, len(la), len(fb), len(fc), len(sbp))
        a = 0x8000 - len(z['MID']); back, worst = D.lz4pack.decompress(z['MID']); assert 0x3000 + worst <= a + 2, f'level {n}: MID would overwrite its own unread input'
        mid = [(0, f'*LOAD {pre}L{n}M {a:04X}'), (1, a, 0x3000, 0)]
        st = [(0, f'*LOAD {pre}L{n}A 3000'), (1, 0x3000, 0x0E00, 0)] + [(1, 0x3000 + len(z['LOW']), 0x8000, b) for b in range(4, 8)]
        st += [(0, f'*LOAD {pre}L{n}B 4000'), (1, 0x4000, 0x8000 + TL, 4), (1, 0x4000 + len(z['F4']), 0x8000 + TL, 5)]
        st += [(0, f'*LOAD {pre}L{n}C 4000'), (1, 0x4000, 0x8000 + TL, 6), (1, 0x4000 + len(z['F6']), 0x8000 + TL, 7)] + mid + [(2,)]
        o = 0x3000; ub = [(0, f'*LOAD {pre}L{n}S 3000')]
        for k, dst, bank in (('LOWB', 0x0E00, 0), ('T7B', 0xBC80, 7), ('F4B', 0x8000 + TL, 4), ('F5B', 0x8000 + TL, 5), ('F6B', 0x8000 + TL, 6)):
            ub.append((1, o, dst, bank)); o += len(zb[k])
        ub += mid + [(2,)]
        x = D.assemble_boot(f'{R}/build/L{n}/bootx', st, B[n]['newlevel'], silent=True); y = D.assemble_boot(f'{R}/build/L{n}/booty', ub, B[n]['resume'], silent=True)
        f += [(f'L{n}A', 0, 0, la), (f'L{n}B', 0, 0, fb), (f'L{n}C', 0, 0, fc), (f'L{n}M', 0, 0, z['MID']), (f'L{n}S', 0, 0, sbp), (f'L{n}X', 0x2D00, 0x2D00, x), (f'L{n}Y', 0x2D00, 0x2D00, y)]
    side[0] += [(k, 0, 0, v) for k, v in attract_data.build()[0].items()] + [('TUNE', 0, 0, music_build.tune())]
    for s in (0, 1): print(f'side {s}: {len(side[s])} files, {sum((len(d) + 255) // 256 for *_, d in side[s])} of 798 sectors')
    open(out, 'wb').write(build_dsd(side[0], side[1], title='ALTERED'))
    print(f'wrote {out}')
if __name__ == '__main__': main()
