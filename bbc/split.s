; part of low.s (one translation unit: included from there)
; ================================================================================================ the CRTC split
; The field (312 lines) is shown as two CRTC frames, so the status panel sits still at PANSCR while the playfield scrolls by its start address in the 16 KB ring:
;   part A, lines 0-159:   the playfield, 20 char rows from rs (R4 = 19, R6 = 20, R7 = 127: no vsync)
;   part B, lines 160-311: the panel, 5 char rows from PANSCR, then 14 blank rows with the vsync at line 248 as before (R4 = 18, R6 = 5, R7 = 11)
; The start address of a frame is taken when it begins, and R4 / R6 / R7 count within the frame being shown, so each part's values are written while it is shown:
; the user VIA's timer 2 (one shot) interrupts once in each part, at about line 6 and line 164.  Both are timed from timer 1 (free running at the field period,
; lined up with the vsync: scroll.s), so a late interrupt does not drift.  The deadlines are line 40 (part A's R6) and line 200 (part B's R6): the OS is held off
; while the screen is paged in (OS_HOLD), so only the OS's own handler and short sei sections can delay the split.  step_commit writes the new start address
; itself (set_crtc), below the panel, as before.
; The handler and its variables live below LOW (RAMI), copied there by split_on: they keep running while a stage change loads a new LOW.
UV_T1CH  = $FE65
UV_T2CL  = $FE68
UV_T2CH  = $FE69
UV_ACR   = $FE6B
UV_IFR   = $FE6D
UV_IER   = $FE6E
IRQ1V    = $0204
IRQ_SAVA = $FC                     ; (the OS keeps A here on an interrupt)
FPERIOD  = 19968                   ; timer 1's period (us) = the field
.define TGT(line) (19966 - (((line) + 312 - 248) .mod 312) * 64)   ; timer 1's count when the beam starts `line` (timer 1 starts at 19966 at the vsync, line 248)
TGT_A    = TGT(6)
TGT_B    = TGT(164)
PANSA    = PANSCR / 8               ; the panel's CRTC start address
.assert (FPERIOD & $FF) = 0, error, "split: the period is added to the high byte only"

.macro CRTC_SET reg, val            ; (A only)
    lda #reg
    sta CRTC_A
    lda val
    sta CRTC_D
.endmacro

.segment "IRQH"
split_irq:
    lda UV_IFR
    and #$20
    bne :+
    jmp (oldirq)                   ; not timer 2: the OS's
:   txa
    pha
    ldx #4                         ; part A's registers (table entries 4..0), or part B's (10..6)
    lda sph
    beq @r
    ldx #10
@r: lda sregs,x
    bmi @d
    sta CRTC_A
    lda svals,x
    sta CRTC_D
    dex
    bpl @r
@d: lda sph                        ; the other part next: timer 2 := the time until timer 1 counts down to its target (from timer 1's high byte: +-128 us, 2 lines)
    eor #1
    sta sph
    tax
    lda #$80
    sec
    sbc stgl,x
    sta UV_T2CL
    lda UV_T1CH
    sbc stgh,x
    bcs :+
    adc #>FPERIOD                  ; (carry clear: once round the field)
:   sta UV_T2CH                    ; (starts timer 2 and clears its flag)
    pla
    tax
    lda IRQ_SAVA
    rti
; part A (the playfield) is being shown: its length (20 rows), no vsync in it, and part B's start (the panel).  Part B is being shown: 19 rows, 5 of them shown,
; the vsync at its row 11 (line 248), and part A's start (the playfield's left column, kept by set_crtc).
sregs:  .byte 4, 6, 7, 12, 13, $80, 4, 6, 7, 12, 13
svals:  .byte 19, 20, 127, >PANSA, <PANSA, 0, 18, 5, 11
sa_hi:  .byte 0
sa_lo:  .byte 0
stgl:   .byte <TGT_A, <TGT_B
stgh:   .byte >TGT_A, >TGT_B
sph:    .byte 0                    ; 0: the next interrupt is part A's, 1: part B's
oldirq: .word 0
.segment "LOW"
.import __IRQH_LOAD__, __IRQH_RUN__, __IRQH_SIZE__

split_on:                          ; (the CRTC shows one frame of the playfield: the first interrupt makes it part A)
    sei
    ldx #<(__IRQH_SIZE__ - 1)
:   lda __IRQH_LOAD__,x
    sta __IRQH_RUN__,x
    dex
    bpl :-
    lda IRQ1V
    sta oldirq
    lda IRQ1V+1
    sta oldirq+1
    lda #<split_irq
    sta IRQ1V
    lda #>split_irq
    sta IRQ1V+1
    lda UV_ACR                     ; timer 2 one shot
    and #<~$20
    sta UV_ACR
    lda #1                         ; (the interrupt routine's scheduling, as if part B's had just run: the next is part A's)
    sta sph
    lda #$80
    sec
    sbc #<TGT_A
    sta UV_T2CL
    lda UV_T1CH
    sbc #>TGT_A
    bcs :+
    adc #>FPERIOD
:   sta UV_T2CH
    dec sph
    lda #$A0                       ; timer 2's interrupt on
    sta UV_IER
    cli
    rts

split_off:                         ; back to one frame (20 rows of the playfield), the OS's interrupt handler alone; nothing if the split is not on
    lda IRQ1V
    cmp #<split_irq
    bne @x
    lda IRQ1V+1
    cmp #>split_irq
    bne @x
    sei
    lda #$20
    sta UV_IER
    lda oldirq
    sta IRQ1V
    lda oldirq+1
    sta IRQ1V+1
    CRTC_SET 4, #38
    CRTC_SET 6, #20
    CRTC_SET 7, #31
    CRTC_SET 12, sa_hi
    CRTC_SET 13, sa_lo
    cli
@x: rts
.assert __IRQH_SIZE__ <= 128, lderror, "split: the handler is copied with an 8-bit count"
