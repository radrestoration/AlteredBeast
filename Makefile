# Altered Beast (C64 source) -> BBC Master port.   make help
-include tools.cfg
tilde = $(patsubst ~%,$(HOME)%,$(1))
RAD_TOOLS ?= $(firstword $(wildcard ../tools/rad-tools ../../tools/rad-tools ../../../tools/rad-tools ../rad-tools))
override RAD_TOOLS := $(call tilde,$(RAD_TOOLS))
# playfield colours: ab (per-level tables with checkers), fixed (the first release's mapping) or cleo (mostly checkers); see tools/level.py.
# A change of palette rebuilds the discs (build/palette-<name>.stamp records the last one).
PALETTE ?= ab
export AB_PALETTE := $(PALETTE)
.DEFAULT_GOAL := game
# what the discs are built from: this port's sources and the rad-tools pieces they use (a disc is rebuilt only when one of these is newer)
SRC := $(wildcard bbc/*.s bbc/*.inc bbc/*.cfg tools/*.py) \
       $(wildcard $(RAD_TOOLS)/bbc/*.s $(RAD_TOOLS)/bbc/*.inc $(RAD_TOOLS)/bbc/*.py $(RAD_TOOLS)/common/*.py $(RAD_TOOLS)/pds2ca65/*.py \
                  $(RAD_TOOLS)/c64-on-bbc/*.py $(RAD_TOOLS)/c64-on-bbc/hal/* $(RAD_TOOLS)/c64-on-bbc/sim/*.py)
PAL_STAMP := build/palette-$(PALETTE).stamp
$(PAL_STAMP):
	@mkdir -p build && rm -f build/palette-*.stamp && touch $@
.PHONY: disc disc-test layout level run-level beast run-beast help game zip run run-disc test sim beam boot-test glue equiv profile clean music music-test run-music title-test explosion
help:
	@echo "make game       build/AB-GAME.ssd, the game disc for a BBC Master (the default target)"
	@echo "make zip        $(ZIP): the double-sided disc (and README.md when there is one)"
	@printf '%b\n' "$(RELEASE_HELP)"
	@echo "make disc        build/AB-GAME.dsd: the whole game (5 levels, two sides; ~15 min, levels build in parallel)"
	@echo "make disc-test   run every level's loaders headless against the .dsd, compare all memory with the build"
	@echo "make layout     rewrite build/layout.json (same variable addresses in every level); rerun if the level code changes"
	@echo "make run        start build/AB-GAME.ssd in b-em (./run-bbc.sh), building it first only if a source is newer"
	@echo "make run-disc   the same with build/AB-GAME.dsd, the whole game"
	@echo "make run-beast  test disc build/AB-BEAST.ssd: start as the altered beast"
	@echo "make test       the checks to run after a change: sim, beam, boot-test"
	@echo "make sim        run the built game headless (Master model) and compare every picture with an independent one (several minutes)"
	@echo "make beam       check that every write of a scroll step is timed so the beam cannot catch it half done"
	@echo "make glue       a standing man must not slide against the ground while the screen scrolls"
	@echo "make boot-test  run the disc's loader headless and compare all memory with the build"
	@echo "make equiv      BBC logic build against the full C64 program: same state every frame? (diverges at the first tomb, see NOTES.md)"
	@echo "make profile    where the CPU time goes, and the logic / picture rates"
	@echo "make music      build/AB-MUSIC.ssd, the intro tune on its own (relocation checked against the original; ~1 min)"
	@echo "make music-test run it headless: every sound chip write against the reference converter"
	@echo "make run-music  build it and start it in b-em"
	@echo "make title-test the title / intro: loads its files, runs every scene, starts on a new press, gives the banks back (PNGs of the scenes in build/shots)"
	@echo "make explosion  every step of an exploding grave reaches the screen"
	@echo "make clean      remove build/"
	@echo "PALETTE=ab|fixed|cleo  playfield colours for any target (default ab; a change rebuilds the discs)"
game: build/AB-GAME.ssd
build/AB-GAME.ssd: $(SRC) $(PAL_STAMP)
	python3 -I tools/make_game_disc.py
disc: build/AB-GAME.dsd
build/AB-GAME.dsd: $(SRC) $(PAL_STAMP)
	python3 -I tools/make_disc.py
disc-test:
	python3 -I tools/disc_test.py
layout:
	python3 -I tools/layout.py
run: build/AB-GAME.ssd
	./run-bbc.sh
run-disc: build/AB-GAME.dsd
	./run-bbc.sh build/AB-GAME.dsd
level:
	LEVEL=$(N) python3 -I tools/make_game_disc.py build/AB-L$(N).ssd
run-level: level
	./run-bbc.sh build/AB-L$(N).ssd
beast:
	BEAST=1 python3 -I tools/make_game_disc.py build/AB-BEAST.ssd
run-beast: beast
	./run-bbc.sh build/AB-BEAST.ssd
test: sim beam boot-test glue title-test explosion
title-test: game
	python3 -I tools/attract_test.py
	@mkdir -p build/shots
	PRESS=3000 python3 -I tools/attract_test.py build/shots 1
explosion:
	python3 -I tools/explosion_check.py 40
sim:
	python3 -I tools/bbc_sim.py 10
beam:
	python3 -I tools/beam_check.py 5
boot-test:
	python3 -I tools/boot_test.py
equiv:
	python3 -I tools/equiv_test.py 400
glue:
	python3 -I tools/glue_check.py 5
profile:
	python3 -I tools/bbc_profile.py 20
music:
	python3 -I tools/music_build.py --disc
music-test: music
	python3 -I tools/music_test.py
run-music: music
	./run-bbc.sh build/AB-MUSIC.ssd

# --- releases: rad-tools release.mk (make release, make publish TAG=vX.Y.Z, make check-release) ---
ZIP := build/AlteredBeast-BBC.zip
zip: $(ZIP)
$(ZIP): build/AB-GAME.dsd
	@d=$$(mktemp -d build/zip.XXXXXX) && cp build/AB-GAME.dsd $$d/AlteredBeast-BBC.dsd && { test ! -f README.md || cp README.md $$d/; } && \
	  (cd $$d && zip -q new.zip *) && mv -f $$d/new.zip $@
	@unzip -l $@
RELEASE_NAME := AlteredBeast-BBC
RELEASE_ZIPS  = $(ZIP)
RELEASE_BUILD_CMD = $(MAKE) -B disc zip
-include $(RAD_TOOLS)/mk/port.mk
ifndef RAD_PORT_MK
release publish check-release:
	@echo "$@: needs rad-tools (RAD_TOOLS=/path/to/rad-tools in tools.cfg, or a tools/rad-tools folder beside the ports)" >&2; exit 1
endif

clean:
	rm -rf build tools/__pycache__
