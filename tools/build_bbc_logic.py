#!/usr/bin/env python3
"""Build Altered Beast's game LOGIC without the C64 hardware code, for the BBC port: pieces of the original sources (X0 definitions, X3 tables, X4 player,
X5 enemies, LEVELn, ENEMYn, SCOPY2's sprite-copy control flow, and the game-flow bits of X2) translated by pds2ca65, plus our own layer in bbc/*.s.
Output: build/bbc/bbclogic.{s,cfg,dbg} and one .bin per ORG block.   usage: build_bbc_logic.py [level]"""
import os, re, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); G = f'{R}/upstream/GAME'; O = os.environ.get('AB_OUT') or f'{R}/build/bbc'      # (AB_OUT: a scan builds the logic for its own purposes in another directory)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import radtools, toolcfg, zpmap
import translate as T
TOOLS = f'{radtools.RAD}/pds2ca65'            # (RAD_TOOLS in tools.cfg)
sys.path.insert(0, TOOLS)
import pds2ca65
def text(name): return pds2ca65.load_text(f'{G}/{name}')
def find(L, pat, start=0, regex=False):
    for i in range(start, len(L)):
        if (re.search(pat, L[i]) if regex else L[i].startswith(pat)): return i
    raise KeyError(pat)
def span(L, a, b, start=0):
    """lines from the one starting with a up to (not including) the first later line containing b"""
    i = find(L, a, start); j = next(k for k in range(i + 1, len(L)) if b in L[k]); return L[i:j]
# The level's colour table, tile blocks and map are loaded into sideways bank 7 (bbc_data), which is paged in while the logic runs, with the BBC's copy of the
# C64's character screen and colour RAM (hal_tick.s keeps them in step with the scroll; the level code reads and writes them for the graves).
DUMMY = {'COLTABLE': 0xA000, 'LNYBBLE': 0x2900, 'BLOCKMEM': 0xA100, 'MAP': 0xA500}
def retarget_screen(x3):
    """the row tables of screen ($F0xx) and colour RAM ($D8xx) addresses -> the buffers at $9C00 / $9800"""
    out = []
    for l in x3:
        if l.startswith('CMAPH') or (out and out[-1].startswith('CMAPH') and False): l = l.replace('&F0', '&9C').replace('&F1', '&9D').replace('&F2', '&9E').replace('&F3', '&9F')
        out.append(l)
    for lab, subs in (('CMAPH', (('&F0', '&9C'), ('&F1', '&9D'), ('&F2', '&9E'), ('&F3', '&9F'))), ('COLH', (('&D8', '&98'), ('&D9', '&99'), ('&DA', '&9A'), ('&DB', '&9B')))):
        i = find(out, lab)
        for k in range(i, i + 4):
            if k > i and re.match(r'^[A-Za-z_]', out[k]): break
            for a, b in subs: out[k] = out[k].replace(a, b)
    return out
_lf = os.environ.get('AB_LAYOUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build', 'layout.json'))
# zero page $00-$8F is free once BASIC is gone (the logic's pointers and indexed variables: $20-$5F; the renderer uses $60-$8F); every other game variable is plain RAM
# at $0400 (the C64 version uses $01-$F9 of its zero page).  rad-tools c64-on-bbc/zpmap.py: the remap, its trial-assembly discovery and the NOW-skip check.
# (X, LIVES: NOW skips an instruction using them, see check_skips)
ZP = zpmap.ZpRemap(layout=_lf, extra={'X', 'LIVES'}, zp_base=0x20, zp_limit=0x60, var_base=0x0400)
CA65 = toolcfg.tool('CA65')                                   # (CC65_HOME / tools.cfg, else PATH)
ENEMY = {1: 1, 2: 2, 3: 3, 4: 1, 5: 5}                                      # the enemy file of each level (level 4 reuses level 1's)
def sprite_constants(level, names):
    """values of the sprite-layout labels (W, EX, Z1, ...) as the full C64 build computes them (they come from INCBIN sizes)"""
    import build_logic
    r = build_logic.build(level=level); assert r.returncode == 0
    vals = {}
    for l in open(f'{build_logic.O}/ablogic.dbg'):
        if l.startswith('sym\t'):
            f = dict(kv.split('=', 1) for kv in l.split('\t', 1)[1].strip().split(','))
            if 'val' in f: vals[f['name'].strip('"')] = int(f['val'], 16)
    return [(n, vals[n.upper()]) for n in names if n.upper() in vals]
def build(level=1, hal=None, defs=()):
    for _ in range(8):
        r = _build(level, hal, defs)
        if r.returncode == 0 or not ZP.discover(O, CA65): break
    if r.returncode == 0: ZP.check_skips(O, CA65)
    return r
def _build(level=1, hal=None, defs=()):
    os.makedirs(O, exist_ok=True)
    X0 = text('X0.DIS'); X2 = text('X2.DIS'); SC = text('SCOPY2.PDS')
    i0 = find(X0, r'^\s*IF\s+GLEVEL\s*=\s*1', regex=True); j0 = find(X0, '\tORG\t&0200')
    names = []                                                                # labels of X0's sprite/charset layout section: their VALUES are needed (sprite numbers), the data is not
    for l in X0[i0:j0]:
        m = re.match(r'^([A-Za-z_]\w*)\s', l)
        if m and m.group(1) not in ('IF', 'ELSE', 'ENDIF', 'ORG', 'DS') and m.group(1) not in names: names.append(m.group(1))
    full = sprite_constants(level, names)
    gm = span(X0, 'GETMEMORY', 'CLEARB')                                       # screen/colour address of a char cell (level code uses it)
    gm = [re.sub(r'&F[04]\s*-\s*&D8', '4', l) for l in gm]                     # the screen buffer is 1 KB above the colour buffer, and there is only one of each
    x0 = X0[:i0] + [f'{n}\tEQU\t&{v:X}' for n, v in full]
    x0 = [re.sub(r'^INTSFX\s+EQU\s+&0478', 'INTSFX\tEQU\tHAL_INTSFX', l) for l in x0]
    x0 = [re.sub(r'^INITSFX\s+EQU\s+&0442', 'INITSFX\tEQU\tHAL_INITSFX', l) for l in x0]
    x0 = [re.sub(r'^FXCHAN(\d)\s+EQU\s+&04(00|07|0E)', lambda m: f'FXCHAN{m.group(1)}\tEQU\t&09' + {'00': '40', '07': '47', '0E': '4E'}[m.group(2)], l) for l in x0]     # the sound effect channels: SFV (sfx.s), not the logic's own variables
    flow = (span(X2, 'BLOCKS', 'SETPLOT') + span(X2, 'MOVESPRITES', '*********') + span(X2, 'CHECKFORSCROLL', 'missal.setup')
            + span(X2, 'MISCALL', 'SETUP FOR NEW SCREEN')[:-1] + span(X2, 'SCOREADD', 'PRINTSCORES')
            + span(X2, 'UPDATETOTAL', 'see if screen needs to be scrolled'))
    sub = lambda L: [re.sub(r'\bPSCREEN\b', 'PANCH', re.sub(r'\bNYBBLE\b', 'PANCO', l)) for l in L]   # the panel's char / colour buffers (rows 20-24) live in LOW on the BBC
    sp = span(X0, 'SETPANC', 'MOVETEST')
    while sp and (not sp[-1].strip() or sp[-1].split()[:1] == ['IF']): sp = sp[:-1]            # (a dangling 'IF MOVEMENT' that belongs to the next routine)
    panel = sub(span(X2, 'PRINTSCORES', '*********')) + sub(sp)
    x0 = x0 + ['PANCH\tEQU\t&2C00-800', 'PANCO\tEQU\t&2D00-800']                      # PANCH+20*40 = $2C00 (200 chars), PANCO+20*40 = $2D00 (200 colours)
    flow = ['\tORG\t&3000'] + gm + panel + flow           # BBC MID area: the logic is assembled here (code + tables + level data)
    flow = [l.replace('FIFTY\tLDA\tSYNC', 'FIFTY\tJSR\tWAITFRAME').replace('FIFTH\tCMP\tSYNC', '\tNOP').replace('\tBEQ\tFIFTH', '') for l in flow]
    # SPRITECOPY: keep the control flow (PLOTC phases, SEE toggle, JUSTADD) but not the sprite data copies: the BBC draws from the frame tables
    sc = list(SC)
    for lab in ('RVSED', 'NORWAY'):
        i = find(sc, lab); j = next(k for k in range(i, len(sc)) if sc[k].strip() == 'RTS'); sc[i:j + 1] = [f'{lab}\tRTS']
    k = find(sc, 'REVERSETABLE')
    sc = sc[:k]
    others = [flow, sc, text('X3.DIS'), text('X4.DIS'), text('X5.DIS'), text(f'LEVEL{level}.PDS'), text(f'ENEMY{ENEMY[level]}.PDS')]
    x0 = ZP.remap(x0, others)
    parts = [('X0DEFS', x0), ('FLOW', flow), ('SCOPY2X', sc)]
    for name, L in parts: open(f'{O}/{name}.PDS', 'w', newline='').write('\r\n'.join(L) + '\r\n')
    x3 = retarget_screen(text('X3.DIS')); a = find(x3, 'ETOPLEFT'); b = find(x3, 'ESPRITECOLOUR')
    open(f'{O}/X3X.PDS', 'w', newline='').write('\r\n'.join(x3[:a] + x3[b:]) + '\r\n')     # enemy frame tables out: only the renderer reads them, from its own converted copy
    lv = text(f'LEVEL{level}.PDS'); out = []; skip_org = False
    lv = list(lv)
    for i, l in enumerate(lv):          # pds2ca65 takes F0F1F2..F9 for the old editor's ruler line and drops all before it: level 2's character table has that run in a HEX line
        if 'F0F1F2F3F4F5F6F7F8F9' in l.split(';')[0]:
            m = re.match(r'^(\s+HEX\s+)([0-9A-F]+)(\s*;.*)?$', l); assert m, l
            k = m.group(2).index('F0F1F2F3F4F5F6F7F8F9') + 10
            lv[i] = f'{m.group(1)}{m.group(2)[:k]}\r\n{m.group(1)}{m.group(2)[k:]}{m.group(3) or ""}'
    hit = [i for i, l in enumerate(lv) if re.match(r'^\s+BCS\s+LEAVAL', l)]; assert len(hit) == (1 if level == 1 else 0), hit      # (the graves are level 1's)
    for i in hit: lv[i] = '\tJMP\tLEAVAL\t; (BBC: one screen only; the original also unplots a punched grave from its hidden second screen)'
    # A grave explodes in up to seven steps, one every third frame: faster than we draw pictures.  A step now waits until the one before it has been on screen
    # (EXPOK: the renderer sets 1 after each picture; $FF = never wait, for the builds without a renderer).
    hit = [i for i, l in enumerate(lv) if re.match(r'^CANUPD\s+LDX\s+#3', l)]; assert len(hit) == (1 if level == 1 else 0), hit
    for h in hit: lv[h:h + 1] = ['CANUPD\tLDA\tEXPOK', '\tBEQ\tEDDY', '\tBMI\tEXPGO', '\tDEC\tEXPOK', 'EXPGO\tLDX\t#3']
    # graves_draw (scroll.s) only searches the screen when something has written to it: every write of the level code goes through PUTSCREEN (hal_tick.s)
    n = 0
    for i, l in enumerate(lv):
        lv[i], k = re.subn(r'^(\s+)STA(\s+)\(SCREEN\),Y', r'\1JSR\2PUTSCREEN', l); n += k
    assert n == (33 if level == 1 else n), n
    build.screen_writes = n
    hit = [i for i, l in enumerate(lv) if re.match(r'^MAKENEWSET\s', l)]; assert len(hit) == (1 if level in (1, 2) else 0), hit      # (levels 1-2's end monster)
    for h in hit: lv[h:h + 1] = ['MAKENEWSET\tRTS\t; (BBC: the end monster is drawn from the frames, not from the C64 character set, which the original swaps at CHARSET = &F800: here that is the OS ROM,',
                             '\t; and the characters of levels 2-5 reach the I/O page there)', '\t' + lv[h].split(None, 1)[1]]
    for l in lv:                                          # the C64 level data (colour table, blocks, map) is only read by the C64's tile plotting: not in MID, just the labels
        t = l.split(';')[0]
        m = re.match(r'^(COLTABLE|LNYBBLE|BLOCKMEM|MAP)\s+INCBIN', t)
        if m: out.append(f'{m.group(1)}\tEQU\t&{DUMMY[m.group(1)]:X}'); continue
        if re.match(r'^\s+ORG\s+NEWPC\b', t): continue
        m = re.match(r'^(\s+ORG\s+)&B([45])00\b', t)                 # COLOURSTORE / SCREENSTORE: scratch RAM the C64 kept in its panel charset area ($B400/$B500) = sideways RAM here
        if m: out.append(f'{m.group(1)}&0{"5" if m.group(2) == "4" else "5"}{"00" if m.group(2) == "4" else "80"}'); continue
        if re.match(r'^NEWPC\s+EQU', t): out.append('NEWPC\tEQU\tPCSAVE'); continue
        out.append(l)
    # the two ORGs above (COLOURSTORE/SCREENSTORE) switched the location counter away: return to the code
    k = next(i for i, l in enumerate(out) if re.match(r'^NEWPC\s+EQU', l)); out.insert(k + 1, '\tORG\tNEWPC')
    open(f'{O}/LEVELX.PDS', 'w', newline='').write('\r\n'.join(out) + '\r\n')
    files = [f'{O}/X0DEFS.PDS', f'{O}/FLOW.PDS', f'{O}/SCOPY2X.PDS', f'{O}/X3X.PDS'] + [f'{G}/{f}' for f in ('X4.DIS', 'X5.DIS')] + [f'{O}/LEVELX.PDS', f'{G}/ENEMY{ENEMY[level]}.PDS']
    r = T.run_pds2ca65(radtools.RAD, G, O, 'bbclogic', files, capture=True)
    unit = open(f'{O}/bbclogic.s').read()
    open(f'{O}/bbclogic.s', 'w').write(zpmap.LONGBRANCH + unit)
    ZP.apply_relax(O)                                                       # branches that no longer reach now that variables are absolute (1 byte longer)
    hal = hal if hal is not None else [f'{R}/bbc/hal_sim.s', f'{R}/bbc/hal_tick.s']
    with open(f'{O}/bbclogic.s', 'a') as f:
        f.write(f'.include "{radtools.RAD}/c64-on-bbc/hal/input_os.inc"\n')               # (TESTKEY, KEYS: the key table in hal_game.s's JOYGET)
        for h in hal: f.write(f'.include "{h}"\n')
    return T.link(radtools.RAD, f'{O}/bbclogic.s', defs)
if __name__ == '__main__':
    r = build(int(sys.argv[1]) if len(sys.argv) > 1 else 1); print(r.stdout[-1200:]); print(r.stderr[-1500:])
