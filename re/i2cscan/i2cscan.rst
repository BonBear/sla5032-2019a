                                      1 ;--------------------------------------------------------
                                      2 ; File Created by SDCC : free open source ISO C Compiler
                                      3 ; Version 4.5.0 #15242 (Linux)
                                      4 ;--------------------------------------------------------
                                      5 	.module i2cscan
                                      6 	
                                      7 	.optsdcc -mmcs51 --model-small
                                      8 ;--------------------------------------------------------
                                      9 ; Public variables in this module
                                     10 ;--------------------------------------------------------
                                     11 	.globl _main
                                     12 	.globl _OEE
                                     13 	.globl _OED
                                     14 	.globl _OEC
                                     15 	.globl _OEB
                                     16 	.globl _OEA
                                     17 	.globl _IOE
                                     18 	.globl _IOD
                                     19 	.globl _IOC
                                     20 	.globl _IOB
                                     21 	.globl _IOA
                                     22 ;--------------------------------------------------------
                                     23 ; special function registers
                                     24 ;--------------------------------------------------------
                                     25 	.area RSEG    (ABS,DATA)
      000000                         26 	.org 0x0000
                           000080    27 _IOA	=	0x0080
                           000090    28 _IOB	=	0x0090
                           0000A0    29 _IOC	=	0x00a0
                           0000B0    30 _IOD	=	0x00b0
                           0000B1    31 _IOE	=	0x00b1
                           0000B2    32 _OEA	=	0x00b2
                           0000B3    33 _OEB	=	0x00b3
                           0000B4    34 _OEC	=	0x00b4
                           0000B5    35 _OED	=	0x00b5
                           0000B6    36 _OEE	=	0x00b6
                                     37 ;--------------------------------------------------------
                                     38 ; special function bits
                                     39 ;--------------------------------------------------------
                                     40 	.area RSEG    (ABS,DATA)
      000000                         41 	.org 0x0000
                                     42 ;--------------------------------------------------------
                                     43 ; overlayable register banks
                                     44 ;--------------------------------------------------------
                                     45 	.area REG_BANK_0	(REL,OVR,DATA)
      000000                         46 	.ds 8
                                     47 ;--------------------------------------------------------
                                     48 ; internal ram data
                                     49 ;--------------------------------------------------------
                                     50 	.area DSEG    (DATA)
      000008                         51 _i2c_read_PARM_2:
      000008                         52 	.ds 1
      000009                         53 _send_code_PARM_2:
      000009                         54 	.ds 1
                                     55 ;--------------------------------------------------------
                                     56 ; overlayable items in internal ram
                                     57 ;--------------------------------------------------------
                                     58 	.area	OSEG    (OVR,DATA)
                                     59 	.area	OSEG    (OVR,DATA)
                                     60 	.area	OSEG    (OVR,DATA)
                                     61 ;--------------------------------------------------------
                                     62 ; Stack segment in internal ram
                                     63 ;--------------------------------------------------------
                                     64 	.area SSEG
      00000A                         65 __start__stack:
      00000A                         66 	.ds	1
                                     67 
                                     68 ;--------------------------------------------------------
                                     69 ; indirectly addressable internal ram data
                                     70 ;--------------------------------------------------------
                                     71 	.area ISEG    (DATA)
                                     72 ;--------------------------------------------------------
                                     73 ; absolute internal ram data
                                     74 ;--------------------------------------------------------
                                     75 	.area IABS    (ABS,DATA)
                                     76 	.area IABS    (ABS,DATA)
                                     77 ;--------------------------------------------------------
                                     78 ; bit data
                                     79 ;--------------------------------------------------------
                                     80 	.area BSEG    (BIT)
                                     81 ;--------------------------------------------------------
                                     82 ; paged external ram data
                                     83 ;--------------------------------------------------------
                                     84 	.area PSEG    (PAG,XDATA)
                                     85 ;--------------------------------------------------------
                                     86 ; uninitialized external ram data
                                     87 ;--------------------------------------------------------
                                     88 	.area XSEG    (XDATA)
                                     89 ;--------------------------------------------------------
                                     90 ; absolute external ram data
                                     91 ;--------------------------------------------------------
                                     92 	.area XABS    (ABS,XDATA)
                                     93 ;--------------------------------------------------------
                                     94 ; initialized external ram data
                                     95 ;--------------------------------------------------------
                                     96 	.area XISEG   (XDATA)
                                     97 	.area HOME    (CODE)
                                     98 	.area GSINIT0 (CODE)
                                     99 	.area GSINIT1 (CODE)
                                    100 	.area GSINIT2 (CODE)
                                    101 	.area GSINIT3 (CODE)
                                    102 	.area GSINIT4 (CODE)
                                    103 	.area GSINIT5 (CODE)
                                    104 	.area GSINIT  (CODE)
                                    105 	.area GSFINAL (CODE)
                                    106 	.area CSEG    (CODE)
                                    107 ;--------------------------------------------------------
                                    108 ; interrupt vector
                                    109 ;--------------------------------------------------------
                                    110 	.area HOME    (CODE)
      000000                        111 __interrupt_vect:
      000000 02 00 4C         [24]  112 	ljmp	__sdcc_gsinit_startup
                                    113 ; restartable atomic support routines
      000003                        114 	.ds	5
      000008                        115 sdcc_atomic_exchange_rollback_start::
      000008 00               [12]  116 	nop
      000009 00               [12]  117 	nop
      00000A                        118 sdcc_atomic_exchange_pdata_impl:
      00000A E2               [24]  119 	movx	a, @r0
      00000B FB               [12]  120 	mov	r3, a
      00000C EA               [12]  121 	mov	a, r2
      00000D F2               [24]  122 	movx	@r0, a
      00000E 80 2C            [24]  123 	sjmp	sdcc_atomic_exchange_exit
      000010 00               [12]  124 	nop
      000011 00               [12]  125 	nop
      000012                        126 sdcc_atomic_exchange_xdata_impl:
      000012 E0               [24]  127 	movx	a, @dptr
      000013 FB               [12]  128 	mov	r3, a
      000014 EA               [12]  129 	mov	a, r2
      000015 F0               [24]  130 	movx	@dptr, a
      000016 80 24            [24]  131 	sjmp	sdcc_atomic_exchange_exit
      000018                        132 sdcc_atomic_compare_exchange_idata_impl:
      000018 E6               [12]  133 	mov	a, @r0
      000019 B5 02 02         [24]  134 	cjne	a, ar2, .+#5
      00001C EB               [12]  135 	mov	a, r3
      00001D F6               [12]  136 	mov	@r0, a
      00001E 22               [24]  137 	ret
      00001F 00               [12]  138 	nop
      000020                        139 sdcc_atomic_compare_exchange_pdata_impl:
      000020 E2               [24]  140 	movx	a, @r0
      000021 B5 02 02         [24]  141 	cjne	a, ar2, .+#5
      000024 EB               [12]  142 	mov	a, r3
      000025 F2               [24]  143 	movx	@r0, a
      000026 22               [24]  144 	ret
      000027 00               [12]  145 	nop
      000028                        146 sdcc_atomic_compare_exchange_xdata_impl:
      000028 E0               [24]  147 	movx	a, @dptr
      000029 B5 02 02         [24]  148 	cjne	a, ar2, .+#5
      00002C EB               [12]  149 	mov	a, r3
      00002D F0               [24]  150 	movx	@dptr, a
      00002E 22               [24]  151 	ret
      00002F                        152 sdcc_atomic_exchange_rollback_end::
                                    153 
      00002F                        154 sdcc_atomic_exchange_gptr_impl::
      00002F 30 F6 E0         [24]  155 	jnb	b.6, sdcc_atomic_exchange_xdata_impl
      000032 A8 82            [24]  156 	mov	r0, dpl
      000034 20 F5 D3         [24]  157 	jb	b.5, sdcc_atomic_exchange_pdata_impl
      000037                        158 sdcc_atomic_exchange_idata_impl:
      000037 EA               [12]  159 	mov	a, r2
      000038 C6               [12]  160 	xch	a, @r0
      000039 F5 82            [12]  161 	mov	dpl, a
      00003B 22               [24]  162 	ret
      00003C                        163 sdcc_atomic_exchange_exit:
      00003C 8B 82            [24]  164 	mov	dpl, r3
      00003E 22               [24]  165 	ret
      00003F                        166 sdcc_atomic_compare_exchange_gptr_impl::
      00003F 30 F6 E6         [24]  167 	jnb	b.6, sdcc_atomic_compare_exchange_xdata_impl
      000042 A8 82            [24]  168 	mov	r0, dpl
      000044 20 F5 D9         [24]  169 	jb	b.5, sdcc_atomic_compare_exchange_pdata_impl
      000047 80 CF            [24]  170 	sjmp	sdcc_atomic_compare_exchange_idata_impl
                                    171 ;--------------------------------------------------------
                                    172 ; global & static initialisations
                                    173 ;--------------------------------------------------------
                                    174 	.area HOME    (CODE)
                                    175 	.area GSINIT  (CODE)
                                    176 	.area GSFINAL (CODE)
                                    177 	.area GSINIT  (CODE)
                                    178 	.globl __sdcc_gsinit_startup
                                    179 	.globl __sdcc_program_startup
                                    180 	.globl __start__stack
                                    181 	.globl __mcs51_genXINIT
                                    182 	.globl __mcs51_genXRAMCLEAR
                                    183 	.globl __mcs51_genRAMCLEAR
                                    184 	.area GSFINAL (CODE)
      0000A5 02 00 49         [24]  185 	ljmp	__sdcc_program_startup
                                    186 ;--------------------------------------------------------
                                    187 ; Home
                                    188 ;--------------------------------------------------------
                                    189 	.area HOME    (CODE)
                                    190 	.area HOME    (CODE)
      000049                        191 __sdcc_program_startup:
      000049 02 03 72         [24]  192 	ljmp	_main
                                    193 ;	return from main will return to caller
                                    194 ;--------------------------------------------------------
                                    195 ; code
                                    196 ;--------------------------------------------------------
                                    197 	.area CSEG    (CODE)
                                    198 ;------------------------------------------------------------
                                    199 ;Allocation info for local variables in function 'wait_done'
                                    200 ;------------------------------------------------------------
                                    201 ;t             Allocated to registers r6 r7 
                                    202 ;------------------------------------------------------------
                                    203 ;	i2cscan.c:49: static uint8_t wait_done(void)
                                    204 ;	-----------------------------------------
                                    205 ;	 function wait_done
                                    206 ;	-----------------------------------------
      0000A8                        207 _wait_done:
                           000007   208 	ar7 = 0x07
                           000006   209 	ar6 = 0x06
                           000005   210 	ar5 = 0x05
                           000004   211 	ar4 = 0x04
                           000003   212 	ar3 = 0x03
                           000002   213 	ar2 = 0x02
                           000001   214 	ar1 = 0x01
                           000000   215 	ar0 = 0x00
                                    216 ;	i2cscan.c:52: while (!(I2CS & bmDONE)) {
      0000A8 7E 50            [12]  217 	mov	r6,#0x50
      0000AA 7F C3            [12]  218 	mov	r7,#0xc3
      0000AC                        219 00105$:
      0000AC 90 E6 78         [24]  220 	mov	dptr,#0xe678
      0000AF E0               [24]  221 	movx	a,@dptr
      0000B0 20 E0 17         [24]  222 	jb	acc.0,00107$
                                    223 ;	i2cscan.c:53: if (I2CS & bmBERR)
      0000B3 90 E6 78         [24]  224 	mov	dptr,#0xe678
      0000B6 E0               [24]  225 	movx	a,@dptr
      0000B7 30 E2 04         [24]  226 	jnb	acc.2,00102$
                                    227 ;	i2cscan.c:54: return 0;
      0000BA 75 82 00         [24]  228 	mov	dpl, #0x00
      0000BD 22               [24]  229 	ret
      0000BE                        230 00102$:
                                    231 ;	i2cscan.c:55: if (--t == 0)
      0000BE 1E               [12]  232 	dec	r6
      0000BF BE FF 01         [24]  233 	cjne	r6,#0xff,00136$
      0000C2 1F               [12]  234 	dec	r7
      0000C3                        235 00136$:
      0000C3 EE               [12]  236 	mov	a,r6
      0000C4 4F               [12]  237 	orl	a,r7
                                    238 ;	i2cscan.c:56: return 0;
      0000C5 70 E5            [24]  239 	jnz	00105$
      0000C7 F5 82            [12]  240 	mov	dpl,a
      0000C9 22               [24]  241 	ret
      0000CA                        242 00107$:
                                    243 ;	i2cscan.c:58: return 1;
      0000CA 75 82 01         [24]  244 	mov	dpl, #0x01
                                    245 ;	i2cscan.c:59: }
      0000CD 22               [24]  246 	ret
                                    247 ;------------------------------------------------------------
                                    248 ;Allocation info for local variables in function 'wait_stop'
                                    249 ;------------------------------------------------------------
                                    250 ;t             Allocated to registers r6 r7 
                                    251 ;------------------------------------------------------------
                                    252 ;	i2cscan.c:61: static void wait_stop(void)
                                    253 ;	-----------------------------------------
                                    254 ;	 function wait_stop
                                    255 ;	-----------------------------------------
      0000CE                        256 _wait_stop:
                                    257 ;	i2cscan.c:64: while ((I2CS & bmSTOP) && --t)
      0000CE 7E 50            [12]  258 	mov	r6,#0x50
      0000D0 7F C3            [12]  259 	mov	r7,#0xc3
      0000D2                        260 00102$:
      0000D2 90 E6 78         [24]  261 	mov	dptr,#0xe678
      0000D5 E0               [24]  262 	movx	a,@dptr
      0000D6 30 E6 09         [24]  263 	jnb	acc.6,00105$
      0000D9 1E               [12]  264 	dec	r6
      0000DA BE FF 01         [24]  265 	cjne	r6,#0xff,00121$
      0000DD 1F               [12]  266 	dec	r7
      0000DE                        267 00121$:
      0000DE EE               [12]  268 	mov	a,r6
      0000DF 4F               [12]  269 	orl	a,r7
      0000E0 70 F0            [24]  270 	jnz	00102$
      0000E2                        271 00105$:
                                    272 ;	i2cscan.c:66: }
      0000E2 22               [24]  273 	ret
                                    274 ;------------------------------------------------------------
                                    275 ;Allocation info for local variables in function 'i2c_read'
                                    276 ;------------------------------------------------------------
                                    277 ;n             Allocated with name '_i2c_read_PARM_2'
                                    278 ;addr          Allocated to registers r7 
                                    279 ;i             Allocated to registers r7 
                                    280 ;------------------------------------------------------------
                                    281 ;	i2cscan.c:69: static uint8_t i2c_read(uint8_t addr, uint8_t n)
                                    282 ;	-----------------------------------------
                                    283 ;	 function i2c_read
                                    284 ;	-----------------------------------------
      0000E3                        285 _i2c_read:
      0000E3 AF 82            [24]  286 	mov	r7, dpl
                                    287 ;	i2cscan.c:73: wait_stop();
      0000E5 C0 07            [24]  288 	push	ar7
      0000E7 12 00 CE         [24]  289 	lcall	_wait_stop
      0000EA D0 07            [24]  290 	pop	ar7
                                    291 ;	i2cscan.c:74: I2CS |= bmSTART;
      0000EC 90 E6 78         [24]  292 	mov	dptr,#0xe678
      0000EF E0               [24]  293 	movx	a,@dptr
      0000F0 44 80            [12]  294 	orl	a,#0x80
      0000F2 F0               [24]  295 	movx	@dptr,a
                                    296 ;	i2cscan.c:75: I2DAT = (addr << 1) | 1;
      0000F3 EF               [12]  297 	mov	a,r7
      0000F4 2F               [12]  298 	add	a,r7
      0000F5 FF               [12]  299 	mov	r7,a
      0000F6 43 07 01         [24]  300 	orl	ar7,#0x01
      0000F9 90 E6 79         [24]  301 	mov	dptr,#0xe679
      0000FC EF               [12]  302 	mov	a,r7
      0000FD F0               [24]  303 	movx	@dptr,a
                                    304 ;	i2cscan.c:76: if (!wait_done() || !(I2CS & bmACK)) {
      0000FE 12 00 A8         [24]  305 	lcall	_wait_done
      000101 E5 82            [12]  306 	mov	a, dpl
      000103 60 07            [24]  307 	jz	00101$
      000105 90 E6 78         [24]  308 	mov	dptr,#0xe678
      000108 E0               [24]  309 	movx	a,@dptr
      000109 20 E1 0E         [24]  310 	jb	acc.1,00102$
      00010C                        311 00101$:
                                    312 ;	i2cscan.c:77: I2CS |= bmSTOP;
      00010C 90 E6 78         [24]  313 	mov	dptr,#0xe678
      00010F E0               [24]  314 	movx	a,@dptr
      000110 44 40            [12]  315 	orl	a,#0x40
      000112 F0               [24]  316 	movx	@dptr,a
                                    317 ;	i2cscan.c:78: wait_stop();
      000113 12 00 CE         [24]  318 	lcall	_wait_stop
                                    319 ;	i2cscan.c:79: return 0;
      000116 75 82 00         [24]  320 	mov	dpl, #0x00
      000119 22               [24]  321 	ret
      00011A                        322 00102$:
                                    323 ;	i2cscan.c:81: if (n == 1)
      00011A 74 01            [12]  324 	mov	a,#0x01
      00011C B5 08 07         [24]  325 	cjne	a,_i2c_read_PARM_2,00105$
                                    326 ;	i2cscan.c:82: I2CS |= bmLASTRD;
      00011F 90 E6 78         [24]  327 	mov	dptr,#0xe678
      000122 E0               [24]  328 	movx	a,@dptr
      000123 44 20            [12]  329 	orl	a,#0x20
      000125 F0               [24]  330 	movx	@dptr,a
      000126                        331 00105$:
                                    332 ;	i2cscan.c:83: i = I2DAT; /* dummy read starts the first byte */
      000126 90 E6 79         [24]  333 	mov	dptr,#0xe679
      000129 E0               [24]  334 	movx	a,@dptr
                                    335 ;	i2cscan.c:84: for (i = 0; i < n; i++) {
      00012A 7F 00            [12]  336 	mov	r7,#0x00
      00012C                        337 00114$:
      00012C C3               [12]  338 	clr	c
      00012D EF               [12]  339 	mov	a,r7
      00012E 95 08            [12]  340 	subb	a,_i2c_read_PARM_2
      000130 50 56            [24]  341 	jnc	00112$
                                    342 ;	i2cscan.c:85: if (!wait_done())
      000132 C0 07            [24]  343 	push	ar7
      000134 12 00 A8         [24]  344 	lcall	_wait_done
      000137 E5 82            [12]  345 	mov	a, dpl
      000139 D0 07            [24]  346 	pop	ar7
      00013B 60 4B            [24]  347 	jz	00112$
                                    348 ;	i2cscan.c:87: if (i == n - 2)
      00013D AD 08            [24]  349 	mov	r5,_i2c_read_PARM_2
      00013F 7E 00            [12]  350 	mov	r6,#0x00
      000141 ED               [12]  351 	mov	a,r5
      000142 24 FE            [12]  352 	add	a,#0xfe
      000144 FB               [12]  353 	mov	r3,a
      000145 EE               [12]  354 	mov	a,r6
      000146 34 FF            [12]  355 	addc	a,#0xff
      000148 FC               [12]  356 	mov	r4,a
      000149 8F 01            [24]  357 	mov	ar1,r7
      00014B 7A 00            [12]  358 	mov	r2,#0x00
      00014D E9               [12]  359 	mov	a,r1
      00014E B5 03 0B         [24]  360 	cjne	a,ar3,00109$
      000151 EA               [12]  361 	mov	a,r2
      000152 B5 04 07         [24]  362 	cjne	a,ar4,00109$
                                    363 ;	i2cscan.c:88: I2CS |= bmLASTRD;
      000155 90 E6 78         [24]  364 	mov	dptr,#0xe678
      000158 E0               [24]  365 	movx	a,@dptr
      000159 44 20            [12]  366 	orl	a,#0x20
      00015B F0               [24]  367 	movx	@dptr,a
      00015C                        368 00109$:
                                    369 ;	i2cscan.c:89: if (i == n - 1)
      00015C 1D               [12]  370 	dec	r5
      00015D BD FF 01         [24]  371 	cjne	r5,#0xff,00169$
      000160 1E               [12]  372 	dec	r6
      000161                        373 00169$:
      000161 8F 03            [24]  374 	mov	ar3,r7
      000163 7C 00            [12]  375 	mov	r4,#0x00
      000165 EB               [12]  376 	mov	a,r3
      000166 B5 05 0B         [24]  377 	cjne	a,ar5,00111$
      000169 EC               [12]  378 	mov	a,r4
      00016A B5 06 07         [24]  379 	cjne	a,ar6,00111$
                                    380 ;	i2cscan.c:90: I2CS |= bmSTOP;
      00016D 90 E6 78         [24]  381 	mov	dptr,#0xe678
      000170 E0               [24]  382 	movx	a,@dptr
      000171 44 40            [12]  383 	orl	a,#0x40
      000173 F0               [24]  384 	movx	@dptr,a
      000174                        385 00111$:
                                    386 ;	i2cscan.c:91: EP0BUF[i] = I2DAT;
      000174 74 40            [12]  387 	mov	a,#0x40
      000176 2F               [12]  388 	add	a, r7
      000177 FD               [12]  389 	mov	r5,a
      000178 E4               [12]  390 	clr	a
      000179 34 E7            [12]  391 	addc	a,#0xe7
      00017B FE               [12]  392 	mov	r6,a
      00017C 90 E6 79         [24]  393 	mov	dptr,#0xe679
      00017F E0               [24]  394 	movx	a,@dptr
      000180 8D 82            [24]  395 	mov	dpl,r5
      000182 8E 83            [24]  396 	mov	dph,r6
      000184 F0               [24]  397 	movx	@dptr,a
                                    398 ;	i2cscan.c:84: for (i = 0; i < n; i++) {
      000185 0F               [12]  399 	inc	r7
      000186 80 A4            [24]  400 	sjmp	00114$
      000188                        401 00112$:
                                    402 ;	i2cscan.c:93: wait_stop();
      000188 C0 07            [24]  403 	push	ar7
      00018A 12 00 CE         [24]  404 	lcall	_wait_stop
      00018D D0 07            [24]  405 	pop	ar7
                                    406 ;	i2cscan.c:94: return i;
      00018F 8F 82            [24]  407 	mov	dpl, r7
                                    408 ;	i2cscan.c:95: }
      000191 22               [24]  409 	ret
                                    410 ;------------------------------------------------------------
                                    411 ;Allocation info for local variables in function 'reply'
                                    412 ;------------------------------------------------------------
                                    413 ;len           Allocated to registers r7 
                                    414 ;want          Allocated to registers r6 
                                    415 ;------------------------------------------------------------
                                    416 ;	i2cscan.c:97: static void reply(uint8_t len)
                                    417 ;	-----------------------------------------
                                    418 ;	 function reply
                                    419 ;	-----------------------------------------
      000192                        420 _reply:
      000192 AF 82            [24]  421 	mov	r7, dpl
                                    422 ;	i2cscan.c:99: uint8_t want = SETUP(6);
      000194 90 E6 BE         [24]  423 	mov	dptr,#0xe6be
      000197 E0               [24]  424 	movx	a,@dptr
      000198 FE               [12]  425 	mov	r6,a
                                    426 ;	i2cscan.c:100: if (SETUP(7) == 0 && want < len)
      000199 A3               [24]  427 	inc	dptr
      00019A E0               [24]  428 	movx	a,@dptr
      00019B 70 07            [24]  429 	jnz	00102$
      00019D C3               [12]  430 	clr	c
      00019E EE               [12]  431 	mov	a,r6
      00019F 9F               [12]  432 	subb	a,r7
      0001A0 50 02            [24]  433 	jnc	00102$
                                    434 ;	i2cscan.c:101: len = want;
      0001A2 8E 07            [24]  435 	mov	ar7,r6
      0001A4                        436 00102$:
                                    437 ;	i2cscan.c:102: EP0BCH = 0;
      0001A4 90 E6 8A         [24]  438 	mov	dptr,#0xe68a
      0001A7 E4               [12]  439 	clr	a
      0001A8 F0               [24]  440 	movx	@dptr,a
                                    441 ;	i2cscan.c:103: EP0BCL = len;
      0001A9 A3               [24]  442 	inc	dptr
      0001AA EF               [12]  443 	mov	a,r7
      0001AB F0               [24]  444 	movx	@dptr,a
                                    445 ;	i2cscan.c:104: }
      0001AC 22               [24]  446 	ret
                                    447 ;------------------------------------------------------------
                                    448 ;Allocation info for local variables in function 'send_code'
                                    449 ;------------------------------------------------------------
                                    450 ;len           Allocated with name '_send_code_PARM_2'
                                    451 ;p             Allocated to registers r6 r7 
                                    452 ;i             Allocated to registers r5 
                                    453 ;------------------------------------------------------------
                                    454 ;	i2cscan.c:118: static void send_code(const __code uint8_t *p, uint8_t len)
                                    455 ;	-----------------------------------------
                                    456 ;	 function send_code
                                    457 ;	-----------------------------------------
      0001AD                        458 _send_code:
      0001AD AE 82            [24]  459 	mov	r6, dpl
      0001AF AF 83            [24]  460 	mov	r7, dph
                                    461 ;	i2cscan.c:121: for (i = 0; i < len; i++)
      0001B1 7D 00            [12]  462 	mov	r5,#0x00
      0001B3                        463 00103$:
      0001B3 C3               [12]  464 	clr	c
      0001B4 ED               [12]  465 	mov	a,r5
      0001B5 95 09            [12]  466 	subb	a,_send_code_PARM_2
      0001B7 50 1A            [24]  467 	jnc	00101$
                                    468 ;	i2cscan.c:122: EP0BUF[i] = p[i];
      0001B9 74 40            [12]  469 	mov	a,#0x40
      0001BB 2D               [12]  470 	add	a, r5
      0001BC FB               [12]  471 	mov	r3,a
      0001BD E4               [12]  472 	clr	a
      0001BE 34 E7            [12]  473 	addc	a,#0xe7
      0001C0 FC               [12]  474 	mov	r4,a
      0001C1 ED               [12]  475 	mov	a,r5
      0001C2 2E               [12]  476 	add	a, r6
      0001C3 F5 82            [12]  477 	mov	dpl,a
      0001C5 E4               [12]  478 	clr	a
      0001C6 3F               [12]  479 	addc	a, r7
      0001C7 F5 83            [12]  480 	mov	dph,a
      0001C9 E4               [12]  481 	clr	a
      0001CA 93               [24]  482 	movc	a,@a+dptr
      0001CB 8B 82            [24]  483 	mov	dpl,r3
      0001CD 8C 83            [24]  484 	mov	dph,r4
      0001CF F0               [24]  485 	movx	@dptr,a
                                    486 ;	i2cscan.c:121: for (i = 0; i < len; i++)
      0001D0 0D               [12]  487 	inc	r5
      0001D1 80 E0            [24]  488 	sjmp	00103$
      0001D3                        489 00101$:
                                    490 ;	i2cscan.c:123: reply(len);
      0001D3 85 09 82         [24]  491 	mov	dpl, _send_code_PARM_2
                                    492 ;	i2cscan.c:124: }
      0001D6 02 01 92         [24]  493 	ljmp	_reply
                                    494 ;------------------------------------------------------------
                                    495 ;Allocation info for local variables in function 'handle_setup'
                                    496 ;------------------------------------------------------------
                                    497 ;req_type      Allocated to registers r7 
                                    498 ;req           Allocated to registers r6 
                                    499 ;i             Allocated to registers r7 
                                    500 ;n             Allocated to registers 
                                    501 ;------------------------------------------------------------
                                    502 ;	i2cscan.c:126: static void handle_setup(void)
                                    503 ;	-----------------------------------------
                                    504 ;	 function handle_setup
                                    505 ;	-----------------------------------------
      0001D9                        506 _handle_setup:
                                    507 ;	i2cscan.c:128: uint8_t req_type = SETUP(0), req = SETUP(1), i, n;
      0001D9 90 E6 B8         [24]  508 	mov	dptr,#0xe6b8
      0001DC E0               [24]  509 	movx	a,@dptr
      0001DD FF               [12]  510 	mov	r7,a
      0001DE A3               [24]  511 	inc	dptr
      0001DF E0               [24]  512 	movx	a,@dptr
      0001E0 FE               [12]  513 	mov	r6,a
                                    514 ;	i2cscan.c:130: if ((req_type & 0x60) == 0) { /* standard request */
      0001E1 EF               [12]  515 	mov	a,r7
      0001E2 54 60            [12]  516 	anl	a,#0x60
      0001E4 60 03            [24]  517 	jz	00246$
      0001E6 02 02 89         [24]  518 	ljmp	00117$
      0001E9                        519 00246$:
                                    520 ;	i2cscan.c:131: switch (req) {
      0001E9 EE               [12]  521 	mov	a,r6
      0001EA 24 F4            [12]  522 	add	a,#0xff - 0x0b
      0001EC 50 03            [24]  523 	jnc	00247$
      0001EE 02 02 79         [24]  524 	ljmp	00114$
      0001F1                        525 00247$:
      0001F1 EE               [12]  526 	mov	a,r6
      0001F2 24 0A            [12]  527 	add	a,#(00248$-3-.)
      0001F4 83               [24]  528 	movc	a,@a+pc
      0001F5 F5 82            [12]  529 	mov	dpl,a
      0001F7 EE               [12]  530 	mov	a,r6
      0001F8 24 10            [12]  531 	add	a,#(00249$-3-.)
      0001FA 83               [24]  532 	movc	a,@a+pc
      0001FB F5 83            [12]  533 	mov	dph,a
      0001FD E4               [12]  534 	clr	a
      0001FE 73               [24]  535 	jmp	@a+dptr
      0001FF                        536 00248$:
      0001FF 4F                     537 	.db	00107$
      000200 81                     538 	.db	00115$
      000201 79                     539 	.db	00114$
      000202 81                     540 	.db	00115$
      000203 79                     541 	.db	00114$
      000204 79                     542 	.db	00114$
      000205 17                     543 	.db	00101$
      000206 79                     544 	.db	00114$
      000207 5E                     545 	.db	00108$
      000208 81                     546 	.db	00115$
      000209 6C                     547 	.db	00109$
      00020A 81                     548 	.db	00115$
      00020B                        549 00249$:
      00020B 02                     550 	.db	00107$>>8
      00020C 02                     551 	.db	00115$>>8
      00020D 02                     552 	.db	00114$>>8
      00020E 02                     553 	.db	00115$>>8
      00020F 02                     554 	.db	00114$>>8
      000210 02                     555 	.db	00114$>>8
      000211 02                     556 	.db	00101$>>8
      000212 02                     557 	.db	00114$>>8
      000213 02                     558 	.db	00108$>>8
      000214 02                     559 	.db	00115$>>8
      000215 02                     560 	.db	00109$>>8
      000216 02                     561 	.db	00115$>>8
                                    562 ;	i2cscan.c:132: case 0x06: /* GET_DESCRIPTOR */
      000217                        563 00101$:
                                    564 ;	i2cscan.c:133: if (SETUP(3) == 1) {
      000217 90 E6 BB         [24]  565 	mov	dptr,#0xe6bb
      00021A E0               [24]  566 	movx	a,@dptr
      00021B FF               [12]  567 	mov	r7,a
      00021C BF 01 0B         [24]  568 	cjne	r7,#0x01,00103$
                                    569 ;	i2cscan.c:134: send_code(dev_desc, 18);
      00021F 75 09 12         [24]  570 	mov	_send_code_PARM_2,#0x12
      000222 90 03 BF         [24]  571 	mov	dptr,#_dev_desc
      000225 12 01 AD         [24]  572 	lcall	_send_code
                                    573 ;	i2cscan.c:135: break;
      000228 80 57            [24]  574 	sjmp	00115$
      00022A                        575 00103$:
                                    576 ;	i2cscan.c:137: if (SETUP(3) == 2 || SETUP(3) == 7) {
      00022A 90 E6 BB         [24]  577 	mov	dptr,#0xe6bb
      00022D E0               [24]  578 	movx	a,@dptr
      00022E FF               [12]  579 	mov	r7,a
      00022F BF 02 02         [24]  580 	cjne	r7,#0x02,00252$
      000232 80 08            [24]  581 	sjmp	00104$
      000234                        582 00252$:
      000234 90 E6 BB         [24]  583 	mov	dptr,#0xe6bb
      000237 E0               [24]  584 	movx	a,@dptr
      000238 FF               [12]  585 	mov	r7,a
      000239 BF 07 0B         [24]  586 	cjne	r7,#0x07,00105$
      00023C                        587 00104$:
                                    588 ;	i2cscan.c:138: send_code(cfg_desc, 18);
      00023C 75 09 12         [24]  589 	mov	_send_code_PARM_2,#0x12
      00023F 90 03 D1         [24]  590 	mov	dptr,#_cfg_desc
      000242 12 01 AD         [24]  591 	lcall	_send_code
                                    592 ;	i2cscan.c:139: break;
      000245 80 3A            [24]  593 	sjmp	00115$
      000247                        594 00105$:
                                    595 ;	i2cscan.c:141: EP0CS |= bmSTALL; /* strings, qualifier: not provided */
      000247 90 E6 A0         [24]  596 	mov	dptr,#0xe6a0
      00024A E0               [24]  597 	movx	a,@dptr
      00024B 44 01            [12]  598 	orl	a,#0x01
      00024D F0               [24]  599 	movx	@dptr,a
                                    600 ;	i2cscan.c:142: return;
      00024E 22               [24]  601 	ret
                                    602 ;	i2cscan.c:143: case 0x00: /* GET_STATUS */
      00024F                        603 00107$:
                                    604 ;	i2cscan.c:144: EP0BUF[0] = 0;
      00024F 90 E7 40         [24]  605 	mov	dptr,#0xe740
      000252 E4               [12]  606 	clr	a
      000253 F0               [24]  607 	movx	@dptr,a
                                    608 ;	i2cscan.c:145: EP0BUF[1] = 0;
      000254 A3               [24]  609 	inc	dptr
      000255 F0               [24]  610 	movx	@dptr,a
                                    611 ;	i2cscan.c:146: reply(2);
      000256 75 82 02         [24]  612 	mov	dpl, #0x02
      000259 12 01 92         [24]  613 	lcall	_reply
                                    614 ;	i2cscan.c:147: break;
                                    615 ;	i2cscan.c:148: case 0x08: /* GET_CONFIGURATION */
      00025C 80 23            [24]  616 	sjmp	00115$
      00025E                        617 00108$:
                                    618 ;	i2cscan.c:149: EP0BUF[0] = 1;
      00025E 90 E7 40         [24]  619 	mov	dptr,#0xe740
      000261 74 01            [12]  620 	mov	a,#0x01
      000263 F0               [24]  621 	movx	@dptr,a
                                    622 ;	i2cscan.c:150: reply(1);
      000264 75 82 01         [24]  623 	mov	dpl, #0x01
      000267 12 01 92         [24]  624 	lcall	_reply
                                    625 ;	i2cscan.c:151: break;
                                    626 ;	i2cscan.c:152: case 0x0A: /* GET_INTERFACE */
      00026A 80 15            [24]  627 	sjmp	00115$
      00026C                        628 00109$:
                                    629 ;	i2cscan.c:153: EP0BUF[0] = 0;
      00026C 90 E7 40         [24]  630 	mov	dptr,#0xe740
      00026F E4               [12]  631 	clr	a
      000270 F0               [24]  632 	movx	@dptr,a
                                    633 ;	i2cscan.c:154: reply(1);
      000271 75 82 01         [24]  634 	mov	dpl, #0x01
      000274 12 01 92         [24]  635 	lcall	_reply
                                    636 ;	i2cscan.c:155: break;
                                    637 ;	i2cscan.c:161: default:  /* GET_DESCRIPTOR etc. not supported */
      000277 80 08            [24]  638 	sjmp	00115$
      000279                        639 00114$:
                                    640 ;	i2cscan.c:162: EP0CS |= bmSTALL;
      000279 90 E6 A0         [24]  641 	mov	dptr,#0xe6a0
      00027C E0               [24]  642 	movx	a,@dptr
      00027D 44 01            [12]  643 	orl	a,#0x01
      00027F F0               [24]  644 	movx	@dptr,a
                                    645 ;	i2cscan.c:163: return;
      000280 22               [24]  646 	ret
                                    647 ;	i2cscan.c:164: }
      000281                        648 00115$:
                                    649 ;	i2cscan.c:165: EP0CS |= bmHSNAK;
      000281 90 E6 A0         [24]  650 	mov	dptr,#0xe6a0
      000284 E0               [24]  651 	movx	a,@dptr
      000285 44 80            [12]  652 	orl	a,#0x80
      000287 F0               [24]  653 	movx	@dptr,a
                                    654 ;	i2cscan.c:166: return;
      000288 22               [24]  655 	ret
      000289                        656 00117$:
                                    657 ;	i2cscan.c:169: if (req == 0xA0) /* firmware load is handled by the FX2 core, not by us */
      000289 BE A0 01         [24]  658 	cjne	r6,#0xa0,00119$
                                    659 ;	i2cscan.c:170: return;
      00028C 22               [24]  660 	ret
      00028D                        661 00119$:
                                    662 ;	i2cscan.c:172: switch (req) {
      00028D BE B0 02         [24]  663 	cjne	r6,#0xb0,00257$
      000290 80 14            [24]  664 	sjmp	00151$
      000292                        665 00257$:
      000292 BE B1 02         [24]  666 	cjne	r6,#0xb1,00258$
      000295 80 5D            [24]  667 	sjmp	00125$
      000297                        668 00258$:
      000297 BE B2 03         [24]  669 	cjne	r6,#0xb2,00259$
      00029A 02 03 16         [24]  670 	ljmp	00129$
      00029D                        671 00259$:
      00029D BE B3 03         [24]  672 	cjne	r6,#0xb3,00260$
      0002A0 02 03 30         [24]  673 	ljmp	00130$
      0002A3                        674 00260$:
      0002A3 02 03 62         [24]  675 	ljmp	00131$
                                    676 ;	i2cscan.c:174: for (i = 0; i < 128; i++) {
      0002A6                        677 00151$:
      0002A6 7F 00            [12]  678 	mov	r7,#0x00
      0002A8                        679 00133$:
                                    680 ;	i2cscan.c:175: EP0BUF[i] = 0;
      0002A8 74 40            [12]  681 	mov	a,#0x40
      0002AA 2F               [12]  682 	add	a, r7
      0002AB FD               [12]  683 	mov	r5,a
      0002AC E4               [12]  684 	clr	a
      0002AD 34 E7            [12]  685 	addc	a,#0xe7
      0002AF FE               [12]  686 	mov	r6,a
      0002B0 8D 82            [24]  687 	mov	dpl,r5
      0002B2 8E 83            [24]  688 	mov	dph,r6
      0002B4 E4               [12]  689 	clr	a
      0002B5 F0               [24]  690 	movx	@dptr,a
                                    691 ;	i2cscan.c:176: if (i >= 0x08 && i <= 0x77)
      0002B6 BF 08 00         [24]  692 	cjne	r7,#0x08,00261$
      0002B9                        693 00261$:
      0002B9 40 26            [24]  694 	jc	00134$
      0002BB EF               [12]  695 	mov	a,r7
      0002BC 24 88            [12]  696 	add	a,#0xff - 0x77
      0002BE 40 21            [24]  697 	jc	00134$
                                    698 ;	i2cscan.c:177: EP0BUF[i] = i2c_read(i, 1) ? 1 : 0;
      0002C0 75 08 01         [24]  699 	mov	_i2c_read_PARM_2,#0x01
      0002C3 8F 82            [24]  700 	mov	dpl, r7
      0002C5 C0 07            [24]  701 	push	ar7
      0002C7 C0 06            [24]  702 	push	ar6
      0002C9 C0 05            [24]  703 	push	ar5
      0002CB 12 00 E3         [24]  704 	lcall	_i2c_read
      0002CE E5 82            [12]  705 	mov	a, dpl
      0002D0 D0 05            [24]  706 	pop	ar5
      0002D2 D0 06            [24]  707 	pop	ar6
      0002D4 D0 07            [24]  708 	pop	ar7
      0002D6 60 02            [24]  709 	jz	00137$
      0002D8 74 01            [12]  710 	mov	a,#0x01
      0002DA                        711 00137$:
      0002DA FC               [12]  712 	mov	r4,a
      0002DB 8D 82            [24]  713 	mov	dpl,r5
      0002DD 8E 83            [24]  714 	mov	dph,r6
      0002DF EC               [12]  715 	mov	a,r4
      0002E0 F0               [24]  716 	movx	@dptr,a
      0002E1                        717 00134$:
                                    718 ;	i2cscan.c:174: for (i = 0; i < 128; i++) {
      0002E1 0F               [12]  719 	inc	r7
      0002E2 BF 80 00         [24]  720 	cjne	r7,#0x80,00265$
      0002E5                        721 00265$:
      0002E5 40 C1            [24]  722 	jc	00133$
                                    723 ;	i2cscan.c:180: EP0BUF[0] = 0;
      0002E7 90 E7 40         [24]  724 	mov	dptr,#0xe740
      0002EA E4               [12]  725 	clr	a
      0002EB F0               [24]  726 	movx	@dptr,a
                                    727 ;	i2cscan.c:181: reply(128);
      0002EC 75 82 80         [24]  728 	mov	dpl, #0x80
      0002EF 12 01 92         [24]  729 	lcall	_reply
                                    730 ;	i2cscan.c:182: break;
                                    731 ;	i2cscan.c:183: case 0xB1:
      0002F2 80 76            [24]  732 	sjmp	00132$
      0002F4                        733 00125$:
                                    734 ;	i2cscan.c:184: n = SETUP(6);
      0002F4 90 E6 BE         [24]  735 	mov	dptr,#0xe6be
      0002F7 E0               [24]  736 	movx	a,@dptr
                                    737 ;	i2cscan.c:185: if (n == 0 || n > 64)
      0002F8 FF               [12]  738 	mov	r7,a
      0002F9 60 05            [24]  739 	jz	00126$
      0002FB EF               [12]  740 	mov	a,r7
      0002FC 24 BF            [12]  741 	add	a,#0xff - 0x40
      0002FE 50 02            [24]  742 	jnc	00127$
      000300                        743 00126$:
                                    744 ;	i2cscan.c:186: n = 64;
      000300 7F 40            [12]  745 	mov	r7,#0x40
      000302                        746 00127$:
                                    747 ;	i2cscan.c:187: n = i2c_read(SETUP(2) & 0x7F, n);
      000302 90 E6 BA         [24]  748 	mov	dptr,#0xe6ba
      000305 E0               [24]  749 	movx	a,@dptr
      000306 FE               [12]  750 	mov	r6,a
      000307 74 7F            [12]  751 	mov	a,#0x7f
      000309 5E               [12]  752 	anl	a,r6
      00030A F5 82            [12]  753 	mov	dpl,a
      00030C 8F 08            [24]  754 	mov	_i2c_read_PARM_2,r7
      00030E 12 00 E3         [24]  755 	lcall	_i2c_read
                                    756 ;	i2cscan.c:188: reply(n);
      000311 12 01 92         [24]  757 	lcall	_reply
                                    758 ;	i2cscan.c:189: break;
                                    759 ;	i2cscan.c:190: case 0xB2:
      000314 80 54            [24]  760 	sjmp	00132$
      000316                        761 00129$:
                                    762 ;	i2cscan.c:191: EP0BUF[0] = 'S'; EP0BUF[1] = 'C'; EP0BUF[2] = 'A'; EP0BUF[3] = 'N';
      000316 90 E7 40         [24]  763 	mov	dptr,#0xe740
      000319 74 53            [12]  764 	mov	a,#0x53
      00031B F0               [24]  765 	movx	@dptr,a
      00031C A3               [24]  766 	inc	dptr
      00031D 74 43            [12]  767 	mov	a,#0x43
      00031F F0               [24]  768 	movx	@dptr,a
      000320 A3               [24]  769 	inc	dptr
      000321 74 41            [12]  770 	mov	a,#0x41
      000323 F0               [24]  771 	movx	@dptr,a
      000324 A3               [24]  772 	inc	dptr
      000325 74 4E            [12]  773 	mov	a,#0x4e
      000327 F0               [24]  774 	movx	@dptr,a
                                    775 ;	i2cscan.c:192: reply(4);
      000328 75 82 04         [24]  776 	mov	dpl, #0x04
      00032B 12 01 92         [24]  777 	lcall	_reply
                                    778 ;	i2cscan.c:193: break;
                                    779 ;	i2cscan.c:194: case 0xB3:
      00032E 80 3A            [24]  780 	sjmp	00132$
      000330                        781 00130$:
                                    782 ;	i2cscan.c:195: EP0BUF[0] = IOA; EP0BUF[1] = IOB; EP0BUF[2] = IOC; EP0BUF[3] = IOD; EP0BUF[4] = IOE;
      000330 90 E7 40         [24]  783 	mov	dptr,#0xe740
      000333 E5 80            [12]  784 	mov	a,_IOA
      000335 F0               [24]  785 	movx	@dptr,a
      000336 A3               [24]  786 	inc	dptr
      000337 E5 90            [12]  787 	mov	a,_IOB
      000339 F0               [24]  788 	movx	@dptr,a
      00033A A3               [24]  789 	inc	dptr
      00033B E5 A0            [12]  790 	mov	a,_IOC
      00033D F0               [24]  791 	movx	@dptr,a
      00033E A3               [24]  792 	inc	dptr
      00033F E5 B0            [12]  793 	mov	a,_IOD
      000341 F0               [24]  794 	movx	@dptr,a
      000342 A3               [24]  795 	inc	dptr
      000343 E5 B1            [12]  796 	mov	a,_IOE
      000345 F0               [24]  797 	movx	@dptr,a
                                    798 ;	i2cscan.c:196: EP0BUF[5] = OEA; EP0BUF[6] = OEB; EP0BUF[7] = OEC; EP0BUF[8] = OED; EP0BUF[9] = OEE;
      000346 A3               [24]  799 	inc	dptr
      000347 E5 B2            [12]  800 	mov	a,_OEA
      000349 F0               [24]  801 	movx	@dptr,a
      00034A A3               [24]  802 	inc	dptr
      00034B E5 B3            [12]  803 	mov	a,_OEB
      00034D F0               [24]  804 	movx	@dptr,a
      00034E A3               [24]  805 	inc	dptr
      00034F E5 B4            [12]  806 	mov	a,_OEC
      000351 F0               [24]  807 	movx	@dptr,a
      000352 A3               [24]  808 	inc	dptr
      000353 E5 B5            [12]  809 	mov	a,_OED
      000355 F0               [24]  810 	movx	@dptr,a
      000356 A3               [24]  811 	inc	dptr
      000357 E5 B6            [12]  812 	mov	a,_OEE
      000359 F0               [24]  813 	movx	@dptr,a
                                    814 ;	i2cscan.c:197: reply(10);
      00035A 75 82 0A         [24]  815 	mov	dpl, #0x0a
      00035D 12 01 92         [24]  816 	lcall	_reply
                                    817 ;	i2cscan.c:198: break;
                                    818 ;	i2cscan.c:199: default:
      000360 80 08            [24]  819 	sjmp	00132$
      000362                        820 00131$:
                                    821 ;	i2cscan.c:200: EP0CS |= bmSTALL;
      000362 90 E6 A0         [24]  822 	mov	dptr,#0xe6a0
      000365 E0               [24]  823 	movx	a,@dptr
      000366 44 01            [12]  824 	orl	a,#0x01
      000368 F0               [24]  825 	movx	@dptr,a
                                    826 ;	i2cscan.c:201: return;
                                    827 ;	i2cscan.c:202: }
      000369 22               [24]  828 	ret
      00036A                        829 00132$:
                                    830 ;	i2cscan.c:203: EP0CS |= bmHSNAK;
      00036A 90 E6 A0         [24]  831 	mov	dptr,#0xe6a0
      00036D E0               [24]  832 	movx	a,@dptr
      00036E 44 80            [12]  833 	orl	a,#0x80
      000370 F0               [24]  834 	movx	@dptr,a
                                    835 ;	i2cscan.c:204: }
      000371 22               [24]  836 	ret
                                    837 ;------------------------------------------------------------
                                    838 ;Allocation info for local variables in function 'main'
                                    839 ;------------------------------------------------------------
                                    840 ;i             Allocated to registers r6 r7 
                                    841 ;j             Allocated to registers r4 r5 
                                    842 ;------------------------------------------------------------
                                    843 ;	i2cscan.c:206: void main(void)
                                    844 ;	-----------------------------------------
                                    845 ;	 function main
                                    846 ;	-----------------------------------------
      000372                        847 _main:
                                    848 ;	i2cscan.c:211: USBCS |= 0x0A;             /* DISCON | RENUM */
      000372 90 E6 80         [24]  849 	mov	dptr,#0xe680
      000375 E0               [24]  850 	movx	a,@dptr
      000376 44 0A            [12]  851 	orl	a,#0x0a
      000378 F0               [24]  852 	movx	@dptr,a
                                    853 ;	i2cscan.c:212: for (i = 0; i < 1500; i++) /* ~1.5 s at 12 MHz */
      000379 7E 00            [12]  854 	mov	r6,#0x00
      00037B 7F 00            [12]  855 	mov	r7,#0x00
                                    856 ;	i2cscan.c:213: for (j = 0; j < 120; j++)
      00037D                        857 00115$:
      00037D 7C 78            [12]  858 	mov	r4,#0x78
      00037F 7D 00            [12]  859 	mov	r5,#0x00
      000381                        860 00108$:
      000381 1C               [12]  861 	dec	r4
      000382 BC FF 01         [24]  862 	cjne	r4,#0xff,00153$
      000385 1D               [12]  863 	dec	r5
      000386                        864 00153$:
      000386 EC               [12]  865 	mov	a,r4
      000387 4D               [12]  866 	orl	a,r5
      000388 70 F7            [24]  867 	jnz	00108$
                                    868 ;	i2cscan.c:212: for (i = 0; i < 1500; i++) /* ~1.5 s at 12 MHz */
      00038A 0E               [12]  869 	inc	r6
      00038B BE 00 01         [24]  870 	cjne	r6,#0x00,00155$
      00038E 0F               [12]  871 	inc	r7
      00038F                        872 00155$:
      00038F 8E 04            [24]  873 	mov	ar4,r6
      000391 8F 05            [24]  874 	mov	ar5,r7
      000393 C3               [12]  875 	clr	c
      000394 EC               [12]  876 	mov	a,r4
      000395 94 DC            [12]  877 	subb	a,#0xdc
      000397 ED               [12]  878 	mov	a,r5
      000398 94 05            [12]  879 	subb	a,#0x05
      00039A 40 E1            [24]  880 	jc	00115$
                                    881 ;	i2cscan.c:215: USBIRQ = 0xFF;
      00039C 90 E6 5D         [24]  882 	mov	dptr,#0xe65d
      00039F 74 FF            [12]  883 	mov	a,#0xff
      0003A1 F0               [24]  884 	movx	@dptr,a
                                    885 ;	i2cscan.c:216: USBCS &= ~0x08;            /* reconnect */
      0003A2 90 E6 80         [24]  886 	mov	dptr,#0xe680
      0003A5 E0               [24]  887 	movx	a,@dptr
      0003A6 54 F7            [12]  888 	anl	a,#0xf7
      0003A8 F0               [24]  889 	movx	@dptr,a
      0003A9                        890 00111$:
                                    891 ;	i2cscan.c:218: if (USBIRQ & 0x01) { /* SUDAV */
      0003A9 90 E6 5D         [24]  892 	mov	dptr,#0xe65d
      0003AC E0               [24]  893 	movx	a,@dptr
      0003AD 30 E0 F9         [24]  894 	jnb	acc.0,00111$
                                    895 ;	i2cscan.c:219: USBIRQ = 0x01;
      0003B0 90 E6 5D         [24]  896 	mov	dptr,#0xe65d
      0003B3 74 01            [12]  897 	mov	a,#0x01
      0003B5 F0               [24]  898 	movx	@dptr,a
                                    899 ;	i2cscan.c:220: handle_setup();
      0003B6 12 01 D9         [24]  900 	lcall	_handle_setup
                                    901 ;	i2cscan.c:223: }
      0003B9 80 EE            [24]  902 	sjmp	00111$
                                    903 	.area CSEG    (CODE)
                                    904 	.area CONST   (CODE)
                                    905 	.area CONST   (CODE)
      0003BF                        906 _dev_desc:
      0003BF 12                     907 	.db #0x12	; 18
      0003C0 01                     908 	.db #0x01	; 1
      0003C1 00                     909 	.db #0x00	; 0
      0003C2 02                     910 	.db #0x02	; 2
      0003C3 FF                     911 	.db #0xff	; 255
      0003C4 FF                     912 	.db #0xff	; 255
      0003C5 FF                     913 	.db #0xff	; 255
      0003C6 40                     914 	.db #0x40	; 64
      0003C7 61                     915 	.db #0x61	; 97	'a'
      0003C8 29                     916 	.db #0x29	; 41
      0003C9 B0                     917 	.db #0xb0	; 176
      0003CA 66                     918 	.db #0x66	; 102	'f'
      0003CB 01                     919 	.db #0x01	; 1
      0003CC 00                     920 	.db #0x00	; 0
      0003CD 00                     921 	.db #0x00	; 0
      0003CE 00                     922 	.db #0x00	; 0
      0003CF 00                     923 	.db #0x00	; 0
      0003D0 01                     924 	.db #0x01	; 1
                                    925 	.area CSEG    (CODE)
                                    926 	.area CONST   (CODE)
      0003D1                        927 _cfg_desc:
      0003D1 09                     928 	.db #0x09	; 9
      0003D2 02                     929 	.db #0x02	; 2
      0003D3 12                     930 	.db #0x12	; 18
      0003D4 00                     931 	.db #0x00	; 0
      0003D5 01                     932 	.db #0x01	; 1
      0003D6 01                     933 	.db #0x01	; 1
      0003D7 00                     934 	.db #0x00	; 0
      0003D8 80                     935 	.db #0x80	; 128
      0003D9 32                     936 	.db #0x32	; 50	'2'
      0003DA 09                     937 	.db #0x09	; 9
      0003DB 04                     938 	.db #0x04	; 4
      0003DC 00                     939 	.db #0x00	; 0
      0003DD 00                     940 	.db #0x00	; 0
      0003DE 00                     941 	.db #0x00	; 0
      0003DF FF                     942 	.db #0xff	; 255
      0003E0 FF                     943 	.db #0xff	; 255
      0003E1 FF                     944 	.db #0xff	; 255
      0003E2 00                     945 	.db #0x00	; 0
                                    946 	.area CSEG    (CODE)
                                    947 	.area XINIT   (CODE)
                                    948 	.area CABS    (ABS,CODE)
