; Intro module B (bank 5): the two pictures that roll down the screen, SEGA's name marching past the first and Activision's sliding in under the second.  After the
; original's ROLLER and sprite routines (upstream/INTRO X1.DIS, X3.DIS).  Entry $8000; module A has left the first picture, compressed, at $5800 (shadow).
; Returns with carry set if a start key was pressed.
.setcpu "6502"
.include "attract.inc"
        jmp enter
.include "attract_common.s"

TOP     = 24                         ; the pictures' first display line
LOGO_Y  = 194
PLINES  = 160
SIZE    = 24                         ; lines in the rolled-up part (the original's 2 * size)
LZSRC    = $60
LZDST    = $62
LZEND    = $64
LZMP    = $66
LZLEN    = $68
LZTOK    = $6A
LZOFF    = $6B

enter:
    tsx
    stx exitsp
    jsr setup_frame
    jsr blank
    SPLITAT 188
    lda #<SCREEN                     ; unpack the first picture, then clear the screen it came from
    sta LZSRC
    lda #>SCREEN
    sta LZSRC+1
    jsr unpack_buffer
    jsr screen_reset
    SCHEME pic_pal, MODE5, pic_pal, MODE5
    lda #<(160)                      ; SEGA starts just off the right edge, one pixel left a frame
    sta lx
    lda #0
    sta lx+1
    lda #<sega
    sta shape
    lda #>sega
    sta shape+1
    lda #SEGAW
    sta width
    lda #SEGAH
    sta height
    lda #<(-48 - 4)
    sta stop
    lda #>(-48 - 4)
    sta stop+1
    jsr roll
@gone:
    lda moving
    beq @second
    jsr vsync
    jsr move_logo
    jsr split
    jmp @gone
@second:
    lda #<stone
    sta LZSRC
    lda #>stone
    sta LZSRC+1
    jsr unpack_buffer                ; (the first picture stays on the screen; the tune goes on from the unpacker)
    SCHEME pic_pal, MODE5, act_pal, MODE5
    lda #160
    sta lx
    lda #0
    sta lx+1
    sta stop+1
    lda #55                          ; where it stops
    sta stop
    lda #<activ
    sta shape
    lda #>activ
    sta shape+1
    lda #ACTW
    sta width
    lda #ACTH
    sta height
    jsr roll
@in:
    lda moving
    beq @hold
    jsr vsync
    jsr move_logo
    jsr split
    jmp @in
@hold:
    lda #100
    ldx #0
    jsr wait
    jsr blank
    clc
    rts

; ---- the roller -------------------------------------------------------------------------------------------------
roll:
    lda #1
    sta moving
    lda #0
    sta ry
@f: jsr vsync
    ldx ry                           ; line ry as it is
    txa
    jsr copy_line
    ldx #1
@y: stx rx                           ; and under it the next lines of the picture wound round the roll
    txa
    clc
    adc ry
    sta dline
    lda ry
    clc
    adc barrow-1,x
    cmp #PLINES-1
    bcc :+
    lda dline
:   tax
    lda dline
    jsr copy_line
    ldx rx
    inx
    cpx #SIZE
    bne @y
    jsr move_logo
    jsr split
    inc ry
    lda ry
    cmp #PLINES - SIZE
    bne @f
    rts

; picture line X (source) to screen line A of the picture
copy_line:
    tay
    lda dest_lo,y
    sta ptr
    lda dest_hi,y
    sta ptr+1
    lda src_lo,x
    sta src
    lda src_hi,x
    sta src+1
    ldx #2                           ; 256 bytes, then 64
    ldy #0
    .repeat 32, k
    ldy #k * 8
    lda (src),y
    sta (ptr),y
    .endrepeat
    inc src+1
    inc ptr+1
    .repeat 8, k
    ldy #k * 8
    lda (src),y
    sta (ptr),y
    .endrepeat
    rts

; ---- the logos below the picture ----------------------------------------------------------------------------------
move_logo:                           ; draw at lx, then step left unless there
    lda moving
    bne :+
    rts
:   jsr draw_logo
    lda lx
    cmp stop
    bne @step
    lda lx+1
    cmp stop+1
    bne @step
    lda #0
    sta moving
    rts
@step:
    lda lx
    bne :+
    dec lx+1
:   dec lx
    rts

; shape (4 shifted copies, `width` bytes a line) at pixel lx (signed), lines LOGO_Y..; clipped to the screen's 40 columns
draw_logo:
    lda lx+1                         ; lcol = lx >> 2 (arithmetic), shift = lx & 3
    sta tmp+1
    lda lx
    sta tmp
    .repeat 2
    lda tmp+1
    cmp #$80
    ror tmp+1
    ror tmp
    .endrepeat
    lda tmp
    sta lcol
    lda lx                           ; src = shape + shift * width * height
    and #3
    tax
    lda shape
    sta src
    lda shape+1
    sta src+1
    cpx #0
    beq dl_sh
dl_m: ldy height
:   lda src
    clc
    adc width
    sta src
    bcc :+
    inc src+1
:   dey
    bne :--
    dex
    bne dl_m
dl_sh:
    lda lcol                         ; the bytes of a line that are on screen: first .. last-1
    bmi dl_left
    cmp #40
    bcc :+
    rts
:   ldx #0
    stx first
    lda #40
    sec
    sbc lcol
    cmp width
    bcc :+
    lda width
:   sta last
    bne dl_go                          ; (at least one byte: lcol < 40)
dl_left:
    eor #$FF
    clc
    adc #1
    sta first
    cmp width
    bcc :+
    rts
:   lda width
    sta last
dl_go:
    lda last
    sec
    sbc first
    sta count
    lda lcol                         ; destination offset of the first byte drawn: (lcol + first) * 8
    clc
    adc first
    sta tmp
    lda #0
    sta tmp+1
    .repeat 3
    asl tmp
    rol tmp+1
    .endrepeat
    lda src                          ; source: the line's first byte drawn
    clc
    adc first
    sta src
    bcc :+
    inc src+1
:   lda height
    sta rows
    ldx #0                           ; line
dl_line:
    lda full_lo,x
    clc
    adc tmp
    sta dst+1
    lda full_hi,x
    adc tmp+1
    sta dst+2
    stx tmp+2
    ldy #0
    ldx #0
dl_b: lda (src),y
    sta $FFFF,x
dst = * - 3
    txa
    clc
    adc #8
    tax
    iny
    cpy count
    bne dl_b
    lda src
    clc
    adc width
    sta src
    bcc :+
    inc src+1
:   ldx tmp+2
    inx
    dec rows
    beq dl_none
    jmp dl_line
dl_none:
    rts

; ---- LZ4 to the picture buffer; the tune and the keys go on while it works ----------------------------------------------
unpack_buffer:
    lda #<BUFFER
    sta LZDST
    lda #>BUFFER
    sta LZDST+1
    lda #2
    sta SYSVIA_IFR
.macro HOOK                          ; between tokens: has a frame gone by?
    lda #2
    bit SYSVIA_IFR
    beq :+
    sta SYSVIA_IFR
    jsr TUNE_FRAME
    jsr keys
:
.endmacro
.include "lz4unpack.inc"                 ; rad-tools bbc/: the LZ4 decompressor (runs HOOK between tokens)

src_lo:  .repeat PLINES, i
         .byte <(BUFFER + (i / 8) * 320 + (i .mod 8))
         .endrepeat
src_hi:  .repeat PLINES, i
         .byte >(BUFFER + (i / 8) * 320 + (i .mod 8))
         .endrepeat
dest_lo: .repeat PLINES, i
         .byte <(SCREEN + ((TOP + i) / 8) * 320 + ((TOP + i) .mod 8))
         .endrepeat
dest_hi: .repeat PLINES, i
         .byte >(SCREEN + ((TOP + i) / 8) * 320 + ((TOP + i) .mod 8))
         .endrepeat
full_lo: .repeat 27, i
         .byte <(SCREEN + ((LOGO_Y + i) / 8) * 320 + ((LOGO_Y + i) .mod 8))
         .endrepeat
full_hi: .repeat 27, i
         .byte >(SCREEN + ((LOGO_Y + i) / 8) * 320 + ((LOGO_Y + i) .mod 8))
         .endrepeat
barrow:  .byte $43-6, $3E-6, $3C-6, $3A-6, $39-6, $37-6, $36-6, $35-6, $34-6, $33-6, $32-6, $31-6, $30-6
         .byte $2F-6, $2E-6, $2D-6, $2C-6, $2B-6, $2A-6, $29-6, $27-6, $26-6, $26-6, $23-6, $22-6, $20-6, $1A-6

pic_pal: PAL4 0, 4, 6, 7             ; black, blue, cyan, white
act_pal: PAL4 0, 1, 3, 7             ; below the second picture: black, red, yellow, white

ry:      .byte 0
rx:      .byte 0
dline:   .byte 0
moving:  .byte 0
lx:      .word 0
stop:    .word 0
shape:   .word 0
width:   .byte 0
height:  .byte 0
lcol:    .byte 0
first:   .byte 0
last:    .byte 0
rows:    .byte 0
count:   .byte 0

stone:   .incbin "stone.lz4"
sega:    .incbin "sega.bin"
activ:   .incbin "activ.bin"
