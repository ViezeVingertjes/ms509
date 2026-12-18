rows=0x2ba6
; MS509 M45PE16: extend the existing PID and string lookups.
.area SENSORS (ABS,CODE)
.org 0x2a79
lookup:
    cjne a,#168,cmp
cmp:
    jc original
    subb a,#168
    mov b,#13
    mul ab
    add a,#<rows
    mov r1,a
    mov a,#>rows
    addc a,b
    mov r2,a
    ret
original:
    mov b,#6
    mul ab
    add a,#0x27
    mov r1,a
    mov a,#2
    addc a,b
    mov r2,a
    ret
    ljmp 0x29f1
.org 0x2ab3
return:
.org 0x2ab6
; The original table stores unit alternates with bit 7 set.
; These two high-numbered requests can collide with existing alternates.
request:
    mov a,r2
    clr c
    subb a,#0x2b
    jnc extended_pid
    lcall 0x17b0
    sjmp mask
extended_pid:
    lcall 0x17b0
    cjne a,#0x87,check9b
    ret
check9b:
    cjne a,#0x9b,mask
    ret
mask:
    anl a,#0x7f
    ret
variant:
    mov a,r2
    clr c
    subb a,#0x2b
    jnc extended_variant
    ljmp 0x17b0
extended_variant:
    lcall 0x17b0
    cjne a,#0x87,alt9b
    clr a
    ret
alt9b:
    cjne a,#0x9b,return
    clr a
    ret
; Low nibble of field byte = support mask, high bits = payload offset.
; Original descriptors use zero as their support mask.
supported:
    mov dptr,#1
    lcall 0x17c9
    mov r5,a
    anl a,#15
    jz yes
    mov r6,a
    mov dptr,#0x002d
    cjne r7,#1,freeze
    sjmp validate
freeze:
    inc dptr
validate:
    movx a,@dptr
    anl a,r6
    jz no
 .org 0x2b21
yes:
.org 0x2b23
no:
    clr c
    ret
select:
    mov dptr,#0x03b9
    movx a,@dptr
    mov r7,a
    mov dptr,#0x03be
    lcall 0x2eca
    lcall 0x299c
    jc accept
    ljmp 0x8e9a
accept:
    ljmp 0x8d59
format:
    lcall 0x299c
    jnc missing
    mov dptr,#0x0496
    ljmp 0x6dab
missing:
    mov r3,#0xff
    mov r2,#>dash
    mov r1,#<dash
    ret
dash:
    .ascii "--"
    .db 0
; Flip sign bit of pressure word, then scale and subtract 327.68.
high:
    movx a,@dptr
    cjne r5,#0x92,unsigned
    xrl a,#0x80
unsigned:
    mov r6,a
    inc dptr
    ret
.org 0x8ce0
    lcall request
    nop
    nop
.org 0xbf1b
    lcall request
    nop
    nop
.org 0x8d06
    lcall variant
.org 0x8d53
    ljmp select
.org 0x6da8
    ljmp format
.org 0x6e00
    lcall high
.org 0x2a0c
initcan:
    inc dptr
    movx @dptr,a
    mov dptr,#0x04a0
    movx @dptr,a
    ret
checkcan:
    mov r4,a
    mov dptr,#0x04a4
    movx a,@dptr
    jz initial
    inc dptr
    movx a,@dptr
    jz bad
    dec dpl
    movx a,@dptr
    clr c
    subb a,#2
    mov b,#7
    div ab
    anl a,#15
    orl a,#0x20
    cjne a,0x04,bad
    ljmp 0x801f
initial:
    mov a,r4
    jz bad
    cjne a,#0x10,single
    ljmp 0x7fc8
single:
    clr c
    subb a,#8
    jnc bad
    ljmp 0x803d
fflen:
    movx a,@dptr
    clr c
    subb a,#8
    jc bad
    subb a,#132
    jnc bad
    movx a,@dptr
    inc a
    mov dptr,#0x04a5
    ljmp 0x7fdb
finished:
    mov dptr,#0x04a5
    movx a,@dptr
    jnz bad
    dec dpl
    ljmp 0x8082
bad:
    clr a
    mov 0x31,a
    mov dptr,#0x039a
    movx @dptr,a
    mov dptr,#0x2b
    movx @dptr,a
    ret
.org 0x7fc3
    ljmp checkcan
.org 0x7fd6
    ljmp fflen
.org 0x807f
    ljmp finished
