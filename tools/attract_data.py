#!/usr/bin/env python3
"""The intro / attract sequence: converts the original's graphics (tools/intro_data.py) to BBC screen bytes, builds the two modules that run from sideways RAM banks 4 and 5
(bbc/attract_a.s, bbc/attract_b.s) and returns them as the disc files ATT4 and ATT5.   usage: attract_data.py"""
import os, re, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import intro_data as I, lz4pack, toolcfg, radtools

O = os.path.join(R, 'build', 'attract')
CA65, LD65 = toolcfg.tool('CA65'), toolcfg.tool('LD65')           # (CC65_HOME / tools.cfg, else PATH)
SEGAH, ACTH = 27, 16                            # the logos' used lines (the rest of the sprites is blank)
BUFFER = 0xA700                                 # module B's picture buffer, to $C000


def m5(px):
    """screen bytes of a strip of 4 MODE 5 pixels (logical colours 0-3)"""
    return sum(((int(c) >> 1) & 1) << (7 - i) | (int(c) & 1) << (3 - i) for i, c in enumerate(px))


def lines(img):
    """(h, 4*w) logical colours -> (h, w) screen bytes"""
    return np.array([[m5(row[x:x + 4]) for x in range(0, img.shape[1], 4)] for row in img], np.uint8)


def remap(img, table):
    t = np.zeros(16, np.uint8)
    for k, v in table.items(): t[k] = v
    return t[img]


def picture(name):
    """black, blue, light blue, white -> logical 0-3, in the screen's own layout (the C64 bitmap's: 8 bytes per character cell)"""
    b = lines(remap(I.picture(name), {0: 0, 6: 1, 14: 2, 1: 3}))
    return b.reshape(20, 8, 40).transpose(0, 2, 1).tobytes()


def eye_chars():
    """the three character sets: black 0, brown red, orange red/yellow dither, yellow -> logical 0 black, 1 red, 2 yellow"""
    sets = I.hex_blocks(); out = []
    for at in (0x4800, 0x5000, 0x5800):
        d = sets[at]; b = bytearray()
        for k, v in enumerate(d):
            px = [(v >> s) & 3 for s in (6, 4, 2, 0)]; y = k & 7
            b.append(m5([0 if p == 0 else 1 if p == 1 else (1 + ((x + y) & 1)) if p == 2 else 2 for x, p in enumerate(px)]))
        out.append(bytes(b))
    return out


COLOUR_LOGO = {6: 1, 14: 2, 1: 3}               # sprite colours -> the pictures' palette


def sprite_rows(first):
    """eight multicolour sprites, 4 x 2 -> 42 x 48 logical colours (transparent = 0)"""
    img = np.zeros((42, 48), np.uint8)
    for i in range(8):
        img[(i // 4) * 21:(i // 4) * 21 + 21, (i % 4) * 12:(i % 4) * 12 + 12] = remap(I.sprite(first + i, 14), COLOUR_LOGO)
    return img


def activision():
    """sprites 16-19 on top of each other (the stripes, 16 in front), 20-22 side by side (the name); hires, halved to 160 wide.  Its own palette below the picture:
    1 red, 2 yellow, 3 white"""
    img = np.zeros((21, 48), np.uint8)
    for n, colour in ((19, 3), (18, 2), (17, 1), (16, 1)):
        s = I.sprite(n, 1, multicolour=False)
        img[:, 0:12][s != 0] = colour
    for k in range(3):
        s = I.sprite(20 + k, 1, multicolour=False)
        img[:, 12 + 12 * k:24 + 12 * k][s != 0] = 3
    return img


def shifted(img):
    """-> four copies of img, each moved 0-3 pixels right in 14 or more bytes per line; the last byte column is blank, so a move of one pixel left erases itself"""
    h, w = img.shape; wb = w // 4 + 2; out = bytearray()
    for s in range(4):
        wide = np.zeros((h, wb * 4), np.uint8); wide[:, s:s + w] = img
        out += lines(wide).tobytes()
    return bytes(out), wb


def credits():
    """the copyright / credits page's lines, from the original's source (X2.DIS, STARTTEXT: 40 columns per line)"""
    text, on = b'', False
    for l in I.source('X2.DIS'):
        if l.startswith('STARTTEXT'): on = True
        if not on: continue
        m = re.search(r'(?:DT|DEFM)\s+"(.*)"', l)
        if m: text += m.group(1).encode('ascii')
        elif re.search(r'DS\s+40,32', l): text += b' ' * 40
        elif re.search(r'DB\s+255', l): break
    assert len(text) % 40 == 0 and len(text) >= 40 * 10, len(text)
    return [text[i:i + 40].decode() for i in range(0, len(text), 40)]


def page(f, label, rows, end=True):
    """rows: (screen row, 40-column text) -> row, first column, characters (less 32), 255; the page ends with 255"""
    f.write(f'{label}:\n')
    for row, s in rows:
        if not s.strip(): continue
        col = len(s) - len(s.lstrip()); s = s.strip()
        assert col + len(s) <= 40 and all(32 <= ord(c) < 96 for c in s), s
        f.write(f'    .byte {row},{col},' + ','.join(str(ord(c) - 32) for c in s) + ',255\n')
    f.write('    .byte 255\n' if end else f'{label}_end:\n')


def centred(s):
    return ' ' * ((40 - len(s)) // 2) + s


def font():
    """characters 32-95 of the original's panel set, one bit per pixel (MODE 4)"""
    return I.font()[32 * 8:96 * 8]


def write_inputs():
    os.makedirs(O, exist_ok=True)
    w = lambda n, d: open(os.path.join(O, n), 'wb').write(bytes(d))
    for k, c in enumerate(eye_chars()): w(f'eyeset{k}.bin', c)
    w('eyemap.bin', I.beast_map().tobytes())
    w('font.bin', font())
    w('japalt.bin', lines(np.pad(sprite_rows(0), ((0, 0), (4, 4)))).T.tobytes())       # 14 byte columns of 42 lines, blank margins (column by column: the drawing is unrolled over the columns)
    w('altered.lz4', lz4pack.compress(picture('ALTERED.PIC')))
    w('stone.lz4', lz4pack.compress(picture('STONE.PIC')))
    sega, segaw = shifted(sprite_rows(8)[:SEGAH]); act, actw = shifted(activision()[:ACTH])
    w('sega.bin', sega); w('activ.bin', act)
    with open(f'{O}/attract.inc', 'w') as f:
        f.write(f'SEGAH = {SEGAH}\nACTH = {ACTH}\nSEGAW = {segaw}\nACTW = {actw}\nBUFFER = ${BUFFER:04X}\n')
    with open(f'{O}/pages.inc', 'w') as f:
        c = credits()
        page(f, 'credit_page', [(9 + i, s) for i, s in enumerate(c)])               # the original starts at its row 6; our screen is centred 3 rows lower
        page(f, 'control_page', [(11, centred('BBC MASTER CONTROLS')),
                                 (14, '          Z  X      LEFT / RIGHT'),
                                 (16, '          COLON     JUMP'),
                                 (18, '          /         CROUCH'),
                                 (20, '          RETURN    PUNCH'),
                                 (23, centred('OR CURSOR KEYS AND SPACE')),
                                 (26, centred('PRESS RETURN TO PLAY'))])
        page(f, 'over_page', [(15, centred('GAME OVER'))])
        page(f, 'hs_head', [(10, ' ' * 8 + 'RANK    SCORE  RD. NAME')], end=False)          # the high score table (bbc/attract_hs.s): the original's layout
        page(f, 'hs_foot', [(28, centred('PRESS RETURN TO PLAY'))], end=False)
        page(f, 'entry_page', [(10, centred('NEW HIGH SCORE')), (13, centred('ENTER YOUR NAME')), (17, ' ' * 18 + '___'), (22, centred('RETURN WHEN DONE'))])
        f.write('ranktxt:\n' + ''.join('    .byte ' + ','.join(str(ord(c) - 32) for c in f' {i}{sfx}') + '\n' for i, sfx in enumerate(['ST', 'ND', 'RD', 'TH', 'TH', 'TH', 'TH'], 1)))


def assemble(name):
    cc = lambda *a: subprocess.check_call(a, cwd=R)
    cc(CA65, '-g', '-I', O, '-I', f'{R}/bbc', '-I', radtools.path('bbc'), '--bin-include-dir', O, '-o', f'{O}/{name}.o', f'{R}/bbc/{name}.s')
    cc(LD65, '-C', f'{R}/bbc/attract.cfg', '-o', f'{O}/{name}.bin', f'{O}/{name}.o', '--dbgfile', f'{O}/{name}.dbg')
    return open(f'{O}/{name}.bin', 'rb').read()


def build():
    write_inputs()
    a, b = assemble('attract_a'), assemble('attract_b')
    assert len(a) <= 0x4000, len(a)
    assert 0x8000 + len(b) <= BUFFER, f'module B runs into its picture buffer: {len(b)} bytes'
    z = {'ATT4': lz4pack.compress(a[:0x2000]), 'ATT6': lz4pack.compress(a[0x2000:]), 'ATT5': lz4pack.compress(b)}     # module A in two halves: a file must fit the 10 KB screen it is staged in
    assert all(len(v) <= 0x2800 for v in z.values()), {k: len(v) for k, v in z.items()}
    for k, dst in (('ATT6', 0xA000), ('ATT5', 0x8000)):                   # the title stages these at the end of their own bank and unpacks them forwards (bbc/title.s load_top)
        src = 0xC000 - len(z[k]); worst = lz4pack.decompress(z[k])[1]
        assert dst + worst <= src + 2, f'{k}: unpacked in place it would overwrite its own unread input ({worst} bytes ahead, room {src + 2 - dst})'
    assert 0xA000 + len(z['ATT4']) <= 0xC000, 'ATT4 is staged at $A000 in bank 4'
    return z, (a, b)


if __name__ == '__main__':
    z, (a, b) = build()
    print(f'ATT4+ATT6 {len(z["ATT4"]) + len(z["ATT6"])} ({len(a)} in bank 4), ATT5 {len(z["ATT5"])} ({len(b)} in bank 5)')
