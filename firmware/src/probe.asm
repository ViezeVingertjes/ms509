.area PROBE (ABS,CODE)
.org 0x7bb4
    mov dptr,#0x048f
    movx a,@dptr
    dec a
    jnz cold
    mov dptr,#0x017a
    movx a,@dptr
    jz cold
; A corrupt cached family must never reach the code-memory jump table.
.org 0x7bc1
    cjne a,#6,range
    dec a
    setb c
range:
    jc select
cold:
    mov a,#3
select:
    mov dptr,#0x048e
    movx @dptr,a
.org 0x7de1
    mov dptr,#0x048e
    movx a,@dptr
    inc a
    movc a,@a+pc
    sjmp advance
    .db 2,4,1,5,0
advance:
    jz repeat
    ljmp select
repeat:
    inc dptr
    movx a,@dptr
    inc a
    movx @dptr,a
    nop
    xrl a,#3
    jz done
    ljmp 0x7bb1
done:
