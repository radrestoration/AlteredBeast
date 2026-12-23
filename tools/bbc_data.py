#!/usr/bin/env python3
"""Everything the BBC renderer needs from the C64 data, as sideways-RAM bank images + a ca65 include:
  build/bbc/bank{4..7}.bin  loaded at $8000: every bank starts with the character set (the background is composed with a sprite bank paged); 4-6 hold the frames
       $8000 CH    dense character set (253 of 255 are used), 16 bytes each (left byte column x 8 lines, right byte column x 8 lines), MODE 2 bytes, colours mapped
       $9000 banks 4-6: MIRT, 256 bytes: pixel-pair swap (mirrored drawing).  Bank 7: BLKT, 64 bytes per (column*4+row) of a 4x4-char tile: the dense
             character number; $9400 MAP, 5 x MAPW tile numbers
       $9100 banks 4-6: frames: per byte column the frame's bounding-box lines, with 8 transparent lines before the first, between columns and after the last
             (data only; the mask is computed from the data)
  build/bbc/frames.inc      MANTAB (frame*2 + facing) and ENTAB (frame): bank, address, first byte column, columns, first line, lines; INVTAB (mask from data byte)"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logic_sim, level, ab_frames
from util import symbols
R = logic_sim.R; O = os.environ.get('AB_OUT') or f'{R}/build/bbc'
C2B = level.C2B; pack = level.pack
def sprite_colour(c64, lvl=None):
    """C64 sprite colour -> logical colour (level.SPRITE, chosen by PALETTE); black must be the opaque logical 8 (0 means transparent in the data)"""
    c = level.sprite_logical(lvl or level.current_level(), c64); return 8 if c == 0 else c
def enemy_logical(m, S, frame, lvl=None):
    """an enemy frame in logical colours.  The C64's light grey (shared by all sprites) is white here, so on a white sprite (the wolf) it would merge with the body and
    leave a shapeless blob: there it is drawn red (PALETTE=fixed) or cyan (the others)."""
    colour = sprite_colour(m[S['ESPRITECOLOUR'] + frame], lvl)
    return ab_frames.to_logical(ab_frames.enemy_image(m, S, frame), colour, grey=(1 if level.PALETTE == 'fixed' else 6) if colour == 7 else 7)
MAN_COLOUR = level.man_colour(level.current_level())          # the man (level.MAN, chosen by PALETTE; the C64's is light red)
BANK_FIRST = 4; BANKS = 4; FRAME_BASE = 0x9100; BANK_ENDS = [0xC000, 0xC000, 0xB400, 0x9100]      # bank 7 has no frames: tile tables, screen buffers, level data and the panel image
TABLEN = 0x1000                    # CH, the part every bank has
def level_files(lvl):
    """(address, bytes) of the C64 level data the logic reads, in bank 7 (hal_tick.s)"""
    n = f'{level.U}/GAME/LEVEL{lvl}/LEVEL{lvl}'
    return [(addr, open(n + ext, 'rb').read()) for addr, ext in ((0xA000, '.COL'), (0xA100, '.BLK'), (0xA500, '.MAP'))]
GRAVE_CHARS = (0x67, 0xB3, 0x64, 0xF8, 0x58, 0x9F, 0xFD, 0x82, 0x4C)     # what the level code writes over the map: stones and their fragments
GRAVE_COLOURS = (0, 4, 0, 7)      # a grave character's four multicolour values: black, blue, black, white: a grey dither that stands out from the cyan and blue behind
def grave_pixels(code):
    """8 x 4 logical colours of grave character `code`"""
    d = open(f'{level.U}/GAME/LEVEL1/LEVEL1.CHR', 'rb').read()[code*8:code*8 + 8]
    return np.array([[GRAVE_COLOURS[(d[y] >> (6 - 2*x)) & 3] for x in range(4)] for y in range(8)], np.uint8)
GLYPH_HOLES = [(0x9640, 12), (0x9B20, 14), (0x9F20, 14), (0xA640, 12), (0xA700, 16), (0xAB20, 14), (0xAF20, 14)]      # bank 7: free pockets (address, 16-byte glyphs): after the map, after each screen buffer...
GADLO, GADHI = 0x9540, 0x95C0                                  # glyph number -> address (128 each); GIDX at $9700: character code -> glyph number + 1
def glyph_list(lvl):
    """[(character code, 8 x 4 logical colours)] of what the level code puts on the character screen that the map does not have.  Level 1: the graves (fixed colours chosen to
    stand out); the other levels: found by playing them (tools/glyph_scan.py), in the colours the level code gives them"""
    if lvl == 1: return [(c, grave_pixels(c)) for c in GRAVE_CHARS]
    import glyph_scan
    out = {}
    for code, colour in glyph_scan.cached(lvl)['pairs']:
        if code in out: print(f'warning: level {lvl} character {code} appears in two colours; only the first is drawn')
        else: out[code] = level.char_pixels(lvl, code, colour)
    return list(out.items())
def glyph_dict(lvl): return dict(glyph_list(lvl))
def grave_files(lvl=1):
    """bank 7: GIDX[code] = glyph number + 1 (0 = not one), GADLO/GADHI[glyph number] = where its 16 bytes are (left byte column x 8 lines, right byte column x 8 lines), and the glyphs"""
    idx = bytearray(256); lo = bytearray(128); hi = bytearray(128); chunks = []
    slots = [h + 16 * k for h, n in GLYPH_HOLES for k in range(n)]
    gl = glyph_list(lvl); assert len(gl) <= min(len(slots), 128), f'level {lvl}: {len(gl)} glyphs, room for {len(slots)}'
    for k, (c, px) in enumerate(gl):
        idx[c] = k + 1; lo[k] = slots[k] & 255; hi[k] = slots[k] >> 8; g = bytearray()
        for half in range(2):
            for line in range(8): g.append(pack(px[line, half*2], px[line, half*2+1]))
        chunks.append((slots[k], bytes(g)))
    return [(0x9700, bytes(idx)), (GADLO, bytes(lo)), (GADHI, bytes(hi))] + chunks
def build(scan=40000, lvl=1, stage='A'):
    """stage 'A': the frames play uses; stage 'B': the frames of the end of the level (the end monster, its explosion, the end sequence) + all man frames, into build/bbcB"""
    out = O if stage == 'A' else O + 'B'
    os.makedirs(out, exist_ok=True)
    L = level.level(lvl); chars = L['chars']; tiles = L['tiles']; mp = L['map']
    used = sorted(set(int(tiles[i, t]) for t in set(int(v) for v in mp.reshape(-1)) for i in range(16)))
    dense = {c: k for k, c in enumerate(used)}
    assert len(used) <= 256, len(used)
    ch = bytearray()
    for c in used:
        for half in range(2):
            for line in range(8): ch.append(pack(chars[c, line, half*2], chars[c, line, half*2+1]))
    blkt = bytearray(16 * 64)
    for i in range(16):
        for t in range(64): blkt[i*64 + t] = dense.get(int(tiles[i, t]), 0)
    w = L['w']; maptab = bytes(mp.reshape(-1))
    g, men, en = ab_frames.used_frames(scan, level=lvl); m = ab_frames.pristine(); S = g.S
    mA = seq_only = None; en_normal = set(en); boss = later = set()
    if stage == 'B':             # the end of the level: the whole level played to its end (tools/glyph_scan.py): the end monster, its explosion, the end sequence
        import glyph_scan
        sc = glyph_scan.cached(lvl)
        men = sorted(set(men) | {tuple(x) for v in sc['men'].values() for x in v})
        boss = {f for ph, v in sc['enemy'].items() if ph in ('1', '2') for f in v}; later = {f for ph, v in sc['enemy'].items() if ph in ('3', '4') for f in v}
        en = sorted(boss | later)               # (what the end monster's phase shows: nothing of the normal enemies)
        m = ab_frames.with_end_sprites(m, S, lvl)
    mB = ab_frames.with_end_sprites(ab_frames.pristine(), S, lvl, final=True) if stage == 'B' and lvl == 5 else m
    seq_only = (later - boss - en_normal) if mB is not m else set()      # level 5's closing wizard: drawn from the sprites SETUPSEQ copies over the boss's
    frames = {}                                  # ('m', frame, dir) / ('e', frame) -> (box, bytes)
    def emit(key, lg):
        if not (lg != 255).any(): return
        c0, nc, r0, nr = level.bbox(lg); b = bytearray([0] * 8)      # 8 blank lines before and after each column; neighbours share them
        for j in range(c0, c0 + nc):
            for y in range(r0, r0 + nr):
                p0, p1 = int(lg[y, 2*j]), int(lg[y, 2*j+1]); b.append(pack(0 if p0 == 255 else p0, 0 if p1 == 255 else p1))
            b.extend([0] * 8)
        frames[key] = ((c0, nc, r0, nr), bytes(b))
    for fr in sorted({f for f, d in men}):       # right-facing only: left-facing is drawn mirrored at run time (MIRT)
        emit(('m', fr, 0), ab_frames.to_logical(ab_frames.man_image(m, S, fr), level.man_colour(lvl)))
    for fr in en:
        emit(('e', fr), enemy_logical(mB if fr in seq_only else m, S, fr, lvl))
    if os.environ.get('FRAME_REPORT'):
        sz = lambda keys: sum(len(frames[k][1]) for k in keys if k in frames)
        print('frame bytes: men', sz([k for k in frames if k[0] == 'm']), 'enemies in normal play', sz([('e', f) for f in en_normal]), 'boss', sz([('e', f) for f in boss - set(en_normal)]),
              'end sequence', sz([('e', f) for f in later - boss - set(en_normal)]), 'total', sz(list(frames)))
    # pack frames into banks (largest first)
    banks = [bytearray() for _ in range(BANKS)]; place = {}; stored = {}
    for key in sorted(frames, key=lambda k: -len(frames[k][1])):
        data = frames[key][1]
        if data in stored: place[key] = stored[data]; continue          # (two frame numbers with the same picture)
        for b in range(BANKS):
            if FRAME_BASE + len(banks[b]) + len(data) <= BANK_ENDS[b]:
                place[key] = stored[data] = (BANK_FIRST + b, FRAME_BASE + len(banks[b])); banks[b].extend(data); break
        else: raise SystemExit(f'frame {key} does not fit: {len(data)} bytes')
    for b in range(BANKS):
        img = bytearray(0x4000)
        assert len(ch) <= TABLEN; img[0:len(ch)] = ch
        img[FRAME_BASE - 0x8000:FRAME_BASE - 0x8000 + len(banks[b])] = banks[b]
        if BANK_FIRST + b != 7: img[0x1000:0x1100] = bytes(((v & 0xAA) >> 1) | ((v & 0x55) << 1) for v in range(256))        # MIRT: read while a sprite bank is paged
        if BANK_FIRST + b == 7:
            assert 0x1400 + len(maptab) <= 0x1700, 'map runs into GIDX'
            img[0x1000:0x1000 + len(blkt)] = blkt; img[0x1400:0x1400 + len(maptab)] = maptab
            for addr, data in level_files(lvl) + grave_files(lvl): img[addr - 0x8000:addr - 0x8000 + len(data)] = data
        open(f'{out}/bank{BANK_FIRST + b}.bin', 'wb').write(img)
    def entry(key):
        if key[0] == 'm' and key[2] == 1:       # mirrored copy of the right-facing frame: bank bit 7, first column reflected within the 12-byte-wide frame
            k0 = ('m', key[1], 0)
            if k0 not in place: return [0] * 7
            (c0, nc, r0, nr), _ = frames[k0]; bk, ad = place[k0]; return [bk | 0x80, ad & 255, ad >> 8, 12 - (c0 + nc), nc, r0, nr]
        if key not in place: return [0] * 7
        (c0, nc, r0, nr), _ = frames[key]; bk, ad = place[key]; return [bk, ad & 255, ad >> 8, c0, nc, r0, nr]
    with open(f'{out}/frames.inc', 'w') as f:
        mann = max(f for f, d in men) + 1; enn = max(en) + 1
        f.write(f'MANN = {mann}\nENN = {enn}                       ; frames beyond these are not drawn (never reached in the level)\n')
        mpres = [fr for fr in range(mann) if ('m', fr, 0) in place]; epres = [fr for fr in range(enn) if ('e', fr) in place]
        f.write('MANIDX:                       ; frame -> row pair in MANTAB ($FF: not drawn)\n    .byte ' + ','.join(str(mpres.index(fr)) if fr in mpres else '255' for fr in range(mann)) + '\n')
        f.write('MANTAB:\n')
        for fr in mpres:
            for d in (0, 1): f.write('    .byte ' + ','.join(str(v) for v in entry(('m', fr, d))) + f'   ; man {fr} {"left" if d else "right"}\n')
        f.write('.segment "TAB7"                  ; (read with bank 7 paged)\nENIDX:\n    .byte ' + ','.join(str(epres.index(fr)) if fr in epres else '255' for fr in range(enn)) + '\nENTAB:\n')
        for fr in epres: f.write('    .byte ' + ','.join(str(v) for v in entry(('e', fr))) + f'   ; enemy {fr}\n')
        f.write('.segment "LOW"                   ; (read with a sprite bank paged)\nINVTAB:\n')
        for d in range(256): f.write('    .byte %d\n' % (0xFF ^ ((0xAA if (d & 0xAA) else 0) | (0x55 if (d & 0x55) else 0))))
    print(f'{len(used)} chars, {len(frames)} frames ({sum(len(v[1]) for v in frames.values())} bytes) in {BANKS} banks:', [len(b) for b in banks])
    open(f'{out}/mapw.inc', 'w').write(f'MAPW = {w}\nGLYPHS = {len(glyph_list(lvl))}                       ; characters the level code puts on the screen that have a glyph (0: no grave check)\n')
    panel_data(out)
    return dict(L=L, frames=frames, place=place, dense=dense)
def panel_data(out=None):
    """build/bbc/panel.inc: the status panel's characters (only the ones used, 8 bytes each, C64 multicolour format) + a 256-byte map from the game's char code to the dense number,
    and PALTAB: for each of 8 char colours the MODE 2 byte of every pair of multicolour pixels (00 background, 01 and 10 the panel's two shared colours, 11 the char colour)"""
    sym = symbols(f'{O}/bbclogic.dbg')
    mid = open(f'{O}/MID.bin', 'rb').read(); at = lambda name, n: list(mid[sym[name] - 0x3000: sym[name] - 0x3000 + n])
    used = set(at('PANNELDATA', 200)) | set(range(10))
    for n in range(1, 7): used |= set(at(f'PO{n}', 5))
    used = sorted(used); dense = {c: k for k, c in enumerate(used)}
    chr_ = open(f'{R}/upstream/GAME/GRAPHICS/PANNEL.CHR', 'rb').read()
    with open(f'{out or O}/panel.inc', 'w') as f:
        f.write('PCHARS:\n')
        for c in used: f.write('    .byte ' + ','.join(str(b) for b in chr_[c*8:c*8+8]) + f'   ; char ${c:02X}\n')
        f.write('.segment "TAB7"                  ; (panel_cell runs with bank 7 paged: it draws into the panel image there)\nPDENSE:\n    .byte ' + ','.join(str(dense.get(c, 0)) for c in range(256)) + '\nPALTAB:\n')
        for col in range(8):                                       # panel colours: bg black, multicolour 1 = C64 11, multicolour 2 = C64 12 (X1 TIMERB)
            pal = [0, C2B[11], C2B[12], C2B[col]]
            f.write('    .byte ' + ','.join(str(pack(pal[v >> 2], pal[v & 3])) for v in range(16)) + f'   ; char colour {col}\n')
        f.write('.segment "LOW"\n')
    print(len(used), 'panel chars')
