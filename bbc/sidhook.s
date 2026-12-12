; The relocated player's writes to the voice control registers (STA $D404,Y or STA $D404/B/12); first thing at the hook address (tools/music_build.py).  Keeps A, X, Y and flags.
HOOKS:  jmp CTRL_Y
        jmp CTRL_0
        jmp CTRL_1
        jmp CTRL_2
.ifdef TUNE_ENTRIES                     ; the game's tune file (bbc/tune.s): fixed entry points at $480C, $480F, $4812
        jmp TUNE_INIT
        jmp TUNE_FRAME
        jmp TUNE_OFF
.endif
CTRL_Y: php
        sta SIDSH+4,y
        pha
        and #1
        bne :+
        lda #1
        sta GOFF,y
:       pla
        plp
        rts
CTRL_0: php
        pha
        txa
        pha
        tsx
        lda $0102,x             ; the value being written
        jsr voice0
        pla
        tax
        pla
        plp
        rts
CTRL_1: php
        pha
        txa
        pha
        tsx
        lda $0102,x             ; the value being written
        jsr voice1
        pla
        tax
        pla
        plp
        rts
CTRL_2: php
        pha
        txa
        pha
        tsx
        lda $0102,x             ; the value being written
        jsr voice2
        pla
        tax
        pla
        plp
        rts
.macro VOICE v
        pha
        tya
        tax                     ; keep Y
        pla
        ldy #7*v
        jsr CTRL_Y
        txa
        tay
        rts
.endmacro
voice0: VOICE 0
voice1: VOICE 1
voice2: VOICE 2
