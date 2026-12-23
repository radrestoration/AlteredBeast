; part of the title (included from title.s into LOW): what has to run from main RAM while the sideways banks are being filled and used
LZSRC  = $60
LZDST  = $62
LZEND  = $64
LZMP   = $66
LZLEN  = $68
LZTOK  = $6A
LZOFF  = $6B
.macro HOOK
.endmacro

names:                              ; 8 bytes each, on drive 0 (a double-sided disc: the other side is :2, and the OS does not always give the drive back) (the OS cannot read a name from sideways RAM)
    .byte ":0.TUNE", 13
    .byte ":0.ATT4", 13
    .byte ":0.ATT5", 13
    .byte ":0.TAB", 13, 0
    .byte ":0.F4", 13, 0, 0
    .byte ":0.F5", 13, 0, 0
    .byte ":0.ATT6", 13
blk:    .res 13                     ; the OSGBPB block: handle, address (4), count (4), pointer (4)
ltop:   .res 1                      ; (load_file / load_top)

put_buf:                            ; (load_file) blkp bytes from IOBUF to (sp), sp advanced: into shadow RAM, or into sideways bank ldbank (this runs from LOW: the title's code is in bank 6)
    lda #<IOBUF
    sta mapp
    lda #>IOBUF
    sta mapp+1
    sei
    lda ldbank
    beq @sh
    sta ROMSEL_SH
    sta ROMSEL
    bne @c
@sh:RING_ON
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
    PAGE_BANK #TITLEBANK
    cli
    rts

att_unpack:                         ; the compressed file at lsrc (shadow, or in bank A itself) -> bank A, from page X
    stx LZDST+1
    ldx #0
    stx LZDST
    ldx lsrc+1
    stx LZSRC+1
    ldx lsrc
    stx LZSRC
    sei
    sta ROMSEL_SH
    sta ROMSEL
    RING_ON
    jsr unpack_lz
    RING_OFF
    PAGE_BANK #TITLEBANK
    cli
    rts
unpack_lz:
.include "lz4unpack.inc"                 ; rad-tools bbc/: the LZ4 decompressor (runs HOOK between tokens)

att_run:                            ; the intro, until RETURN or SPACE
    sei
    RING_ON
    lda #0
    sta $8A                         ; (the modules' "start keys seen up" flag)
    jsr $480C                       ; TUNE_INIT
    lda lost
    beq @loop
    lda #3                          ; GAME OVER
    ldx #4
    jsr att_call
    bcs @go
@loop:
    lda #0                          ; the eyes
    ldx #4
    jsr att_call
    bcs @go
    lda #4                          ; the first picture, for module B
    ldx #4
    jsr att_call
    lda #0                          ; the pictures
    ldx #5
    jsr att_call
    bcs @go
    lda #1                          ; credits
    ldx #4
    jsr att_call
    bcs @go
    lda #2                          ; controls
    ldx #4
    jsr att_call
    bcc @loop
@go:
    RING_OFF
    PAGE_BANK #TITLEBANK
    cli
    rts
att_call:                           ; module in bank X, scene A; carry set when a start key ended it
    stx ROMSEL_SH
    stx ROMSEL
    jsr $8000
    lda #TITLEBANK
    sta ROMSEL_SH
    sta ROMSEL
    rts
