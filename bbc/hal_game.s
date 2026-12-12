; The game layer that lives in MID with the logic (runs with ACCCON.X = 0): what the C64's raster IRQ and joystick routine did for the logic.
; Included at the end of the logic unit (build_bbc_logic.py). Real input; the scroll tick counts ticks for the renderer.
OSBYTE = $FFF4

SFX_INIT  = $B400               ; the sound effects: bank 6 (bbc/sfx.s); the logic runs with bank 7 paged
SFX_FRAME = $B403
.macro SFXCALL entry
    lda #6
    sta $F4
    sta $FE30
    jsr entry
    lda #7
    sta $F4
    sta $FE30
    rts
.endmacro
HAL_INITSFX:    SFXCALL SFX_INIT
HAL_INTSFX:     SFXCALL SFX_FRAME
WAITFRAME:      rts
SCREENOFF:      rts
COPYINSPRITES:  rts
CHECKPLAYER:    clc             ; "not in the high score table" (there is none yet): the player is simply dead.  Carry set would start name entry
                rts
NAMES:          .res 8
DONTSCROLL:     .res 1
CO0:            .res 2
CO1:            .res 2
CO2:            .res 2
CO3:            .res 2
SPRITETHERE:    .res 2
TICKCNT:        .res 1          ; scroll ticks (one hires pixel each) not yet applied to the screen
EXPOK:          .byte $FF       ; 1: the last explosion step has been drawn, the next may happen (low.s main loop)


; ---- controls -------------------------------------------------------------------------------------------------------------------------
; Keys stand in for player 1's joystick (UP DOWN LEFT RIGHT FIRE: 2-byte arrays, the original reads CIA port 1 into them; player 2 is idle).  Each action has two keys,
; both always active: the BBC games' usual Z X : / RETURN, and the cursor keys with SPACE.  The numbers are internal key numbers (INKEY(-n) is the number + 1).
; To change a key, edit the table in JOYGET.
.macro TESTKEY keynum           ; X = $FF if that key is down
    ldx #(keynum ^ $FF)
    ldy #$FF
    lda #$81                    ; OSBYTE 129: INKEY(-n)
    jsr OSBYTE
    cpx #$FF
.endmacro
.macro KEYS key1, key2, var     ; var = 1 if either key is down
    .local yes, done
    TESTKEY key1
    beq yes
    TESTKEY key2
    beq yes
    lda #0
    beq done
yes:
    lda #1
done:
    sta var
.endmacro
JOYGET:
    ;     BBC  cursor
    KEYS $48, $39, UP           ; :      up       (jump)
    KEYS $68, $29, DOWN         ; /      down     (crouch)
    KEYS $61, $19, LEFT         ; Z      left
    KEYS $42, $79, RIGHT        ; X      right
    KEYS $49, $62, FIRE         ; RETURN SPACE
    lda #0
    sta UP+1
    sta DOWN+1
    sta LEFT+1
    sta RIGHT+1
    sta FIRE+1
    rts
