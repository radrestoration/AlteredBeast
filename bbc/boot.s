; !BOOT for Altered Beast on the BBC Master (boot option 2): checks for a Master, switches to shadow MODE 7 (so loading over $3000-$7FFF does not scramble the display),
; then runs the load script (bootscript.inc, written by tools/make_game_disc.py): *LOAD a compressed file (LZ4 block + 2-byte length), unpack it to RAM or into a sideways RAM bank.
; Assembled at $2D00 (LOW ends below $2C00; its buffers there are only used once the game runs).   -D START=<address of the game's `start`>
.setcpu "6502"
.ifndef START
.error "assemble with -D START=<address of start>"
.endif
OSBYTE    = $FFF4
OSCLI     = $FFF7
OSASCI    = $FFE3
OSWRCH    = $FFEE
ROMSEL    = $FE30
ROMSEL_SH = $F4
SRC = $70
DST = $72
END = $74
MP  = $76
LEN = $78
TOK = $7A
OFF = $7B                       ; 2 bytes
PTR = $7D                       ; script pointer

.ifndef SILENT
.ifndef NOCHECK                 ; (-D NOCHECK: the RESTART loader, run by the game itself: no check, and LOSTFLAG ($0A02) says why)
        lda #0                  ; OSBYTE 0, X=1: OS version; Master 128 = 3, Master Compact = 5
        ldx #1
        jsr OSBYTE
        cpx #3
        beq ok
        cpx #5
        beq ok
        ldx #0
:       lda nomaster,x
        beq :+
        jsr OSASCI
        inx
        bne :-
:       rts
ok:     lda #0                  ; a first start: the game has not been lost
        sta $0A02
.endif
        lda #22
        jsr OSWRCH
        lda #135
        jsr OSWRCH
        ldx #0
:       lda hello,x
        beq :+
        jsr OSASCI
        inx
        bne :-
:       lda #<script
        sta PTR
        lda #>script
        sta PTR+1
.endif
.ifdef SILENT
        lda #<script            ; a stage change: no mode change, no text (the game's screen stays as it is)
        sta PTR
        lda #>script
        sta PTR+1
.endif
step:   ldy #0
        lda (PTR),y
        beq do_cli              ; 0 = *command (CR-terminated string follows)
        cmp #1
        beq do_unpack           ; 1 = unpack src(2) dst(2) bank(1)
        jmp START               ; 2 = done
do_cli: clc                     ; X/Y -> the string
        lda PTR
        adc #1
        tax
        lda PTR+1
        adc #0
        tay
        jsr OSCLI
        ldy #1                  ; step past the CR
:       lda (PTR),y
        iny
        cmp #13
        bne :-
        tya
        jmp adv
do_unpack:
        ldy #1
        lda (PTR),y
        sta SRC
        iny
        lda (PTR),y
        sta SRC+1
        iny
        lda (PTR),y
        sta DST
        iny
        lda (PTR),y
        sta DST+1
        iny
        lda (PTR),y             ; bank (0 = main RAM)
        beq :+
        sta ROMSEL_SH
        sta ROMSEL
:       jsr unpack
        lda #6
adv:    clc                     ; PTR += A
        adc PTR
        sta PTR
        bcc step
        inc PTR+1
        bne step

; ---- LZ4 block decompressor: SRC -> blob (2-byte block length, block), DST -> destination ----
.macro INC16 v
        inc v
        bne :+
        inc v+1
:
.endmacro
unpack: ldy #0
        lda (SRC),y
        sta END
        iny
        lda (SRC),y
        sta END+1
        clc                     ; SRC += 2; END += SRC
        lda SRC
        adc #2
        sta SRC
        bcc :+
        inc SRC+1
:       clc
        lda END
        adc SRC
        sta END
        lda END+1
        adc SRC+1
        sta END+1
@tok:   ldy #0
        lda (SRC),y
        sta TOK
        INC16 SRC
        lsr a
        lsr a
        lsr a
        lsr a
        sta LEN
        lda #0
        sta LEN+1
        lda LEN
        cmp #15
        bne @lits
@ext:   ldy #0
        lda (SRC),y
        tax
        INC16 SRC
        txa
        clc
        adc LEN
        sta LEN
        bcc :+
        inc LEN+1
:       cpx #255
        beq @ext
@lits:  lda LEN
        ora LEN+1
        beq @after
@lc:    ldy #0
        lda (SRC),y
        sta (DST),y
        INC16 SRC
        INC16 DST
        lda LEN
        bne :+
        dec LEN+1
:       dec LEN
        lda LEN
        ora LEN+1
        bne @lc
@after: lda SRC
        cmp END
        bne @more
        lda SRC+1
        cmp END+1
        beq @done
@more:  ldy #0
        lda (SRC),y
        sta OFF
        INC16 SRC
        lda (SRC),y
        sta OFF+1
        INC16 SRC
        sec                     ; MP = DST - offset
        lda DST
        sbc OFF
        sta MP
        lda DST+1
        sbc OFF+1
        sta MP+1
        lda TOK
        and #15
        clc
        adc #4
        sta LEN
        lda #0
        sta LEN+1
        lda TOK
        and #15
        cmp #15
        bne @mc
@mext:  ldy #0
        lda (SRC),y
        tax
        INC16 SRC
        txa
        clc
        adc LEN
        sta LEN
        bcc :+
        inc LEN+1
:       cpx #255
        beq @mext
@mc:    ldy #0
        lda (MP),y
        sta (DST),y
        INC16 MP
        INC16 DST
        lda LEN
        bne :+
        dec LEN+1
:       dec LEN
        lda LEN
        ora LEN+1
        bne @mc
        jmp @tok
@done:  rts

hello:    .byte "ALTERED BEAST - loading...",13,10,0
nomaster: .byte "This version needs a BBC Master 128",13,10,0
script:
.include "bootscript.inc"
