; the OS commands low.s uses to start other loaders: the default (a disc of one level: tools/make_game_disc.py)
HAVE_NEXT = 0
CMD_STAGE:   .byte "RUN BOOTB", 13
.segment "TITLE"
CMD_RESTART: .byte "RUN RESTART", 13
