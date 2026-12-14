; part of low.s (one translation unit: included from there)
; The title: the intro sequence of the original (eyes, the two pictures, credits) plus a controls page, run by two modules in sideways RAM (bank 4: attract_a.s, bank 5:
; attract_b.s) while the tune plays.  The modules, the tune and the pictures come from disc each time the title appears (the banks hold the game's sprite frames the rest
; of the time, so they are put back afterwards from the same files the boot loader used).  This code is at the end of bank 6; the OS cannot read file names from a
; sideways bank, so the names are in LOW, and disc data goes through a buffer at $2C00 (main RAM, free at this point).
; A game over starts with a GAME OVER page.
.segment "TITLE"
OSFIND  = $FFCE
OSGBPB  = $FFD1
TUNE_INIT = $480C
IOBUF   = $2C00
SHADOW  = $5800
F_TUNE = 0
F_ATT4 = 8
F_ATT5 = 16
F_TAB  = 24
F_F4   = 32
F_F5   = 40
F_ATT6 = 48

title:
    lda lost                        ; 1: a game lost in place (from the first level): keep its score for the table (2: the reboot has done it)
    cmp #1
    bne :+
    jsr gosave
:   ldx #0
:   lda mode_text,x
    jsr OSWRCH
    inx
    cpx #mode_end - mode_text
    bne :-
    ldx #15                         ; (the screen is cleared; all colours black until the pictures)
:   txa
    asl a
    asl a
    asl a
    asl a
    ora #7
    sta $FE21
    dex
    bpl :-
    lda #F_TUNE
    ldx #$30
    jsr load_file
    lda #F_ATT4
    ldx #>SHADOW
    jsr load_file
    lda #4
    ldx #$80
    jsr att_unpack
    lda #F_ATT6
    ldx #>SHADOW
    jsr load_file
    lda #4
    ldx #$A0
    jsr att_unpack
    lda #F_ATT5
    ldx #>SHADOW
    jsr load_file
    lda #5
    ldx #$80
    jsr att_unpack
    jsr att_run
    lda #F_TAB                      ; the game's banks again: background tables (the same in both), then the frames
    ldx #>SHADOW
    jsr load_file
    lda #4
    ldx #$80
    jsr att_unpack
    lda #5
    ldx #$80
    jsr att_unpack
    lda #F_F4
    ldx #>SHADOW
    jsr load_file
    lda #4
    ldx #$90
    jsr att_unpack
    lda #F_F5
    ldx #>SHADOW
    jsr load_file
    lda #5
    ldx #$90
    jmp att_unpack

; file number A (offset into the name table) -> shadow RAM from page X; a missing file is skipped
load_file:
    stx sp+1
    ldx #0
    stx sp
    clc
    adc #<names
    tax
    lda #>names
    adc #0
    tay
    lda #$40
    jsr OSFIND
    tay
    bne @open
    rts
@open:
    sty blk
@more:
    lda #<IOBUF
    sta blk+1
    lda #>IOBUF
    sta blk+2
    lda #$FF
    sta blk+3
    sta blk+4
    lda #0
    sta blk+5
    lda #4
    sta blk+6                       ; up to 1024 bytes
    lda #0
    sta blk+7
    sta blk+8
    lda #4
    ldx #<blk
    ldy #>blk
    jsr OSGBPB
    php
    sec                             ; bytes read = 1024 - what is left
    lda #0
    sbc blk+5
    sta blkp
    lda #4
    sbc blk+6
    sta blkp+1
    ora blkp
    bne @copy
    jmp @empty
@copy:
    lda #<IOBUF
    sta mapp
    lda #>IOBUF
    sta mapp+1
    sei
    RING_ON
@c: ldy #0
    lda (mapp),y
    sta (sp),y
    inc mapp
    bne :+
    inc mapp+1
:   inc sp
    bne :+
    inc sp+1
:   lda blkp
    bne :+
    dec blkp+1
:   dec blkp
    lda blkp
    ora blkp+1
    bne @c
    RING_OFF
    cli
@empty:
    plp
    bcs @end
    jmp @more
@end:
    lda #0
    ldy blk
    jsr OSFIND
    rts

mode_text:
    .byte 22, 133, 23, 1, 0, 0, 0, 0, 0, 0, 0, 0      ; shadow MODE 5, no cursor
mode_end:
.segment "LOW"
.include "attract_low.s"
