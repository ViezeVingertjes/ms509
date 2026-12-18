buildid=0x9c
.area MAINT (ABS,CODE)
; 299c checks width on all responses, including the fields with masks.
; Keep the support-bit test, then return to the common length check.
.org 0x2afe
    sjmp valid
key:
    cjne r7,#0x7b,enter
    sjmp disable
enter:
    cjne r7,#0x6f,esc
    sjmp disable
esc:
    cjne r7,#0x5f,extra
    sjmp disable
extra:
    cjne r7,#0x7d,ignored
disable:
    ljmp 0xdac9
ignored:
    ret
.org 0x2b21
valid:
    setb c
    ret
; The stock 1ba3 consumes four literal bytes. Clear the complete counter
; explicitly before ageing the partial input across eight refresh intervals.
.org 0xc920
    mov dptr,#0x03ab
    clr a
    movx @dptr,a
    inc dptr
    movx @dptr,a
    lcall age
.org 0x298b
age:
    inc dptr
    movx @dptr,a
    inc dptr
    movx @dptr,a
    mov dptr,#0x0276
    movx a,@dptr
    add a,#32
    jnc store
    clr a
store:
    movx @dptr,a
    ret
; The extension table ends with PID 0 at 2cde. Never change that byte.
; An alternate final '?' requests a build code without changing mode.
.org 0x2cdf
identify:
    cjne a,#0x35,unknown
    cjne r5,#6,unknown
    mov r7,#buildid
    lcall 0xee54
unknown:
    ret
.org 0x2e06
    cjne r7,#0x7f,leave
    jbc 0x98,read
    ret
read:
    mov a,0x99
    mov r6,a
    mov dptr,#0x0276
    movx a,@dptr
    anl a,#7
    mov r5,a
    cjne a,#7,compare
compare:
    jnc reset
    add a,#(token-base)
    movc a,@a+pc
base:
    xrl a,r6
    jz match
    lcall identify
    mov r7,#0x7f
reset:
    clr a
    movx @dptr,a
    ret
match:
    inc r5
    cjne r5,#7,save
    mov r7,#0x7b
    lcall 0xee54
leave:
    ljmp key
save:
    mov a,r5
    movx @dptr,a
    ret
token:
    .ascii "RMC-PC\n"
