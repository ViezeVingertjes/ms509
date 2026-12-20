; Lab only. Use internal RAM and the stack, never XRAM for scratch.
.area LAB (ABS,CODE)
flags = 0x30
first_h = 0x40
first_l = 0x41
block = 0x42
sum_l = 0x43
sum_h = 0x44
column = 0x45
row = 0x46

.org 0x3920
    push 0xa8
    clr 0xaf
    mov r0,#flags
save:
    mov a,@r0
    push acc
    inc r0
    cjne r0,#0x47,save
    lcall probe
    mov r0,#0x47
restore:
    dec r0
    pop acc
    mov @r0,a
    cjne r0,#flags,restore
    mov dptr,#0xbf00
release:
    lcall key
    jnz release
wait_key:
    lcall key
    jz wait_key
    pop 0xa8
    ret
.org 0x3950
key:
    movx a,@dptr
    anl a,#0x7f
    xrl a,#0x7f
    ret

; The stock single-slot print menu also calls 1e0a. Make it a no-op
; while this image borrows the print routine. Only 3920 runs the probe.
.org 0x1e0a
    ret
probe:
    mov first_h,#0
    mov block,#flags
    lcall total
    mov sum_l,r0
    mov sum_h,r1
    mov dptr,#0x0400
new_block:
    mov r7,#0
next:
    xrl dph,#4
    movx a,@dptr
    mov r5,a
    xrl dph,#4
    movx a,@dptr
    mov r4,a
    mov a,dpl
    xrl a,dph
    xrl a,#0x5a
    mov r6,a
    movx @dptr,a
    movx a,@dptr
    xrl a,r6
    jnz bad
    mov a,r6
    cpl a
    mov r6,a
    movx @dptr,a
    movx a,@dptr
    xrl a,r6
    jnz bad

; Flip one bit from the original. A physical alias changes all its
; addresses in the same direction. Sum over 2048 bytes must change by
; exactly +1 or -1 modulo 65536, even when the first pattern matched.
    mov a,r4
    xrl a,#1
    movx @dptr,a
    push dpl
    push dph
    lcall total
    pop dph
    pop dpl
    mov a,r4
    jb acc.0,minus
    mov a,r0
    dec r0
    jnz compare
    dec r1
    sjmp compare
minus:
    inc r0
    mov a,r0
    jnz compare
    inc r1
compare:
    mov a,r0
    xrl a,sum_l
    jnz bad
    mov a,r1
    xrl a,sum_h
    jz undo
bad:
    mov r7,#1
    mov a,first_h
    jnz undo
    mov first_h,dph
    mov first_l,dpl
undo:
    mov a,r4
    movx @dptr,a
    xrl dph,#4
    movx a,@dptr
    xrl a,r5
    jz done
    mov a,r5
    movx @dptr,a
done:
    xrl dph,#4
    inc dptr
    mov a,dpl
    anl a,#63
    jnz next
    mov r0,block
    mov a,r7
    mov @r0,a
    inc block
    mov a,block
    cjne a,#flags+16,new_block

; Timer 2 settings from stock E297 for R6:R7=e100 (57600).
; E297 itself would overwrite 0491..0494 during the calculation.
    push 0x87
    push 0x98
    push 0xc8
    clr 0xca
    push 0xca
    push 0xcb
    push 0xcc
    push 0xcd
    mov 0x87,#0
    mov 0xc8,#0x30
    mov 0xcb,#0xff
    mov 0xca,#0xf3
    mov 0xcd,#0xff
    mov 0xcc,#0xf3
    mov 0x98,#0x40    ; start with TI clear, even for the first byte
    setb 0xca
    mov r0,#flags
send:
    mov a,@r0
    mov r7,a
    lcall 0xee54
    inc r0
    cjne r0,#flags+16,send

; Overwrite two complete LCD rows. The low-level stock glyph renderer
; uses internal RAM and LCD I/O only. Avoid the XRAM string formatter.
    mov row,#2
    mov column,#0
    mov dptr,#ok
    mov a,first_h
    jz title
    mov dptr,#fail
title:
    clr a
    movc a,@a+dptr
    jz address
    inc dptr
    lcall put
    sjmp title
address:
    mov a,first_h
    jz pad
    lcall hexbyte
    mov a,first_l
    lcall hexbyte
pad:
    lcall spaces
    mov row,#3
    mov column,#0
    mov block,#flags
bitmap:
    mov r0,block
    mov a,@r0
    add a,#48
    lcall put
    inc block
    mov a,block
    cjne a,#flags+16,bitmap
    lcall spaces
; The final stop bit has finished by the time the LCD is drawn.
    clr 0xca
    pop 0xcd
    pop 0xcc
    pop 0xcb
    pop 0xca
    pop 0xc8
    pop 0x98
    pop 0x87
    ret
spaces:
    mov a,#32
    lcall put
    mov a,column
    cjne a,#126,spaces
    ret
hexbyte:
    push acc
    swap a
    lcall digit
    pop acc
digit:
    anl a,#15
    add a,#0x90
    da a
    addc a,#0x40
    da a
put:
    push dpl
    push dph
    mov r3,a
    mov r5,row
    mov r7,column
    lcall 0xeb52
    mov r7,0x03
    mov r5,#0
    lcall 0xe495
    mov a,column
    add a,#6
    mov column,a
    pop dph
    pop dpl
    ret
ok:
    .ascii "XRAM OK"
    .db 0
fail:
    .ascii "XRAM FAIL "
    .db 0

total:
    mov dptr,#0
    mov r0,#0
    mov r1,#0
    mov r2,#8
page:
    mov r3,#0
sum:
    movx a,@dptr
    add a,r0
    mov r0,a
    jnc carry_done
    inc r1
carry_done:
    inc dptr
    djnz r3,sum
    djnz r2,page
    ret
