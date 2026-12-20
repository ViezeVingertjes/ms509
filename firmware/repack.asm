; The live and playback Mode 06 readers now walk three-byte rows.
; Do not modify the common helpers used by other diagnostic modes.
.area MODE06 (ABS,CODE)
.org 0x326a
    mov b,#3
.org 0x7320
    mov b,#3
.org 0x2633
    lcall units
.org 0x3dbf
    lcall units
.org 0x2641
    lcall live_label
.org 0x3dcc
    lcall saved_label
.org 0x26e9
    lcall label
.org 0x3e88
    lcall test_label
.org 0x2714
    lcall format
.org 0x2730
    lcall format
.org 0x3eb0
    lcall format
.org 0x3ed2
    lcall format
.org 0x271d
    lcall scale
.org 0x2739
    lcall scale
.org 0x3eb9
    lcall scale
.org 0x3edb
    lcall scale
.org 0x2764
    lcall offset
.org 0x3f03
    lcall offset
    sjmp 0x3f12

.org 0x0b8e
units:
    lcall 0x17c9
    anl a,#0x80
    rl a
    ret
live_label:
    lcall label
    ljmp 0x2ef6
saved_label:
    lcall label
    ljmp 0x725c
test_label:
    lcall label
    ljmp 0x733a
label:
    mov dptr,#1
    lcall 0x17c9
    anl a,#0x7f
    mov b,#0
    jz done
    mov b,#2
done:
    ret

; Dictionary entry [format, four IEEE-754 bytes]. Load its code pointer.
lookup:
    mov dptr,#2
    lcall 0x17c9
    mov dpl,a
    mov dph,#0x0c
    ret
format:
    lcall 0x2eca
    lcall lookup
    clr a
    movc a,@a+dptr
    ljmp 0x2e9f
scale:
    lcall lookup
    inc dptr
    ljmp 0x1dac
offset:
    lcall lookup
    clr c
    subb a,#10
    mov dptr,#0x0624
    jnc add_offset
    mov dptr,#0x063c
add_offset:
    lcall 0x1de2
    lcall 0x1134
    ljmp 0x31be
