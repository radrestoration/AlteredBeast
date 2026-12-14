; LZ4 block decompressor (as in rad-tools bbc/loader.s): LZSRC -> blob (2-byte block length, block), LZDST -> destination.  Define the macro HOOK (run before each token) and LZSRC.. before
; including; the code starts where it is included, so a caller sets LZSRC / LZDST and falls in or JSRs to the label before the include.
.macro INC16 v
        inc v
        bne :+
        inc v+1
:
.endmacro
        ldy #0
        lda (LZSRC),y
        sta LZEND
        iny
        lda (LZSRC),y
        sta LZEND+1
        clc                     ; LZSRC += 2; LZEND += LZSRC
        lda LZSRC
        adc #2
        sta LZSRC
        bcc :+
        inc LZSRC+1
:       clc
        lda LZEND
        adc LZSRC
        sta LZEND
        lda LZEND+1
        adc LZSRC+1
        sta LZEND+1
@tok:   HOOK
        ldy #0
        lda (LZSRC),y
        sta LZTOK
        INC16 LZSRC
        lsr a
        lsr a
        lsr a
        lsr a
        sta LZLEN
        lda #0
        sta LZLEN+1
        lda LZLEN
        cmp #15
        bne @lits
@ext:   ldy #0
        lda (LZSRC),y
        tax
        INC16 LZSRC
        txa
        clc
        adc LZLEN
        sta LZLEN
        bcc :+
        inc LZLEN+1
:       cpx #255
        beq @ext
@lits:  lda LZLEN
        ora LZLEN+1
        beq @after
@lc:    ldy #0
        lda (LZSRC),y
        sta (LZDST),y
        INC16 LZSRC
        INC16 LZDST
        lda LZLEN
        bne :+
        dec LZLEN+1
:       dec LZLEN
        lda LZLEN
        ora LZLEN+1
        bne @lc
@after: lda LZSRC
        cmp LZEND
        bne @more
        lda LZSRC+1
        cmp LZEND+1
        beq @done
@more:  ldy #0
        lda (LZSRC),y
        sta LZOFF
        INC16 LZSRC
        lda (LZSRC),y
        sta LZOFF+1
        INC16 LZSRC
        sec                     ; LZMP = LZDST - offset
        lda LZDST
        sbc LZOFF
        sta LZMP
        lda LZDST+1
        sbc LZOFF+1
        sta LZMP+1
        lda LZTOK
        and #15
        clc
        adc #4
        sta LZLEN
        lda #0
        sta LZLEN+1
        lda LZTOK
        and #15
        cmp #15
        bne @mc
@mext:  ldy #0
        lda (LZSRC),y
        tax
        INC16 LZSRC
        txa
        clc
        adc LZLEN
        sta LZLEN
        bcc :+
        inc LZLEN+1
:       cpx #255
        beq @mext
@mc:    ldy #0
        lda (LZMP),y
        sta (LZDST),y
        INC16 LZMP
        INC16 LZDST
        lda LZLEN
        bne :+
        dec LZLEN+1
:       dec LZLEN
        lda LZLEN
        ora LZLEN+1
        bne @mc
        jmp @tok
@done:  rts

