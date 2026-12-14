; Shared by the two intro modules (attract_a.s in bank 4, attract_b.s in bank 5).  They run with interrupts off and ACCCON.X = 1 throughout, so no OS calls: vsync, keys,
; palette and the screen split are done on the hardware here.  Screen: shadow, 10 KB at $5800 (MODE 5 / MODE 4 are chosen by the video ULA alone).
ROMSEL    = $FE30
CRTC_A    = $FE00
CRTC_D    = $FE01
ULA       = $FE20
PALETTE   = $FE21
SYSVIA_B  = $FE40
SYSVIA_DA = $FE43
SYSVIA_IFR = $FE4D
SYSVIA_AN = $FE4F
USRVIA_T1L = $FE64
USRVIA_T1H = $FE65
USRVIA_ACR = $FE6B
USRVIA_IFR = $FE6D
USRVIA_IER = $FE6E
TUNE_FRAME = $480F
TUNE_OFF   = $4812
SCREEN    = $5800
MODE4     = $88
MODE5     = $C4

; zero page (the game's renderer has these while it runs; the tune keeps to $70/$71, which it preserves)
sc      = $80           ; 2: scroll offset in the 10 KB screen, bytes (a multiple of 8)
ptr     = $82           ; 2
src     = $84           ; 2
tmp     = $86           ; 4
armed   = $8A           ; the start keys have been seen up
exitsp  = $8B
topula  = $8C
botula  = $8D
frames  = $8E           ; 2
p2      = $6C           ; 2

.macro SPLITAT line                 ; the screen changes to the bottom palette at this display line (vsync is 40 lines before line 0; the timer counts microseconds)
    lda #<(2560 + (line) * 64)
    sta split_t
    lda #>(2560 + (line) * 64)
    sta split_t+1
.endmacro
.macro SCHEME toppal_, topula_, botpal_, botula_
    lda #<(toppal_)
    sta toppal
    lda #>(toppal_)
    sta toppal+1
    lda #<(botpal_)
    sta botpal
    lda #>(botpal_)
    sta botpal+1
    lda #topula_
    sta topula
    lda #botula_
    sta botula
.endmacro
; video ULA palette bytes: entry = logical colour (bit 3, and bit 1 in 4-colour modes) | physical colour EOR 7
.macro PAL4 c0, c1, c2, c3
    .repeat 16, i
    .byte (i << 4) | (((((i & 8) = 0) .and ((i & 2) = 0)) * (c0 ^ 7)) | ((((i & 8) = 0) .and ((i & 2) <> 0)) * (c1 ^ 7)) | ((((i & 8) <> 0) .and ((i & 2) = 0)) * (c2 ^ 7)) | ((((i & 8) <> 0) .and ((i & 2) <> 0)) * (c3 ^ 7)))
    .endrepeat
.endmacro
.macro PAL2 c0, c1
    .repeat 16, i
    .byte (i << 4) | ((((i & 8) = 0) * (c0 ^ 7)) | (((i & 8) <> 0) * (c1 ^ 7)))
    .endrepeat
.endmacro

setup_frame:                        ; one-shot timer on the user VIA, its interrupt off
    lda #$40
    sta USRVIA_IER
    lda USRVIA_ACR
    and #$3F
    sta USRVIA_ACR
    rts

; wait for the vsync, show the top half's palette, start the split timer.  About 2.5 ms of blank screen follow: scroll and draw now, then call split.
vsync:
    lda #2
    sta SYSVIA_IFR
:   bit SYSVIA_IFR
    beq :-
    lda split_t
    sta USRVIA_T1L
    lda split_t+1
    sta USRVIA_T1H                  ; (starts it and clears its flag)
    lda topula
    sta ULA
    ldx #15
    ldy #15
:   lda $FFFF,x
toppal = * - 2
    sta PALETTE
    dex
    bpl :-
    rts

; wait for the split line, change palette (and mode), then one frame of the tune and the start keys (which leave the module: carry set)
split:
    lda #$40
:   bit USRVIA_IFR
    beq :-
    lda botula
    sta ULA
    ldx #15
:   lda $FFFF,x
botpal = * - 2
    sta PALETTE
    dex
    bpl :-
    jsr TUNE_FRAME
    ; fall through
keys:
    lda nokeys                      ; (the high score name entry reads the keyboard itself)
    bne @idle
    lda #$03
    sta SYSVIA_B                    ; keyboard autoscan off
    lda #$7F
    sta SYSVIA_DA
    ldx #$49                        ; RETURN
    stx SYSVIA_AN
    lda SYSVIA_AN
    bmi @down
    ldx #$62                        ; SPACE
    stx SYSVIA_AN
    lda SYSVIA_AN
    bmi @down
    lda #1
    sta armed
    bne @done
@down:
    lda armed
    bne @fire
@done:
    jsr @restore
    rts
@idle:
    rts
@restore:
    lda #$0B
    sta SYSVIA_B
    lda #$FF
    sta SYSVIA_DA
    rts
@fire:
    jsr @restore
    jsr blank
    jsr TUNE_OFF
    ldx exitsp
    txs
    sec
    rts

nokeys: .byte 0                     ; 1: the start keys are not looked at

frame:                              ; a frame with nothing to draw
    jsr vsync
    jmp split

wait:                               ; frames to wait in A (low) / X (high)
    sta frames
    stx frames+1
@l: jsr frame
    lda frames
    bne :+
    dec frames+1
:   dec frames
    lda frames
    ora frames+1
    bne @l
    rts

blank:                              ; everything black (also stops a split from showing)
    lda #<black
    sta toppal
    sta botpal
    lda #>black
    sta toppal+1
    sta botpal+1
    ldx #15
:   lda black,x
    sta PALETTE
    dex
    bpl :-
    rts

screen_reset:                       ; black, cleared, unscrolled
    jsr blank
    lda #0
    sta sc
    sta sc+1
    jsr set_start
    lda #<SCREEN
    sta ptr
    lda #>SCREEN
    sta ptr+1
    ldx #>$2800
    lda #0
    tay
:   sta (ptr),y
    iny
    bne :-
    inc ptr+1
    dex
    bne :-
    rts

set_start:                          ; CRTC start address = (SCREEN + sc) / 8
    lda sc+1
    sta tmp
    lda sc
    lsr tmp
    ror a
    lsr tmp
    ror a
    lsr tmp
    ror a
    ldx #13
    stx CRTC_A
    sta CRTC_D
    lda tmp
    clc
    adc #>(SCREEN / 8)
    ldx #12
    stx CRTC_A
    sta CRTC_D
    rts

black:   PAL4 0, 0, 0, 0
split_t: .word 0
