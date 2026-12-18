.area PERMANENT (ABS,CODE)
; A CAN-only third menu item, separate from the two recorded lists.
.org 0x9513
    mov r3,#0xff
    lcall menu
    nop
.org 0x9539
    nop
    nop
    nop
.org 0x9654
    ljmp save
.org 0xeb3c
    ljmp empty

; Load titles from the same table as the CAN menu.
.org 0x2fd2
    .db <(entries-2)
.org 0x2fd8
    .db >(entries-2)

.org 0x0a91
entries:
    .db 0,2,0,3,0xf1,0x71,0,0
permanent:
    .db 1,10
menu:
    lcall 0x320f
    jnz original
    mov r2,#>entries
    mov r1,#<entries
    ret
original:
    mov r2,#0x0f
    mov r1,#0xef
    ret

.org 0x0912
    .ascii "No perm. DTCs"
    .db 0
.org 0x0940
    mov r5,#9
    cjne r6,#0xf1,stock
    mov 0x00,r7
    sjmp copy
stock:
    cjne r6,#0,normal
    cjne r7,#239,normal
    mov r5,#7
    mov r0,#<airflow
copy:
    mov r7,#0
loop:
    mov dph,r5
    mov dpl,r0
    mov a,r7
    movc a,@a+dptr
    mov r4,a
    mov a,r7
    add a,#0x76
    mov dpl,a
    mov dph,#2
    mov a,r4
    movx @dptr,a
    jz done
    inc r7
    sjmp loop
done:
    ljmp 0xcb3f
normal:
    ljmp 0x2b59
.org 0x0751
airflow:
    .ascii "MAF lb/min"
    .db 0
.org 0x0971
    .ascii "Permanent DTCs"
    .db 0

.org 0x93fb
save:
    jnb 0x14,skip
    mov dptr,#0x03b3
    movx a,@dptr
    cjne a,#3,record
skip:
    ljmp 0x96c1
record:
    dec a
    mov r7,a
    lcall 0xda35
    ljmp 0x9657

.org 0x955c
    clr a
    mov dptr,#0x03b5
    movx @dptr,a
    mov dptr,#0x03b3
    movx a,@dptr
    cjne a,#1,request
    lcall 0x320f
    jz request
    lcall 0x3308
    mov r2,#0xde
    mov r1,#0x86
    lcall 0xad95
    mov 0x34,#8
    mov dptr,#0x03a3
    movx a,@dptr
    mov r7,a
    lcall 0xc4be
    mov dptr,#0x002d
    movx a,@dptr
    anl a,#127
    jnz delay
    ljmp 0x95f8
delay:
    mov r7,#50
    mov r6,#0
    lcall 0xe2e7
    sjmp request
request:
    mov dptr,#0x03b3
    movx a,@dptr
    cjne a,#1,second
    mov r2,#0xd4
    mov r1,#0x75
    sjmp send
second:
    cjne a,#2,third
    mov r2,#0xde
    mov r1,#0xd1
    sjmp send
third:
    cjne a,#3,error
    lcall 0x320f
    jnz error
    mov r2,#>permanent
    mov r1,#<permanent
send:
    mov dpl,r1
    mov dph,r2
    mov a,#1
    movc a,@a+dptr
    mov dptr,#0x061a
    movx @dptr,a
    lcall 0x96cd
    jc ready
    lcall 0x320f
    jnz ready
    lcall 0x33be
    jnc ready
    cpl 0x0f
    sjmp request
ready:
    mov dptr,#0x061a
    movx a,@dptr
    mov r7,a
    lcall 0xc42f
    ljmp 0x95f8
error:
    clr a
    mov 0x31,a
    sjmp ready
empty:
    cjne a,#3,pending_empty
    mov r4,#0xf1
    mov r5,#0x12
    ljmp 0xeb40
pending_empty:
    mov r4,#2
    mov r5,#0xf4
    ljmp 0xeb40
.org 0x96e2
    mov a,0x31
    jz retry
    mov dptr,#0x061a
    movx a,@dptr
    add a,#0x40
    mov r6,a
    mov dptr,#0x002b
    movx a,@dptr
    xrl a,r6
    jnz retry
    setb c
    ret
retry:
    clr c
    ret
