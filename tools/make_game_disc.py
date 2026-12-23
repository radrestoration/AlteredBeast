#!/usr/bin/env python3
"""Build the BBC Master game disc: build/AB-GAME.ssd (!BOOT, LOW, MID, TAB, F4..F7), boot option 2, and TUNE (the title screen's music).  The files are LZ4-compressed (tools/lz4pack.py) and unpacked by the
shared loader (rad-tools/bbc/loader.s, assembled by rad-tools/bbc/disc.py from the steps below): the character set, identical in all four sideways banks, is stored once.  usage: make_game_disc.py [out.ssd]"""
import os, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_bbc, bbc_data, lz4pack, music_build, attract_data, util, disc
R = build_bbc.R; O = build_bbc.O
TABLEN = bbc_data.TABLEN                          # what every bank starts with
def blobs():
    rd = lambda n: open(f'{O}/{n}', 'rb').read()
    banks = {b: rd(f'bank{b}.bin') for b in range(4, 8)}
    assert all(banks[b][:TABLEN] == banks[4][:TABLEN] for b in banks), 'background tables differ between banks'
    z = {'LOW': lz4pack.compress(rd('LOW.bin')), 'MID': lz4pack.compress(rd('MID.bin')), 'TAB': lz4pack.compress(banks[4][:TABLEN])}
    # the whole of each bank, zeros included: a frame's transparent lines are zero bytes, and whatever sideways RAM held before must not show through them
    for b in range(4, 8): z[f'F{b}'] = lz4pack.compress(banks[b][TABLEN:])
    return z
def script(z):
    """the loader's steps (rad-tools/bbc/disc.py: ('load', file, addr), ('unpack', src, dst, bank)).  Staging: $3000 for LOW and the tables, $4000 for the frames, MID last,
    loaded so that it ends at $8000 and unpacks forwards into $3000 (checked: the output never runs into what is still unread)."""
    st = [('load', 'LOW', 0x3000), ('unpack', 0x3000, 0x0E00, 0), ('load', 'TAB', 0x3000)] + [('unpack', 0x3000, 0x8000, b) for b in range(4, 8)]
    for b in range(4, 8): st += [('load', f'F{b}', 0x4000), ('unpack', 0x4000, 0x8000 + TABLEN, b)]
    a = 0x8000 - len(z['MID']); back, worst = lz4pack.decompress(z['MID'])
    assert 0x3000 + worst <= a + 2, f'MID would overwrite its own unread input ({worst} bytes ahead, room {a + 2 - 0x3000})'
    st += [('load', 'MID', a), ('unpack', a, 0x3000, 0)]
    return st
def loading_picture():
    """the loading screen: the intro's ALTERED BEAST picture (tools/attract_data.py), centred on a shadow MODE 5 screen (rows 6-25 of 32), compressed"""
    scr = bytearray(0x2800); pic = attract_data.picture('STONE.PIC'); scr[6 * 320:6 * 320 + len(pic)] = pic
    return lz4pack.compress(bytes(scr))
LOADING_PALETTE = bytes(b for l, p in enumerate((0, 4, 6, 7)) for b in (19, l, p, 0, 0, 0))     # black, blue, cyan, white (the intro's pic_pal)
def loading_steps():
    """before the game's own files: the palette, then the picture, unpacked in main RAM at $5800 and copied into the shadow screen (main RAM is the loader's staging
    area from then on; the shadow screen is what MODE 133 shows)"""
    return [('vdu', LOADING_PALETTE), ('load', 'LPIC', 0x3000), ('unpack', 0x3000, 0x5800, 0), ('shadow',)]
def stage_b_blobs():
    """the second stage of the level (build_bbc.stage_b): LOWB, the frame tables of bank 7 (T7B), the frame regions of banks 4-6; the boot script for it"""
    OB = O + 'B'; rd = lambda n: open(f'{OB}/{n}', 'rb').read()
    z = {'LOWB': lz4pack.compress(rd('LOW.bin')), 'T7B': lz4pack.compress(rd('LOW.bin.tab7'))}
    for b in (4, 5, 6): z[f'F{b}B'] = lz4pack.compress(rd(f'bank{b}.bin')[TABLEN:])
    return z
def script_b(z, zmid):
    """the second stage's steps"""
    st = [('load', 'LOWB', 0x3000), ('unpack', 0x3000, 0x0E00, 0), ('load', 'T7B', 0x3000), ('unpack', 0x3000, 0xBC80, 7)]
    for b in (4, 5, 6): st += [('load', f'F{b}B', 0x4000), ('unpack', 0x4000, 0x8000 + TABLEN, b)]
    a = 0x8000 - len(zmid); back, worst = lz4pack.decompress(zmid)
    assert 0x3000 + worst <= a + 2, 'MID would overwrite its own unread input'
    st += [('load', 'MID', a), ('unpack', a, 0x3000, 0)]
    return st
# the loaders (rad-tools/bbc/loader.s at $2D00, !BOOT and RESTART at $2C00: LOW ends below $2C00; its buffers there are only used once the game runs)
LOADER = dict(org=0x2D00, limit=0x3000)
BOOT_ORG = 0x2C00                                 # !BOOT and RESTART (the game is not running): a page lower, for the loading screen's steps; the shadow copy's buffer is $0E00,
                                                  # where LOW goes only after it
def loader_opts(start, silent=False, nocheck=False):
    """!BOOT: Master check, LOSTFLAG ($0A02) = 0 (a first start: the game has not been lost), MODE 133 with the cursor off for the loading screen (loading_steps); nocheck
    (RESTART, run by the game itself): no check and LOSTFLAG kept; silent (a stage change): nothing, the game's screen stays as it is"""
    o = dict(LOADER, start=start, nomaster='This version needs a BBC Master 128')
    if silent: return dict(o, check=False)
    return dict(o, org=BOOT_ORG, check=not nocheck, lostflag=0 if nocheck else 0x0A02, mode=133, cursor_off=True, buf=0x0E00)
def write_loader_files(files):
    """the first and second stage loaders as separate files (tools/stage_test.py, boot_test.py read them): build/bbc/BOOT.bin, build/bbcB/BOOT.bin"""
    for d, name in ((O, '!BOOT'), (O + 'B', 'BOOTB')): os.makedirs(d, exist_ok=True); open(f'{d}/BOOT.bin', 'wb').write(files[name])
def build(out=None):
    start = build_bbc.main()[0]; z = blobs(); st = script(z)
    build_bbc.stage_b(); zb = stage_b_blobs(); stb = script_b(zb, z['MID'])
    OB = O + 'B'
    resume = util.symbols(f'{OB}/low.dbg')['resume']
    d = disc.Disc('ALTERED', boot_option=2, sides=1)
    d.loader('!BOOT', loading_steps() + st, **loader_opts(start))
    d.loader('RESTART', loading_steps() + st, **loader_opts(start, nocheck=True))     # what the game starts when it is over: the same start, no check of the machine
    d.add('LPIC', loading_picture())
    for n, v in z.items(): d.add(n, v)
    for n, v in zb.items(): d.add(n, v)
    d.loader('BOOTB', stb, **loader_opts(resume, silent=True))                          # the level's second stage (stage_change in bbc/low.s)
    for n, v in attract_data.build()[0].items(): d.add(n, v)                             # the intro's two modules (bank 4, 5), loaded by the title screen
    d.add('TUNE', music_build.tune())                                                    # not unpacked by the loader: the title screen reads it (bbc/title.s)
    out = out or f'{R}/build/AB-GAME.ssd'
    open(out, 'wb').write(d.build())
    files = d.sides[0]; write_loader_files({n: x for n, _, _, x in files})
    tot = sum(len(x) for _, _, _, x in files)
    print(f'wrote {out}: ' + ', '.join(f'{n} {len(x)}' for n, _, _, x in files) + f' = {tot} bytes')
    return z, st, start
if __name__ == '__main__': build(sys.argv[1] if len(sys.argv) > 1 else None)
