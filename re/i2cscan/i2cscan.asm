;--------------------------------------------------------
; File Created by SDCC : free open source ISO C Compiler
; Version 4.5.0 #15242 (Linux)
;--------------------------------------------------------
	.module i2cscan
	
	.optsdcc -mmcs51 --model-small
;--------------------------------------------------------
; Public variables in this module
;--------------------------------------------------------
	.globl _main
	.globl _OEE
	.globl _OED
	.globl _OEC
	.globl _OEB
	.globl _OEA
	.globl _IOE
	.globl _IOD
	.globl _IOC
	.globl _IOB
	.globl _IOA
;--------------------------------------------------------
; special function registers
;--------------------------------------------------------
	.area RSEG    (ABS,DATA)
	.org 0x0000
_IOA	=	0x0080
_IOB	=	0x0090
_IOC	=	0x00a0
_IOD	=	0x00b0
_IOE	=	0x00b1
_OEA	=	0x00b2
_OEB	=	0x00b3
_OEC	=	0x00b4
_OED	=	0x00b5
_OEE	=	0x00b6
;--------------------------------------------------------
; special function bits
;--------------------------------------------------------
	.area RSEG    (ABS,DATA)
	.org 0x0000
;--------------------------------------------------------
; overlayable register banks
;--------------------------------------------------------
	.area REG_BANK_0	(REL,OVR,DATA)
	.ds 8
;--------------------------------------------------------
; internal ram data
;--------------------------------------------------------
	.area DSEG    (DATA)
_i2c_read_PARM_2:
	.ds 1
_send_code_PARM_2:
	.ds 1
;--------------------------------------------------------
; overlayable items in internal ram
;--------------------------------------------------------
	.area	OSEG    (OVR,DATA)
	.area	OSEG    (OVR,DATA)
	.area	OSEG    (OVR,DATA)
;--------------------------------------------------------
; Stack segment in internal ram
;--------------------------------------------------------
	.area SSEG
__start__stack:
	.ds	1

;--------------------------------------------------------
; indirectly addressable internal ram data
;--------------------------------------------------------
	.area ISEG    (DATA)
;--------------------------------------------------------
; absolute internal ram data
;--------------------------------------------------------
	.area IABS    (ABS,DATA)
	.area IABS    (ABS,DATA)
;--------------------------------------------------------
; bit data
;--------------------------------------------------------
	.area BSEG    (BIT)
;--------------------------------------------------------
; paged external ram data
;--------------------------------------------------------
	.area PSEG    (PAG,XDATA)
;--------------------------------------------------------
; uninitialized external ram data
;--------------------------------------------------------
	.area XSEG    (XDATA)
;--------------------------------------------------------
; absolute external ram data
;--------------------------------------------------------
	.area XABS    (ABS,XDATA)
;--------------------------------------------------------
; initialized external ram data
;--------------------------------------------------------
	.area XISEG   (XDATA)
	.area HOME    (CODE)
	.area GSINIT0 (CODE)
	.area GSINIT1 (CODE)
	.area GSINIT2 (CODE)
	.area GSINIT3 (CODE)
	.area GSINIT4 (CODE)
	.area GSINIT5 (CODE)
	.area GSINIT  (CODE)
	.area GSFINAL (CODE)
	.area CSEG    (CODE)
;--------------------------------------------------------
; interrupt vector
;--------------------------------------------------------
	.area HOME    (CODE)
__interrupt_vect:
	ljmp	__sdcc_gsinit_startup
; restartable atomic support routines
	.ds	5
sdcc_atomic_exchange_rollback_start::
	nop
	nop
sdcc_atomic_exchange_pdata_impl:
	movx	a, @r0
	mov	r3, a
	mov	a, r2
	movx	@r0, a
	sjmp	sdcc_atomic_exchange_exit
	nop
	nop
sdcc_atomic_exchange_xdata_impl:
	movx	a, @dptr
	mov	r3, a
	mov	a, r2
	movx	@dptr, a
	sjmp	sdcc_atomic_exchange_exit
sdcc_atomic_compare_exchange_idata_impl:
	mov	a, @r0
	cjne	a, ar2, .+#5
	mov	a, r3
	mov	@r0, a
	ret
	nop
sdcc_atomic_compare_exchange_pdata_impl:
	movx	a, @r0
	cjne	a, ar2, .+#5
	mov	a, r3
	movx	@r0, a
	ret
	nop
sdcc_atomic_compare_exchange_xdata_impl:
	movx	a, @dptr
	cjne	a, ar2, .+#5
	mov	a, r3
	movx	@dptr, a
	ret
sdcc_atomic_exchange_rollback_end::

sdcc_atomic_exchange_gptr_impl::
	jnb	b.6, sdcc_atomic_exchange_xdata_impl
	mov	r0, dpl
	jb	b.5, sdcc_atomic_exchange_pdata_impl
sdcc_atomic_exchange_idata_impl:
	mov	a, r2
	xch	a, @r0
	mov	dpl, a
	ret
sdcc_atomic_exchange_exit:
	mov	dpl, r3
	ret
sdcc_atomic_compare_exchange_gptr_impl::
	jnb	b.6, sdcc_atomic_compare_exchange_xdata_impl
	mov	r0, dpl
	jb	b.5, sdcc_atomic_compare_exchange_pdata_impl
	sjmp	sdcc_atomic_compare_exchange_idata_impl
;--------------------------------------------------------
; global & static initialisations
;--------------------------------------------------------
	.area HOME    (CODE)
	.area GSINIT  (CODE)
	.area GSFINAL (CODE)
	.area GSINIT  (CODE)
	.globl __sdcc_gsinit_startup
	.globl __sdcc_program_startup
	.globl __start__stack
	.globl __mcs51_genXINIT
	.globl __mcs51_genXRAMCLEAR
	.globl __mcs51_genRAMCLEAR
	.area GSFINAL (CODE)
	ljmp	__sdcc_program_startup
;--------------------------------------------------------
; Home
;--------------------------------------------------------
	.area HOME    (CODE)
	.area HOME    (CODE)
__sdcc_program_startup:
	ljmp	_main
;	return from main will return to caller
;--------------------------------------------------------
; code
;--------------------------------------------------------
	.area CSEG    (CODE)
;------------------------------------------------------------
;Allocation info for local variables in function 'wait_done'
;------------------------------------------------------------
;t             Allocated to registers r6 r7 
;------------------------------------------------------------
;	i2cscan.c:49: static uint8_t wait_done(void)
;	-----------------------------------------
;	 function wait_done
;	-----------------------------------------
_wait_done:
	ar7 = 0x07
	ar6 = 0x06
	ar5 = 0x05
	ar4 = 0x04
	ar3 = 0x03
	ar2 = 0x02
	ar1 = 0x01
	ar0 = 0x00
;	i2cscan.c:52: while (!(I2CS & bmDONE)) {
	mov	r6,#0x50
	mov	r7,#0xc3
00105$:
	mov	dptr,#0xe678
	movx	a,@dptr
	jb	acc.0,00107$
;	i2cscan.c:53: if (I2CS & bmBERR)
	mov	dptr,#0xe678
	movx	a,@dptr
	jnb	acc.2,00102$
;	i2cscan.c:54: return 0;
	mov	dpl, #0x00
	ret
00102$:
;	i2cscan.c:55: if (--t == 0)
	dec	r6
	cjne	r6,#0xff,00136$
	dec	r7
00136$:
	mov	a,r6
	orl	a,r7
;	i2cscan.c:56: return 0;
	jnz	00105$
	mov	dpl,a
	ret
00107$:
;	i2cscan.c:58: return 1;
	mov	dpl, #0x01
;	i2cscan.c:59: }
	ret
;------------------------------------------------------------
;Allocation info for local variables in function 'wait_stop'
;------------------------------------------------------------
;t             Allocated to registers r6 r7 
;------------------------------------------------------------
;	i2cscan.c:61: static void wait_stop(void)
;	-----------------------------------------
;	 function wait_stop
;	-----------------------------------------
_wait_stop:
;	i2cscan.c:64: while ((I2CS & bmSTOP) && --t)
	mov	r6,#0x50
	mov	r7,#0xc3
00102$:
	mov	dptr,#0xe678
	movx	a,@dptr
	jnb	acc.6,00105$
	dec	r6
	cjne	r6,#0xff,00121$
	dec	r7
00121$:
	mov	a,r6
	orl	a,r7
	jnz	00102$
00105$:
;	i2cscan.c:66: }
	ret
;------------------------------------------------------------
;Allocation info for local variables in function 'i2c_read'
;------------------------------------------------------------
;n             Allocated with name '_i2c_read_PARM_2'
;addr          Allocated to registers r7 
;i             Allocated to registers r7 
;------------------------------------------------------------
;	i2cscan.c:69: static uint8_t i2c_read(uint8_t addr, uint8_t n)
;	-----------------------------------------
;	 function i2c_read
;	-----------------------------------------
_i2c_read:
	mov	r7, dpl
;	i2cscan.c:73: wait_stop();
	push	ar7
	lcall	_wait_stop
	pop	ar7
;	i2cscan.c:74: I2CS |= bmSTART;
	mov	dptr,#0xe678
	movx	a,@dptr
	orl	a,#0x80
	movx	@dptr,a
;	i2cscan.c:75: I2DAT = (addr << 1) | 1;
	mov	a,r7
	add	a,r7
	mov	r7,a
	orl	ar7,#0x01
	mov	dptr,#0xe679
	mov	a,r7
	movx	@dptr,a
;	i2cscan.c:76: if (!wait_done() || !(I2CS & bmACK)) {
	lcall	_wait_done
	mov	a, dpl
	jz	00101$
	mov	dptr,#0xe678
	movx	a,@dptr
	jb	acc.1,00102$
00101$:
;	i2cscan.c:77: I2CS |= bmSTOP;
	mov	dptr,#0xe678
	movx	a,@dptr
	orl	a,#0x40
	movx	@dptr,a
;	i2cscan.c:78: wait_stop();
	lcall	_wait_stop
;	i2cscan.c:79: return 0;
	mov	dpl, #0x00
	ret
00102$:
;	i2cscan.c:81: if (n == 1)
	mov	a,#0x01
	cjne	a,_i2c_read_PARM_2,00105$
;	i2cscan.c:82: I2CS |= bmLASTRD;
	mov	dptr,#0xe678
	movx	a,@dptr
	orl	a,#0x20
	movx	@dptr,a
00105$:
;	i2cscan.c:83: i = I2DAT; /* dummy read starts the first byte */
	mov	dptr,#0xe679
	movx	a,@dptr
;	i2cscan.c:84: for (i = 0; i < n; i++) {
	mov	r7,#0x00
00114$:
	clr	c
	mov	a,r7
	subb	a,_i2c_read_PARM_2
	jnc	00112$
;	i2cscan.c:85: if (!wait_done())
	push	ar7
	lcall	_wait_done
	mov	a, dpl
	pop	ar7
	jz	00112$
;	i2cscan.c:87: if (i == n - 2)
	mov	r5,_i2c_read_PARM_2
	mov	r6,#0x00
	mov	a,r5
	add	a,#0xfe
	mov	r3,a
	mov	a,r6
	addc	a,#0xff
	mov	r4,a
	mov	ar1,r7
	mov	r2,#0x00
	mov	a,r1
	cjne	a,ar3,00109$
	mov	a,r2
	cjne	a,ar4,00109$
;	i2cscan.c:88: I2CS |= bmLASTRD;
	mov	dptr,#0xe678
	movx	a,@dptr
	orl	a,#0x20
	movx	@dptr,a
00109$:
;	i2cscan.c:89: if (i == n - 1)
	dec	r5
	cjne	r5,#0xff,00169$
	dec	r6
00169$:
	mov	ar3,r7
	mov	r4,#0x00
	mov	a,r3
	cjne	a,ar5,00111$
	mov	a,r4
	cjne	a,ar6,00111$
;	i2cscan.c:90: I2CS |= bmSTOP;
	mov	dptr,#0xe678
	movx	a,@dptr
	orl	a,#0x40
	movx	@dptr,a
00111$:
;	i2cscan.c:91: EP0BUF[i] = I2DAT;
	mov	a,#0x40
	add	a, r7
	mov	r5,a
	clr	a
	addc	a,#0xe7
	mov	r6,a
	mov	dptr,#0xe679
	movx	a,@dptr
	mov	dpl,r5
	mov	dph,r6
	movx	@dptr,a
;	i2cscan.c:84: for (i = 0; i < n; i++) {
	inc	r7
	sjmp	00114$
00112$:
;	i2cscan.c:93: wait_stop();
	push	ar7
	lcall	_wait_stop
	pop	ar7
;	i2cscan.c:94: return i;
	mov	dpl, r7
;	i2cscan.c:95: }
	ret
;------------------------------------------------------------
;Allocation info for local variables in function 'reply'
;------------------------------------------------------------
;len           Allocated to registers r7 
;want          Allocated to registers r6 
;------------------------------------------------------------
;	i2cscan.c:97: static void reply(uint8_t len)
;	-----------------------------------------
;	 function reply
;	-----------------------------------------
_reply:
	mov	r7, dpl
;	i2cscan.c:99: uint8_t want = SETUP(6);
	mov	dptr,#0xe6be
	movx	a,@dptr
	mov	r6,a
;	i2cscan.c:100: if (SETUP(7) == 0 && want < len)
	inc	dptr
	movx	a,@dptr
	jnz	00102$
	clr	c
	mov	a,r6
	subb	a,r7
	jnc	00102$
;	i2cscan.c:101: len = want;
	mov	ar7,r6
00102$:
;	i2cscan.c:102: EP0BCH = 0;
	mov	dptr,#0xe68a
	clr	a
	movx	@dptr,a
;	i2cscan.c:103: EP0BCL = len;
	inc	dptr
	mov	a,r7
	movx	@dptr,a
;	i2cscan.c:104: }
	ret
;------------------------------------------------------------
;Allocation info for local variables in function 'send_code'
;------------------------------------------------------------
;len           Allocated with name '_send_code_PARM_2'
;p             Allocated to registers r6 r7 
;i             Allocated to registers r5 
;------------------------------------------------------------
;	i2cscan.c:118: static void send_code(const __code uint8_t *p, uint8_t len)
;	-----------------------------------------
;	 function send_code
;	-----------------------------------------
_send_code:
	mov	r6, dpl
	mov	r7, dph
;	i2cscan.c:121: for (i = 0; i < len; i++)
	mov	r5,#0x00
00103$:
	clr	c
	mov	a,r5
	subb	a,_send_code_PARM_2
	jnc	00101$
;	i2cscan.c:122: EP0BUF[i] = p[i];
	mov	a,#0x40
	add	a, r5
	mov	r3,a
	clr	a
	addc	a,#0xe7
	mov	r4,a
	mov	a,r5
	add	a, r6
	mov	dpl,a
	clr	a
	addc	a, r7
	mov	dph,a
	clr	a
	movc	a,@a+dptr
	mov	dpl,r3
	mov	dph,r4
	movx	@dptr,a
;	i2cscan.c:121: for (i = 0; i < len; i++)
	inc	r5
	sjmp	00103$
00101$:
;	i2cscan.c:123: reply(len);
	mov	dpl, _send_code_PARM_2
;	i2cscan.c:124: }
	ljmp	_reply
;------------------------------------------------------------
;Allocation info for local variables in function 'handle_setup'
;------------------------------------------------------------
;req_type      Allocated to registers r7 
;req           Allocated to registers r6 
;i             Allocated to registers r7 
;n             Allocated to registers 
;------------------------------------------------------------
;	i2cscan.c:126: static void handle_setup(void)
;	-----------------------------------------
;	 function handle_setup
;	-----------------------------------------
_handle_setup:
;	i2cscan.c:128: uint8_t req_type = SETUP(0), req = SETUP(1), i, n;
	mov	dptr,#0xe6b8
	movx	a,@dptr
	mov	r7,a
	inc	dptr
	movx	a,@dptr
	mov	r6,a
;	i2cscan.c:130: if ((req_type & 0x60) == 0) { /* standard request */
	mov	a,r7
	anl	a,#0x60
	jz	00246$
	ljmp	00117$
00246$:
;	i2cscan.c:131: switch (req) {
	mov	a,r6
	add	a,#0xff - 0x0b
	jnc	00247$
	ljmp	00114$
00247$:
	mov	a,r6
	add	a,#(00248$-3-.)
	movc	a,@a+pc
	mov	dpl,a
	mov	a,r6
	add	a,#(00249$-3-.)
	movc	a,@a+pc
	mov	dph,a
	clr	a
	jmp	@a+dptr
00248$:
	.db	00107$
	.db	00115$
	.db	00114$
	.db	00115$
	.db	00114$
	.db	00114$
	.db	00101$
	.db	00114$
	.db	00108$
	.db	00115$
	.db	00109$
	.db	00115$
00249$:
	.db	00107$>>8
	.db	00115$>>8
	.db	00114$>>8
	.db	00115$>>8
	.db	00114$>>8
	.db	00114$>>8
	.db	00101$>>8
	.db	00114$>>8
	.db	00108$>>8
	.db	00115$>>8
	.db	00109$>>8
	.db	00115$>>8
;	i2cscan.c:132: case 0x06: /* GET_DESCRIPTOR */
00101$:
;	i2cscan.c:133: if (SETUP(3) == 1) {
	mov	dptr,#0xe6bb
	movx	a,@dptr
	mov	r7,a
	cjne	r7,#0x01,00103$
;	i2cscan.c:134: send_code(dev_desc, 18);
	mov	_send_code_PARM_2,#0x12
	mov	dptr,#_dev_desc
	lcall	_send_code
;	i2cscan.c:135: break;
	sjmp	00115$
00103$:
;	i2cscan.c:137: if (SETUP(3) == 2 || SETUP(3) == 7) {
	mov	dptr,#0xe6bb
	movx	a,@dptr
	mov	r7,a
	cjne	r7,#0x02,00252$
	sjmp	00104$
00252$:
	mov	dptr,#0xe6bb
	movx	a,@dptr
	mov	r7,a
	cjne	r7,#0x07,00105$
00104$:
;	i2cscan.c:138: send_code(cfg_desc, 18);
	mov	_send_code_PARM_2,#0x12
	mov	dptr,#_cfg_desc
	lcall	_send_code
;	i2cscan.c:139: break;
	sjmp	00115$
00105$:
;	i2cscan.c:141: EP0CS |= bmSTALL; /* strings, qualifier: not provided */
	mov	dptr,#0xe6a0
	movx	a,@dptr
	orl	a,#0x01
	movx	@dptr,a
;	i2cscan.c:142: return;
	ret
;	i2cscan.c:143: case 0x00: /* GET_STATUS */
00107$:
;	i2cscan.c:144: EP0BUF[0] = 0;
	mov	dptr,#0xe740
	clr	a
	movx	@dptr,a
;	i2cscan.c:145: EP0BUF[1] = 0;
	inc	dptr
	movx	@dptr,a
;	i2cscan.c:146: reply(2);
	mov	dpl, #0x02
	lcall	_reply
;	i2cscan.c:147: break;
;	i2cscan.c:148: case 0x08: /* GET_CONFIGURATION */
	sjmp	00115$
00108$:
;	i2cscan.c:149: EP0BUF[0] = 1;
	mov	dptr,#0xe740
	mov	a,#0x01
	movx	@dptr,a
;	i2cscan.c:150: reply(1);
	mov	dpl, #0x01
	lcall	_reply
;	i2cscan.c:151: break;
;	i2cscan.c:152: case 0x0A: /* GET_INTERFACE */
	sjmp	00115$
00109$:
;	i2cscan.c:153: EP0BUF[0] = 0;
	mov	dptr,#0xe740
	clr	a
	movx	@dptr,a
;	i2cscan.c:154: reply(1);
	mov	dpl, #0x01
	lcall	_reply
;	i2cscan.c:155: break;
;	i2cscan.c:161: default:  /* GET_DESCRIPTOR etc. not supported */
	sjmp	00115$
00114$:
;	i2cscan.c:162: EP0CS |= bmSTALL;
	mov	dptr,#0xe6a0
	movx	a,@dptr
	orl	a,#0x01
	movx	@dptr,a
;	i2cscan.c:163: return;
	ret
;	i2cscan.c:164: }
00115$:
;	i2cscan.c:165: EP0CS |= bmHSNAK;
	mov	dptr,#0xe6a0
	movx	a,@dptr
	orl	a,#0x80
	movx	@dptr,a
;	i2cscan.c:166: return;
	ret
00117$:
;	i2cscan.c:169: if (req == 0xA0) /* firmware load is handled by the FX2 core, not by us */
	cjne	r6,#0xa0,00119$
;	i2cscan.c:170: return;
	ret
00119$:
;	i2cscan.c:172: switch (req) {
	cjne	r6,#0xb0,00257$
	sjmp	00151$
00257$:
	cjne	r6,#0xb1,00258$
	sjmp	00125$
00258$:
	cjne	r6,#0xb2,00259$
	ljmp	00129$
00259$:
	cjne	r6,#0xb3,00260$
	ljmp	00130$
00260$:
	ljmp	00131$
;	i2cscan.c:174: for (i = 0; i < 128; i++) {
00151$:
	mov	r7,#0x00
00133$:
;	i2cscan.c:175: EP0BUF[i] = 0;
	mov	a,#0x40
	add	a, r7
	mov	r5,a
	clr	a
	addc	a,#0xe7
	mov	r6,a
	mov	dpl,r5
	mov	dph,r6
	clr	a
	movx	@dptr,a
;	i2cscan.c:176: if (i >= 0x08 && i <= 0x77)
	cjne	r7,#0x08,00261$
00261$:
	jc	00134$
	mov	a,r7
	add	a,#0xff - 0x77
	jc	00134$
;	i2cscan.c:177: EP0BUF[i] = i2c_read(i, 1) ? 1 : 0;
	mov	_i2c_read_PARM_2,#0x01
	mov	dpl, r7
	push	ar7
	push	ar6
	push	ar5
	lcall	_i2c_read
	mov	a, dpl
	pop	ar5
	pop	ar6
	pop	ar7
	jz	00137$
	mov	a,#0x01
00137$:
	mov	r4,a
	mov	dpl,r5
	mov	dph,r6
	mov	a,r4
	movx	@dptr,a
00134$:
;	i2cscan.c:174: for (i = 0; i < 128; i++) {
	inc	r7
	cjne	r7,#0x80,00265$
00265$:
	jc	00133$
;	i2cscan.c:180: EP0BUF[0] = 0;
	mov	dptr,#0xe740
	clr	a
	movx	@dptr,a
;	i2cscan.c:181: reply(128);
	mov	dpl, #0x80
	lcall	_reply
;	i2cscan.c:182: break;
;	i2cscan.c:183: case 0xB1:
	sjmp	00132$
00125$:
;	i2cscan.c:184: n = SETUP(6);
	mov	dptr,#0xe6be
	movx	a,@dptr
;	i2cscan.c:185: if (n == 0 || n > 64)
	mov	r7,a
	jz	00126$
	mov	a,r7
	add	a,#0xff - 0x40
	jnc	00127$
00126$:
;	i2cscan.c:186: n = 64;
	mov	r7,#0x40
00127$:
;	i2cscan.c:187: n = i2c_read(SETUP(2) & 0x7F, n);
	mov	dptr,#0xe6ba
	movx	a,@dptr
	mov	r6,a
	mov	a,#0x7f
	anl	a,r6
	mov	dpl,a
	mov	_i2c_read_PARM_2,r7
	lcall	_i2c_read
;	i2cscan.c:188: reply(n);
	lcall	_reply
;	i2cscan.c:189: break;
;	i2cscan.c:190: case 0xB2:
	sjmp	00132$
00129$:
;	i2cscan.c:191: EP0BUF[0] = 'S'; EP0BUF[1] = 'C'; EP0BUF[2] = 'A'; EP0BUF[3] = 'N';
	mov	dptr,#0xe740
	mov	a,#0x53
	movx	@dptr,a
	inc	dptr
	mov	a,#0x43
	movx	@dptr,a
	inc	dptr
	mov	a,#0x41
	movx	@dptr,a
	inc	dptr
	mov	a,#0x4e
	movx	@dptr,a
;	i2cscan.c:192: reply(4);
	mov	dpl, #0x04
	lcall	_reply
;	i2cscan.c:193: break;
;	i2cscan.c:194: case 0xB3:
	sjmp	00132$
00130$:
;	i2cscan.c:195: EP0BUF[0] = IOA; EP0BUF[1] = IOB; EP0BUF[2] = IOC; EP0BUF[3] = IOD; EP0BUF[4] = IOE;
	mov	dptr,#0xe740
	mov	a,_IOA
	movx	@dptr,a
	inc	dptr
	mov	a,_IOB
	movx	@dptr,a
	inc	dptr
	mov	a,_IOC
	movx	@dptr,a
	inc	dptr
	mov	a,_IOD
	movx	@dptr,a
	inc	dptr
	mov	a,_IOE
	movx	@dptr,a
;	i2cscan.c:196: EP0BUF[5] = OEA; EP0BUF[6] = OEB; EP0BUF[7] = OEC; EP0BUF[8] = OED; EP0BUF[9] = OEE;
	inc	dptr
	mov	a,_OEA
	movx	@dptr,a
	inc	dptr
	mov	a,_OEB
	movx	@dptr,a
	inc	dptr
	mov	a,_OEC
	movx	@dptr,a
	inc	dptr
	mov	a,_OED
	movx	@dptr,a
	inc	dptr
	mov	a,_OEE
	movx	@dptr,a
;	i2cscan.c:197: reply(10);
	mov	dpl, #0x0a
	lcall	_reply
;	i2cscan.c:198: break;
;	i2cscan.c:199: default:
	sjmp	00132$
00131$:
;	i2cscan.c:200: EP0CS |= bmSTALL;
	mov	dptr,#0xe6a0
	movx	a,@dptr
	orl	a,#0x01
	movx	@dptr,a
;	i2cscan.c:201: return;
;	i2cscan.c:202: }
	ret
00132$:
;	i2cscan.c:203: EP0CS |= bmHSNAK;
	mov	dptr,#0xe6a0
	movx	a,@dptr
	orl	a,#0x80
	movx	@dptr,a
;	i2cscan.c:204: }
	ret
;------------------------------------------------------------
;Allocation info for local variables in function 'main'
;------------------------------------------------------------
;i             Allocated to registers r6 r7 
;j             Allocated to registers r4 r5 
;------------------------------------------------------------
;	i2cscan.c:206: void main(void)
;	-----------------------------------------
;	 function main
;	-----------------------------------------
_main:
;	i2cscan.c:211: USBCS |= 0x0A;             /* DISCON | RENUM */
	mov	dptr,#0xe680
	movx	a,@dptr
	orl	a,#0x0a
	movx	@dptr,a
;	i2cscan.c:212: for (i = 0; i < 1500; i++) /* ~1.5 s at 12 MHz */
	mov	r6,#0x00
	mov	r7,#0x00
;	i2cscan.c:213: for (j = 0; j < 120; j++)
00115$:
	mov	r4,#0x78
	mov	r5,#0x00
00108$:
	dec	r4
	cjne	r4,#0xff,00153$
	dec	r5
00153$:
	mov	a,r4
	orl	a,r5
	jnz	00108$
;	i2cscan.c:212: for (i = 0; i < 1500; i++) /* ~1.5 s at 12 MHz */
	inc	r6
	cjne	r6,#0x00,00155$
	inc	r7
00155$:
	mov	ar4,r6
	mov	ar5,r7
	clr	c
	mov	a,r4
	subb	a,#0xdc
	mov	a,r5
	subb	a,#0x05
	jc	00115$
;	i2cscan.c:215: USBIRQ = 0xFF;
	mov	dptr,#0xe65d
	mov	a,#0xff
	movx	@dptr,a
;	i2cscan.c:216: USBCS &= ~0x08;            /* reconnect */
	mov	dptr,#0xe680
	movx	a,@dptr
	anl	a,#0xf7
	movx	@dptr,a
00111$:
;	i2cscan.c:218: if (USBIRQ & 0x01) { /* SUDAV */
	mov	dptr,#0xe65d
	movx	a,@dptr
	jnb	acc.0,00111$
;	i2cscan.c:219: USBIRQ = 0x01;
	mov	dptr,#0xe65d
	mov	a,#0x01
	movx	@dptr,a
;	i2cscan.c:220: handle_setup();
	lcall	_handle_setup
;	i2cscan.c:223: }
	sjmp	00111$
	.area CSEG    (CODE)
	.area CONST   (CODE)
	.area CONST   (CODE)
_dev_desc:
	.db #0x12	; 18
	.db #0x01	; 1
	.db #0x00	; 0
	.db #0x02	; 2
	.db #0xff	; 255
	.db #0xff	; 255
	.db #0xff	; 255
	.db #0x40	; 64
	.db #0x61	; 97	'a'
	.db #0x29	; 41
	.db #0xb0	; 176
	.db #0x66	; 102	'f'
	.db #0x01	; 1
	.db #0x00	; 0
	.db #0x00	; 0
	.db #0x00	; 0
	.db #0x00	; 0
	.db #0x01	; 1
	.area CSEG    (CODE)
	.area CONST   (CODE)
_cfg_desc:
	.db #0x09	; 9
	.db #0x02	; 2
	.db #0x12	; 18
	.db #0x00	; 0
	.db #0x01	; 1
	.db #0x01	; 1
	.db #0x00	; 0
	.db #0x80	; 128
	.db #0x32	; 50	'2'
	.db #0x09	; 9
	.db #0x04	; 4
	.db #0x00	; 0
	.db #0x00	; 0
	.db #0x00	; 0
	.db #0xff	; 255
	.db #0xff	; 255
	.db #0xff	; 255
	.db #0x00	; 0
	.area CSEG    (CODE)
	.area XINIT   (CODE)
	.area CABS    (ABS,CODE)
