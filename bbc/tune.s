; The intro tune for the game's title screen: relocated player, hooks and SID->SN converter, loaded into shadow RAM at $3000
; (call with ACCCON.X = 1 and interrupts off).  Entries after the four hooks: TUNE_INIT, TUNE_FRAME (50 Hz), TUNE_OFF.
        .setcpu "6502"
SIDSH  = $0900                  ; the player's SID registers (tools/music_build.py): unused main RAM in the game
GOFF   = $0920

.segment "PLAYER"
INITTUNE:                       ; $3000  A = track
        .incbin "player_title.bin"
PLAY    = INITTUNE + $5A

.segment "CONV"                 ; $4800
TUNE_ENTRIES = 1
        .include "sidhook.s"

TUNE_INIT:
        lda $70                 ; the player's two zero page bytes are the game's
        pha
        lda $71
        pha
        lda #0
        ldx #31
:       sta SIDSH,x
        sta GOFF,x
        dex
        bpl :-
        sta MUS_MUTE
        jsr MUS_RESET
        jsr TUNE_OFF
        lda #0
        jsr INITTUNE
        jmp zpback

TUNE_FRAME:
        lda $70
        pha
        lda $71
        pha
        jsr PLAY
        jsr MUS_CONVERT
zpback: pla
        sta $71
        pla
        sta $70
        rts

TUNE_OFF = silence
        .include "snout.s"
        .include "sidsn.s"
