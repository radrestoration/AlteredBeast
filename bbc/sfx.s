; The game's sound effects, in sideways bank 6 at $B400 (called from the logic's HAL stubs in MID: hal_game.s).  The original effects engine (tools/sfx_build.py translates it to
; engine.s) writes SID registers into a shadow; once per frame the SID -> SN converter (sidsn.s, as for the title tune) turns them into sound chip writes.
.setcpu "6502"
SIDSH  = $0900                  ; the 25 SID registers (as the tune: unused main RAM in the game)
GOFF   = $0920                  ; voice gate-offs within the frame (offsets 0, 7, 14)
SFV    = $0940                  ; the engine's state ($44 bytes: the channels' effect numbers at +0, +7, +14)
SFRND  = $0984                  ; the "oscillator 3" value, a shift register

.segment "CODE"
        jmp sfx_init
        jmp sfx_frame

sfx_init:                       ; INITSFX: silence, nothing playing
        ldx #$43
        lda #0
:       sta SFV,x
        dex
        bpl :-
        ldx #31
:       sta SIDSH,x
        sta GOFF,x
        dex
        bpl :-
        lda #$A5
        sta SFRND
        jsr MUS_RESET
        lda #0
        sta MUS_MUTE
        jsr silence
        jmp INITSFX

sfx_frame:                      ; INTSFX, once per 50 Hz frame
        lda SFRND               ; 8-bit shift register
        asl a
        bcc :+
        eor #$1D
:       sta SFRND
        jsr INTSFX
        jmp MUS_CONVERT

        .include "engine_entry.inc"
        .include "snout.s"
        .include "sidsn.s"
        .include "tables.inc"
