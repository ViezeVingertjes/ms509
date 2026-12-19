.area FIXES (ABS,CODE)
; Double the 6x8 font in both dimensions. Original large alphabet
; 0-9 A-F P U minus blank, 12 columns, two pages, same LCD ABI.
.org 0xdc61
    mov 0x01,r7
    mov 0x04,r5
    mov a,r3
    clr c
    subb a,#19
    jc digit
    mov r3,#19
digit:
    mov dptr,#alphabet
    mov a,r3
    movc a,@a+dptr
    add a,#-32
    mov b,#6
    mul ab
    add a,#0x3e
    mov 0x51,a
    mov a,b
    addc a,#0x34
    mov 0x50,a
    mov r2,#0
half:
    mov 0x07,r1
    mov a,r4
    add a,r2
    mov r5,a
    lcall 0xeb52
    mov r6,#0
column:
    mov dph,0x50
    mov dpl,0x51
    mov a,r6
    movc a,@a+dptr
    cjne r2,#0,upper
    sjmp expand
upper:
    swap a
expand:
    anl a,#15
    mov dptr,#pixels
    movc a,@a+dptr
    mov r7,a
    setb 6
    lcall 0xee36
    lcall 0xee36
    inc r6
    cjne r6,#6,column
    inc r2
    cjne r2,#2,half
    ret
pixels:
    .db 0,3,12,15,48,51,60,63,192,195,204,207,240,243,252,255
.org 0x37f2
alphabet:
    .ascii "0123456789ABCDEFPU- "

; The response contains a page echo for every supported discovery mode.
; 03e4 is the displacement from 002c to the bitmap, including any
; service-specific selector. Legacy adds one checksum byte.
.org 0x2aad
    nop
    nop
    nop
.org 0xbef7
    mov dptr,#0x017a
    movx a,@dptr
    xrl a,#3
    add a,#255
    lcall required
    nop
    mov dptr,#1
    movx a,@dptr
    clr c
    subb a,r5
    jc invalid
    mov a,r7
    ret
invalid:
    clr a
    ret

.org 0xdcc4
required:
    mov dptr,#0x03e4
    movx a,@dptr
    addc a,#8
    mov r5,a
    ret
.org 0x3806
; Discovery stops with E3 zero after all five attempts have failed.
; Missing pages before/including 40 leave the scaling bits unknown.
calibration:
    mov dptr,#0x03e3
    movx a,@dptr
    jnz advertised
    mov dptr,#0x03dd
    movx a,@dptr
    clr c
    subb a,#0x41
    jnc advertised
    mov dptr,#0x0606
    mov a,#3
    movx @dptr,a
    clr a
    ret
advertised:
    mov dptr,#0x01c6
    movx a,@dptr
    ret
.org 0x0859
    lcall calibration
    nop

; A second single-frame answer must agree with the first raw answer
; including both identifier bytes and the entire claimed payload.
.org 0x7fc3
    ljmp single_guard
.org 0x3822
single_guard:
    mov r4,a
    jz pass
    clr c
    subb a,#8
    jnc pass
    mov dptr,#0x04a4
    movx a,@dptr
    jz pass
    ; R7 is the raw offset, R6 the matching source byte.
    mov a,r7
    add a,#0x2a
    mov r1,a
    mov dph,#0
previous:
    mov a,r1
    clr c
    subb a,#11
    jc reject
    mov r1,a
    subb a,#0x2a
    jc reject
    mov dpl,r1
    movx a,@dptr
    xrl a,r6
    jnz previous
    dec r1
    mov a,r4
    add a,#3
    mov r2,a
compare:
    ; The final raw record can cross the 00ff/0100 boundary.
    mov a,r7
    add a,#0x29
    lcall 0xb5c6
    movx a,@dptr
    mov r3,a
    mov dph,#0
    mov dpl,r1
    movx a,@dptr
    xrl a,r3
    jnz reject
    inc r7
    inc r1
    djnz r2,compare
    ljmp 0x806f
reject:
    ljmp 0x2a60
pass:
    mov a,r4
    ljmp 0x2a13

; Five language entries in this optional alternate directory. Both
; table base pages in each entry must precede the recording area.
directory:
    mov dptr,#0x0028
    movx a,@dptr
    cjne a,#5,fallback
    mov r7,a
next_entry:
    inc dptr
    movx a,@dptr
    jz fallback
    inc dptr
    lcall check_page
    jnc fallback
    mov a,dpl
    add a,#4
    mov dpl,a
    lcall check_page
    jnc fallback
    inc dptr
    inc dptr
    inc dptr
    djnz r7,next_entry
    ret
check_page:
    movx a,@dptr
    clr c
    subb a,#0x1e
    ret
fallback:
    mov dptr,#0x0057
    ljmp 0x3f5b
verify_tag:
    inc dptr
    movx a,@dptr
    cjne a,#0x5d,fallback
    sjmp directory
.org 0x2a70
    ljmp verify_tag
; Avoid silently truncating the sensor selection at 150 entries.
.org 0x2982
    ljmp limit
.org 0x38a3
limit:
    lcall 0xec50
    mov r1,#<notice
    mov r2,#>notice
    mov r3,#0xff
    mov r5,#3
    mov r7,#10
    lcall 0xb2ad
    mov r6,#4
    mov r7,#0
    lcall 0xe2e7
    ljmp 0x8ea3
notice:
    .ascii "150 sensor limit"
    .db 0
