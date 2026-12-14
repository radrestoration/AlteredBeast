"""Finds the shared rad-tools folder and puts its bbc/ on sys.path (dfs.py: DFS .ssd / .dsd).  RAD: the folder, for the assembly
include (bbc/osload.inc) and the translator (RAD/pds2ca65).  Where it is: RAD_TOOLS in the environment, else RAD_TOOLS= in the port's
tools.cfg (the same file run-bbc.sh and the Makefile read), else a tools/rad-tools folder beside the ports folder."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _cfg(name):
    try:
        for line in open(os.path.join(ROOT, 'tools.cfg')):
            k, _, v = line.split('#', 1)[0].partition('=')
            if k.strip() == name and v.strip(): return os.path.normpath(os.path.join(ROOT, os.path.expanduser(v.strip())))
    except OSError: pass
RAD = os.path.abspath(os.environ.get('RAD_TOOLS') or _cfg('RAD_TOOLS') or os.path.join(ROOT, '..', '..', 'tools', 'rad-tools'))
if not os.path.isfile(f'{RAD}/bbc/dfs.py'): sys.exit(f'rad-tools not found at {RAD}: set RAD_TOOLS=/path/to/rad-tools in tools.cfg or the environment')
sys.path.insert(0, f'{RAD}/bbc')
