; Preserve the stock battery input selection. The bottom seven rows
; form the body, bit zero is the terminal, column six is spacing.
.area BATTERY (ABS,CODE)
.org 0x36ba
    .db 0xfe,0x82,0x83,0x82,0xfe,0x00   ; 8A outline
    .db 0xfe,0xfe,0xff,0xfe,0xfe,0x00   ; 8B filled
