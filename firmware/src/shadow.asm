tag1=0x6d
tag2=0x5d
; Optional read-only alternate header. Original page zero is never changed.
; Four slots use padding after the descriptor lookups.
.area ALT (ABS,CODE)
.org 0xdbfd
    lcall alternate
.org 0x32b9
    ljmp 0x2a79
alternate:
    mov r6,#0x16
    mov r7,#0x7f
    lcall 0xcff2
    ljmp verify
.org 0x3fa0
    ljmp 0x2a79
verify:
    mov dptr,#0x0056
    movx a,@dptr
    cjne a,#tag1,fallback
    ljmp second
.org 0x2a70
second:
    inc dptr
    movx a,@dptr
    cjne a,#tag2,bad
    ret
bad:
    ljmp fallback
.org 0x3f59
    sjmp resume
fallback:
    ; AA99 writes A into the header scratch area at DPTR+1 and resets
    ; the read arguments. CFF2 retained destination 01:0028.
    lcall 0xaa99
    ljmp 0xcff2
.org 0x3f62
resume:
    .db 0x74
