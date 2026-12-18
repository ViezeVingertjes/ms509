.area FRESH (ABS,CODE)
; A directed reading must have a fresh packet from the selected module.
.org 0xbea6
    lcall receive
.org 0xdf16
    lcall receive
.org 0xbf58
    lcall receive
.org 0x08c4
receive:
    push 0x07
    lcall 0x8800
    pop 0x06
    mov a,0x31
    jz stale
    mov a,r6
    jz done
    mov dptr,#0x017a
    movx a,@dptr
    mov dptr,#0x0029
    cjne a,#3,legacy
    sjmp compare
legacy:
    inc dptr
compare:
    movx a,@dptr
    xrl a,r6
    jz done
stale:
    ; Fail the stock service check, retaining its bounded retries.
    mov dptr,#0x002b
    clr a
    movx @dptr,a
done:
    ret

; The list uses a fixed 18-character row. Render the existing missing
; value marker on failure without resetting the reconnect counter.
.org 0x60d9
    lcall refresh
.org 0x08ec
refresh:
    lcall 0xbf0f
    mov a,r7
    jnz done
    lcall 0x2b46
    mov dptr,#0x0493
    mov a,r3
    lcall 0x3f64
    ljmp 0xbf9c
