.area HOOKS (ABS,CODE)
; Descriptor lookup and offset mask
.org 0x328b
    .db 0x70
.org 0x3f56
    lcall 0x2a79
.org 0x3f61
    nop
.org 0xa8c1
    lcall 0x2a79
    .db 0,0,0,0,0,0,0,0,0
; Contrast uses a 62-step scale
.org 0xdb6b
    mov a,#31
    sjmp 0xdb74
    .db 0,0,0,0,0
.org 0xe473
    .db 31
.org 0xe47a
    .db 31

; Preserve unused instruction tails for binary compatibility with v1.7.0.
.org 0x299a
    .db 0x2b,0x08
.org 0x2b94
    .db 0x88
.org 0x2ded
    .db 0x8f,0x8c,0x8f
.org 0x7f9a
    .db 0x0c,0
