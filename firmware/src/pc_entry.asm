; Home owns the UART until a key wins.
.area UART (ABS,CODE)
.org 0xc907
    lcall home
.org 0xc92a
    lcall poll
.org 0xe1a1
    lcall label
    nop
    nop
    nop
.org 0xeb86
    lcall label
    nop
    nop
    nop
.org 0xdab4
label:
    mov r1,#<caption
    mov r2,#>caption
    lcall 0xdad0
    mov r5,#2
    mov r7,a
    ljmp 0xb2ad
caption:
    .ascii "MS509"
    .db 0
.org 0x2df0
home:
    lcall 0xeb75
    mov r6,#0xe1
    mov r7,#0
    lcall 0xe297
    mov dptr,#0x0276
    clr a
    movx @dptr,a
    mov 0x98,#0x50
    ret
poll:
    lcall 0xd2e0
.org 0xdac9
disable:
    mov 0x98,#0
    mov 0xc8,#0
    ret
