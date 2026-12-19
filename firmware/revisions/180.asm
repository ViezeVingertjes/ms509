.area RECORDINGS (ABS,CODE)
; The main menu keeps the existing cursor and language resources.
; Separate standalone playback from Review Data and the vehicle link.
.org 0xe043
    mov dptr,#0x03af
    mov a,#1
    movx @dptr,a
again:
    mov r3,#0xff
    mov r2,#>choices
    mov r1,#<choices
    mov dptr,#0x03af
    movx a,@dptr
    mov dptr,#0x03de
    movx @dptr,a
    mov r7,#169
    mov r6,#0
    lcall 0x78dc
    mov a,r7
    dec a
    clr c
    subb a,#7+batch
    jnc exit
    mov dptr,#0x03af
    mov a,r7
    movx @dptr,a
    dec a
    lcall action
    clr a
    mov dptr,#0x017a
    movx @dptr,a
    sjmp again
exit:
    ret
action:
    mov b,#3
    mul ab
    mov dptr,#targets
    jmp @a+dptr
targets:
    ljmp 0x9acf
    ljmp 0xe83c
    ljmp 0xb173
    ljmp 0x9e18
    ljmp 0x9fb5
    ljmp 0xe244
    ljmp 0xc369
.if batch
    ljmp 0x3920
.endif
.org 0x38d0
choices:
    .db 0,88,0,23,0,90,0,91,0,89,0,92,0,93
.if batch
    .db 0xf2,0x0f
.else
    .db 0,0
.endif

; Replace the star in Select Memory with the actual count of stored
; frames. The native picker has just read this word from slot page +2.
.org 0x7b5f
    lcall count
    sjmp 0x7b6e
.org 0x38e0
    .db 0,0
count:
    mov a,r6
    jnz invalid
    mov a,r7
    clr c
    subb a,#61
    jnc invalid
    mov a,r7
    mov b,#10
    div ab
    add a,#48
    mov r3,a
    mov a,b
    add a,#48
    sjmp digits
invalid:
    mov r3,#63
    mov a,r3
digits:
    push acc
    mov a,r4
    lcall 0xa9f6
    mov r7,#90
    lcall 0xecf5
    pop 0x03
    mov dptr,#0x03e2
    movx a,@dptr
    lcall 0xa9f6
    mov r7,#96
    ljmp 0xecf5

; The original 03e9 list collides with AC45's 0425 scratch at entry 61.
; Playback is offline. Reuse the idle CAN assembly buffer (04dd..05b8).
.org 0x4d4e
    mov a,#4
    movx @dptr,a
    inc dptr
    mov a,#0xdd
.org 0x4d86
    lcall check_count
    jnc 0x4ddb
.org 0x7b64
check_count:
    mov dptr,#0x03dc
    movx a,@dptr
    mov r3,a
    dec a
    clr c
    subb a,#150
    ret
