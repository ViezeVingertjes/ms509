base=0x1700
indexpage=0x1701
entries=0x1941
; A miss in the selected language AND English can consult a separate index.
; Leave all original pointers, duplicate-key ordering and OEM rows intact.
.area DTC (ABS,CODE)
.org 0xd285
    ljmp extension
    nop
.org 0x29e4
extension:
    lcall 0xcac7
    mov r6,#>base
    mov r7,#<base
    mov r4,#0
    mov r5,#0
    mov r2,#0
    mov r3,#8
    lcall 0xcff2
    mov r0,#0
compare:
    mov dptr,#token
    mov a,r0
    movc a,@a+dptr
    mov r7,a
    mov a,r0
    add a,#0x76
    mov dpl,a
    mov dph,#2
    movx a,@dptr
    xrl a,r7
    ljmp compare_end
.org 0x2ddb
compare_end:
    jz matched
    ljmp absent
matched:
    inc r0
    cjne r0,#8,again
    mov dptr,#0x039d
    ljmp search
again:
    ljmp compare
.org 0x2e70
search:
    mov a,#>indexpage
    movx @dptr,a
    inc dptr
    mov a,#<indexpage
    movx @dptr,a
    inc dptr
    mov a,#>entries
    movx @dptr,a
    inc dptr
    mov a,#<entries
    movx @dptr,a
    lcall 0xcb34
    mov r7,#127
    lcall 0xa2ab
    cpl c
    mov 0x01,c
    lcall 0xdbf2
    ljmp 0xd2a6
.org 0x2b95
absent:
    setb 0x01
    ljmp 0xd2a6
token:
    .db 82,77,67,49,253,138,235,204

; German entries confirmed with a P/U mismatch. Reject only those exact
; index keys, leaving normal generic and English fallback in control.
.org 0xd270
    lcall guard
.org 0xebbe
guard:
    mov dptr,#0x0104
    movx a,@dptr
    cjne a,#1,normal
    cjne r7,#33,other
    cjne r4,#0x10,normal
    mov a,r5
    anl a,#0xfe
    jz reject
normal:
    ljmp 0xa2ab
reject:
    clr c
    ret
other:
    cjne r7,#34,normal
    ljmp group34
.org 0xe1a9
group34:
    cjne r4,#0x21,accept
    cjne r5,#2,check
accept:
    ljmp 0xa2ab
check:
    mov a,r5
    clr c
    subb a,#9
    jnc accept
    clr c
    ret
