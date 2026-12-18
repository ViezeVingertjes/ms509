.area LABELS (ABS,CODE)
.org 0x2b59
    cjne r6,#0xf0,standard
    mov a,r7
    subb a,#156
    jnc check
    mov a,r7
check:
    cjne a,#24,bound
bound:
    jnc vendor
lookup:
    mov b,#9
    mul ab
    mov r0,a
    ; A full slot uses byte ten in the output buffer as terminator.
    mov dptr,#0x027f
    clr a
    movx @dptr,a
    mov r7,a
    ljmp copy
standard:
    mov a,r6
    jnz high
    cjne r7,#184,units
    mov a,#23
    sjmp lookup
high:
    cjne a,#3,vendor
units:
    mov a,r7
    anl a,#0xfe
    cjne a,#96,vendor
    mov a,r7
    add a,#181
    sjmp lookup
vendor:
    mov 0x05,r7
    mov 0x04,r6
    ljmp 0xd588
.org 0x2dc1
copy:
    mov dptr,#0x2ceb
    mov a,r0
    movc a,@a+dptr
    mov r5,a
    mov a,r7
    add a,#0x76
    mov dpl,a
    mov dph,#2
    mov a,r5
    movx @dptr,a
    jz finish
    inc r0
    inc r7
    cjne r7,#9,copy
finish:
    ljmp 0xcb3f
