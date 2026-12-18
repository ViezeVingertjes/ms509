.area PACK (ABS,CODE)
; Keep row numbers stable. The 24 appended rows still use their original
; 13-byte layout. The first 168 use a one-byte coefficient pair offset.
.org 0x400f
    ljmp advance
.org 0x8dfb
    lcall advance
.org 0xa8db
    lcall nextrow
    nop
    nop
    nop
    nop
.org 0x6e6a
    lcall multiplier
.org 0x6e8d
    lcall multiplier
.org 0x6eb5
    lcall offset
.org 0x0700
advance:
    movx a,@dptr
    lcall stride
    clr a
    ljmp 0x18b3
nextrow:
    mov a,r2
    lcall stride
    mov a,b
    add a,r1
    mov r1,a
    clr a
    addc a,r2
    mov r2,a
    ret
stride:
    mov b,#13
    clr c
    subb a,#2
    clr c
    subb a,#5
    jnc original
    mov b,#6
original:
    ret
multiplier:
    mov a,r2
    clr c
    subb a,#0x2b
    jnc extended
    lcall pair
    ljmp 0x1ae8
extended:
    ljmp 0x31af
offset:
    mov a,r2
    clr c
    subb a,#0x2b
    jnc original_offset
    lcall pair
    mov dpl,#4
    ljmp 0x31b8
original_offset:
    ljmp 0x31b5
pair:
    mov dptr,#5
    lcall 0x17c9
    mov r1,a
    mov r2,#6
    mov dptr,#0
    ret
; Preserve a full character of space before large imperial airflow readings.
.org 0xd584
    ljmp 0x0940
