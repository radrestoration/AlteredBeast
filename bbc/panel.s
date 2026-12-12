; part of low.s (one translation unit: included from there)
; ================================================================================================ the status panel (rows 20-24, 40 x 5 chars)
; The logic's PRINTSCORES keeps the C64 panel char / colour buffers (PANCHB / PANCOB); here they are drawn as multicolour chars into the ring.  The panel does not scroll,
; so every cell is redrawn whenever the ring steps (panel_all); otherwise only the cells that changed since the last frame (panel_sync).
panel_all:                         ; build the whole panel image (no ring writes)
    lda #0
    sta pring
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

panel_sync:                        ; draw the cells whose char or colour changed (into the image and the ring); looked at every 4th picture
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
    lda pend                       ; a ring step is pending: the ring copy of the panel is made by panel_blit, after the vsync
    eor #1
    sta pring
    jsr panel_cell
    ldx pidx
    lda PANCHB,x
    sta SHCH,x
    lda PANCOB,x
    sta SHCO,x
    jmp @n

; draw cell (pc, pr) = PANCHB[pidx] / PANCOB[pidx]: 8 lines of 4 multicolour pixels = 2 byte columns, into the panel image PB (sideways RAM bank 7: 5 rows x 640 bytes, laid out
; exactly like ring rows) and, when pring = 1, also straight into the ring.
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
    lda pc                         ; sp = PB + pr*640 + pc*16 (left byte column; right is +8)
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
    lda pring
    beq @nor
    lda sp                         ; the same cell in the ring: dst = rs + (sp - PB - pr*640... computed again from pc,pr: rs + pc*16 + (20+pr)*640, wrapped once
    sec
    sbc pbrow_lo,x
    sta dst                        ; = pc*16 (low)
    lda sp+1
    sbc pbrow_hi,x
    sta dst+1
    ldx pr
    lda dst
    clc
    adc rowoff_lo,x
    sta dst
    lda dst+1
    adc rowoff_hi,x
    sta dst+1
    lda dst
    clc
    adc rs
    sta dst
    lda dst+1
    adc rs+1
    sta dst+1
    WRAP_HI dst
   lda dst
    clc
    adc #8
    sta mapp
    lda dst+1
    adc #0
    sta mapp+1
@nor:
    sei
    PAGE_BANK #PANBANK
    lda pring
    beq @l0
    RING_ON
@l0:ldy #0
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
    ldx pring
    beq :+
    sta (dst),y
:   lda t1
    and #15
    ora t2
    tax
    lda PALTAB,x
    sta (ip),y
    ldx pring
    beq :+
    sta (mapp),y
:   iny
    cpy #8
    bne @l
    GFX_OFF
    rts

; The panel does not scroll but lives in the ring, so every ring step it has to move one byte column (8 bytes) in memory.  Only the part of the image that is not blank (cells 5..34,
; byte columns 10..69, plus the vacated column 9) is copied, 5 rows x PBLEN bytes; render calls this right after a vsync, together with set_crtc, because the display has just finished
; the panel rows and the new start address only takes effect at the next frame.  The 8 bytes that enter the panel zone at its far end each step are blacked out.
PBCOL0 = 9
PBLEN  = 61*8
panel_blit:
    lda #0
    sta pr
@r: ldx pr
    lda rs                         ; dst = rs + (20+pr)*640 + PBCOL0*8, wrapped once
    clc
    adc boff_lo,x
    sta dst
    lda rs+1
    adc boff_hi,x
    sta dst+1
    WRAP_HI dst
   lda pbs_lo,x                   ; src = PB + pr*640 + PBCOL0*8
    sta sp
    lda pbs_hi,x
    sta sp+1
    lda #<RINGEND                  ; first part = min(PBLEN, RINGEND - dst)
    sec
    sbc dst
    sta t1
    lda #>RINGEND
    sbc dst+1
    sta t2
    jsr panel_page
    lda t2
    cmp #3
    bcs @all
    cmp #2
    bcc @split
    lda t1
    cmp #<PBLEN
    bcs @all
@split:                            ; PBLEN > room: copy `room` bytes, then the rest from the start of the ring
    lda t1
    sta cnt
    lda t2
    sta t3
    jsr copy_t
    lda #0
    sta dst
    lda #>RING
    sta dst+1
    lda #<PBLEN
    sec
    sbc t1
    sta t1
    lda #>PBLEN
    sbc t2
    sta t2
    jmp @last
@all:
    lda #<PBLEN
    sta t1
    lda #>PBLEN
    sta t2
@last:
    lda t1
    sta cnt
    lda t2
    sta t3
    jsr copy_t
    GFX_OFF
    inc pr
    lda pr
    cmp #5
    beq @dn
    jmp @r
@dn:                               ; the last cell of the panel zone (rs + 24*640 + 632) is new memory this step: black it (source: PB's blank first cell)
    lda rs
    clc
    adc #<(24*640+632)
    sta dst
    lda rs+1
    adc #>(24*640+632)
    sta dst+1
    WRAP_HI dst
   lda #<PB
    sta sp
    lda #>PB
    sta sp+1
    lda #8
    sta cnt
    lda #0
    sta t3
    jsr panel_page
    jsr copy_t
    GFX_OFF
    rts

panel_page:                        ; PB paged in, the ring visible (undone by GFX_OFF)
    GFX_ON #PANBANK
    rts

.macro PATCHQ lab, lo, hi            ; operand := (hi:lo), then (hi:lo) += q
    lda lo
    sta lab+1
    lda hi
    sta lab+2
    lda lo
    clc
    adc cq
    sta lo
    bcc :+
    inc hi
:
.endmacro
; copy L = t3*256+cnt bytes (a multiple of 8, up to 2040) from (sp) to (dst); both advance.  The block is cut into 8 equal streams q = L/8 apart, so one loop of
; `lda S+j*q,x / sta D+j*q,x` (j = 0..7, operands patched in, x counting from 256-q up to 0) moves 8 bytes in 77 cycles.
copy_t:
    lda cnt
    lsr a
    lsr a
    lsr a
    sta cq
    lda t3
    asl a
    asl a
    asl a
    asl a
    asl a
    ora cq
    sta cq
    bne :+
    rts
:   lda #0
    sec
    sbc cq
    sta cpk                        ; k = 256 - q
    lda sp                         ; S0 = sp - k, S1 = S0 + q, ...
    sec
    sbc cpk
    sta s0lo
    lda sp+1
    sbc #0
    sta s0hi
    lda dst
    sec
    sbc cpk
    sta d0lo
    lda dst+1
    sbc #0
    sta d0hi
    .repeat 8, j
    PATCHQ .ident(.concat("CPS", .string(j))), s0lo, s0hi
    .endrepeat
    .repeat 8, j
    PATCHQ .ident(.concat("CPD", .string(j))), d0lo, d0hi
    .endrepeat
    ldx cpk
CPL:
    .repeat 8, j
    .ident(.concat("CPS", .string(j))): lda $FFFF,x
    .ident(.concat("CPD", .string(j))): sta $FFFF,x
    .endrepeat
    inx
    bne CPL
    lda cnt                        ; advance both pointers by L
    clc
    adc sp
    sta sp
    lda t3
    adc sp+1
    sta sp+1
    lda cnt
    clc
    adc dst
    sta dst
    lda t3
    adc dst+1
    sta dst+1
    rts
.macro ROWTAB lo, hi, base, step  ; 5 entries base + i*step, as low and high bytes
lo: .repeat 5, i
        .byte <((base) + i*(step))
    .endrepeat
hi: .repeat 5, i
        .byte >((base) + i*(step))
    .endrepeat
.endmacro
ROWTAB pbrow_lo, pbrow_hi, PB, 640                       ; panel image rows
ROWTAB pbs_lo,   pbs_hi,   PB + PBCOL0*8, 640            ; ... from the first copied column
ROWTAB rowoff_lo, rowoff_hi, 20*640, 640                 ; panel rows in the ring
ROWTAB boff_lo,  boff_hi,  20*640 + PBCOL0*8, 640        ; ... from the first copied column
