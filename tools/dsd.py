"""Reader for the game's disc images: .dsd (interleaved double-sided 80-track) and .ssd.  files(path) -> {(side, name): (load, exec, data)}."""
def files(path):
    img = open(path, 'rb').read(); T = 2560; dsd = path.endswith('.dsd'); out = {}
    for side in ((0, 1) if dsd else (0,)):
        def sector(k):
            t, s = divmod(k, 10); o = ((t * 2 + side) if dsd else t) * T + s * 256; return img[o:o + 256]
        cat0, cat1 = sector(0), sector(1); n = cat1[5] // 8
        for i in range(n):
            nm = cat0[8 + 8 * i:15 + 8 * i].decode('ascii').rstrip(); inf = cat1[8 + 8 * i:16 + 8 * i]
            load = inf[0] | inf[1] << 8 | (inf[6] >> 2 & 3) << 16; ex = inf[2] | inf[3] << 8 | (inf[6] >> 6 & 3) << 16
            ln = inf[4] | inf[5] << 8 | (inf[6] >> 4 & 3) << 16; st = inf[7] | (inf[6] & 3) << 8
            data = b''.join(sector(st + k) for k in range((ln + 255) // 256))[:ln]; out[(side, nm)] = (load, ex, data)
    return out
def lookup(fs, name, cur=0):
    """a DFS file spec as the game writes it: ':n.NAME' (drive 0 or 2 = side 0 or 1) or NAME on the current drive"""
    if name.startswith(':'): d, name = name[1:].split('.', 1); side = {'0': 0, '2': 1}[d]
    else: side = cur
    return fs[(side, name)]
