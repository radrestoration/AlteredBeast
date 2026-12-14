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
from shot import write_png                      # (rad-tools common/shot.py: the PNG writer)
