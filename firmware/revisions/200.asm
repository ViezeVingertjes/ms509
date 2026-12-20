; Early, independent LEFT recovery. The three strcpy callers all select
; XDATA -> XDATA (1CE1 -> 1D14). See test_recovery.py for the dispatch proof.
.area RECOVERY (ABS,CODE)
.org 0xd376
    ljmp stub

.org 0x1c73
stub:
    ; The stock EBFA keypad masks bit 7. Only LEFT alone selects recovery.
    ; Apply C8B3's AUXR value before sampling the external bus.
    mov r7,0x8e
    mov 0x8e,#0x10
    mov dptr,#0xbf00
    movx a,@dptr
    anl a,#0x7f
    xrl a,#0x7b
    jz recovery_left
    ; D3B4 reloads DPTR, clears A and loads R7 from the initialiser.
    mov 0x8e,r7
    ljmp 0xd3b4

recovery_left:
    ; C8B3 ports, power settling and SPI identification. Interrupts are
    ; still masked from reset. Initialise the key state normally set by EE2B.
    mov 0x90,#0xeb
    clr 0xb3
    mov r7,#10
    lcall 0xe2e7
    lcall 0x1ff1
    cjne r7,#0x20,recovery_keys
    mov dptr,#0x01a7
    mov a,#2
    movx @dptr,a
recovery_keys:
    mov dptr,#0x05bb
    mov a,#0x7f
    movx @dptr,a
    mov dptr,#0xdf00
    mov a,#3
    movx @dptr,a

    ; E451 LCD command list, with fixed recovery contrast. Skip DB14 and
    ; EDBA so recovery never writes U12 settings or uses a contrast hook.
    ; Stock ED96 returns with R6 zero after the eighth bit.
recovery_lcd:
    mov a,r6
    mov dptr,#0x39d2
    movc a,@a+dptr
    mov r7,a
    lcall 0xee36
    inc r6
    cjne r6,#13,recovery_lcd
    mov dptr,#0x03af
    mov a,#31
    movx @dptr,a
    lcall 0xe484
    mov r3,#3
    sjmp recovery_directory

.org 0x1ce3
recovery_directory:
    ; Read the installed language like E3C5. Use the original page-zero
    ; directory via DBF2's ABI.
    ; Avoid the alternate directory hook at DBFD and its validation code.
    lcall 0xcac7
    mov r2,#0
    mov r5,#0xfb
    lcall 0xcb03
    lcall 0xcff2
    lcall recovery_language
    mov dptr,#0x0104
    movx @dptr,a
    lcall 0xaa81
    clr a
    movx @dptr,a
    mov a,#0x28
    lcall 0xaa99
    lcall 0xcff2
    lcall 0xdc00
    ; Stock 9733 sets UART baud. ESC returns to a complete normal reset.
    lcall 0x970c
    ljmp 0xd36d

.org 0x1d32
recovery_language:
    ; E3F4 rejects zero and high-bit IDs. Do not write a fallback to U12.
    mov dptr,#0x0276
    movx a,@dptr
    jz recovery_default
    jnb acc.7,recovery_valid
recovery_default:
    mov a,#2
recovery_valid:
    ret
; End of recovery stub
