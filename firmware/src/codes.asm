.area CODES (ABS,CODE)
.org 0x95f8
    ljmp result
.org 0xc42f
parse:
    mov a,0x31
    jz invalid
    mov dptr,#0x017a
    movx a,@dptr
    cjne a,#3,legacy
    mov dptr,#0x039a
    movx a,@dptr
    xrl a,0x31
    jnz invalid
legacy:
    mov a,r7
    add a,#0x40
    mov r3,a
    mov r0,#0x28
    mov r1,#0
record:
    inc r1
    mov dph,#0
    mov dpl,r1
    movx a,@dptr
    mov r5,a
    add a,r0
    jc invalid
    mov dptr,#0x017a
    movx a,@dptr
    cjne a,#3,old
    inc r0
    lcall take
    mov r4,a
    lcall take
    add a,#3
    jc invalid
    xrl a,r5
    jnz invalid
    lcall take
    xrl a,r3
    jnz invalid
    lcall take
    mov r6,a
    clr c
    subb a,#31
    jnc invalid
    mov a,r6
    rl a
    add a,#5
    xrl a,r5
    jnz invalid
    mov 0x05,r6
    sjmp source
invalid:
    mov dptr,#0x03a9
    mov a,#255
    movx @dptr,a
    ret
old:
    ; Three header bytes, service, one to three pairs and checksum.
    mov a,r5
    clr c
    subb a,#7
    jc invalid
    subb a,#5
    jnc invalid
    mov a,r5
    jnb acc.0,invalid
    add a,#0xfb
    rr a
    mov r5,a
    inc r0
    inc r0
    lcall take
    mov r4,a
    lcall take
    xrl a,r3
    jnz invalid
source:
    mov dptr,#0x03a3
    movx a,@dptr
    jz pairs
    xrl a,r4
    jnz invalid
pairs:
    ljmp decode
take:
    mov dph,#0
    mov dpl,r0
    movx a,@dptr
    inc r0
    ret
status:
    lcall 0x08c4
    mov dptr,#0x002b
    movx a,@dptr
    cjne a,#0x41,unknown
    inc dptr
    movx a,@dptr
    cjne a,#1,unknown
    mov dptr,#1
    movx a,@dptr
    cjne a,#10,unknown
    mov dptr,#0x002d
    movx a,@dptr
    anl a,#127
    mov dptr,#0x0619
    movx @dptr,a
    ret
unknown:
    clr a
    mov dptr,#0x0619
    movx @dptr,a
    mov dptr,#0x002d
    inc a
    movx @dptr,a
    ret

.org 0xc734
    ljmp parse
decode:
    mov a,r5
    jz advance
    lcall take
    mov r6,a
    lcall take
    mov r7,a
    orl a,r6
    jz padding
    mov dptr,#0x03a9
    movx a,@dptr
    clr c
    subb a,#30
    jnc reject
    movx a,@dptr
    mov r2,a
    lcall 0x8bc0
    mov a,r2
    lcall 0x8bd1
    lcall 0x8ad7
    mov a,r6
    lcall 0x8b32
    mov a,r7
    movx @dptr,a
    lcall 0x8b42
    mov a,r4
    movx @dptr,a
    mov dptr,#0x03a9
    movx a,@dptr
    inc a
    movx @dptr,a
    djnz r5,decode
advance:
    mov dptr,#0x017a
    movx a,@dptr
    cjne a,#3,checksum
    sjmp more
checksum:
    inc r0
more:
    mov a,r1
    xrl a,0x31
    jz complete
    ljmp record
padding:
    mov dptr,#0x017a
    movx a,@dptr
    cjne a,#3,tail
reject:
    ljmp invalid
tail:
    dec r5
    mov a,r5
    jz advance
    lcall take
    jnz reject
    lcall take
    jnz reject
    sjmp tail
complete:
    mov dptr,#0x017a
    movx a,@dptr
    cjne a,#3,check_total
    ret
check_total:
    cjne r3,#0x43,ok
    mov dptr,#0x0619
    movx a,@dptr
    jz ok
    mov r6,a
    mov dptr,#0x03a9
    movx a,@dptr
    xrl a,r6
    jnz reject
ok:
    ret
result:
    mov dptr,#0x03a9
    movx a,@dptr
    cjne a,#255,show
    clr a
    movx @dptr,a
    mov r7,#79
    mov r6,#0
    lcall 0xebdb
    mov dptr,#0x0104
    movx a,@dptr
    cjne a,#2,local
    mov r3,#0xff
    mov r2,#>message
    mov r1,#<message
    mov r5,#3
    mov r7,#6
    lcall 0xb2ad
    sjmp waitkey
local:
    mov r3,#158
    mov r2,#0
    mov r5,#3
    mov r7,#0
    lcall 0xe662
waitkey:
    lcall 0xec18
    ljmp 0x9513
show:
    lcall 0x2fc9
    ljmp 0x95fb
.org 0x0900
message:
    .ascii "Codes unconfirmed"
    .db 0
; A multi-frame positive reply is complete when the CAN receiver returns it.
; Its byte length does not indicate a reason to switch addressing modes.
.org 0x33c6
    .db 4
