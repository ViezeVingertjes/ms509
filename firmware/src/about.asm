.area ABOUT (ABS,CODE)
; Suppress the factory burn-date label. This screen describes the app build.
.org 0xc397
    lcall caption
.org 0xc3a3
    mov r2,#0x2d
    mov r1,#0xba
.org 0xc3bf
    ; Read only the original serial field and terminate before rendering it.
    mov dptr,#0x04d3
    mov a,#1
    movx @dptr,a
    inc dptr
    mov a,#2
    movx @dptr,a
    inc dptr
    mov a,#0x76
    movx @dptr,a
    mov r3,#10
    mov r2,#0
    clr a
    mov r5,a
    mov r4,a
    mov r7,#0xfe
    mov r6,#0x1f
    lcall 0xcff2
    mov dptr,#0x0276
    mov r7,#10
scan:
    movx a,@dptr
    clr c
    subb a,#0x20
    jc finish
    jz advance
    cjne a,#4,ascii
    sjmp finish
ascii:
    clr c
    subb a,#95
    jnc finish
advance:
    inc dptr
    djnz r7,scan
finish:
    clr a
    movx @dptr,a
    lcall 0xcb3f
    mov r5,#2
    mov r7,#66
    lcall 0xb2ad
    mov r2,#>date
    mov r1,#<date
    lcall 0xdb0a
    mov r5,#3
    mov r7,#0
    lcall 0xb2ad
    ljmp 0xec18
caption:
    cjne r5,#3,draw
    ret
draw:
    ljmp 0xe662
date:
    .ascii "Built    : 2026-12-18"
    .db 0
