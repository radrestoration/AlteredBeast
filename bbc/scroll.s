; part of low.s (one translation unit: included from there)
; ================================================================================================ render a frame
render:
@s: lda TICKCNT                    ; scroll the screen one byte column (2 px) per 4 scroll ticks (hires pixels)
    cmp #4
    bcc @a
    sbc #4
    sta TICKCNT
    jsr ring_step
    jmp @s
@a: lda pend
    beq :+
    jsr step_commit
commit_done:
:   jsr panel_sync
    lda sc_base
    sta scb
    jsr actors_boxes
    jsr actors_draw
    jmp graves_draw

; the level code draws graves (and their flying pieces) into its character screen: redraw every cell that changed since it was drawn.  Rows 6..19 are the only ones
; they use, screen columns 0..38 (39 is the hidden edge).  Screen column n is the map's character column n + scb; its ring byte columns are 2 x that, minus the window's.
graves_draw:
.if GLYPHS = 0                     ; (this level's code never puts characters on the screen)
    rts
.endif
    lda GRDIRTY                    ; nothing written since the last look (hal_tick.s): nothing to find
    bne :+
    rts
:   lda #0
    sta GRDIRTY
    lda #GRROW0
    sta gr
@row:
    ldx gr
    lda scr_lo,x                   ; patch the addresses with this row's (SHOWN = SCRS + $1000)
    sta @a+1
    sta @b+1
    sta @c+1
    lda scr_hi,x
    sta @a+2
    sta @c+2
    clc
    adc #>(SHOWN - SCRS)
    sta @b+2
    sta @d+2
    lda scr_lo,x
    sta @d+1
    ldx #38
@col:
@a: lda SCRS,x
@b: cmp SHOWN,x
    beq @next
    stx gn
@c: lda SCRS,x                     ; remember it as drawn
@d: sta SHOWN,x
    jsr grave_cell
    ldx gn
@next:
    dex
    bpl @col
    inc gr
    lda gr
    cmp #WIN_ROWS
    bne @row
    rts

grave_cell:                        ; redraw cell (screen column gn, row gr): its two ring byte columns, background and actors
    lda gn                         ; map character column = gn + scb, modulo the map
    clc
    adc scb
    bcs @w
    cmp #56*4
    bcc @m
@w: sbc #56*4                      ; (carry set)
@m: sta gx
    lda #0
    asl gx                         ; byte column in the map = 2 x character column ...
    rol a
    sta gx+1
    lda txl                        ; ... minus the window's left edge (txl*8 + k0)
    sta t1
    lda #0
    asl t1
    rol a
    asl t1
    rol a
    asl t1
    rol a
    sta t2
    lda t1
    ora k0
    sta t1
    lda gx
    sec
    sbc t1
    sta gx
    lda gx+1
    sbc t2
    sta gx+1
    bpl @in
    lda gx                         ; round the map: + the map's width in byte columns
    clc
    adc #<(56*8)
    sta gx
    lda gx+1
    adc #>(56*8)
    sta gx+1
@in:
    lda gx+1
    bne @out
    jsr @one
    inc gx
    jmp @one
@out:
    rts
@one:
    lda gx
    cmp #WIN_W
    bcs @out
    sta col
    lda gr
    sta row0
    lda #1
    sta rown
    jsr build_col
    lda #0
    sta pair
    GFX_ON #PANBANK
    jsr plot_column
    GFX_OFF
    lda #0
    sta csn
    rts

; ================================================================================================ the scroll ring
ring_clear:                        ; all 20 KB of the screen (the panel and the ring) to black
    OS_HOLD
    RING_ON
    lda #>SCREEN
    sta @p+2
    lda #0
    tax
@p: sta RING,x                     ; (self-modifying: the high byte steps through the ring)
    inx
    bne @p
    inc @p+2
    ldy @p+2
    cpy #>RINGEND
    bne @p
    RING_OFF
    OS_RELEASE
    rts

ring_init:
    lda sc_base
    sta scb
    lda #TX0                       ; (TX0: test builds start further along the map)
    sta txl
    lda #0
    sta k0
    sta pair
    sta csn
    lda #<(RING + RS0)             ; (RS0: test builds start the ring part-way round, to exercise the wrap)
    sta rs
    lda #>(RING + RS0)
    sta rs+1
    lda #0
    sta row0
    lda #WIN_ROWS
    sta rown
    lda #0
    sta col
:   jsr col_crit
    inc col
    lda col
    cmp #WIN_W
    bne :-
    jmp set_crtc

; plot_column inside a critical section (bank 4: any bank has the background tables)
col_crit:
    GFX_ON #PANBANK
    jsr plot_column
    GFX_OFF
    rts

ring_step:
    lda sc_base
    sta scb
    lda pend                       ; a second step in one picture: finish the first one (waiting for the beam) before the ring moves on
    beq :+
    jsr step_commit
:   inc k0
    lda k0
    cmp #8
    bne @k
    lda #0
    sta k0
    inc txl
    lda txl
    cmp #MAPW
    bne @k
    lda #0
    sta txl
@k: lda rs
    clc
    adc #8
    sta rs
    bcc @nc
    inc rs+1
@nc:lda rs+1
    cmp #>RINGEND
    bcc @w
    sbc #WRAPHI
    sta rs+1
@w: ldx #4                         ; the actors' old boxes move left with the picture
@o: lda have,x
    beq @n
    lda ox,x
    beq @edge
    dec ox,x
    jmp @n
@edge:
    dec oc,x                       ; its left column scrolled out of the window
    bne @n
    lda #0
    sta have,x
@n: dex
    bpl @o
    ldx #4                         ; the screen has caught up by 2 pixels (an actor the scroll did not move, e.g. at the left limit, stays at -1 or above)
@so:lda SCRXOFF,x
    sec
    sbc #2
    bpl @sk
    cmp #$FF
    beq @sk
    lda #0
@sk:sta SCRXOFF,x
    dex
    bpl @so
    lda #0
    sta pair
    sta csn
    lda #WIN_W-1
    sta col
    lda #0
    sta row0
    lda #WIN_ROWS
    sta rown
    RING_ADD pdst, 8*(WIN_W-1)     ; the new column is built in tbuf and goes into the ring later (step_commit): in the frame displayed now that place is the left
                                   ; column of the row below
    lda #1
    sta tmpf
    SET_STEP 8
    jsr col_crit
    lda #0
    sta tmpf
    SET_STEP 640
    lda #1
    sta pend
    rts

; tbuf -> the ring column at pdst (20 cells)
; The user VIA's timer 1 runs free at the CRTC's frame period (312 lines x 64 us = 19968 us, both from the same clock), started at a vsync by `start`.  Its counter shows where the
; beam is: line 200 (the end of the panel) is 3072 us before the vsync, i.e. counter high byte < 12.  wait_win returns when the beam is in the blank below the picture, early
; enough for the work after it (about 17 ms) to stay ahead of the beam in the next frame.
VIA_T1CH = $FE65
VIA_T1LL = $FE66
VIA_T1LH = $FE67
VIA_ACR  = $FE6B
timer_sync:                        ; (re)start timer 1's count at a vsync
    lda #19
    jsr OSBYTE
    lda #>19966
    sta VIA_T1CH
    rts
wait_win:
@a: lda VIA_T1CH
    cmp #4
    bcs @b                         ; (>= 4: still time)
@c: lda VIA_T1CH                   ; too late in this window: wait for the counter to wrap
    cmp #12
    bcc @c
@b: lda VIA_T1CH                   ; wait until the counter high byte is below 12
    cmp #12
    bcs @b
    rts

flush_col:
    OS_HOLD
    RING_ON
    lda pdst
    sta dst
    lda pdst+1
    sta dst+1
    ldx #0
    lda #WIN_ROWS
    sta t1
@r: .repeat 8, k
    lda tbuf+k,x
    ldy #k
    sta (dst),y
    .endrepeat
    ADD640
    txa
    clc
    adc #8
    tax
    dec t1
    bne @r
    RING_OFF
    OS_RELEASE
    rts

; a ring step is pending: once the beam is below the panel (wait_win) the start address moves and the new column goes into the ring
step_commit:
    inc nsync                      ; every 16th step: line the timer up with a vsync again (insurance against any drift)
    lda nsync
    and #15
    bne :+
    jsr timer_sync
:   jsr wait_win
    jsr set_crtc
    jsr flush_col
    lda #0
    sta pend
    rts
set_crtc:                          ; the playfield's start address: written now (the beam is below the panel, or the split is not on yet), and kept for the split's handler
    sei
    lda rs+1
    lsr a
    lsr a
    lsr a
    sta sa_hi
    ldx #12
    stx CRTC_A
    sta CRTC_D
    lda rs
    lsr a
    lsr a
    lsr a
    sta t1
    lda rs+1
    and #7
    asl a
    asl a
    asl a
    asl a
    asl a
    ora t1
    sta sa_lo
    ldx #13
    stx CRTC_A
    sta CRTC_D
    cli
    rts
