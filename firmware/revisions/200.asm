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
.area PLAYBACK (ABS,CODE)
; The lookup returns a pointer. Give corrupt indices the same "--"
; pointer as the sensor formatter. Leave both row strides to the packer.
.org 0x2a79
    ljmp bounded_row
.org 0x0968
    ljmp next_char
.org 0xac60
    ljmp playback_field
.org 0x5128
    ljmp playback_detail

.org 0x0df0
bounded_row:
    cjne a,#192,row_limit
row_limit:
    jnc missing_row
    cjne a,#168,row_kind
row_kind:
    jc packed_row
    ljmp 0x2a7e
packed_row:
    ljmp 0x2a8d
missing_row:
    ljmp 0x2b46

; The stock field formatter terminates the 18-column line at 0288
; (AD8F). Never read or copy another character once it is full.
next_char:
    inc r7
    cjne r7,#18,more_chars
    inc dptr
    clr a
    movx @dptr,a
    ljmp 0xcb3f
more_chars:
    ljmp 0x0955

; AC45 walks earlier descriptors to compute the byte offset of the
; requested field. Once one is invalid, later offsets are unknown too.
playback_field:
    lcall 0x3f97
    cjne r2,#0x2b,real_field
    cjne r1,#0x4d,real_field
    mov dptr,#0x0276
    mov a,#45
    movx @dptr,a
    inc dptr
    movx @dptr,a
    inc dptr
    clr a
    movx @dptr,a
    ret
real_field:
    ljmp 0xac63

; ENTER must not reinterpret the missing-reading string as a label ID.
playback_detail:
    lcall 0x3f71
    cjne r2,#0x2b,real_detail
    cjne r1,#0x4d,real_detail
    ljmp 0x504d
real_detail:
    ljmp 0x512b
.area HOME (ABS,CODE)
; Save the cached family before drawing Home or enabling reception.
.org 0x2df0
    lcall enter_home
.org 0x2dfa
    mov dptr,#x_home_state
.org 0x298f
    mov dptr,#x_home_state
.org 0x2e10
    mov dptr,#x_home_state
.org 0x2b12
    ljmp leave_home
.org 0x2e22
    ljmp mismatch
.org 0x2e2e
    ljmp prompt
.org 0x0cd0
enter_home:
    mov dptr,#0x017a
    movx a,@dptr
    mov r7,a
    clr a
    movx @dptr,a
    mov dptr,#x_saved_family
    mov a,r7
    movx @dptr,a
    ljmp 0xeb75
leave_home:
    lcall 0xdac9
    mov dptr,#x_saved_family
    movx a,@dptr
    mov dptr,#0x017a
    movx @dptr,a
    ret
mismatch:
    ; A contains incoming byte XOR expected token byte.
    cjne r6,#0x52,dispatch_query
    mov a,#1
    movx @dptr,a
    ret
dispatch_query:
    ljmp query

; Use the stock mode 2 line renderer directly. Never intercept 8FC7:
; the stock updater also returns through it after a restore or ESC.
.org 0x0cfc
show_line:
    lcall 0xdad0
    mov r7,a
    ljmp 0xb2ad
prompt:
    clr a
    movx @dptr,a
    lcall 0xec50
    mov r1,#<message
    mov r2,#>message
    mov r5,#3
    lcall show_line
    mov r1,#<yes
    mov r2,#>yes
    mov r5,#4
    lcall show_line
    mov r1,#<no
    mov r2,#>no
    mov r5,#5
    lcall show_line
    mov r7,#0x7a
    lcall 0xee54
    mov r1,#250
    mov r2,#0
wait_key:
    lcall 0xebfa
    cjne r7,#0x7f,pressed
    mov r2,#1
    sjmp tick
pressed:
    cjne r7,#0x5f,confirm
    sjmp decline
confirm:
    cjne r7,#0x6f,tick
    mov a,r2
    jz tick
    mov r7,#0x7b
    lcall 0xee54
    ljmp 0x2b00
tick:
    mov r6,#0
    ; Bench F5A3 measured 15.02 s at 250 x 60. Double the delay per poll.
    mov r7,#120
    lcall 0xe2e7
    djnz r1,wait_key
decline:
    mov r7,#0x7c
    lcall 0xee54
    lcall 0xeb75
release_key:
    lcall 0xebfa
    cjne r7,#0x7f,release_key
    clr 0x98
    mov r7,#0x7f
    ret
message:
    .ascii "USB update?"
    .db 0
yes:
    .ascii "ENTER = yes"
    .db 0
no:
    .ascii "ESC = no"
    .db 0
.area TAGGED (ABS,CODE)
; Select framing explicitly at both callers, including the first legacy
; print after power-on. 03af remains only a menu cursor.
.org 0xe944
    lcall print_plain
.org 0x3920
    clr 0xaf
    lcall set_tag
    mov r7,a
    mov r6,#0xe1
    lcall 0xe297
    mov r6,#0
    mov r7,#91
    lcall 0xebdb
    mov r6,#1
batch_slot:
    ; The stock sender 0xee54 only touches SBUF and TI.
    mov r7,#0x1d
    lcall 0xee54
    mov r7,#0x52
    lcall 0xee54
    mov a,r6
    add a,#48
    mov r7,a
    lcall 0xee54
    push 0x06
    mov a,r6
    mov r7,a
    lcall 0x1e0a
    lcall 0xedcb
    pop 0x06
    inc r6
    cjne r6,#4,batch_slot
    lcall clear_tag
    setb 0xaf
    ret

.org 0x3992
    mov dptr,#x_export_flag
    movx a,@dptr
    cjne a,#1,plain_tag
.org 0x39a7
    mov r6,a
    mov r7,#0x1f
    lcall 0xee54
    swap a
    lcall tag_nibble
    mov a,r6
    lcall tag_nibble
plain_tag:
    ljmp 0x70d3
tag_nibble:
    anl a,#15
    add a,#65
    mov r7,a
    ljmp 0xee54
print_plain:
    lcall clear_tag
    ljmp 0x1e0a
set_tag:
    mov a,#1
    sjmp store_tag
clear_tag:
    clr a
store_tag:
    mov dptr,#x_export_flag
    movx @dptr,a
    clr a
    ret
; Fletcher-16 over every decoded application byte. End-around carry
; reduces modulo 255, with 0xff normalized to the canonical zero.
.org 0x0d88
query:
    cjne r5,#6,identify
    cjne r6,#0x23,identify
    mov dptr,#0
    mov r3,#0
    mov r4,#0
sum_loop:
    clr a
    movc a,@a+dptr
    add a,r3
    addc a,#0
    cjne a,#255,low
    clr a
low:
    mov r3,a
    add a,r4
    addc a,#0
    cjne a,#255,high
    clr a
high:
    mov r4,a
    inc dptr
    mov a,dph
    cjne a,#0xee,sum_loop
    mov a,dpl
    cjne a,#0x68,sum_loop
    lcall 0x2ce5
    mov r7,0x04
    lcall 0xee54
    mov r7,0x03
    lcall 0xee54
    lcall 0x2ce5
    mov dptr,#x_home_state
    ljmp 0x2e25
identify:
    lcall 0x2cdf
    ljmp 0x2e25

; Center the visible version with the title. Skip the three legacy spaces.
.org 0xe1c7
    mov r1,#0xaa

; The menu formatter leaves DPTR at the NUL after "index/total" at 0370.
; Redraw columns 92..109 before right-aligning the 3..5 character count.
; Blank its overlap and one extra cell, including when moving back to 9/10.
.org 0x7ad5
    mov a,dpl
    add a,#0x8e          ; length minus two
    mov b,#6
    mul ab
    mov r4,a             ; 6, 12 or 18 blank columns
    mov r5,#1
    mov r7,#92
    lcall 0xeb52
    setb 0x06
    mov r6,#18
menu_divider:
    mov a,r4
    clr c
    subb a,r6
    subb a,acc
    anl a,#0x14
    mov r7,a
    lcall 0xee36
    djnz r6,menu_divider
    mov r1,#0x70         ; R3:R2 still select XDATA page 03
