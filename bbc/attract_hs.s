; Part of attract_a.s: the high score table.  The original's (upstream/GAME/X0.DIS, "high score table stuff"): seven entries kept in rank order by OFFSET (an index into the score /
; level / name arrays), the same insertion (CHECKPLAYER) and the same page (DISPLAYHIGH: RANK SCORE RD. NAME).  Different here: the name is typed (the original steers three
; letters with the joystick), and the table lives in main RAM at $0A50, which the loaders of every level leave alone, so it lasts until the machine is switched off.
; The game's score arrives in PERSIST ($0A48...: low.s `gosave`, saved when a game is lost) and is used up by gameover.
HS      = $0A50
SCL     = HS + 4                    ; score, low / middle / high byte (two BCD digits each), by entry
SCM     = HS + 11
SCH     = HS + 18
LVG     = HS + 25                   ; the round reached
OFF     = HS + 32                   ; entry number by rank
NAM     = HS + 39                   ; the letters, as font indices: all the first letters, then the seconds, then the thirds
PSL     = $0A48                     ; the game's score (player 1), and the round it was lost in
PSM     = $0A4A
PSH     = $0A4C
PLV     = $0A4E
HSBUF   = $B800                     ; the page is built here (free in bank 4 at this point)
NHS     = 7

.macro NM s                         ; font indices (ASCII - 32)
    .repeat .strlen(s), i
    .byte .strat(s, i) - 32
    .endrepeat
.endmacro

hs_default:                         ; a marker, then the original's start table
    .byte $A5, $5A, $3C, $C3
    .byte 0, 0, 0, 0, 0, 0, 0                 ; SCORETABL
    .byte 7, 6, 5, 4, 3, 2, 1                 ; SCORETABM
    .byte 0, 0, 0, 0, 0, 0, 0                 ; SCORETABH
    .byte 2, 1, 1, 1, 1, 1, 1                 ; LEVELG
    .byte 0, 1, 2, 3, 4, 5, 6                 ; OFFSET
    NM "MMJJSRJ"
    NM "JAAE H "
    NM "AKSFWBL"
hs_default_end:

hs_init:                            ; the start table, unless the table is there already
    ldx #3
:   lda HS,x
    cmp hs_default,x
    bne @fill
    dex
    bpl :-
    rts
@fill:
    ldx #hs_default_end - hs_default - 1
:   lda hs_default,x
    sta HS,x
    dex
    bpl :-
    rts

hs_insert:                          ; the game's score into the table: carry set if it gets in, with Y = the entry made free for it
    ldx #0
@in:
    ldy OFF,x
    lda PSH
    cmp SCH,y
    bcc @below
    bne @ins
    lda PSM
    cmp SCM,y
    bcc @below
    bne @ins
    lda PSL
    cmp SCL,y
    bcs @ins
@below:
    inx
    cpx #NHS
    bne @in
    clc
    rts
@ins:
    stx tmp                         ; the rank
    lda OFF + NHS - 1               ; the last place falls off the table: its entry is free
    sta tmp+1
    cpx #NHS - 1
    beq @noshuf
    ldy #NHS - 1
:   lda OFF - 1,y                   ; everyone from this rank down moves one place
    sta OFF,y
    dey
    cpy tmp
    bne :-
@noshuf:
    ldx tmp
    lda tmp+1
    sta OFF,x
    tay
    lda PSL
    sta SCL,y
    lda PSM
    sta SCM,y
    lda PSH
    sta SCH,y
    lda PLV
    sta LVG,y
    lda #0                          ; no name yet
    sta NAM,y
    sta NAM + 7,y
    sta NAM + 14,y
    sec
    rts

; ---- typing the name --------------------------------------------------------------------------------------
hs_slot: .byte 0
hs_pos:  .byte 0
hs_last: .byte 0

hs_name:                            ; Y = the entry: its page, three letters (A-Z, SPACE; DELETE takes one back, RETURN ends)
    sty hs_slot
    lda #<entry_page
    ldx #>entry_page
    jsr page
    lda #1
    sta nokeys                      ; (the start keys do not leave the module meanwhile)
@up:                                ; wait for every key to be up: RETURN started the game, it must not also end the name
    jsr frame
    jsr scankey
    bne @up
    sta hs_pos
    sta hs_last
@loop:
    jsr frame
    jsr scankey
    tay
    cpy hs_last
    sty hs_last
    beq @loop                       ; nothing new
    tya
    beq @loop                       ; a key came up
    cmp #$FE                        ; RETURN
    beq @done
    cmp #$FF                        ; DELETE
    beq @del
    cmp #$FD                        ; SPACE
    bne :+
    lda #0
:   pha
    ldx hs_pos
    lda nameoff,x
    clc
    adc hs_slot
    tay
    pla
    sta NAM,y
    ldx hs_pos
    jsr putch
    inc hs_pos
    lda hs_pos
    cmp #3
    bne @loop
    lda #30                         ; the third letter stays on the screen a moment
    ldx #0
    jsr wait
    jmp @done
@del:
    lda hs_pos
    beq @loop
    dec hs_pos
    ldx hs_pos
    lda nameoff,x
    clc
    adc hs_slot
    tay
    lda #0
    sta NAM,y
    lda #63                         ; '_'
    jsr putch
    jmp @loop
@done:
    lda #0
    sta nokeys
    sta armed                       ; (RETURN, if still down, must come up before it starts the game)
    jsr blank
    rts
nameoff: .byte 0, 7, 14

putch:                              ; font index A at the name's position X (row 17, column 18 on)
    sta tmp
    txa
    asl a
    asl a
    asl a
    clc
    adc #<(SCREEN + 17 * 320 + 18 * 8)
    sta ptr
    lda #>(SCREEN + 17 * 320 + 18 * 8)
    adc #0
    sta ptr+1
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
    rts

scankey:                            ; A = the key that is down, as a font index; $FD SPACE, $FE RETURN, $FF DELETE; 0 none.  (The keyboard matrix, as `keys` reads it.)
    lda #$03
    sta SYSVIA_B                    ; keyboard autoscan off
    lda #$7F
    sta SYSVIA_DA
    ldx #keychar - keycode - 1
:   lda keycode,x
    sta SYSVIA_AN
    lda SYSVIA_AN
    bmi @hit
    dex
    bpl :-
    lda #0
    beq @fin
@hit:
    lda keychar,x
@fin:
    ldx #$0B
    stx SYSVIA_B
    ldx #$FF
    stx SYSVIA_DA
    tax                             ; (for the flags)
    rts
; internal key numbers (what INKEY(-n) is, less one): A to Z, then SPACE, RETURN, DELETE
keycode: .byte $41, $64, $52, $32, $22, $43, $53, $54, $25, $45, $46, $56, $65, $55, $36, $37, $10, $33, $51, $23, $35, $63, $21, $42, $44, $61, $62, $49, $5A
keychar: .repeat 26, i
    .byte 33 + i
    .endrepeat
    .byte $FD, $FE, $FF

; ---- the table page -----------------------------------------------------------------------------------------
hs_build:                           ; HSBUF = the page: the heading, one line a rank, the foot
    ldx #hs_head_end - hs_head - 1
:   lda hs_head,x
    sta HSBUF,x
    dex
    bpl :-
    ldy #hs_head_end - hs_head
    ldx #0
@line:
    stx tmp+3                       ; the rank
    txa
    asl a
    clc
    adc #12                         ; row 12, 14, ... (two rows a line, as the original)
    jsr put
    lda #8
    jsr put
    lda tmp+3
    asl a
    asl a
    tax
    lda ranktxt,x
    jsr put
    lda ranktxt+1,x
    jsr put
    lda ranktxt+2,x
    jsr put
    lda ranktxt+3,x
    jsr put
    lda #0
    jsr put
    lda #0
    jsr put
    ldx tmp+3
    lda OFF,x
    sta tmp+2                       ; the entry
    sty tmp                         ; where the digits start
    ldx tmp+2
    lda SCH,x
    jsr put_bcd
    lda SCM,x
    jsr put_bcd
    lda SCL,x
    jsr put_bcd
    lda tmp                         ; no leading zeros (the last digit stays)
    clc
    adc #5
    sta tmp+1
    ldx tmp
:   lda HSBUF,x
    cmp #16
    bne :+
    lda #0
    sta HSBUF,x
    inx
    cpx tmp+1
    bne :-
:   lda #16                         ; the score as the panel shows it: a zero after the digits
    jsr put
    lda #0
    jsr put
    jsr put
    jsr put
    ldx tmp+2
    lda LVG,x
    clc
    adc #16
    jsr put
    lda #0
    jsr put
    jsr put
    lda NAM,x
    jsr put
    lda NAM + 7,x
    jsr put
    lda NAM + 14,x
    jsr put
    lda #255
    jsr put
    ldx tmp+3
    inx
    cpx #NHS
    beq @lines
    jmp @line
@lines:
    ldx #0                          ; the foot
:   lda hs_foot,x
    jsr put
    inx
    cpx #hs_foot_end - hs_foot
    bne :-
    lda #255
    jmp put
put:
    sta HSBUF,y
    iny
    rts
put_bcd:                            ; two digits of the BCD byte A
    pha
    lsr a
    lsr a
    lsr a
    lsr a
    clc
    adc #16
    jsr put
    pla
    and #15
    clc
    adc #16
    jmp put

hs_show:                            ; the table, for a while (a start key leaves the module)
    jsr hs_init
    jsr hs_build
    lda #<HSBUF
    ldx #>HSBUF
    jsr page
    lda #<500
    ldx #>500
    jsr wait
    jmp blank
