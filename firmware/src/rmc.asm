.area RMC (ABS,CODE)
.org 0xe124
    lcall 0x17b0
.org 0xe19e
    lcall 0xec50
.org 0xe1a7
    sjmp title
.org 0xe1ba
title:
    mov r1,#0x98
    mov r2,#0xeb
.org 0xe1c2
    .db 4
.org 0xe1c7
    mov r1,#0xa7
    mov r2,#0xeb
.org 0xeb98
    .ascii "Read My Car"
    .db 0,0,0,0
.org 0xeb78
home:
    mov r1,#0x98
    mov r2,#0xeb
    lcall 0xdad0
    mov r5,#0
    mov r7,a
    lcall 0xb2ad
    nop
.org 0xebbb
    ljmp home

; Protect the 150-byte selected-index array. Never write into the next object.
.org 0x8cc8
    ljmp bounds
.org 0x2979
bounds:
    mov dptr,#0x03bb
    movx a,@dptr
    clr c
    subb a,#150
    jc scanmore
    ljmp 0x8ea3
scanmore:
    mov dptr,#0x03ba
    ljmp 0x8ccb
.org 0x299c
; Never present another PID's bytes as a reading. Verify both the positive
; service and the actual wire PID, including OEM alternate descriptors.
response:
    lcall 0x2ab6
    mov r6,a
    mov dptr,#0x002b
    movx a,@dptr
    xrl a,#0x40
    xrl a,r7
    jnz stale
    inc dptr
    movx a,@dptr
    xrl a,r6
    jnz stale
    lcall 0x2b16
    jnc stale
    ; Check width for legacy descriptors as well. Offset excludes header.
    mov dptr,#1
    lcall 0x17c9
    mov r5,a
    swap a
    anl a,#7
    add a,#6
    mov r6,a
    mov dptr,#4
    lcall 0x17c9
    jnb acc.7,bytefield
    inc r6
bytefield:
    cjne r7,#1,freeze
    sjmp protocol
freeze:
    inc r6
protocol:
    mov dptr,#0x017a
    movx a,@dptr
    cjne a,#3,legacy
    sjmp check
legacy:
    inc r6
check:
    mov dptr,#1
    movx a,@dptr
    clr c
    subb a,r6
    cpl c
    ret
stale:
    clr c
    ret
.org 0x2a6c
    dec r5
    ljmp 0xe0f3
.org 0xeb8c
    mov r1,#<first
    mov r2,#>first
    lcall 0xdad0
    mov r5,#5
    ljmp bottom
.org 0x2e40
bottom:
    mov r7,a
    lcall 0xb2ad
    mov r1,#<second
    mov r2,#>second
    lcall 0xdad0
    mov r5,#6
    mov r7,a
    ljmp 0xb2ad
first:
    .ascii "[ENTER]  Menu "
    .db 0
second:
    .ascii "[ESC]    Setup"
    .db 0
