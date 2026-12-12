; Stand-alone test of the intro tune on a BBC Master.  *RUN MTEST: loads the relocated player + converter (MUSIC) into
; sideways bank 4 and plays one frame per vsync.   1 2 3 mute voices, F fade out, R restart, Q quit.
; 4 5 6 play one voice alone, 0 all; rows 10-12 show each voice: on or off, tone or drum, and its envelope level.
        .setcpu "6502"
OSWRCH = $FFEE
OSBYTE = $FFF4
OSCLI  = $FFF7
ROMSEL = $FE30
ROMSEL_SH = $F4
SIDSH  = $0900                  ; the player's SID registers (tools/music_build.py)
GOFF   = $0920                  ; gate-off marks, at offsets 0, 7, 14
BANK   = 4
FADER  = $8059

.segment "PLAYER"
INITTUNE:                       ; $8000  A = track
        .incbin "player.bin"
PLAY    = $805A

.segment "CONV"
        .include "sidhook.s"
        .include "sidsn.s"

.segment "CODE"
start:  ldx #<loadcmd
        ldy #>loadcmd
        jsr OSCLI
        lda #200                ; ESCAPE does nothing special
        ldx #1
        ldy #0
        jsr OSBYTE
        ldx #0
:       lda text,x
        beq :+
        jsr OSWRCH
        inx
        bne :-
:       jsr restart
loop:   lda #19
        jsr OSBYTE
        php
        sei
        jsr page
        jsr PLAY
        jsr MUS_CONVERT
        jsr unpage
        plp
        jsr clock
        jsr meter
        lda #$81                ; INKEY(0)
        ldx #0
        ldy #0
        jsr OSBYTE
        bcs loop
        txa
        cmp #'0'                ; 0 all on, 1-3 switch a voice, 4-6 that voice alone
        bcc @letter
        cmp #'7'
        bcs @letter
        sec
        sbc #'0'
        tax
        lda MUS_MUTE
        cpx #0
        bne :+
        lda #0
        beq @set
:       cpx #4
        bcs @solo
        eor bits-1,x
        jmp @set
@solo:  lda bits-4,x
        eor #7
@set:   sta MUS_MUTE
        jmp loop
@letter:
        and #$DF
        cmp #'F'
        bne :+
        jsr page
        lda #10
        sta FADER
        jsr unpage
        jmp loop
:       cmp #'R'
        bne :+
        jsr restart
        jmp loop
:       cmp #'Q'
        bne loop
        jsr silence
        rts

; one voice's row a frame: on/off, what it is playing and how loud (its envelope, even when switched off)
meter:  ldx row
        inx
        cpx #3
        bcc :+
        ldx #0
:       stx row
        lda #31
        jsr OSWRCH
        lda #0
        jsr OSWRCH
        lda row
        clc
        adc #10
        jsr OSWRCH
        lda row
        clc
        adc #'1'
        jsr OSWRCH
        ldx row
        ldy #0
        lda MUS_MUTE
        and bits,x
        beq :+
        ldy #4
:       jsr word                ; " ON " / " OFF"
        ldx row
        ldy voice7,x
        lda SIDSH+4,y
        ldy #8
        asl a                   ; bit 7: noise waveform
        bcc :+
        ldy #12
:       jsr word                ; " ton" / "drum"
        lda #' '
        jsr OSWRCH
        ldx row
        lda MUS_LVL_H,x
        lsr a
        lsr a
        lsr a
        lsr a
        sta bar
        ldx #0
@b:     lda #' '
        cpx bar
        bcs :+
        lda #255                ; solid block
:       stx col
        jsr OSWRCH
        ldx col
        inx
        cpx #16
        bne @b
        rts
word:   lda #4
        sta bar
:       lda words,y
        jsr OSWRCH
        iny
        dec bar
        bne :-
        rts
words:  .byte " ON  OFF tondrum"
bits:   .byte 1, 2, 4
voice7: .byte 0, 7, 14

page:   lda #BANK
        bne setbank
unpage: lda oldbank
setbank:
        sta ROMSEL_SH
        sta ROMSEL
        rts

restart:
        lda ROMSEL_SH
        sta oldbank
        jsr silence
        php
        sei
        lda #0
        sta secs
        sta mins
        sta frames
        ldx #31
:       sta SIDSH,x
        sta GOFF,x
        dex
        bpl :-
        jsr page
        lda #0
        sta MUS_MUTE
        jsr MUS_RESET
        lda #0
        jsr INITTUNE
        jsr unpage
        plp
        rts

        .include "snout.s"

clock:  inc frames
        lda frames
        cmp #50
        bcc @x
        lda #0
        sta frames
        inc secs
        lda secs
        cmp #60
        bcc @show
        lda #0
        sta secs
        inc mins
@show:  lda #31
        jsr OSWRCH
        lda #8
        jsr OSWRCH
        lda #8
        jsr OSWRCH
        lda mins
        jsr dec2
        lda #':'
        jsr OSWRCH
        lda secs
        jmp dec2
@x:     rts
dec2:   ldx #'0'-1
        sec
:       inx
        sbc #10
        bcs :-
        adc #10+'0'
        pha
        txa
        jsr OSWRCH
        pla
        jmp OSWRCH

oldbank: .byte 0
frames:  .byte 0
secs:    .byte 0
mins:    .byte 0
row:     .byte 0
bar:     .byte 0
col:     .byte 0
loadcmd: .byte "SRLOAD MUSIC 8000 4", 13
text:    .byte 22, 7, "ALTERED BEAST - intro tune", 13, 10, 10
         .byte "1 2 3  switch a voice on/off", 13, 10
         .byte "4 5 6  hear voice 1, 2 or 3 alone", 13, 10
         .byte "0      all voices", 13, 10
         .byte "F      fade out", 13, 10
         .byte "R      restart", 13, 10
         .byte "Q      quit", 13, 10, 0
