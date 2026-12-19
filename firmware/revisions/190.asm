.area EXPORT (ABS,CODE)
; Dedicated batch action. Old Print Data paths retain stock framing.
; The old six-entry menu was moved to 38d0 in 1.8.
.org 0x110f
    .ascii "Export slots"
    .db 0
.org 0xd584
    ljmp label
.org 0x3915
label:
    cjne r6,#0xf2,normal
    mov r5,#0x11
    ljmp 0x0945
normal:
    ljmp 0x0940
.org 0x3920
batch_export:
    clr 0xaf
    mov r7,#0
    mov r6,#0xe1
    lcall 0xe297
    mov r6,#0
    mov r7,#91
    lcall 0xebdb
    mov r7,#1
slot:
    push 0x07
    mov r7,#0x1d
    lcall 0xee54
    mov r7,#0x52
    lcall 0xee54
    pop acc
    push acc
    add a,#48
    mov r7,a
    lcall 0xee54
    pop 0x07
    push 0x07
    lcall 0x1e0a
    lcall 0xedcb
    pop 0x07
    inc r7
    cjne r7,#4,slot
    setb 0xaf
    ret

; Do not copy an erased slot's 255-byte index into the 150-byte list.
indices:
    mov dptr,#0x03b8
    movx a,@dptr
    jz empty
    clr c
    subb a,#151
    jnc empty
    mov dptr,#0x03bb
    ljmp 0x1e4d
empty:
    ljmp 0x1e7f
frames:
    mov dptr,#0x03b8
    movx a,@dptr
    mov r7,a
    mov dptr,#0x01df
validate:
    movx a,@dptr
    clr c
    subb a,#192
    jnc empty
    inc dptr
    djnz r7,validate
    mov dptr,#0x03a5
    movx a,@dptr
    jnz empty
    inc dptr
    movx a,@dptr
    jz empty
    clr c
    subb a,#61
    jnc empty
    ljmp 0x1e85

; Descriptor byte as two A..P digits, disjoint from all print controls.
field:
    mov dptr,#0x03af
    movx a,@dptr
    cjne a,#8,plain
    mov dptr,#0x03b7
    movx a,@dptr
    add a,#0xdf
    mov dpl,a
    clr a
    addc a,#1
    mov dph,a
    movx a,@dptr
    push acc
    mov r7,#0x1f
    lcall 0xee54
    pop acc
    push acc
    swap a
    lcall nibble
    pop acc
    lcall nibble
plain:
    ljmp 0x70d3
nibble:
    anl a,#15
    add a,#65
    mov r7,a
    ljmp 0xee54
.org 0x1e4a
    ljmp indices
.org 0x1e79
    ljmp frames
.org 0x1fb3
    lcall field
