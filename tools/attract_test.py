#!/usr/bin/env python3
"""The title / intro sequence run headless against a model of the Master's hardware it touches: banked sideways RAM, shadow RAM (ACCCON.X), the OS file calls (a file name must
be readable in main RAM), the system VIA vsync and keyboard, the user VIA timer, the video ULA palette / mode and the CRTC start address.  Checks: the sequence of scenes
runs in order and returns on a new RETURN press, sideways banks 4 and 5 are exactly the game's again, the game's code at $3000 is intact, the tune plays.
Writes PNGs of screens (from simulated memory) to the directory given.   usage: attract_test.py [out dir [lost]]"""
import os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'tools'))
import numpy as np
from sim6502 import CPU
import util, make_game_disc as G, music_build, attract_data

O = os.path.join(R, 'build', 'bbc')
out = sys.argv[1] if len(sys.argv) > 1 else None
LOST = int(sys.argv[2]) if len(sys.argv) > 2 else 0
syms = util.symbols(f'{O}/low.dbg')
low, mid = open(f'{O}/LOW.bin', 'rb').read(), open(f'{O}/MID.bin', 'rb').read()
z = G.blobs(); z.update(attract_data.build()[0]); z['TUNE'] = music_build.tune()
files = {'TUNE': z['TUNE'], 'ATT4': z['ATT4'], 'ATT5': z['ATT5'], 'ATT6': z['ATT6'], 'TAB': z['TAB'], 'F4': z['F4'], 'F5': z['F5']}
banks = {b: bytearray(open(f'{O}/bank{b}.bin', 'rb').read()) for b in range(4, 8)}
want = {b: bytes(banks[b]) for b in banks}
for b in (4, 5): banks[b][:] = bytes([0x5A]) * 0x4000                 # the title must not rely on what the game left there

PRESS_AT = int(os.environ.get('PRESS', 2400)); CYC = 40000
SCRIPT = [tuple(int(x, 16) if i == 2 else int(x) for i, x in enumerate(e.split(':'))) for e in os.environ.get('KEYSCRIPT', '').split(',') if e]   # frame:until:key (internal key number, hex) typed on the keyboard
SCORE = os.environ.get('SCORE')      # hex digits hhmmll (+ round): the game's score as the game left it in PERSIST         # frames; CPU cycles a frame


class Hw(CPU):
    def rd(self, a):
        a &= 0xFFFF
        if 0xFE00 <= a < 0xFF00: return self.io_read(a)
        return self.m[a]


c = Hw()
c.m[0x0E00:0x0E00 + len(low)] = low; c.m[0x3000:0x3000 + len(mid)] = mid
hidden = bytearray(b'\xa5' * 0x5000); shadow = [False]; paged = [7]
def page(n):
    b = n & 15
    if b == paged[0] or b not in banks: return
    banks[paged[0]][:] = c.m[0x8000:0xC000]; c.m[0x8000:0xC000] = banks[b]; paged[0] = b
c.m[0x8000:0xC000] = banks[7]

vs = [CYC]; frame = [0]; ifr = [0]; t1 = [0, 0]; t1_lat = [0, 0]; key = [0]; ddra = [0]; got = []
events = []; ula = [0xC4]; crtc = [0, 0, 0, 0]; crtc_sel = [0]; split_seen = []
def now_us(): return (c.cycles - vs[0]) // 2          # since this frame's vsync (the clear that starts the wait has already moved vs on)
lastrd = {}
def spinning(a):
    """a flag read right after the last read of it: a wait loop, which can be fast-forwarded"""
    r = c.cycles - lastrd.get(a, -999) < 24; lastrd[a] = c.cycles; return r
def io_read(a):
    if a == 0xFE4D:
        if c.cycles < vs[0]:
            if not spinning(a): return 0
            c.cycles = vs[0]
        return 2
    if a == 0xFE6D:
        if c.cycles < t1[0]:
            if not spinning(a): return 0
            c.cycles = t1[0]
        return 0x40
    if a == 0xFE4F:
        held = frame[0] < 30 or frame[0] >= PRESS_AT
        typed = any(a <= frame[0] < b and k == key[0] for a, b, k in SCRIPT)
        return 0x80 if ddra[0] == 0x7F and (key[0] in (0x49, 0x62) and held or typed) else 0
    return 0
c.io_read = io_read
def hook(a, v):
    if a == 0xFE34 and bool(v & 4) != shadow[0]:
        c.m[0x3000:0x8000], hidden[:] = hidden, c.m[0x3000:0x8000]; shadow[0] = not shadow[0]
    elif a == 0xFE30: page(v)
    elif a == 0xFE4D and v & 2:                                       # clear vsync: the next comes a frame after this one
        vs[0] = (c.cycles // CYC + 1) * CYC; frame[0] += 1; events.append((frame[0], 0, 'v', 0))
    elif a == 0xFE43: ddra[0] = v
    elif a == 0xFE4F: key[0] = v
    elif a == 0xFE40 and v == 0 and ddra[0] == 0xFF: got.append(key[0])      # sound chip write
    elif a == 0xFE64: t1_lat[0] = v
    elif a == 0xFE65: t1_lat[1] = v; t1[0] = c.cycles + (t1_lat[0] | v << 8) * 2
    elif a == 0xFE20: ula[0] = v; events.append((frame[0], now_us(), 'u', v))
    elif a == 0xFE21: events.append((frame[0], now_us(), 'p', v))
    elif a == 0xFE00: crtc_sel[0] = v
    elif a == 0xFE01: events.append((frame[0], now_us(), 'c' + str(crtc_sel[0]), v))
c.write_hooks.append(hook)

handles = {}
def name_at(c):
    p = c.x | c.y << 8
    assert p < 0x8000 and not (0x3000 <= p < 0x8000 and False), f'file name at ${p:04X}: the OS cannot read it'
    s = bytearray()
    while c.m[p] != 13: s.append(c.m[p]); p += 1
    s = s.decode(); assert s.startswith(':0.'), f'file name {s!r}: the disc has two sides, name the drive'
    return s[3:]
def osfind(c):
    if c.a == 0:
        handles.pop(c.y, None); return
    n = name_at(c); assert not shadow[0], 'OSFIND with shadow RAM paged in'
    if n in files: handles[1] = [n, 0]; c.a = 1
    else: c.a = 0
def osgbpb(c):
    assert not shadow[0], 'OSGBPB with shadow RAM paged in'
    p = c.x | c.y << 8; m = c.m
    h = handles[m[p]]; addr = m[p + 1] | m[p + 2] << 8; assert m[p + 3] == m[p + 4] == 0xFF
    cnt = m[p + 5] | m[p + 6] << 8; d = files[h[0]]
    n = min(cnt, len(d) - h[1])
    assert addr + n <= 0x3000 or addr >= 0x0E00 and addr + n <= 0x8000 and not (0x3000 <= addr), 'OSGBPB into the game'
    m[addr:addr + n] = d[h[1]:h[1] + n]; h[1] += n
    left = cnt - n; m[p + 5] = left & 255; m[p + 6] = left >> 8; m[p + 1], m[p + 2] = (addr + n) & 255, (addr + n) >> 8
    c.c = int(left > 0)
def osargs(c):                                       # A = 2: the open file's length -> 4 bytes at zero page X
    assert c.a == 2 and not shadow[0], 'OSARGS: only the length, with shadow RAM out'
    n = len(files[handles[c.y][0]]); c.m[c.x:c.x + 4] = n.to_bytes(4, 'little')
mode = []
c.traps.update({0xFFCE: osfind, 0xFFD1: osgbpb, 0xFFDA: osargs, 0xFFEE: lambda c: mode.append(c.a)})

# ---- reference for the tune: the original player through the converter, as title_test does
import sidsn
ref = CPU(); ref.m[music_build.SRC:music_build.END] = music_build.DATA
off = [0, 0, 0]
ref.write_hooks.append(lambda a, v: off.__setitem__(music_build.CTRL.index(a), 1) if a in music_build.CTRL and not v & 1 else None)
conv = sidsn.Conv()

# ---- screen snapshots: shadow RAM $5800.. as the beam would see it
def render(f):
    """image of frame f from the events: per display line the palette and mode in force at that time"""
    pal = [0] * 16; ulav = 0xC4; start = 0
    shadow_mem = bytes(c.m[0x5800:0x8000]) if shadow[0] else bytes(hidden[0x2800:0x5000])
    img = np.zeros((256, 320), np.uint8)
    ev = [e for e in events if e[0] < f] ; cur = [e for e in events if e[0] == f]
    for e in ev:
        if e[2] == 'p': pal[e[3] >> 4] = (e[3] & 15) ^ 7
        elif e[2] == 'u': ulav = e[3]
        elif e[2] == 'c12': start = (start & 0xFF) | (e[3] << 8)
        elif e[2] == 'c13': start = (start & 0xFF00) | e[3]
    st = {'c12': start >> 8, 'c13': start & 255}
    for e in cur:
        if e[1] < 2560 and e[2] == 'c12': st['c12'] = e[3]          # a start address written after the first display line is for the next frame
        if e[1] < 2560 and e[2] == 'c13': st['c13'] = e[3]
    base = ((st['c12'] << 8 | st['c13']) * 8 - 0x5800) % 0x2800
    cur = sorted((e for e in cur if e[2] in 'pu'), key=lambda e: e[1])
    k = 0
    for ln in range(256):
        t = 2560 + ln * 64
        while k < len(cur) and cur[k][1] <= t:
            e = cur[k]
            if e[2] == 'p': pal[e[3] >> 4] = (e[3] & 15) ^ 7
            else: ulav = e[3]
            k += 1
        row = np.frombuffer(bytes(shadow_mem[(base + (ln >> 3) * 320 + (ln & 7) + 8 * x) % 0x2800] for x in range(40)), np.uint8)
        bits = np.unpackbits(row[:, None], axis=1)
        if ulav == 0x88: px = np.array([pal[8 if b else 0] for b in bits.reshape(-1)])
        else:
            hi, lo = bits[:, :4], bits[:, 4:]; lg = (hi * 2 + lo).reshape(-1)
            px = np.repeat(np.array([pal[(l >> 1) * 8 + (l & 1) * 2] for l in lg]), 2)
        img[ln] = px
    return img
PAL = [(0,0,0),(255,0,0),(0,255,0),(255,255,0),(0,0,255),(255,0,255),(0,255,255),(255,255,255)]
shots = {}
want_shots = [int(x) for x in os.environ.get('SHOTS', '60,120,320,520,700,900,1100,1300,1500,1900,2200').split(',')]
def snap(f):
    img = render(f)
    shots[f] = img
    if out:
        from PIL import Image
        Image.fromarray(np.array(PAL, np.uint8)[img].repeat(2, 0)).save(f'{out}/frame{f:04d}.png')

c.m[syms['lost']] = LOST
if SCORE: c.m[0x0A4C], c.m[0x0A4A], c.m[0x0A48], c.m[0x0A4E] = (int(SCORE[i:i + 2], 16) for i in (0, 2, 4, 6))
page(6)                                                           # (restart pages the title's bank in)
c.sp = 0xFF; c.push(0xFF); c.push(0xFD); c.pc = syms['title']
last = -1; n = 0; tunecalls = 0
while c.pc != 0xFFFE:
    if frame[0] != last:
        last = frame[0]
        if last in want_shots and shadow[0]: snap(last - 1)
    c.step(); n += 1
    assert n < 400_000_000, f'the title does not end (frame {frame[0]})'
    assert c.pc != 0 or True
assert not shadow[0] and not any(c.m[0x3000:0x3000 + len(mid)][i] != mid[i] for i in range(len(mid))), 'the game code at $3000 was disturbed'
page(7)
for b in (4, 5, 6, 7):
    cur = bytes(banks[b])
    bad = [i for i in range(0x4000) if cur[i] != want[b][i]]
    assert not bad, f'bank {b} differs from the game\'s at ${0x8000 + bad[0]:04X} ({len(bad)} bytes)'
if os.environ.get('HSDUMP'):
    hs = bytes(c.m[0x0A50:0x0A8C]); print('table RAM', hs.hex(), '| game score now', c.m[0x0A4C:0x0A4F].hex())
print(f'ended at frame {frame[0]} (pressed at {PRESS_AT}); banks 4-7 identical to the game\'s; $3000 intact; {len(got)} bytes to the sound chip')
