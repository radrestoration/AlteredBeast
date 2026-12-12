#!/usr/bin/env python3
"""The original intro's graphics (upstream/INTRO), read from the PDS sources and raw files.  Run directly to write PNG previews.

Everything is C64 multicolour: images are numpy arrays of C64 colour numbers, one element per double-width pixel."""
import os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
INTRO = os.path.join(HERE, '..', 'upstream', 'INTRO')

RGB = [(0, 0, 0), (255, 255, 255), (136, 0, 0), (170, 255, 238), (204, 68, 204), (0, 204, 85), (0, 0, 170), (238, 238, 119),
       (221, 136, 85), (102, 68, 0), (255, 119, 119), (51, 51, 51), (119, 119, 119), (170, 255, 102), (0, 136, 255), (187, 187, 187)]


def raw(*p):
    return open(os.path.join(INTRO, *p), 'rb').read()


def source(name):
    t = raw(name).replace(b'\r', b'\n').replace(b'\0', b'').decode('latin1')
    return t[t.index('PDS P'):].split('\n')


def hex_blocks():
    """X5.DIS: {ORG address: bytes} of the HEX lines."""
    out, org = {}, None
    for l in source('X5.DIS'):
        m = re.match(r'\s*ORG\s+&([0-9A-F]+)', l)
        if m:
            org = int(m.group(1), 16)
            out[org] = bytearray()
        m = re.match(r'\s*HEX\s+([0-9A-F]+)', l)
        if m:
            out[org] += bytes.fromhex(m.group(1))
    return out


def beast_map():
    """X1.DIS BEASTDATA: 18 rows of 80 character codes."""
    b, on = bytearray(), False
    for l in source('X1.DIS'):
        on = on or l.startswith('BEASTDATA')
        m = re.search(r'HEX\s+([0-9A-F]+)', l)
        if on and m:
            b += bytes.fromhex(m.group(1))
    assert len(b) == 18 * 80, len(b)
    return np.array(b, np.uint8).reshape(18, 80)


def mc_cell(bytes8, colours):
    v = np.array(list(bytes8), np.uint8)
    px = np.stack([(v >> s) & 3 for s in (6, 4, 2, 0)], 1)
    return np.array(colours, np.uint8)[px]


def eyes():
    """The whole 80 x 18 character face (144 x 320).  Three character sets, for rows 0-7, 8-15 and 16-17 (the NMI changes sets)."""
    sets = hex_blocks()
    m = beast_map()
    img = np.zeros((144, 320), np.uint8)
    for r in range(18):
        cs = sets[(0x4800, 0x5000, 0x5800)[r // 8]]
        for c in range(80):
            code = int(m[r, c])
            img[r * 8:r * 8 + 8, c * 4:c * 4 + 4] = mc_cell(cs[code * 8:code * 8 + 8].ljust(8, b'\0'), (0, 9, 8, 7))
    return img


def picture(name):
    """ALTERED.PIC / STONE.PIC: 160 lines, bitmap layout (character cells of 8 bytes); black, blue, light blue, white."""
    d = raw('GRAPHICS', name)
    img = np.zeros((160, 160), np.uint8)
    for r in range(20):
        for c in range(40):
            o = r * 320 + c * 8
            img[r * 8:r * 8 + 8, c * 4:c * 4 + 4] = mc_cell(d[o:o + 8], (0, 6, 14, 1))
    return img


def sprite(n, colour, mc0=6, mc1=1, multicolour=True):
    d = raw('SPRITES', 'SPRITES.SPR')[n * 64:n * 64 + 63]
    bits = np.unpackbits(np.array(list(d), np.uint8)).reshape(21, 24)
    if not multicolour:                         # hires: halve the width by OR (for previews and the 160-wide screen)
        return (bits[:, 0::2] | bits[:, 1::2]).astype(np.uint8) * colour
    v = bits[:, 0::2] * 2 + bits[:, 1::2]
    return np.array((0, mc0, colour, mc1), np.uint8)[v]


def font():
    return raw('GRAPHICS', 'PANNEL.CHR')


def png(img, path, sx=4, sy=2):
    from PIL import Image
    a = np.array(RGB, np.uint8)[img]
    Image.fromarray(a.repeat(sy, 0).repeat(sx, 1)).save(path)


if __name__ == '__main__':
    out = sys.argv[1]
    png(eyes(), os.path.join(out, 'eyes.png'))
    png(picture('ALTERED.PIC'), os.path.join(out, 'altered.png'))
    png(picture('STONE.PIC'), os.path.join(out, 'stone.png'))
    n = len(raw('SPRITES', 'SPRITES.SPR')) // 64
    sheet = np.zeros(((n + 7) // 8 * 22, 8 * 13), np.uint8)
    for i in range(n):
        sheet[i // 8 * 22:i // 8 * 22 + 21, i % 8 * 13:i % 8 * 13 + 12] = sprite(i, 14)
    png(sheet, os.path.join(out, 'sprites.png'))
    f = font()
    chars = np.zeros((8 * 9, 32 * 9), np.uint8)
    for i in range(256):
        b = np.unpackbits(np.array(list(f[i * 8:i * 8 + 8]), np.uint8)).reshape(8, 8)
        chars[i // 32 * 9:i // 32 * 9 + 8, i % 32 * 9:i % 32 * 9 + 8] = b
    png(chars, os.path.join(out, 'font.png'), 2, 2)
    print(n, 'sprites')
