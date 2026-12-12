#!/bin/bash -e
# Runs the Altered Beast game disc in b-em (model 10 = Master 128, autoboots), building it first if needed.  Tool paths: tools.cfg (BEM, BEM_DIR).
cd "$(dirname "$0")"
[ -f tools.cfg ] && . ./tools.cfg
BEM=${BEM:-b-em}
DISC=${1:-build/AB-GAME.ssd}          # (make run-music passes the tune disc)
[ -f "$DISC" ] || make game
DISC="$(realpath "$DISC")"
[ -n "$BEM_DIR" ] && cd "$(eval echo $BEM_DIR)"
exec $BEM -m10 -disc "$DISC" -autoboot
