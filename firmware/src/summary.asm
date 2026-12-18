; Connection status. Keep the original module list, driver and LCD formatters.
.area SUMMARY (ABS,CODE)
.org 0x9322
    mov dptr,#0x060a
    mov r7,#16
    clr a
wipe:
    movx @dptr,a
    inc dptr
    djnz r7,wipe
    mov dptr,#0x03b5
    movx @dptr,a
    mov dptr,#0x01a6
    movx a,@dptr
    clr c
    subb a,#10
    jnc failed
module:
    mov dptr,#0x03b5
    movx a,@dptr
    mov r6,a
    mov dptr,#0x01a6
    movx a,@dptr
    xrl a,r6
    jnz select
    ljmp totals
select:
    mov a,#0x7d
    add a,r6
    lcall 0x3292
    mov dptr,#0x03a3
    movx @dptr,a
    mov r5,a
    ; A repeated module ID cannot be counted twice.
duplicate:
    mov a,r6
    jz start
    dec r6
    add a,#0x7c
    lcall 0x3292
    xrl a,r5
    jz failed
    sjmp duplicate
start:
    mov dptr,#0x03b3
    mov a,#3
    movx @dptr,a
retry:
    ; Preserve stock request timing and the selected module address.
    mov r2,#0xde
    mov r1,#0x83
    lcall 0x3270
    mov r5,#1
    lcall 0xe8e3
    lcall 0x3007
    mov r2,#1
    mov r1,#0xa9
    lcall 0xad95
    lcall 0x31c4
    lcall 0x8800
    lcall status_ok
    jc good
    mov dptr,#0x03b3
    movx a,@dptr
    dec a
    movx @dptr,a
    jnz retry
failed:
    mov dptr,#0x0617
    mov a,#1
    movx @dptr,a
    ljmp 0x9414
good:
    mov r0,#0x2d
    mov r1,#0xa9
copy:
    mov dph,#0
    mov dpl,r0
    movx a,@dptr
    mov dph,#1
    mov dpl,r1
    movx @dptr,a
    inc r0
    inc r1
    cjne r0,#0x31,copy
    ; Spark and compression ignition assign different meanings to C/D.
    mov dptr,#0x01aa
    movx a,@dptr
    anl a,#8
    mov r7,a
    mov dptr,#0x03b5
    movx a,@dptr
    mov dptr,#0x0618
    jz first
    movx a,@dptr
    xrl a,r7
    jnz failed
first:
    mov a,r7
    movx @dptr,a
    clr 0x00
    lcall 0xd08a
    mov dptr,#0x01ef
    movx a,@dptr
    mov r7,a
    mov dptr,#0x0616
    movx a,@dptr
    add a,r7
    jc failed
    movx @dptr,a
    ; Maximum per slot: incomplete > complete > unsupported. OR the MIL.
    mov r0,#0xdf
    mov r1,#0x0a
merge:
    mov dph,#1
    mov dpl,r0
    movx a,@dptr
    mov r7,a
    mov dph,#6
    mov dpl,r1
    movx a,@dptr
    clr c
    subb a,r7
    jnc next
    mov a,r7
    movx @dptr,a
next:
    inc r0
    inc r1
    cjne r1,#0x16,merge
    mov dptr,#0x03b5
    movx a,@dptr
    inc a
    movx @dptr,a
    ljmp module

.org 0x944a
    mov dptr,#0x0617
    movx a,@dptr
    jz valid
    mov dptr,#0x03b3
    mov a,#2
unavailable:
    movx @dptr,a
    mov r5,a
    mov r3,#158
    mov r2,#0
    mov a,#4
    lcall 0x3392
    mov r7,a
    lcall 0xe662
    mov dptr,#0x03b3
    movx a,@dptr
    inc a
    cjne a,#7,unavailable
    ljmp 0x9509
valid:
    mov dptr,#0x03b5
    mov a,#0x10
    movx @dptr,a
    ljmp 0x94a0

.org 0x09e0
status_ok:
    mov a,0x31
    jz bad
    mov dptr,#0x002b
    movx a,@dptr
    cjne a,#0x41,bad
    inc dptr
    movx a,@dptr
    cjne a,#1,bad
    mov dptr,#0x017a
    movx a,@dptr
    mov dptr,#0x0029
    mov r7,#9
    cjne a,#3,legacy
    sjmp source
legacy:
    inc dptr
    inc r7
source:
    movx a,@dptr
    mov r6,a
    mov dptr,#0x03a3
    movx a,@dptr
    xrl a,r6
    jnz bad
    mov dptr,#1
    movx a,@dptr
    xrl a,r7
    jnz bad
    setb c
    ret
bad:
    clr c
    ret
totals:
    mov dptr,#0x060a
    movx a,@dptr
    mov dptr,#0x01df
    movx @dptr,a
    mov dptr,#0x0616
    movx a,@dptr
    mov dptr,#0x01ef
    movx @dptr,a
    clr a
    inc dptr
    movx @dptr,a
    inc dptr
    movx @dptr,a
    inc dptr
    movx @dptr,a
    mov r0,#0x0b
count:
    mov dph,#6
    mov dpl,r0
    movx a,@dptr
    add a,#0xf0
    mov dpl,a
    mov dph,#1
    movx a,@dptr
    inc a
    movx @dptr,a
    inc r0
    cjne r0,#0x16,count
    ljmp 0x9414

; English overview. Preserve the resource lookup for other languages.
.org 0x943d
    lcall caption
.org 0x9478
caption:
    mov dptr,#0x0104
    movx a,@dptr
    cjne a,#2,local
    mov a,r5
    add a,#0xfe
    swap a
    add a,#0x44
    mov r1,a
    mov r2,#0x0a
    mov r3,#0xff
    mov dptr,#0x04ce
    clr a
    movx @dptr,a
    inc dptr
    movx @dptr,a
    ljmp 0xb2ad
local:
    ljmp 0xe662
.org 0x0a44
    .ascii "Check engine"
    .db 0
.org 0x0a54
    .ascii "Stored codes"
    .db 0
.org 0x0a64
    .ascii "Unsupported"
    .db 0
.org 0x0a74
    .ascii "Tests complete"
    .db 0
.org 0x0a84
    .ascii "Not complete"
    .db 0
