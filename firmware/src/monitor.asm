.area MON (ABS,CODE)
; 299c checks every selected field length including service and transport.
; Retain the offset in R6 and 03bc for the native sentinel tests.
.org 0x8d59
    lcall 0x3284
    mov r6,a
    mov dptr,#0x03b9
    movx a,@dptr
    dec a
    add a,r6
    mov r6,a
    mov dptr,#0x03bc
    movx @dptr,a
    sjmp resume
; Change scan order only for current data. Do not renumber any PID or
; recording index. Bring RPM through throttle ahead of bank fuel trims.
advance:
    mov dptr,#0x03b9
    movx a,@dptr
    cjne a,#1,save
    cjne r7,#7,afterTrim
    mov r7,#19
    sjmp save
afterTrim:
    cjne r7,#19,afterEngine
    mov r7,#28
    sjmp save
afterEngine:
    cjne r7,#28,save
    mov r7,#7
save:
    mov dptr,#0x03ba
    mov a,r7
    movx @dptr,a
    ljmp 0x8cc8
.org 0x8d8e
resume:
    mov dptr,#0x03be
.org 0x8e9a
    mov dptr,#0x03ba
    movx a,@dptr
    inc a
    mov r7,a
    ljmp advance
