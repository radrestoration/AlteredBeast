#!/usr/bin/env python3
"""The intro's music player (upstream/INTRO/MUSIC.DAT, runs at $E000) relocated to sideways RAM at $8000 for the BBC.

The player is only available assembled, so the bytes to change are found by running it: every byte that ends up as the
high byte of an address inside the player (instruction operands, immediates, pointer tables) is followed back to where it
sits in the file.  SID addresses go to a shadow block in main RAM, the two zero page bytes move, and writes to the voice
control registers become calls to a hook (a gate switched off and on within one frame must still restart the note).
The relocated copy is then run against the original for the whole tune: the registers must be identical every frame.
usage: music_build.py [--disc]    writes build/music/player.bin (and build/AB-MUSIC.ssd)"""
import hashlib, os, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'tools'))
import radtools, toolcfg
HAL = radtools.path('c64-on-bbc', 'hal')          # rad-tools: hal/sidsn.s, the SID -> SN converter (its model and tables: c64-on-bbc/sidsn.py, via tools/sidsn.py)
CA65, LD65 = toolcfg.tool('CA65'), toolcfg.tool('LD65')           # (CC65_HOME / tools.cfg, else PATH)
from sim6502 import CPU, MODES

SRC, DST, SIDSH, GOFF, HOOK = 0xE000, 0x8000, 0x0900, 0x0920, 0x9800
INIT, PLAY, FADER, STATUS = 0xE000, 0xE05A, 0xE059, 0xE058
ZPMAP = {0xFE: 0x70, 0xFF: 0x71}
CTRL = (0xD404, 0xD40B, 0xD412)
LEN = {'imp': 1, 'acc': 1, 'imm': 2, 'zp': 2, 'zpx': 2, 'zpy': 2, 'izx': 2, 'izy': 2, 'rel': 2, 'abs': 3, 'abx': 3, 'aby': 3, 'ind': 3}
DATA = open(os.path.join(R, 'upstream', 'INTRO', 'MUSIC.DAT'), 'rb').read()
END = SRC + len(DATA)


def call(c, addr, a=0, before=None):
    c.a, c.sp = a, 0xFF
    c.push(0xFF); c.push(0xFE); c.pc = addr
    n = 0
    while c.pc != 0xFFFF:
        if before: before(c)
        c.step()
        n += 1
        assert n < 100000, 'player does not return'


def tune_frames(c, base):
    """Init, then play until the whole state repeats.  Yields after each frame; returns (frames, loop start)."""
    seen = {}
    for f in range(60000):
        yield f
        k = hashlib.sha1(bytes(c.m[0:0x400]) + bytes(c.m[base:base + len(DATA)])).digest()
        if k in seen:
            return f + 1, seen[k]
        seen[k] = f


def analyse(dst):
    """-> {file offset: new byte value} for relocation, plus the offsets of control register STA instructions"""
    c = CPU()
    c.m[SRC:END] = DATA
    org = {}                    # memory address -> where its value came from (file address)
    reg = {'a': None, 'x': None, 'y': None}
    stack = {}
    hi_pages = set(range(SRC >> 8, (END - 1 >> 8) + 1))
    need, sid, zps, ctl, code = set(), set(), set(), set(), set()

    def of(a):
        return org[a] if a in org else (a if SRC <= a < END else None)

    def pick(p, q):             # of two origins, the one holding a page of the player (a pointer's high byte)
        for o in (p, q):
            if o is not None and DATA[o - SRC] in hi_pages:
                return o
        return p if p is not None else q

    def before(c):
        pc = c.pc
        name, mode, _ = MODES[c.m[pc]]
        code.add(pc)
        ea = None
        if mode in ('abs', 'abx', 'aby'):
            base = c.m[pc + 1] | c.m[pc + 2] << 8
            ea = (base + (c.x if mode == 'abx' else c.y if mode == 'aby' else 0)) & 0xFFFF
            if SRC <= base < END:
                need.add(of(pc + 2))
            elif 0xD400 <= base < 0xD420:
                sid.add(of(pc + 2))
                if ea in CTRL:
                    assert name == 'STA' and mode in ('abs', 'aby'), (hex(pc), name, mode)
                    ctl.add(pc)
            else:
                assert not (SRC <= ea < END), f'{pc:04X}: base {base:04X} outside the player reaches inside it'
        elif mode in ('zp', 'zpx', 'zpy', 'izy', 'izx'):
            z = c.m[pc + 1]
            if z in ZPMAP:
                zps.add(pc + 1)
            if mode == 'zp':
                ea = z
            elif mode == 'zpx':
                ea = (z + c.x) & 255
            elif mode == 'zpy':
                ea = (z + c.y) & 255
            else:
                z = (z + (c.x if mode == 'izx' else 0)) & 255
                hi = c.m[(z + 1) & 255]
                p = c.m[z] | hi << 8
                ea = (p + (c.y if mode == 'izy' else 0)) & 0xFFFF
                if hi in hi_pages:
                    o = of((z + 1) & 255)
                    assert o is not None, f'{pc:04X}: pointer {p:04X} of unknown origin'
                    need.add(o)
        elif mode == 'ind':
            raise AssertionError('indirect jump: not handled')
        src = of(pc + 1) if mode == 'imm' else (of(ea) if ea is not None else None)
        if name in ('LDA', 'LDX', 'LDY'):
            reg[name[2].lower()] = src
        elif name in ('STA', 'STX', 'STY'):
            org[ea] = reg[name[2].lower()]
        elif name in ('TAX', 'TAY', 'TXA', 'TYA'):
            reg[name[2].lower()] = reg[name[1].lower()]
        elif name in ('ADC', 'SBC', 'AND', 'ORA', 'EOR'):
            reg['a'] = pick(reg['a'], src)
        elif name == 'PHA':
            stack[c.sp] = reg['a']
        elif name == 'PLA':
            reg['a'] = stack.get((c.sp + 1) & 255)

    call(c, INIT, 0, before)
    frames = 0
    for frames in tune_frames(c, SRC):
        call(c, PLAY, before=before)
    c.m[FADER] = 10                                  # the fade the intro uses when a game starts
    for _ in range(400):
        call(c, PLAY, before=before)

    # code the run never reached (follow every branch from what it did reach)
    todo = list(code) + [INIT, PLAY]
    done = set()
    while todo:
        pc = todo.pop()
        while SRC <= pc < END and pc not in done and DATA[pc - SRC] in MODES:
            done.add(pc)
            name, mode, _ = MODES[DATA[pc - SRC]]
            if mode in ('abs', 'abx', 'aby'):
                t = DATA[pc + 1 - SRC] | DATA[pc + 2 - SRC] << 8
                if SRC <= t < END:
                    need.add(pc + 2)
                elif 0xD400 <= t < 0xD420:
                    sid.add(pc + 2)
                    if t in CTRL and name == 'STA':
                        ctl.add(pc)
                if name in ('JSR', 'JMP') and SRC <= t < END:
                    todo.append(t)
            elif mode in ('zp', 'zpx', 'zpy', 'izx', 'izy') and DATA[pc + 1 - SRC] in ZPMAP:
                zps.add(pc + 1)
            elif mode == 'rel':
                o = DATA[pc + 1 - SRC]
                todo.append(pc + 2 + (o - 256 if o > 127 else o))
            if name in ('RTS', 'RTI', 'JMP', 'BRK'):
                break
            pc += LEN[mode]

    patch = {}
    for o in need:
        v = DATA[o - SRC]
        assert v in hi_pages, f'{o:04X}: byte {v:02X} is not a page of the player'
        patch[o - SRC] = v - (SRC >> 8) + (dst >> 8)
    for o in sid:
        patch[o - SRC] = SIDSH >> 8
    for o in zps:
        patch[o - SRC] = ZPMAP[DATA[o - SRC]]
    return patch, sorted(ctl), len(done - code)


def relocate(dst=DST, hook=HOOK):
    patch, ctl, unreached = analyse(dst)
    out = bytearray(DATA)
    for k, v in patch.items():
        out[k] = v
    for pc in ctl:                                    # STA ctrl[,Y]  ->  JSR hook (+3 for the form without Y)
        o = pc - SRC
        indexed = MODES[DATA[o]][1] == 'aby'
        voice = None if indexed else CTRL.index(DATA[o + 1] | DATA[o + 2] << 8)
        t = hook + (0 if indexed else 3 * (voice + 1))
        out[o:o + 3] = bytes((0x20, t & 255, t >> 8))
    return bytes(out), len(patch), len(ctl), unreached


def verify(out, dst=DST, hook=HOOK):
    """original and relocated player side by side; -> (frames, loop start, retriggers)"""
    a, b = CPU(), CPU()
    a.m[SRC:END] = DATA
    b.m[SRC:END] = b'\x5a' * len(DATA)                # any access left un-relocated reads junk
    b.m[dst:dst + len(out)] = out
    ev = [[], []]                                     # control register writes of each, in order

    def hooked(voice):
        def f(c):
            y = c.y if voice is None else voice * 7
            c.m[SIDSH + 4 + y] = c.a
            ev[1].append((4 + y, c.a))
        return f
    for i, v in enumerate((None, 0, 1, 2)):
        b.traps[hook + 3 * i] = hooked(v)
    a.write_hooks.append(lambda ad, v: ev[0].append((ad - 0xD400, v)) if ad in CTRL else None)

    reloc = lambda x: x - SRC + dst

    def same(what):
        assert a.m[0xD400:0xD419] == b.m[SIDSH:SIDSH + 25], f'{what}: registers differ'
        assert ev[0] == ev[1], f'{what}: control writes differ'

    call(a, INIT, 0); call(b, reloc(INIT), 0); same('init')
    seen, loop, f = {}, 0, 0
    retrig = 0
    prev = [0, 0, 0]
    while True:
        ev[0].clear(); ev[1].clear()
        call(a, PLAY); call(b, reloc(PLAY)); same(f'frame {f}')
        for v in range(3):
            gates = [x & 1 for r, x in ev[0] if r == 4 + 7 * v]
            now = a.m[CTRL[v]] & 1
            retrig += bool(now and prev[v] and 0 in gates)
            prev[v] = now
        k = hashlib.sha1(bytes(a.m[0:0x400]) + bytes(a.m[SRC:END])).digest()
        f += 1
        if k in seen:
            loop = seen[k]
            break
        seen[k] = f - 1
    a.m[FADER] = b.m[reloc(FADER)] = 10
    for i in range(400):
        call(a, PLAY); call(b, reloc(PLAY)); same(f'fade frame {i}')
    return f, loop, retrig


TUNE_AT, TUNE_HOOK, TUNE_LIMIT = 0x3000, 0x4800, 0x5800      # the game's title screen: shadow RAM below a MODE 133 screen


def tune():
    """-> the file the game's title screen loads: player, hooks and converter at TUNE_AT (rebuilt only when a source changed)"""
    o = os.path.join(R, 'build', 'music')
    out = f'{o}/tune.bin'
    srcs = [f'{R}/bbc/{n}' for n in ('tune.s', 'tune.cfg', 'sidhook.s', 'snout.s')] + [f'{HAL}/sidsn.s', radtools.path('c64-on-bbc', 'sidsn.py')]
    srcs += [f'{R}/tools/music_build.py', f'{R}/upstream/INTRO/MUSIC.DAT']
    if os.path.exists(out) and os.path.getmtime(out) > max(map(os.path.getmtime, srcs)):
        return open(out, 'rb').read()
    os.makedirs(o, exist_ok=True)
    import sidsn
    sidsn.write_tables(o)
    player = relocate(TUNE_AT, TUNE_HOOK)[0]
    verify(player, TUNE_AT, TUNE_HOOK)
    open(f'{o}/player_title.bin', 'wb').write(player)
    subprocess.check_call([CA65, '-I', o, '-I', f'{R}/bbc', '-I', HAL, '--bin-include-dir', o, '-o', f'{o}/tune.o', f'{R}/bbc/tune.s'])
    subprocess.check_call([LD65, '-C', f'{R}/bbc/tune.cfg', '-o', out, f'{o}/tune.o'])
    data = open(out, 'rb').read()
    assert TUNE_AT + len(data) <= TUNE_LIMIT, 'the tune runs into the title screen'
    return data


def disc():
    o = os.path.join(R, 'build', 'music')
    import sidsn
    sidsn.write_tables(o)
    subprocess.check_call([CA65, '-g', '-I', o, '-I', f'{R}/bbc', '-I', HAL, '--bin-include-dir', o, '-o', f'{o}/musictest.o', f'{R}/bbc/musictest.s'])
    subprocess.check_call([LD65, '-C', f'{R}/bbc/musictest.cfg', '-o', f'{o}/test', f'{o}/musictest.o',
                           '--dbgfile', f'{o}/musictest.dbg'])
    main, bank = open(f'{o}/test.main', 'rb').read(), open(f'{o}/test.bank', 'rb').read()
    from dfs import build_ssd
    boot = b'*RUN MTEST\r'
    img = build_ssd([('!BOOT', 0, 0, boot), ('MTEST', 0xFF2000, 0xFF2000, main), ('MUSIC', 0xFF8000, 0xFF8000, bank)],
                    title='AB-MUSIC', boot_option=3)
    open(os.path.join(R, 'build', 'AB-MUSIC.ssd'), 'wb').write(img)
    print(f'wrote build/AB-MUSIC.ssd: program {len(main)} bytes, music bank {len(bank)} bytes')


if __name__ == '__main__':
    os.makedirs(os.path.join(R, 'build', 'music'), exist_ok=True)
    out, np, nc, unreached = relocate()
    frames, loop, retrig = verify(out)
    print(f'relocated: {np} bytes changed, {nc} control writes hooked, {unreached} instructions never executed in the trace')
    print(f'identical to the original for {frames} frames (loop back to {loop}) and the fade; {retrig} in-frame retriggers')
    open(os.path.join(R, 'build', 'music', 'player.bin'), 'wb').write(out)
    if '--disc' in sys.argv:
        disc()
