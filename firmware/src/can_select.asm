.area CAN_SELECT (ABS,CODE)
; The grouping pass has populated the source list and counted unique ECUs.
.org 0x7f6c
    mov r6,#0
    mov dptr,#0x039a
    movx a,@dptr
    jnz choose
    ret
choose:
    jb 0x13,source
    mov dptr,#0x03a3
    movx a,@dptr
    jz source
    ; A directed request has at most one result, irrespective of how
    ; many ECUs answered. The assembly loop still sees every raw frame.
    mov dptr,#0x0386
    movx @dptr,a
    mov dptr,#0x039a
    mov a,#1
    movx @dptr,a
source:
    lcall 0xb5a1
    movx a,@dptr
    mov dptr,#0x04a2
    movx @dptr,a
    clr a
    inc dptr
    movx @dptr,a
    inc dptr
    movx @dptr,a
    lcall 0x2a0c
    sjmp 0x7f9c
.org 0x8082
    movx a,@dptr
    jnz valid
    ljmp 0x2a60
valid:
    mov r7,a
    mov dptr,#0x049f
    lcall 0xb5c1
    mov a,r7
    movx @dptr,a
    mov dptr,#0x049f
    movx a,@dptr
    mov r6,a
    mov dptr,#0x039a
    movx a,@dptr
    xrl a,r6
    jz done
    ljmp source
done:
    ; Downstream iterators need the number of assembled messages.
    mov 0x31,r6
    mov r7,#0
copy:
    mov a,r7
    add a,#0xdd
    mov dpl,a
    clr a
    addc a,#4
    mov dph,a
    movx a,@dptr
    mov r6,a
    mov a,r7
    add a,#0x28
    lcall 0xb5c6
    mov a,r6
    movx @dptr,a
    inc r7
    cjne r7,#0xdc,copy
    ret

; The receiver clears nine source slots beginning at 0386. Do not write
; beyond that allocation. A repeated source at capacity is still valid.
.org 0x7f0f
    mov r5,a
    mov dptr,#0x039a
    movx a,@dptr
    mov r7,a
    mov r6,#0
scan:
    mov a,r6
    xrl a,r7
    jz append
    lcall 0xb5a1
    movx a,@dptr
    xrl a,r5
    jz 0x7f59
    inc r6
    sjmp scan
append:
    mov a,r7
    clr c
    subb a,#9
    jc space
    ljmp 0x2a60
space:
    mov dptr,#0x039a
    mov a,r7
    inc a
    movx @dptr,a
    lcall 0xb5a1
    mov a,r5
    movx @dptr,a
    sjmp 0x7f59
