; SN76489 output: silence all four channels; SN_OUT sends one byte through the system VIA (keeps X)
silence:
        lda #$9F
        jsr SN_OUT
        lda #$BF
        jsr SN_OUT
        lda #$DF
        jsr SN_OUT
        lda #$FF
        ; fall through
; one byte to the sound chip through the system VIA (keeps X)
SN_OUT: php
        sei
        ldy #$FF
        sty $FE43               ; port A all outputs
        sta $FE4F
        ldy #0
        sty $FE40               ; latch bit 0 (sound write) low
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        ldy #8
        sty $FE40
        plp
        rts
