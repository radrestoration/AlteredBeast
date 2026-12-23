; part of low.s (one translation unit: included from there)
; ---- plot_column: window column `col`, char rows row0 .. row0+rown-1 (in a critical section: shadow screen visible, bank paged) ----
; The cell is background only, unless the column list (build_col: csn entries) has actors on this row.  pair = 1 (only with csn = 0): also the right half of the
; same char, col+1.
plot_column:
    lda col
    clc
    adc k0
    pha
    and #7
    sta kk
    pla
    lsr a
    lsr a
    lsr a
    clc
    adc txl
    cmp #MAPW
    bcc :+
    sbc #MAPW
:   sta tx
    lda col                        ; dst = rs + col*8 (wrap)
    sta dst
    lda #0
    sta dst+1
    asl dst
    rol dst+1
    asl dst
    rol dst+1
    asl dst
    rol dst+1
    lda dst
    clc
    adc rs
    sta dst
    lda dst+1
    adc rs+1
    sta dst+1
    WRAP_HI dst
   lda tmpf
    beq @nt
    lda #<tbuf
    sta dst
    lda #>tbuf
    sta dst+1
@nt:lda row0                       ; dst += row0 * 640 (only the ring starts below row 0: the tbuf column is always built from row 0)
    beq @go                        ; 640 * r = 512 * r + 128 * r: low byte + (r & 1) * 128, high byte + 2r + (r >> 1)
    lsr a
    tax                            ; r >> 1
    lda #0
    ror a                          ; (r & 1) * 128, carry clear
    adc dst
    sta dst
    txa
    adc row0
    adc row0
    adc dst+1
    sta dst+1
    WRAP_HI dst                    ; (at most 19 * 640 bytes on: one wrap at most)
@go:
.if GLYPHS                          ; (levels whose code never puts characters on the screen have no glyphs: no grave check)
    lda #0                         ; can this column hold graves?  map character column = tile column * 4 + half; screen column = that - scb
    sta ovon
    lda tx
    asl a
    asl a
    sta t1
    lda kk
    lsr a
    ora t1
    sec
    sbc scb
    bcs :+
    adc #56*4                      ; (carry clear)
:   cmp #39
    bcs @nov
    inc ovon
    ldx row0
    clc
    adc scr_lo,x
    sta ovp
    sta ovm
    lda scr_hi,x
    adc #0
    sta ovp+1
    clc
    adc #>(SCRM - SCRS)
    sta ovm+1
@nov:
.endif
    lda row0
    sta cr
    clc
    adc rown
    sta rend                       ; the row after the last
    lda kk                         ; per column: the BLKT page of this tile column pair, the half-char offset, the column's tile numbers
    lsr a
    clc
    adc #>BLKT
    sta blkp+1
    lda #0
    sta blkp
    lda kk
    and #1
    asl a
    asl a
    asl a
    sta hb                         ; 0 = left byte column of a char, 8 = right
    ldy tx
    .repeat 5, i
    lda MAPT + i*MAPW,y
    sta tilec+i
    .endrepeat
@row:
    ldx cr                         ; the char at this cell: tile row -> tile number | row-in-tile*64 -> BLKT -> dense char -> bgp
    ldy TROW,x
    lda tilec,y
    ora CY64,x
    tay
    lda (blkp),y
    tax                            ; bgp = CH + char*16 (+8 for the right byte column)
    asl a
    asl a
    asl a
    asl a
    ora hb
    sta bgp
    txa
    lsr a
    lsr a
    lsr a
    lsr a
    ora #>CH                       ; CH is page aligned and below 4 KB long
    sta bgp+1
.if GLYPHS
    lda ovon                       ; a grave (or a piece of one) here instead of the map's character?
    beq @nog
    ldy #0
    lda (ovp),y
    cmp (ovm),y
    beq @nxg
    tax
    ldy GIDX,x
    beq @nxg
    dey
    lda GADLO,y                    ; glyph n: 16 bytes (+8: right half)
    sta bgp
    lda GADHI,y
    sta bgp+1
    ldy #15                        ; into main memory: an actor's bank is paged in while the cell is composed
:   lda (bgp),y
    sta gbuf,y
    dey
    bpl :-
    lda #<gbuf                     ; (bit 3 of gbuf's address is clear: checked at the end of low.s)
    ora hb
    sta bgp
    lda #>gbuf
    sta bgp+1
@nxg:
    lda ovp                        ; next row
    clc
    adc #40
    sta ovp
    sta ovm
    bcc @nog
    inc ovp+1
    inc ovm+1
.endif
@nog:
    ldx csn                        ; actors in this cell?
    beq @plain
    jsr cell_actors
    bcs @next                      ; yes: the cell has been written
@plain:
    ldy #0
    .repeat 8
    lda (bgp),y
    sta (dst),y
    iny
    .endrepeat
    lda pair
    beq @next
    .repeat 8                      ; (kk even) the right half goes to the next byte column: bgp+8.., dst+8..
    lda (bgp),y
    sta (dst),y
    iny
    .endrepeat
@next:
    ADD640
    inc cr
    lda cr
    cmp rend
    beq @end
    jmp @row
@end:
    rts

; the actors on row cr of this column (csn = list length).  Carry set = the cell was written (background + actors), clear = no actor on this row.
cell_actors:
    lda #0
    sta ncell
    ldx csn
    dex
    bne @k                         ; one actor in this column: is it on this row?
    lda cr
    cmp cs_ra
    bcc @none
    lda cs_rb
    cmp cr
    bcc @none
    inc ncell                      ; (ncell = 1: straight to the screen)
    bne @go                        ; (always)
@k: lda cr
    cmp cs_ra,x
    bcc :+
    lda cs_rb,x
    cmp cr
    bcc :+
    inc ncell
:   dex
    bpl @k
    lda ncell
    bne :+
@none:
    clc
    rts
:   cmp #2
    bcc @go                        ; one actor: straight to the screen; more: put the cell together off screen first, so it is never seen half done
    lda dst
    sta dstsv
    lda dst+1
    sta dstsv+1
    lda #<cbuf
    sta dst
    lda #>cbuf
    sta dst+1
@go:lda #0
    sta comp                       ; (first actor: over the background; the others: over what is there)
    sta ci
@a: ldx ci
    lda cr
    cmp cs_ra,x
    bcc @skip
    lda cs_rb,x
    cmp cr
    bcc @skip
    lda cs_bank,x                  ; (the background tables are in every bank, so bgp stays valid)
    sta ROMSEL_SH
    sta ROMSEL
    lda cs_pl,x
    sta sp
    clc
    adc #8                         ; the next row of this actor column
    sta cs_pl,x
    lda cs_ph,x
    sta sp+1
    adc #0
    sta cs_ph,x
    lda cs_mir,x
    beq :+
    jsr compose_mir                ; mirrored: the pixel pairs swapped through MIRT on the way
    jmp :++
:   jsr compose_cell
:
    lda #2
    sta comp
@skip:
    inc ci
    lda ci
    cmp csn
    bne @a
    lda ncell
    cmp #2
    bcc @done
    lda dstsv
    sta dst
    lda dstsv+1
    sta dst+1
    ldy #7
:   lda cbuf,y
    sta (dst),y
    dey
    bpl :-
@done:
    PAGE_BANK #PANBANK             ; (the next cell reads the character screen)
    sec
    rts

; write 8 lines to (dst): (under & mask(data)) | data, data at (sp), under = the background (bgp), or what is at (dst) already when comp = 2
compose_cell:
    ldy #0
    lda comp
    cmp #2
    beq @over
    .repeat 8
    lda (sp),y
    tax
    lda INVTAB,x
    and (bgp),y
    ora (sp),y
    sta (dst),y
    iny
    .endrepeat
    rts
@over:
    .repeat 8
    lda (sp),y
    tax
    lda INVTAB,x
    and (dst),y
    ora (sp),y
    sta (dst),y
    iny
    .endrepeat
    rts

; compose_cell for a mirrored actor (the man facing left): each data byte goes through MIRT (pixel pair swap) first.  A transparent byte (0) leaves what is under it.
compose_mir:
    ldy #0
    lda comp
    cmp #2
    beq @over
@l: lda (sp),y
    beq @t
    tax
    lda MIRT,x
    sta mt
    tax
    lda INVTAB,x
    and (bgp),y
    ora mt
@s: sta (dst),y
    iny
    cpy #8
    bne @l
    rts
@t: lda (bgp),y
    jmp @s
@over:
    lda (sp),y
    beq @n
    tax
    lda MIRT,x
    sta mt
    tax
    lda INVTAB,x
    and (dst),y
    ora mt
    sta (dst),y
@n: iny
    cpy #8
    bne @over
    rts

scr_lo: .repeat WIN_ROWS, i
            .byte <(SCRS + i*40)
        .endrepeat
scr_hi: .repeat WIN_ROWS, i
            .byte >(SCRS + i*40)
        .endrepeat
TROW:   .repeat 25, i
            .byte i / 4
        .endrepeat
CY64:   .repeat 25, i
            .byte (i .mod 4) * 64
        .endrepeat
