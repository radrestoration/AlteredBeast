#!/usr/bin/env python3
"""Build Altered Beast's game LOGIC without the C64 hardware code, for the BBC port: pieces of the original sources (X0 definitions, X3 tables, X4 player,
X5 enemies, LEVELn, ENEMYn, SCOPY2's sprite-copy control flow, and the game-flow bits of X2) translated by pds2ca65, plus our own layer in bbc/*.s.
Output: build/bbc/bbclogic.{s,cfg,dbg} and one .bin per ORG block.   usage: build_bbc_logic.py [level]"""
import os, re, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); G = f'{R}/upstream/GAME'; O = os.environ.get('AB_OUT') or f'{R}/build/bbc'      # (AB_OUT: a scan builds the logic for its own purposes in another directory)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import radtools, toolcfg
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
LONGBRANCH = '''; long branches: the original's short branches that stop reaching when zero-page variables become absolute (instructions grow by a byte)
.macro lbcc t
    bcs :+
    jmp t
:
.endmacro
.macro lbcs t
    bcc :+
    jmp t
:
.endmacro
.macro lbeq t
    bne :+
    jmp t
:
.endmacro
.macro lbne t
    beq :+
    jmp t
:
.endmacro
.macro lbmi t
    bpl :+
    jmp t
:
.endmacro
.macro lbpl t
    bmi :+
    jmp t
:
.endmacro
.macro lbvc t
    bvs :+
    jmp t
:
.endmacro
.macro lbvs t
    bvc :+
    jmp t
:
.endmacro
'''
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
LAYOUT = {'extra': set(), 'ptr': set()}
_lf = os.path.join(os.environ.get('AB_LAYOUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build', 'layout.json')))
if os.path.exists(_lf):
    import json; _j = json.load(open(_lf)); LAYOUT = {'extra': set(_j['extra']), 'ptr': set(_j['ptr'])}
ZP_BASE = 0x20            # zero page $00-$8F is free once BASIC is gone (the logic's pointers and indexed variables: $20-$5F); the renderer uses $60-$8F
ZP_LIMIT = 0x60
VAR_BASE = 0x0400         # every other game variable: plain RAM (the C64 version uses $01-$F9 of its zero page)
def remap_vars(x0, others, extra=()):
    """X0 allocates ~250 bytes of zero page with the ZP macro from address 1; entries with size 0 are aliases of the NEXT sized entry (per-level overlays).
    The BBC has far less, so: a group (alias names + the sized variable) goes to a fixed zero-page address if one of its names is in `extra` (stored with
    STX/STY zp,index or an address used as an 8-bit value: found by trial assembly) or is a pointer used as (name),Y / (name,X) AND the group is at least 2 bytes
    (SCREEN / COLOUR alias a 1-byte variable in the original and only work because the next variable follows: those get a private zero-page pair instead);
    everything else is allocated from VAR_BASE by the original ZP macro."""
    code = '\n'.join('\n'.join(L) for L in others)
    ptr = set(x.upper() for m in re.finditer(r'\((\w+)(?:\+\d+)?\)\s*,\s*Y|\((\w+)(?:\+\d+)?\s*,\s*X\)', code, re.I) for x in m.groups() if x)
    remap_vars.ptrs = ptr; ptr = ptr | LAYOUT['ptr']          # (LAYOUT: the union over all levels, so every level has the same variable addresses, see tools/layout.py)
    extra = set(x.upper() for x in extra) | LAYOUT['extra']
    out = []; zp = ZP_BASE; moved = []; pend = []
    def take(n):
        nonlocal zp
        a = zp; zp += n; assert zp <= ZP_LIMIT, 'zero page region full'; return a
    for l in x0:
        m = re.match(r'^\s+ZP\s+(\w+)\s*,\s*(\d+)', l)
        if m and int(m.group(2)) == 0: pend.append((l, m.group(1))); continue
        if m:
            size = int(m.group(2)); group = [n for _, n in pend] + [m.group(1)]
            if any(n.upper() in extra for n in group) or (size >= 2 and any(n.upper() in ptr for n in group)):
                a = take(size)
                for n in group: out.append(f'{n}\tEQU\t&{a:02X}\t; zero page')
                moved.append((tuple(group), a))
            else:
                pn = [n for n in group if n.upper() in ptr]
                if pn:                                              # pointer overlaying a variable that is too small: private pair
                    a = take(2)
                    for n in pn: out.append(f'{n}\tEQU\t&{a:02X}\t; zero page pointer (private pair)')
                    moved.append((tuple(pn), a))
                out.extend(f'{ln}' for ln, n in pend if n not in pn); out.append(l)
            pend = []; continue
        out.extend(x for x, _ in pend); pend = []
        if re.match(r'^VARS\s*=\s*1\s*$', l.split(';')[0].rstrip()): out.append(f'VARS\t=\t&{VAR_BASE:04X}')
        else: out.append(l)
    remap_vars.moved = moved
    return out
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
        if r.returncode == 0 or not _discover(): break
    if r.returncode == 0: check_skips()
    return r
def check_skips():
    """the original's NOW is the opcode of BIT abs: it skips the next instruction, which therefore must be 2 bytes.  A variable moved out of zero page makes that
    instruction 3 bytes and the skip lands inside it (add the variable to build.extra)"""
    lst = f'{O}/bbclogic.lst'
    subprocess.run([os.path.join(toolcfg.value('CC65_HOME', '~/retro/emulators/cc65'), 'bin', 'ca65'), '-i', 'bbclogic.s', '-o', os.devnull, '-l', lst, '--list-bytes', '16'], cwd=O, check=True)
    rows = [re.match(r'^[0-9A-F]{6}r?\s+\d\s\s((?:[0-9A-Frx]{2} )*) *(.*)$', l) for l in open(lst, encoding='latin1').read().split('\n')]
    rows = [(len(m.group(1).split()), m.group(2).strip()) for m in rows if m]
    used = 0; bad = []
    for i, (n, text) in enumerate(rows):
        if not (re.match(r'NOW\b', text) and n): continue
        used += 1
        size, what = next((k, t) for k, t in rows[i + 1:] if k)
        if size != 2: bad.append(what)
    assert used and not bad, f'NOW would skip into the middle of: {bad}'
def _discover():
    """assemble and look at 'Range error' / 'Illegal addressing mode' lines: names of moved variables on them must go back to zero page"""
    ca = subprocess.run([os.path.join(toolcfg.value('CC65_HOME', '~/retro/emulators/cc65'), 'bin', 'ca65'), '-i', 'bbclogic.s', '-o', os.devnull], cwd=O, capture_output=True, text=True)
    before = (len(build.extra), len(build.relax))
    x0 = open(f'{O}/X0DEFS.PDS', encoding='latin1').read(); names = set(re.findall(r'^\s+ZP\s+(\w+)', x0, re.M)); new = set()
    for l in ca.stdout.split('\n') + ca.stderr.split('\n'):
        mb = re.match(r'^(\S+)\((\d+)\): Error: Range error \(-?\d+ not in \[-128\.\.127\]\)', l)
        if mb: build.relax.add((mb.group(1), int(mb.group(2)))); new.add('__relax')
        m = re.match(r'^(\S+)\((\d+)\): Error: (Range error|Illegal addressing)', l)
        if not m or mb: continue
        try: line = open(f'{O}/{m.group(1)}').read().split('\n')[int(m.group(2)) - 1]
        except OSError: continue
        new |= {i for i in re.findall(r'[A-Za-z_]\w*', line.split(';')[0]) if i in names}
    build.extra |= (new - {'__relax'}); return (len(build.extra), len(build.relax)) != before
build.extra = {'X', 'LIVES'}; build.relax = set()      # (X, LIVES: NOW skips an instruction using them, see check_skips)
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
    x0 = remap_vars(x0, others, build.extra)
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
    r = subprocess.run([sys.executable, '-I', f'{TOOLS}/pds2ca65.py', '-I', G, '-o', O, '--unit', 'bbclogic'] + files, capture_output=True, text=True)
    unit = open(f'{O}/bbclogic.s').read()
    open(f'{O}/bbclogic.s', 'w').write(LONGBRANCH + unit)
    for (fn, ln) in sorted(build.relax):                                    # branches that no longer reach now that variables are absolute (1 byte longer)
        path = f'{O}/{fn}'; lines = open(path).read().split('\n'); lines[ln - 1] = re.sub(r'^(\s*)(b(?:cc|cs|eq|ne|mi|pl|vc|vs))\b', r'\1l\2', lines[ln - 1]); open(path, 'w').write('\n'.join(lines))
    hal = hal if hal is not None else [f'{R}/bbc/hal_sim.s', f'{R}/bbc/hal_tick.s']
    with open(f'{O}/bbclogic.s', 'a') as f:
        for h in hal: f.write(f'.include "{h}"\n')
    return subprocess.run([sys.executable, '-I', f'{TOOLS}/pds_link.py', f'{O}/bbclogic.s'] + [x for d in defs for x in ('-D', d)], capture_output=True, text=True)
if __name__ == '__main__':
    r = build(int(sys.argv[1]) if len(sys.argv) > 1 else 1); print(r.stdout[-1200:]); print(r.stderr[-1500:])
