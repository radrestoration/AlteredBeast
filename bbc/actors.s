; part of low.s (one translation unit: included from there)
; ================================================================================================ actors
; get_desc: fills exist, nx, nc, ny, nl, dbank, soff, stride for actor `act` from the game's variables; exist = 0 if it is not on screen.
; Men: frame table MANTAB[(MANIDX[FRAME]*2 + facing)*7]; enemies: ENTAB[ENIDX[FRAME]*7] (the indexes skip the frames a level never uses); entry = bank, address, first byte column, columns, first line, lines.
get_desc:
    ldx act
    lda #0
    sta exist
    lda GX,x                       ; off screen to the right (or parked off left at $F7)
    cmp #168
    bcc :+
    rts
:   cpx #2
    bcs @enemy
    lda LIVES,x                    ; a man: needs lives
    bne :+
    rts
:   lda BLANKING,x                ; just lost a life: flashing while it counts down (255 = held, not flashing)
    beq :+
    cmp #255
    beq :+
    and #4
    bne :+
    rts
:   lda GFRAME,x
    cmp #MANN
    bcc :+
    rts                            ; a frame that was never reached in the level (not converted)
:   tay
    lda MANIDX,y
    bpl :+
    rts
:   asl a                          ; index = row pair*2 + facing left
    sta cl
    lda GDIR,x
    beq @idx
    inc cl
    bne @idx                       ; (always: cl is a row pair * 2 + 1)
@enemy:
    lda ENEMY,x
    bne :+
    rts
:   lda GFRAME,x
    cmp #ENN
    bcc :+
    rts
:   tay
    lda ENIDX,y
    bpl :+
    rts
:   sta cl
@idx:                              ; entry = base + 7*index = base + (index<<3) - index
    lda cl
    sta t1
    lda #0
    sta t2
    asl t1
    rol t2
    asl t1
    rol t2
    asl t1
    rol t2
    lda t1
    sec
    sbc cl
    sta t1
    lda t2
    sbc #0
    sta t2
    ldx act
    cpx #2
    bcs :+
    lda t1
    clc
    adc #<MANTAB
    sta t3
    lda t2
    adc #>MANTAB
    sta t4
    bne @have                      ; (always: the table is not in page 0)
:   lda t1
    clc
    adc #<ENTAB
    sta t3
    lda t2
    adc #>ENTAB
    sta t4
@have:
    ldy #0
    lda (t3),y
    bne :+
    rts                            ; blank frame
:   tax
    and #$7F
    sta dbank
    txa                            ; bit 7 of the bank byte = mirrored
    asl a
    lda #0
    rol a
    sta mir
    iny
    lda (t3),y
    sta dptr
    iny
    lda (t3),y
    sta dptr+1
    iny
    lda (t3),y
    sta cl                         ; c0
    iny
    lda (t3),y
    sta t1                         ; nc0
    iny
    lda (t3),y
    sta bxl                        ; r0
    iny
    lda (t3),y
    sta t2                         ; nr
    clc
    adc #8                         ; (the 8 blank lines between two columns serve both)
    sta stride
    lda #0
    sta strideh
    lda mir
    beq :+
    lda #0                         ; mirrored: step back through the data columns
    sec
    sbc stride
    sta stride
    lda #$FF
    sta strideh
:
    ; ---- horizontal: first byte column = ((X - 16) >> 1, arithmetic) + c0, clipped to 0..79
    ldx act
    lda GX,x
    clc
    adc SCRXOFF,x                  ; (signed) scroll movement the screen does not show yet
    sec
    sbc #16
    bcc @hneg
    lsr a
    bpl @hsh                       ; (always: bit 7 is clear after lsr)
@hneg:
    cmp #$80
    ror a
@hsh:
    clc
    adc cl                         ; signed first column (-8..87)
    sta t3
    lda #0
    sta skipc
    lda t1
    sta nc
    sta ncf
    lda t3
    bpl @colpos
    eor #$FF                       ; negative: skip -c columns
    clc
    adc #1
    sta skipc
    cmp nc
    bcc :+
    rts                            ; entirely off the left
:   lda nc
    sec
    sbc skipc
    sta nc
    lda #0
    sta nx
    beq @colok                     ; (always)
@colpos:
    sta nx
    cmp #WIN_W
    bcc :+
    rts
:   clc
    adc nc
    cmp #WIN_W+1
    bcc @colok
    lda #WIN_W
    sec
    sbc nx
    sta nc
@colok:
    ; ---- vertical: first line = (Y - 50) + r0 as 16 bits (t3:t4), clipped to 0..159
    ldx act
    lda GY,x
    sec
    sbc #50
    sta t4
    lda #0
    bcs :+
    lda #$FF
:   sta t3
    lda t4
    clc
    adc bxl                        ; + r0
    sta t4
    lda t3
    adc #0
    sta t3
    lda t2
    sta nl                         ; nr
    lda #0
    sta skipl
    lda t3
    beq @linepos                   ; 0..255
    bmi @lineneg
    rts                            ; >= 256: off the bottom
@lineneg:
    lda t4                         ; negative first line: skip -line lines
    eor #$FF
    clc
    adc #1
    sta skipl
    cmp nl
    bcc :+
    rts
:   lda nl
    sec
    sbc skipl
    sta nl
    lda #0
    sta ny
    beq @lineok                    ; (always)
@linepos:
    lda t4
    cmp #WIN_ROWS*8
    bcc :+
    rts
:   sta ny
    clc
    adc nl
    cmp #WIN_ROWS*8+1
    bcc @lineok
    lda #WIN_ROWS*8
    sec
    sbc ny
    sta nl
@lineok:
    ; soff = dptr + 8 + skipl + skipc*stride
    lda dptr
    clc
    adc #8
    sta soff
    lda dptr+1
    adc #0
    sta soff+1
    lda skipl
    clc
    adc soff
    sta soff
    bcc :+
    inc soff+1
:   lda mir                        ; mirrored: start at the last data column
    beq @nm
    ldx ncf
    dex
    beq @nm
:   lda soff
    sec
    sbc stride
    sta soff
    lda soff+1
    sbc strideh
    sta soff+1
    dex
    bne :-
@nm:ldx skipc
    beq @done
:   lda soff
    clc
    adc stride
    sta soff
    lda soff+1
    adc strideh
    sta soff+1
    dex
    bne :-
@done:
    lda #1
    sta exist
    rts

; ---- drawing the actors ------------------------------------------------------------------------------------------------------------------
; Nothing is ever drawn on its own: each screen cell that needs redrawing is built complete (background, then every actor that covers it, back to front) and
; written once, so characters that overlap never blink.  Pass 1 (actors_boxes) takes every actor's box and notes which areas changed; pass 2 (actors_draw)
; redraws those areas.  "slot" 0..3 is the draw order.
order:  .byte 2, 3, 4, 0           ; enemies behind, player 1 in front (player 2 is not drawn in this version)

actors_boxes:
    lda #0
    sta slot
@s: ldx slot
    lda order,x
    sta act
    jsr get_desc
    ldy slot
    lda #0
    sta bx_ch,y
    lda exist
    sta bx_on,y
    beq @gone
    lda nx                         ; the box as it is now, for pass 2
    sta bx_x,y
    lda nc
    sta bx_c,y
    lda ny
    and #7
    sta bx_fine,y
    lda ny
    lsr a
    lsr a
    lsr a
    sta bx_ra,y                    ; first and last char row it touches
    lda ny
    clc
    adc nl
    sec
    sbc #1
    lsr a
    lsr a
    lsr a
    sta bx_rb,y
    lda soff
    sta bx_sl,y
    lda soff+1
    sta bx_sh,y
    lda stride
    sta bx_stl,y
    lda strideh
    sta bx_sth,y
    lda dbank
    sta bx_bank,y
    lda mir
    sta bx_mir,y
    ldx act
    lda have,x
    bne @chk
    lda nx                         ; first time: the old box is the new one
    sta ox,x
    lda nc
    sta oc,x
    lda ny
    sta oy,x
    lda nl
    sta ol,x
    jmp @changed
@gone:
    ldx act
    lda have,x
    bne :+
    jmp @next                      ; nothing before, nothing now
:   lda #0                         ; it was there: redraw the old box
    sta have,x
    lda ox,x
    sta nx
    lda oc,x
    sta nc
    lda oy,x
    sta ny
    lda ol,x
    sta nl
    jmp @changed
@chk:                              ; same box, same frame data as last time: nothing to do (the picture scrolled with the ring)
    lda nx
    cmp ox,x
    bne @changed
    lda nc
    cmp oc,x
    bne @changed
    lda ny
    cmp oy,x
    bne @changed
    lda nl
    cmp ol,x
    bne @changed
    lda soff
    cmp osl,x
    bne @changed
    lda soff+1
    cmp osh,x
    bne @changed
    lda dbank
    cmp obk,x
    bne @changed
    lda mir
    cmp omir,x
    bne @changed
    jmp @next
@changed:                          ; area = union of the old box and the new one: columns lx..rx, char rows row0 .. row0+rown-1
    lda #1
    sta bx_ch,y
    lda nx                         ; lx = min(nx, ox); rx = max(nx+nc, ox+oc) - 1
    cmp ox,x
    bcc :+
    lda ox,x
:   sta bx_lx,y
    lda nx
    clc
    adc nc
    sta t1
    lda ox,x
    clc
    adc oc,x
    cmp t1
    bcs :+
    lda t1
:   sec
    sbc #1
    sta bx_rx,y
    lda ny                         ; row0 = min(ny, oy)>>3, last = (max(ny+nl, oy+ol)-1)>>3
    cmp oy,x
    bcc :+
    lda oy,x
:   lsr a
    lsr a
    lsr a
    sta bx_row0,y
    lda ny
    clc
    adc nl
    sta t1
    lda oy,x
    clc
    adc ol,x
    cmp t1
    bcs :+
    lda t1
:   sec
    sbc #1
    lsr a
    lsr a
    lsr a
    sec
    sbc bx_row0,y
    clc
    adc #1
    sta bx_rown,y
    lda bx_on,y
    beq @next
    lda nx                         ; remember what is about to be on screen
    sta ox,x
    lda nc
    sta oc,x
    lda ny
    sta oy,x
    lda nl
    sta ol,x
    lda soff
    sta osl,x
    lda soff+1
    sta osh,x
    lda dbank
    sta obk,x
    lda mir
    sta omir,x
    lda #1
    sta have,x
@next:
    inc slot
    lda slot
    cmp #SLOTS
    beq :+
    jmp @s
:   rts

actors_draw:
    lda #0
    sta slot
@s: ldx slot
    lda bx_ch,x
    beq @next
    lda bx_row0,x
    sta row0
    lda bx_rown,x
    sta rown
    lda bx_rx,x
    sta rx
    lda bx_lx,x
    sta col
@c: jsr build_col                  ; which actors cover this column
    lda #0
    sta pair
    lda csn
    bne @plot
    lda col                        ; no actor: both halves of a char at once, if the next column has none either
    clc
    adc k0
    and #1
    bne @plot
    lda col
    cmp rx
    bcs @plot
    inc col
    jsr covered
    dec col
    bcs @plot
    inc pair
@plot:
    GFX_ON #PANBANK
    jsr plot_column
    GFX_OFF
    lda col
    sec
    adc pair                       ; col += 1 + pair
    sta col
    lda rx
    cmp col
    bcs @c
@next:
    inc slot
    lda slot
    cmp #SLOTS
    bne @s
    lda #0
    sta csn
    sta pair
    rts

; carry set if any actor's box contains column `col`
covered:
    ldx #SLOTS-1
@l: lda bx_on,x
    beq @n
    lda col
    sec
    sbc bx_x,x
    bcc @n
    cmp bx_c,x
    bcc @yes
@n: dex
    bpl @l
    clc
    rts
@yes:
    sec
    rts

; the list of actor columns covering screen column `col`, back to front: data pointer at the first cell row each touches, its rows, bank, mirrored
build_col:
    lda #0
    sta csn
    tax                            ; x = slot
@l: lda bx_on,x
    beq @n
    lda col
    sec
    sbc bx_x,x
    bcc @n
    cmp bx_c,x
    bcs @n
    tay                            ; y = column within the box
    lda bx_sl,x
    sta t1
    lda bx_sh,x
    sta t2
    cpy #0
    beq @at
@m: lda t1
    clc
    adc bx_stl,x
    sta t1
    lda t2
    adc bx_sth,x
    sta t2
    dey
    bne @m
@at:ldy csn
    lda t1                         ; back to the top of the first char cell (the 8 transparent lines before the data make this safe)
    sec
    sbc bx_fine,x
    sta cs_pl,y
    lda t2
    sbc #0
    sta cs_ph,y
    lda row0                       ; the area may start below this actor's first row: skip those rows of its data
    sec
    sbc bx_ra,x
    bcc :+
    asl a
    asl a
    asl a
    clc
    adc cs_pl,y
    sta cs_pl,y
    lda cs_ph,y
    adc #0
    sta cs_ph,y
:   lda bx_ra,x
    sta cs_ra,y
    lda bx_rb,x
    sta cs_rb,y
    lda bx_bank,x
    sta cs_bank,y
    lda bx_mir,x
    sta cs_mir,y
    inc csn
@n: inx
    cpx #SLOTS
    bne @l
    rts
