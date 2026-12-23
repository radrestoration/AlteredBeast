; part of low.s (one translation unit: included from there)
; ================================================================================================ the status panel (rows 20-24, 40 x 5 chars)
; The logic's PRINTSCORES keeps the C64 panel char / colour buffers (PANCHB / PANCOB); here they are drawn as multicolour chars at PANSCR, which the CRTC shows as the
; second frame of the field (split.s), so the panel never moves: panel_all draws it all at a start, panel_sync the cells that changed.
panel_all:                         ; draw the whole panel
    lda #0
    sta pr
    sta pidx
@r: lda #0
    sta pc
@c: jsr panel_cell
    inc pidx
    inc pc
    lda pc
    cmp #40
    bne @c
    inc pr
    lda pr
    cmp #5
    bne @r
    rts

panel_copy:                        ; remember what is drawn
    ldx #199
:   lda PANCHB,x
    sta SHCH,x
    lda PANCOB,x
    sta SHCO,x
    dex
    cpx #$FF
    bne :-
    rts

panel_sync:                        ; draw the cells whose char or colour changed; looked at every 4th picture
    inc psync
    lda psync
    and #3
    beq @go
    rts
@go:ldx #199
@l: lda PANCHB,x
    cmp SHCH,x
    bne @d
    lda PANCOB,x
    cmp SHCO,x
    bne @d
@n: dex
    bpl @l
    rts
@d: stx pidx                       ; changed: pr = idx / 40, pc = idx mod 40
    txa
    ldy #0
:   cmp #40
    bcc :+
    sbc #40
    iny
    bne :-
:   sta pc
    sty pr
    jsr panel_cell
    ldx pidx
    lda PANCHB,x
    sta SHCH,x
    lda PANCOB,x
    sta SHCO,x
    jmp @n

; draw cell (pc, pr) = PANCHB[pidx] / PANCOB[pidx]: 8 lines of 4 multicolour pixels = 2 byte columns, at PANSCR + pr*640 + pc*16 (rows of 640 bytes, like the ring's)
panel_cell:
    ldx pidx
    lda PANCHB,x
    tay
    lda PDENSE,y                   ; dense char number -> bgp = PCHARS + 8 * number
    sta bgp
    lda #0
    sta bgp+1
    asl bgp
    rol bgp+1
    asl bgp
    rol bgp+1
    asl bgp
    rol bgp+1
    lda bgp
    clc
    adc #<PCHARS
    sta bgp
    lda bgp+1
    adc #>PCHARS
    sta bgp+1
    lda PANCOB,x                   ; palette row: char colour 0..7 * 16
    and #7
    asl a
    asl a
    asl a
    asl a
    sta t2
    lda pc                         ; sp = PANSCR + pr*640 + pc*16 (left byte column; right is +8)
    sta sp
    lda #0
    sta sp+1
    asl sp
    rol sp+1
    asl sp
    rol sp+1
    asl sp
    rol sp+1
    asl sp
    rol sp+1
    ldx pr
    lda sp
    clc
    adc pbrow_lo,x
    sta sp
    lda sp+1
    adc pbrow_hi,x
    sta sp+1
    lda sp
    clc
    adc #8
    sta ip
    lda sp+1
    adc #0
    sta ip+1
    GFX_ON #PANBANK
    ldy #0
@l: lda (bgp),y
    sta t1
    lsr a
    lsr a
    lsr a
    lsr a
    ora t2
    tax
    lda PALTAB,x
    sta (sp),y
    lda t1
    and #15
    ora t2
    tax
    lda PALTAB,x
    sta (ip),y
    iny
    cpy #8
    bne @l
    GFX_OFF
    rts

.macro ROWTAB lo, hi, base, step  ; 5 entries base + i*step, as low and high bytes
lo: .repeat 5, i
        .byte <((base) + i*(step))
    .endrepeat
hi: .repeat 5, i
        .byte >((base) + i*(step))
    .endrepeat
.endmacro
ROWTAB pbrow_lo, pbrow_hi, PANSCR, 640                   ; panel rows on the screen
