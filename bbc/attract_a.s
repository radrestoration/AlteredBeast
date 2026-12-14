; Intro module A (bank 4): the beast's eyes scrolling over the Japanese logo, and the text pages (credits, controls, game over).  After the original's intro
; (upstream/INTRO X1-X3.DIS).  Entry $8000, A = what to show; returns with carry set if a start key was pressed.
.setcpu "6502"
.include "attract.inc"
        jmp enter
.include "attract_common.s"

LOGO_LINE = 194                      ; the original's sprites: 170 lines down its 200, which sit 24 lines down our 256
LOGO_COL  = 13
LOGO_W    = 14
LOGO_H    = 42
FACE_ROW  = 3
FACE_ROWS = 18

enter:
    tsx
    stx exitsp
    pha
    jsr setup_frame
    pla
    asl a
    tax
    lda table+1,x
    pha
    lda table,x
    pha
    rts
table:  .word eyes-1, credits-1, controls-1, gameover-1, stage-1

; ---- the eyes ----------------------------------------------------------------------------------------------
eyes:
    jsr screen_reset
    lda #39
    sta pos
    lda #0
    sta column
@all:                                ; the whole face, black, before it is shown
    jsr draw_column
    inc column
    lda column
    cmp #40
    bne @all
    lda #<(LOGO_LINE / 8 * 320 + (LOGO_LINE .mod 8) + LOGO_COL * 8)
    sta logo_at
    lda #>(LOGO_LINE / 8 * 320 + (LOGO_LINE .mod 8) + LOGO_COL * 8)
    sta logo_at+1
    lda #<japalt
    ldx #>japalt
    jsr draw_logo
    SCHEME face_pal, MODE5, logo_pal, MODE5
    SPLITAT 180
    lda #40
    ldx #0
    jsr wait
@left:                               ; the window moves left over the face: 39 steps, one a frame
    lda sc
    sec
    sbc #8
    sta sc
    bcs :+
    dec sc+1
    bpl :+
    lda sc+1
    clc
    adc #>$2800
    sta sc+1
:   dec pos
    lda #0
    jsr step
    lda pos
    bne @left
    lda #30
    ldx #0
    jsr wait
@right:
    lda sc
    clc
    adc #8
    sta sc
    bcc :+
    inc sc+1
:   lda sc+1
    cmp #>$2800
    bcc :+
    sbc #>$2800
    sta sc+1
:   inc pos
    lda #39
    jsr step
    lda pos
    cmp #39
    bne @right
    lda #40
    ldx #0
    jsr wait
    jsr blank
    clc
    rts

step:                                ; one scroll step: the new start address, the column that came in (A) and the logo put back where it was
    sta column
    jsr vsync
    jsr set_start
    jsr draw_column
    lda #<japalt
    ldx #>japalt
    jsr draw_logo
    jmp split

; ptr = SCREEN + (A/X + sc) mod $2800
at_ring:
    clc
    adc sc
    sta ptr
    txa
    adc sc+1
    cmp #>$2800
    bcc :+
    sbc #>$2800
:   clc
    adc #>SCREEN
    sta ptr+1
    rts

next_row:                            ; ptr += 320, round the ring
    lda ptr
    clc
    adc #<320
    sta ptr
    lda ptr+1
    adc #>320
    bpl :+
    sec
    sbc #$28
:   sta ptr+1
    rts

draw_column:                         ; screen column `column` (0-39) of the face at map column pos + column, black above and below
    lda #0                           ; ptr = the column's top cell
    sta tmp
    lda column
    asl a
    asl a
    asl a
    rol tmp                          ; (columns 32-39: 256 and more)
    ldx tmp
    jsr at_ring
    ldx #FACE_ROW
    jsr zero_rows
    lda pos
    clc
    adc column
    sta mapx
    lda #<eyemap
    clc
    adc mapx
    sta src
    lda #>eyemap
    adc #0
    sta src+1
    lda #0
    sta row
@r: ldy #0
    lda (src),y                      ; the character code; its 8 bytes are at set + code * 8
    sta tmp
    sty tmp+1
    asl a
    rol tmp+1
    asl a
    rol tmp+1
    asl a
    rol tmp+1
    ldx row
    cpx #8
    bcc @s0
    cpx #16
    bcc @s1
    clc
    adc #<eyeset2
    sta tmp+2
    lda tmp+1
    adc #>eyeset2
    bne @set
@s0:
    clc
    adc #<eyeset0
    sta tmp+2
    lda tmp+1
    adc #>eyeset0
    bne @set
@s1:
    clc
    adc #<eyeset1
    sta tmp+2
    lda tmp+1
    adc #>eyeset1
@set:
    sta tmp+3
    ldy #7
:   lda (tmp+2),y
    sta (ptr),y
    dey
    bpl :-
    jsr next_row
    lda src
    clc
    adc #80
    sta src
    bcc :+
    inc src+1
:   inc row
    lda row
    cmp #FACE_ROWS
    bne @r
    ldx #32 - FACE_ROW - FACE_ROWS
    ; fall through
zero_rows:                           ; X character cells of zeros down from ptr
    ldy #7
    lda #0
:   sta (ptr),y
    dey
    bpl :-
    jsr next_row
    dex
    bne zero_rows
    rts

; the logo (japalt: LOGO_W columns of LOGO_H lines) at screen offset logo_at (+ sc), unrolled over the columns
draw_logo:
    lda logo_at
    clc
    adc sc
    sta line_at
    lda logo_at+1
    adc sc+1
    sta line_at+1
    lda logo_at                      ; line within the character row
    and #7
    sta tmp+3
    ldx #0
@line:
    lda line_at+1
:   cmp #>$2800
    bcc :+
    sbc #>$2800
    jmp :-
:   tay
    lda line_at
    cpy #>($2800 - 8 * LOGO_W)       ; a line that runs over the end of the ring is drawn the slow way
    bcc @fast
    bne @slow
    cmp #<($2800 - 8 * LOGO_W)
    bcs @slow
@fast:
    sta ptr
    tya
    clc
    adc #>SCREEN
    sta ptr+1
    .repeat LOGO_W, k
    ldy #k * 8
    lda japalt + k * LOGO_H,x
    sta (ptr),y
    .endrepeat
    jmp @next
@slow:
    sta ptr
    sty ptr+1                        ; (the line's offset in the ring)
    stx tmp+2
    txa
    clc
    adc #<japalt
    sta src
    lda #>japalt
    adc #0
    sta src+1
    lda #LOGO_W
    sta tmp+1
@k: ldy #0
    lda (src),y
    sta tmp
    lda ptr
    sta p2
    lda ptr+1
    clc
    adc #>SCREEN
    sta p2+1
    lda tmp
    sta (p2),y
    lda ptr
    clc
    adc #8
    sta ptr
    bcc :+
    inc ptr+1
:   lda ptr+1
    cmp #>$2800
    bcc :+
    sbc #>$2800
    sta ptr+1
:   lda src
    clc
    adc #LOGO_H
    sta src
    bcc :+
    inc src+1
:   dec tmp+1
    bne @k
    ldx tmp+2
@next:
    inc tmp+3                        ; next line: +1, or on to the next character row
    lda tmp+3
    cmp #8
    beq @row
    inc line_at
    bne @n
    inc line_at+1
    bne @n
@row:
    lda #0
    sta tmp+3
    lda line_at
    clc
    adc #<(320 - 7)
    sta line_at
    lda line_at+1
    adc #>(320 - 7)
    sta line_at+1
@n: inx
    cpx #LOGO_H
    beq :+
    jmp @line
:   rts

; ---- text pages -----------------------------------------------------------------------------------------------
credits:
    lda #<credit_page
    ldx #>credit_page
    jsr page
    lda #<510
    ldx #>510
    jsr wait
    jsr blank
    clc
    rts
controls:
    lda #<control_page
    ldx #>control_page
    jsr page
    lda #<350
    ldx #>350
    jsr wait
    jsr hs_show                      ; then the high scores
    clc
    rts
gameover:
    jsr hs_init                      ; a score that gets into the table: the name first (it would be lost if a start key left this page)
    jsr hs_insert
    lda #0
    sta PSL                          ; (the score is used up)
    sta PSM
    sta PSH
    bcc :+
    jsr hs_name
:   lda #<over_page
    ldx #>over_page
    jsr page
    lda #150
    ldx #0
    jsr wait
    jsr hs_show
    clc
    rts

page:                                ; the Japanese logo (MODE 5) over the page's text (MODE 4)
    sta page_at
    stx page_at+1
    jsr screen_reset
    lda #<(21 / 8 * 320 + (21 .mod 8) + LOGO_COL * 8)
    sta logo_at
    lda #>(21 / 8 * 320 + (21 .mod 8) + LOGO_COL * 8)
    sta logo_at+1
    lda #<japalt
    ldx #>japalt
    jsr draw_logo
    lda page_at
    sta src
    lda page_at+1
    sta src+1
@line:
    jsr getb
    cmp #255
    beq @done
    sta tmp                          ; row: ptr = SCREEN + row * 320 + column * 8
    lda #<SCREEN
    sta ptr
    lda #>SCREEN
    sta ptr+1
    ldx tmp
    beq @col
:   jsr next_row
    dex
    bne :-
@col:
    jsr getb
    sta tmp
    lda #0
    sta tmp+1
    asl tmp
    rol tmp+1
    asl tmp
    rol tmp+1
    asl tmp
    rol tmp+1
    lda ptr
    clc
    adc tmp
    sta ptr
    lda ptr+1
    adc tmp+1
    sta ptr+1
@ch:
    jsr getb
    cmp #255
    beq @line
    sta tmp
    lda #0
    sta tmp+1
    asl tmp
    rol tmp+1
    asl tmp
    rol tmp+1
    asl tmp
    rol tmp+1
    lda tmp
    clc
    adc #<font
    sta tmp+2
    lda tmp+1
    adc #>font
    sta tmp+3
    ldy #7
:   lda (tmp+2),y
    sta (ptr),y
    dey
    bpl :-
    lda ptr
    clc
    adc #8
    sta ptr
    bcc @ch
    inc ptr+1
    bne @ch
@done:
    SCHEME logo_pal, MODE5, text_pal, MODE4
    SPLITAT 68
    rts

getb:
    ldy #0
    lda (src),y
    inc src
    bne :+
    inc src+1
:   rts

; ---- hand the first picture to module B: compressed, in the (black) screen ------------------------------------
stage:
    jsr blank
    lda #<altered
    sta src
    lda #>altered
    sta src+1
    lda #<SCREEN
    sta ptr
    lda #>SCREEN
    sta ptr+1
    ldx #>(altered_end - altered + 255)
    ldy #0
:   lda (src),y
    sta (ptr),y
    iny
    bne :-
    inc src+1
    inc ptr+1
    dex
    bne :-
    clc
    rts

face_pal: PAL4 0, 1, 3, 7            ; black, red, yellow
logo_pal: PAL4 0, 4, 6, 7            ; black, blue, cyan, white
text_pal: PAL2 0, 7

pos:     .byte 0
column:  .byte 0
row:     .byte 0
mapx:    .byte 0
logo_at: .word 0
line_at: .word 0
page_at: .word 0

.include "attract_hs.s"
.include "pages.inc"
eyemap:  .incbin "eyemap.bin"
eyeset0: .incbin "eyeset0.bin"
eyeset1: .incbin "eyeset1.bin"
eyeset2: .incbin "eyeset2.bin"
font:    .incbin "font.bin"
japalt:  .incbin "japalt.bin"
altered: .incbin "altered.lz4"
altered_end:
