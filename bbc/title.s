; part of low.s (one translation unit: included from there)
; The title: the intro sequence of the original (eyes, the two pictures, credits) plus a controls page, run by two modules in sideways RAM (bank 4: attract_a.s, bank 5:
; attract_b.s) while the tune plays.  The modules, the tune and the pictures come from disc each time the title appears (the banks hold the game's sprite frames the rest
; of the time, so they are put back afterwards from the same files the boot loader used).  This code is at the end of bank 6; the OS cannot read file names from a
; sideways bank, so the names are in LOW, and disc data goes through a buffer at $2C00 (main RAM, free at this point).
; A game over starts with a GAME OVER page.
.segment "TITLE"
OSFIND  = $FFCE
OSGBPB  = $FFD1
OSARGS  = $FFDA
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
:   lda lpic                        ; the boot loader's picture is up (MODE 133 already): it stays until the eyes clear the screen, so nothing below may write
    bne @keep                       ; the shown screen ($5800-$7FFF shadow): the intro's modules are put together in their own banks
    ldx #0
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
@keep:
    lda #0
    sta lpic
    sta ldbank
    lda #F_TUNE                     ; shadow $3000 (not shown in MODE 5)
    ldx #$30
    jsr load_file
    lda #4                          ; ATT4 (module A's first 8 KB) at $A000 in bank 4, unpacked to $8000
    sta ldbank
    lda #F_ATT4
    ldx #$A0
    jsr load_file
    lda #4
    ldx #$80
    jsr att_unpack
    lda #F_ATT6                     ; ATT6 (the rest) at the end of bank 4, unpacked forwards to $A000 (attract_data.py checks the output never reaches unread input)
    jsr load_top
    lda #4
    ldx #$A0
    jsr att_unpack
    lda #5                          ; ATT5 (module B) at the end of bank 5, unpacked forwards to $8000 (the same check)
    sta ldbank
    lda #F_ATT5
    jsr load_top
    lda #5
    ldx #$80
    jsr att_unpack
    lda #0                          ; (the game's files below go through the screen again, as before: the intro has had it by then)
    sta ldbank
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

; file number A (offset into the name table) -> shadow RAM from page X, or sideways bank ldbank; a missing file is skipped.  load_top: so that it ends at $C000 in bank
; ldbank (its length from OSARGS); lsrc = where it starts.  (load_file sets lsrc too.)
load_top:
    ldx #$C0
    ldy #1
    bne lf_go
load_file:
    ldy #0
lf_go:
    sty ltop
    stx sp+1
    stx lsrc+1
    ldx #0
    stx sp
    stx lsrc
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
    lda ltop
    beq @more
    lda #2                          ; OSARGS 2: the file's length -> $74..$77; sp = lsrc = $C000 - length
    ldx #$74
    jsr OSARGS
    lda #0
    sec
    sbc $74
    sta sp
    sta lsrc
    lda #$C0
    sbc $75
    sta sp+1
    sta lsrc+1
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
    jsr put_buf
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
