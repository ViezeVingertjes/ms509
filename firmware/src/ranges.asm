snapshot=0x1
code_base=0x760
query_base=0x830
cache=0x600
; Native float result at 04A8. Apply range adjustments after the original
; conversion so that the original signed offset and unit variant survive.
.area RANGES (ABS,CODE)
.org 0x6eb8
    ljmp adjust
.org code_base
adjust:
.if snapshot
    lcall matches_service
    jnz skip
.else
    mov dptr,#0x002b
    movx a,@dptr
    cjne a,#0x41,skip
    .endif
    sjmp current
skip:
    ljmp 0x6f50
current:
    mov dptr,#0x002c
    movx a,@dptr
    mov r7,#3
    cjne a,#11,air
    sjmp apply
air:
    inc r7
    cjne a,#16,oxygen
    sjmp apply
oxygen:
    mov r7,#0
    cjne a,#0x44,wide
    sjmp apply
wide:
    mov r6,a
    anl a,#0xef
    clr c
    subb a,#0x24
    clr c
    subb a,#8
    jnc finish
    mov dptr,#0x0496
    lcall 0x2eca
    mov dptr,#1
    lcall 0x17c9
    jz apply
    inc r7
    mov a,r6
    jnb acc.4,apply
    inc r7
apply:
    ; Each advertised profile is required only for its own fields.
    mov r4,#2
    cjne r7,#4,profile
    dec r4
profile:
    mov dptr,#cache+6
    movx a,@dptr
    anl a,r4
    jz finish
    inc dptr
    movx a,@dptr
    anl a,r4
    jz missing
    inc dptr
    movx a,@dptr
    mov r5,a
    mov dptr,#0x017a
    movx a,@dptr
    xrl a,r5
    jnz missing
    lcall sender
    mov dptr,#cache+5
    movx a,@dptr
    xrl a,r5
    jnz missing
    mov dptr,#cache
    mov a,r7
    add a,dpl
    mov dpl,a
    movx a,@dptr
    jz finish
    mov r4,a
    push 0x07
    clr a
    lcall 0x1442
    pop acc
    rl a
    rl a
    add a,#<factors
    mov dpl,a
    clr a
    addc a,#>factors
    mov dph,a
    lcall 0x1de2
    lcall 0x1225
    mov dptr,#0x04a8
    lcall 0x1dc9
    lcall 0x1225
    mov dptr,#0x04a8
    lcall 0x1b97
finish:
    ljmp 0x6f50
missing:
    ljmp 0x2b46
factors:
    .db 0x3f,0x00,0x00,0x80
    .db 0x3e,0x00,0x00,0x80
    .db 0x3c,0x00,0x00,0x00
    .db 0x3d,0x20,0xa0,0xa1
    .db 0x3c,0x7a,0x00,0xfa

; CAN buffer: ID hi, ID lo, size, service. Legacy: three header bytes.
sender:
    mov dptr,#0x017a
    movx a,@dptr
    mov dptr,#0x0029
    cjne a,#3,legacy
    sjmp get
legacy:
    inc dptr
get:
    movx a,@dptr
    mov r5,a
    ret
.org 0x91ab
    lcall calibrate
.org query_base
reset:
    mov dptr,#cache
    clr a
.if snapshot
    mov r7,#10
.else
    mov r7,#9
.endif
clear:
    movx @dptr,a
    inc dptr
    djnz r7,clear
    ret
calibrate:
    lcall 0xbe25
    lcall reset
    mov dptr,#0x017a
    movx a,@dptr
    mov dptr,#cache+8
    movx @dptr,a
    mov dptr,#0x03d9
    movx a,@dptr
.if snapshot
    cjne a,#1,check_frame
    sjmp remember
check_frame:
    cjne a,#2,end
remember:
    mov dptr,#cache+9
    movx @dptr,a
.else
    cjne a,#1,end
.endif
    mov dptr,#0x01c6
    movx a,@dptr
    anl a,#3
    jz end
    mov dptr,#cache+6
    movx @dptr,a
    jnb acc.1,flow
    mov r5,#0x4f
    lcall request
    jnc flow
    mov dptr,#cache+5
    mov a,r5
    movx @dptr,a
    mov dptr,#cache+7
    mov a,#2
    movx @dptr,a
.if snapshot
    lcall payload
    mov r0,dpl
.else
    mov r0,#0x2d
.endif
    mov r1,#0
    mov r7,#4
save:
    mov dph,#0
    mov dpl,r0
    movx a,@dptr
    mov dph,#>cache
    mov dpl,r1
    movx @dptr,a
    inc r0
    inc r1
    djnz r7,save
flow:
    mov dptr,#cache+6
    movx a,@dptr
    jnb acc.0,end
    mov r5,#0x50
    lcall request
    jnc end
    mov dptr,#cache+7
    movx a,@dptr
    jz owner
    mov dptr,#cache+5
    movx a,@dptr
    xrl a,r5
    jnz end
owner:
    mov dptr,#cache+7
    movx a,@dptr
    orl a,#1
    movx @dptr,a
    mov dptr,#cache+5
    mov a,r5
    movx @dptr,a
.if snapshot
    lcall payload
.else
    mov dptr,#0x002d
.endif
    movx a,@dptr
    mov dptr,#cache+4
    movx @dptr,a
end:
    ret
.if snapshot
.org 0x980
payload:
    mov dptr,#cache+9
    movx a,@dptr
    add a,#0x2c
    mov dptr,#0
    mov dpl,a
    ret
matches_service:
    mov dptr,#cache+9
    movx a,@dptr
    orl a,#0x40
    mov r7,a
    mov dptr,#0x002b
    movx a,@dptr
    xrl a,r7
    ret
request:
    mov dptr,#cache+9
    movx a,@dptr
    mov r7,a
    lcall 0xded6
    lcall matches_service
    jnz invalid
    mov dptr,#cache+9
    movx a,@dptr
    mov r6,a
    cjne a,#2,check_pid
    mov dptr,#0x002d
    movx a,@dptr
    jnz invalid
check_pid:
    mov dptr,#0x002b
.else
request:
    mov r7,#1
    lcall 0xded6
    mov dptr,#0x002b
    movx a,@dptr
    cjne a,#0x41,invalid
.endif
    inc dptr
    movx a,@dptr
    mov r7,a
    mov dptr,#0x03c9
    movx a,@dptr
    xrl a,r7
    jnz invalid
    mov dptr,#0x017a
    movx a,@dptr
    xrl a,#3
    add a,#255
    clr a
.if snapshot
    addc a,#8
    add a,r6
.else
    addc a,#9
.endif
    mov r7,a
    mov dptr,#1
    movx a,@dptr
    xrl a,r7
    jnz invalid
    lcall sender
    setb c
    ret
invalid:
    clr c
    ret

; A new connection invalidates all scale bytes, including reconnects.
.org 0x7b89
    ljmp connect
.org 0x0920
connect:
    clr 0xab
    jb 0x02,reconnect
    lcall reset
    ljmp 0x7b8e
reconnect:
    ; Keep the required bits. A reconnect must never silently revert
    ; a nonstandard sensor to factory scaling before fresh discovery.
    mov dptr,#cache+7
    clr a
    movx @dptr,a
    ljmp 0x7bab
