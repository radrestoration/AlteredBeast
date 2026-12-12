; our replacements for what the C64 hardware files provided to the game logic (first version: stubs + the scroll tick, for the headless equivalence test)
HAL_INITSFX:    rts
HAL_INTSFX:     rts
WAITFRAME:      rts
SCREENOFF:      rts
COPYINSPRITES:  rts
JOYGET:         rts             ; the harness writes UP/DOWN/LEFT/RIGHT/FIRE; real input comes later
DONTSCROLL = $0F00
CO0 = $0F02
CO1 = $0F04
CO2 = $0F06
CO3 = $0F08
SPRITETHERE = $0F0A


TICKCNT: .res 1
EXPOK:   .byte $FF      ; no renderer: the grave explosion never waits for a picture

CHECKPLAYER:    rts             ; high-score table insert (X0): not in the first version
NAMES:          .res 8
