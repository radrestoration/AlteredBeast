# Altered Beast (C64 source) -> BBC Master port.   make help
.PHONY: disc disc-test layout level run-level beast run-beast help game run test sim beam boot-test glue equiv profile clean music music-test run-music title-test explosion
help:
	@echo "make game       build/AB-GAME.ssd, the game disc for a BBC Master"
	@echo "make disc        build/AB-GAME.dsd: the whole game (5 levels, two sides; ~15 min, levels build in parallel)"
	@echo "make disc-test   run every level's loaders headless against the .dsd, compare all memory with the build"
	@echo "make layout     rewrite build/layout.json (same variable addresses in every level); rerun if the level code changes"
	@echo "make run        build it and start it in b-em (./run-bbc.sh)"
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
game:
	python3 -I tools/make_game_disc.py
disc:
	python3 -I tools/make_disc.py
disc-test:
	python3 -I tools/disc_test.py
layout:
	python3 -I tools/layout.py
run: game
	./run-bbc.sh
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
clean:
	rm -rf build tools/__pycache__
