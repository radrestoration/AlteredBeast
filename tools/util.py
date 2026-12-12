"""Small things several tools need."""
import os, struct, zlib
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def symbols(path, kind=None):
    """name -> address from a cc65 debug file (kind='lab' for labels only)"""
    d = {}
    for l in open(path):
        if l.startswith('sym\t'):
            f = dict(kv.split('=', 1) for kv in l.split('\t', 1)[1].strip().split(','))
            if 'val' in f and (kind is None or f.get('type') == kind): d[f['name'].strip('"')] = int(f['val'], 16)
    return d
def write_png(path, rgb):
    """rgb: numpy uint8 array (height, width, 3)"""
    h, w = rgb.shape[:2]; raw = b''.join(b'\0' + rgb[y].tobytes() for y in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
