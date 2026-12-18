.area VALIDATION (ABS,CODE)
; Entry called with DPTR pointing to the requested service.
; The caller compares A against R7 and checks R6 for carry.
.org 0x2a9d
    lcall 0x318b
    cjne a,0x07,return
    cjne a,#0x42,live
    inc dptr
    inc dptr
    movx a,@dptr
    jnz reject
    sjmp page
live:
    cjne a,#0x41,return
page:
    ljmp verify_page
.org 0x2ab3
return:
    ret
reject:
    clr a
    ret

; The application requests frame zero. Apply the same rule to the
; per-PID formatter and selection filter, before optional mask checks.
.org 0x2b16
frame:
    cjne r7,#2,normal
    inc dptr
    movx a,@dptr
    jnz bad
normal:
    ljmp 0x2ae5
bad:
    ; Equality in CJNE cleared carry.
    ret

; Store four bytes at 01BD + page / 8. The caller initializes the
; complete map once. Invalid replies never touch it.
.org 0xbea9
    mov dptr,#0x03d9
    lcall 0x2a9d
    xrl a,r7
    jz accepted
    mov dptr,#0x03e3
    movx a,@dptr
    dec a
    movx @dptr,a
    jnz 0xbe94
    ret
accepted:
    mov dptr,#0x03dd
    movx a,@dptr
    rr a
    rr a
    rr a
    add a,#0xbd
    mov r7,a
    mov dptr,#0x03e4
    movx a,@dptr
    add a,#0x2c
    mov r6,a
    mov r5,#4
copy:
    mov dph,#0
    mov dpl,r6
    movx a,@dptr
    mov dph,#1
    mov dpl,r7
    movx @dptr,a
    inc r6
    inc r7
    djnz r5,copy
    jnb acc.0,exit
    mov dptr,#0x03dd
    movx a,@dptr
    add a,#32
    movx @dptr,a
    jnz 0xbe8e
exit:
    ret
verify_page:
    mov dptr,#0x002c
    movx a,@dptr
    mov r5,a
    mov dptr,#0x03dd
    movx a,@dptr
    xrl a,r5
    jnz invalid
    mov dptr,#0x017a
    movx a,@dptr
    xrl a,#3
    add a,#255
    mov a,r7
    addc a,#0xc8
    mov r5,a
length:
    mov dptr,#1
    movx a,@dptr
    clr c
    subb a,r5
    jc invalid
    mov a,r7
    ret
invalid:
    clr a
    ret
