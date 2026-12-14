; ---- the C64's per-frame raster IRQ, reduced to its game-logic effects (X1 main IRQ + X2 SETUPPLOT / DATASTRIP): sprite move with the scroll,
; scroll tick every SSPEED frames, tile counter / round / end-of-scroll, the level's per-column hook (MOVESOMETHING), joystick read.
; Screen plotting, colour memory, the sprite multiplexer and the screen swap are not here: the BBC draws from the game's variables.
hal_setgame:                    ; what SETGAME leaves for the logic (screen plotting aside)
    lda #0                      ; (a new level: the end-of-level state machine starts again)
    sta ENDPH
    sta LVLEND
    lda #7
    sta XSCROLL
    lda #8
    sta STRIP
    lda #9+TILEOFF              ; 9 tiles were plotted for the first screen
    sta COUNTER
    rts

; The scroll moves the actors a pixel at a time, but the screen only moves two at a time, later.  SCRXOFF = how far the scroll has moved each actor that the screen
; does not show yet: the renderer draws it at X + SCRXOFF, so it stays on its spot of ground until the ground itself moves (ring_step takes 2 off again).
SCRXOFF:    .res 5
XWAS:       .res 5

frame_irq:
    ldx #1                      ; a player who has just lost a life cannot be hit while BLANKING counts down (the original does this in its sprite multiplexer; it also
@bl:lda BLANKING,x              ; flashes the player: get_desc hides it while bit 2 is clear).  255 = held.
    beq @nb
    cmp #255
    beq @nb
    dec BLANKING,x
@nb:dex
    bpl @bl
    lda SCROLL2                 ; move the sprites once, just before the tick
    cmp #SSPEED-1
    bne @a
    lda ENDSCROLL
    ora PAUSE
    bne @a
    lda SCROLL
    beq @a
    ldx #4                      ; note which actors the scroll moves (one pixel left), for the renderer: see SCRXOFF
@was:
    lda _X,x
    sta XWAS,x
    dex
    bpl @was
    jsr MOVESPRITES
    ldx #4
@did:
    lda XWAS,x
    sec
    sbc _X,x
    cmp #1
    bne @same
    inc SCRXOFF,x
@same:
    dex
    bpl @did
@a: lda TIMEING
    clc
    adc #1
    cmp #SSPEED
    sta TIMEING
    bcc @b
    lda #0
    sta TIMEING
@b: lda ENDSCROLL
    ora PAUSE
    bne @done
    lda SCROLL
    beq @done
    lda SCROLL2
    clc
    adc #1
    sta SCROLL2
    sta TIMEING
    cmp #SSPEED
    bcc @done
    lda #0
    sta SCROLL2
    sta TIMEING
    inc TICKCNT                 ; one tick = one hires pixel (the renderer scrolls the screen every 4)
    lda XSCROLL                 ; XSCROLL 7..0 steps through a character column
    cmp #7
    bne @n7
    jsr tick_setupplot
    jmp @adv
@n7:cmp #0
    bne @adv
    jsr tick_datastrip
@adv:
    lda XSCROLL
    sec
    sbc #1
    and #7
    sta XSCROLL
@done:
    lda DONTSCROLL              ; the original's DONTSCROLL is the opcode of `JSR JOYGET`: $2C (BIT) switches the joystick read off, so that the end sequence's own
    cmp #$2C                    ; LEFT / RIGHT values (it walks the players) are not overwritten by the keyboard
    beq @nojoy
    jmp JOYGET
@nojoy:
    rts

tick_setupplot:                 ; X2 SETUPPLOT: next strip; every 4 strips a new tile
    lda STRIP
    clc
    adc #4
    cmp #16
    bne @more
    inc COUNTER
    ldy LEVEL
    lda SIZE1TABLE-1,y          ; map width in tiles
    cmp COUNTER
    bne @no
    inc ROUND                   ; once round the map
    lda #0
    sta COUNTER
@no:lda #0
@more:
    sta STRIP
    rts

tick_datastrip:                 ; X2 DATASTRIP: end of a character column
    jsr screen_shift
    jsr screen_right
    ldx #39
    jsr col_copies
    jsr MOVESOMETHING
    lda COUNTER
    bne @res
    lda STRIP
    bne @res
    lda ROUND
    cmp #SCREENS
    beq @stop
    lda LIVES+0
    beq @althr
    lda ALTERED
    beq @res
    lda LIVES+1
    beq @stop
@althr:
    lda ALTERED+1
    beq @res
@stop:
    lda #255
    sta ENDSCROLL
    lda #0
    sta SCROLL
@res:
    rts


; ---- the character screen ----------------------------------------------------------------------------------------------------------------
; The BBC's copy of the C64's 20 x 40 character screen and colour RAM (bank 7, see build_bbc_logic.py).  Column n is the level's character column n plus the
; characters scrolled, exactly as on the C64.  It is kept here only for the logic to read and write: the renderer draws from the map.
SCRC  = $9800                   ; colour
SCRS  = $9C00                   ; characters
LVCOL = $A000                   ; the level's colour of each character
LVBLK = $A100                   ; tiles: 16 bytes each, 4 columns x 4 rows, column by column
LVMAP = $A500                   ; 5 rows of tile numbers
SCRM  = $A800                   ; the characters as the map has them (what the level code writes shows up as a difference)
SHOWN  = $AC00                   ; the characters as drawn on the screen
scmap = $58                     ; zero page pointers
scblk = $5A
scchr = $5C
sccol = $5E

; a write to the character screen by the level code: note it, so the renderer looks for the change (registers and flags as after STA)
PUTSCREEN:
    sta (SCREEN),y
    php
    pha
    lda #1
    sta GRDIRTY
    pla
    plp
    rts
GRDIRTY:    .byte 1             ; 1 = SCRS may differ from SHOWN

screen_shift:                   ; everything one character left (800 bytes each, 4 x 200); a change in the hidden column 39 comes into view
    lda #1
    sta GRDIRTY
    ldx #0
@l: .repeat 4, p
    lda SCRS+p*200+1,x
    sta SCRS+p*200,x
    lda SCRC+p*200+1,x
    sta SCRC+p*200,x
    lda SCRM+p*200+1,x
    sta SCRM+p*200,x
    lda SHOWN+p*200+1,x
    sta SHOWN+p*200,x
    .endrepeat
    inx
    cpx #200
    beq @d
    jmp @l
@d: inc sc_base                 ; characters scrolled, modulo the map's width in characters
    lda sc_base
    cmp #56*4
    bcc @r
    lda #0
    sta sc_base
@r: rts

col_copies:                     ; column X has just been written from the map: the same into SCRM and SHOWN
    .repeat 20, r
    lda SCRS+r*40,x
    sta SCRM+r*40,x
    sta SHOWN+r*40,x
    .endrepeat
    rts

; one screen column: X = column, A = tile column of the map, Y = character column within the tile * 4 (the original's STRIP)
screen_column:
    sty sc_strip
    stx scchr
    stx sccol
    clc
    adc #<LVMAP
    sta scmap
    lda #>LVMAP
    adc #0
    sta scmap+1
    lda #>SCRS
    sta scchr+1
    lda #>SCRC
    sta sccol+1
    lda #5
    sta sc_rows
@tile:
    ldy #0
    lda (scmap),y
    sta scblk                   ; blocks + tile * 16 + strip
    tya
    .repeat 4
    asl scblk
    rol a
    .endrepeat
    sta scblk+1
    lda scblk
    clc
    adc sc_strip
    sta scblk
    lda scblk+1
    adc #>LVBLK
    sta scblk+1
    lda #0
    sta sc_k
@char:
    ldy sc_k
    lda (scblk),y
    ldy #0
    sta (scchr),y
    tax
    lda LVCOL,x
    sta (sccol),y
    lda scchr
    clc
    adc #40
    sta scchr
    sta sccol
    bcc :+
    inc scchr+1
    inc sccol+1
:   inc sc_k
    lda sc_k
    cmp #4
    bne @char
    ldy LEVEL                   ; the next map row
    lda SIZE1TABLE-1,y
    clc
    adc scmap
    sta scmap
    bcc :+
    inc scmap+1
:   dec sc_rows
    bne @tile
    rts

; the new right-hand column: the character column after the one at (COUNTER, STRIP) -- the original's screen is one ahead of those
screen_right:
    ldx #39
    lda STRIP
    clc
    adc #4
    tay
    lda COUNTER
    cpy #16
    bcs @nt
    jmp screen_column
@nt:
    ldy #0
    ldx LEVEL
    clc
    adc #1
    cmp SIZE1TABLE-1,x          ; once round the map
    bcc :+
    lda #0
:   ldx #39
    jmp screen_column

; the first screen: character columns 0..39 of the map
screen_init:
    lda #0
    sta sc_c
@l: lda sc_c
    and #3
    asl a
    asl a
    tay
    ldx sc_c
    lda sc_c
    lsr a
    lsr a
    jsr screen_column
    ldx sc_c
    jsr col_copies
    inc sc_c
    lda sc_c
    cmp #40
    beq @d
    jmp @l
@d: lda #0
    sta sc_base
    rts

sc_base:    .res 1
sc_strip:   .res 1
sc_rows:    .res 1
sc_k:       .res 1
sc_c:       .res 1

; ---- the end of a level: the original's PLAY (X2.DIS) once the scroll has finished (ENDSCROLL), as a state machine, one logic frame per call.  PLOTENDSPRITES (the boss's
; sprite data) is not needed: the renderer has the boss's frames converted (tools/bbc_data.py).  Phases: 0 playing; 1 the end monster (until KILLED); 2 explosion, waiting until
; the players are free (ENDSEQUENC); 3 the end sequence (hole, tube) until it has finished; 4 level complete (LVLEND = 1).  LVLEND = 2: the end monster killed the last player.
STAGE    = $0A00                ; 0 = the level's first stage (play), 1 = its second (the end: other frames loaded, bbc/low.s stage_change); kept across the reload
STAGEREQ = $0A01                ; the logic asks the main loop for the second stage
ENDPH:      .byte 0
LVLEND:     .byte 0
ENDON:      .byte 0                 ; 0 = the end of the level is not played (the boss's frames are not on the disc: they do not fit yet, see NOTES.md); the scan sets it
HAL_FRAME:
    lda ENDPH
    asl a
    tax
    lda @tab+1,x
    pha
    lda @tab,x
    pha
    rts
@tab: .word @p0-1, @p1-1, @p2-1, @p3-1, @idle-1
@idle:
    rts
@p0:
    jsr UPDATETOTAL
    jsr CHECKFORSCROLL
    lda ENDSCROLL                   ; the scroll has reached the end: the end monster comes
    beq @idle
    lda ENDON
    beq @idle
    lda STAGE                       ; the end monster's frames are in the second stage's frame set: have it loaded first
    bne @boss
    lda #1
    sta STAGEREQ
    rts
@boss:
    lda #0
    sta KILLED
    jsr EXPLOSIONBIT
    lda #MONSTER_ACT
    sta ENEMY+2
    sta ENEMY+3
    sta ENEMY+4
    jsr ENDSTART
    lda #1
    sta ENDPH
    rts
@p1:
    jsr UPDATEEND
    bcc @alive
    jsr ENDFINISH                   ; both players gone
    lda #2
    sta LVLEND
    lda #4
    sta ENDPH
    rts
@alive:
    lda KILLED
    beq @idle
    jsr EXPLOSIONBIT
    jsr ENDFINISH
    lda #2
    sta ENDPH
    rts
@p2:
    jsr UPDATEEND                   ; ENDSEQUENC: until nobody is dying or doing a high score
    bcc :+
    lda #2
    sta LVLEND
    lda #4
    sta ENDPH
    rts
:   lda LIVES
    beq @nonl
    lda ACTION
    cmp #DIE_ACT
    bcc @c1
    rts
@c1:
@nonl:
    lda LIVES+1
    beq @go
    lda ACTION+1
    cmp #DIE_ACT
    bcc @go
    rts
@go:
    jsr SETUPSEQ
    lda #3
    sta ENDPH
    rts
@p3:
    jsr UPDATEEND
    lda ACTION+2                    ; 0 = the sequence has finished (for all three)
    ora ACTION+3
    ora ACTION+4
    beq @bonus
    rts
@bonus:
    ldx #0                          ; the bonus: BONP twice for each player that is alive (the original leaves PLAY at the first one that is not)
    lda LIVES
    beq @done
    jsr BONP
    jsr BONP
    lda LIVES+1
    beq @done
    ldx #1
    jsr BONP
    jsr BONP
@done:
    lda #1
    sta LVLEND
    lda #4
    sta ENDPH
    rts
BONP:                               ; score for the round, as the original's BONP
    ldy ROUND
    lda BONSC-1,y
    tay
    lda #0
    jmp SCOREADD
BONSC: .byte $50, $25, $25
