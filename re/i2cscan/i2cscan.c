/*
 * SLA5032 FX2 RAM firmware: READ-ONLY I2C bus explorer.
 *
 * Loaded into FX2 RAM with vendor request 0xA0 (never touches the EEPROM).
 * Unplugging the analyzer restores the original firmware from EEPROM.
 *
 * Vendor requests (EP0, all device-to-host):
 *   0xB0  scan:  returns 128 bytes, [a] = 1 if 7-bit address a ACKs
 *                (address-only probe, R/W bit = READ, one byte read then NAK+STOP)
 *   0xB1  read:  wValue = 7-bit address, wLength = n (1..64): plain I2C read
 *   0xB2  ping:  returns "SCAN" (to check that this firmware is running)
 *   0xB3  port:  returns IOA..IOE and OEA..OEE (pin state, not changed)
 *
 * There is deliberately NO I2C write and no port output: nothing on the
 * board can be changed by this firmware.
 */
#include <stdint.h>

#define XREG(a) (*(volatile __xdata uint8_t *)(a))
#define I2CS     XREG(0xE678)
#define I2DAT    XREG(0xE679)
#define USBIRQ   XREG(0xE65D)
#define EP0BCH   XREG(0xE68A)
#define EP0BCL   XREG(0xE68B)
#define EP0CS    XREG(0xE6A0)
#define SETUP(i) XREG(0xE6B8 + (i))
#define EP0BUF   ((volatile __xdata uint8_t *)0xE740)

__sfr __at(0x80) IOA;
__sfr __at(0x90) IOB;
__sfr __at(0xA0) IOC;
__sfr __at(0xB0) IOD;
__sfr __at(0xB1) IOE;
__sfr __at(0xB2) OEA;
__sfr __at(0xB3) OEB;
__sfr __at(0xB4) OEC;
__sfr __at(0xB5) OED;
__sfr __at(0xB6) OEE;

#define bmSTART  0x80
#define bmSTOP   0x40
#define bmLASTRD 0x20
#define bmBERR   0x04
#define bmACK    0x02
#define bmDONE   0x01
#define bmHSNAK  0x80
#define bmSTALL  0x01

static uint8_t wait_done(void)
{
	uint16_t t = 50000;
	while (!(I2CS & bmDONE)) {
		if (I2CS & bmBERR)
			return 0;
		if (--t == 0)
			return 0;
	}
	return 1;
}

static void wait_stop(void)
{
	uint16_t t = 50000;
	while ((I2CS & bmSTOP) && --t)
		;
}

/* Read n bytes from 7-bit address addr into EP0BUF. Returns bytes read (0 = NAK/error). */
static uint8_t i2c_read(uint8_t addr, uint8_t n)
{
	uint8_t i;

	wait_stop();
	I2CS |= bmSTART;
	I2DAT = (addr << 1) | 1;
	if (!wait_done() || !(I2CS & bmACK)) {
		I2CS |= bmSTOP;
		wait_stop();
		return 0;
	}
	if (n == 1)
		I2CS |= bmLASTRD;
	i = I2DAT; /* dummy read starts the first byte */
	for (i = 0; i < n; i++) {
		if (!wait_done())
			break;
		if (i == n - 2)
			I2CS |= bmLASTRD;
		if (i == n - 1)
			I2CS |= bmSTOP;
		EP0BUF[i] = I2DAT;
	}
	wait_stop();
	return i;
}

static void reply(uint8_t len)
{
	uint8_t want = SETUP(6);
	if (SETUP(7) == 0 && want < len)
		len = want;
	EP0BCH = 0;
	EP0BCL = len;
}

#define USBCS    XREG(0xE680)

/* Same VID:PID as the original firmware so the installed libusb driver binds again. */
static __code const uint8_t dev_desc[18] = {
	18, 1, 0x00, 0x02, 0xFF, 0xFF, 0xFF, 64,
	0x61, 0x29, 0xB0, 0x66, 0x01, 0x00, 0, 0, 0, 1
};
static __code const uint8_t cfg_desc[18] = {
	9, 2, 18, 0, 1, 1, 0, 0x80, 50,      /* config: 1 interface, bus powered 100 mA */
	9, 4, 0, 0, 0, 0xFF, 0xFF, 0xFF, 0   /* interface 0, EP0 only */
};

static void send_code(const __code uint8_t *p, uint8_t len)
{
	uint8_t i;
	for (i = 0; i < len; i++)
		EP0BUF[i] = p[i];
	reply(len);
}

static void handle_setup(void)
{
	uint8_t req_type = SETUP(0), req = SETUP(1), i, n;

	if ((req_type & 0x60) == 0) { /* standard request */
		switch (req) {
		case 0x06: /* GET_DESCRIPTOR */
			if (SETUP(3) == 1) {
				send_code(dev_desc, 18);
				break;
			}
			if (SETUP(3) == 2 || SETUP(3) == 7) {
				send_code(cfg_desc, 18);
				break;
			}
			EP0CS |= bmSTALL; /* strings, qualifier: not provided */
			return;
		case 0x00: /* GET_STATUS */
			EP0BUF[0] = 0;
			EP0BUF[1] = 0;
			reply(2);
			break;
		case 0x08: /* GET_CONFIGURATION */
			EP0BUF[0] = 1;
			reply(1);
			break;
		case 0x0A: /* GET_INTERFACE */
			EP0BUF[0] = 0;
			reply(1);
			break;
		case 0x09: /* SET_CONFIGURATION */
		case 0x0B: /* SET_INTERFACE */
		case 0x01: /* CLEAR_FEATURE */
		case 0x03: /* SET_FEATURE */
			break;
		default:  /* GET_DESCRIPTOR etc. not supported */
			EP0CS |= bmSTALL;
			return;
		}
		EP0CS |= bmHSNAK;
		return;
	}

	if (req == 0xA0) /* firmware load is handled by the FX2 core, not by us */
		return;

	switch (req) {
	case 0xB0:
		for (i = 0; i < 128; i++) {
			EP0BUF[i] = 0;
			if (i >= 0x08 && i <= 0x77)
				EP0BUF[i] = i2c_read(i, 1) ? 1 : 0;
		}
		/* i2c_read wrote into EP0BUF[0]; the reserved addresses 0..7 are not probed */
		EP0BUF[0] = 0;
		reply(128);
		break;
	case 0xB1:
		n = SETUP(6);
		if (n == 0 || n > 64)
			n = 64;
		n = i2c_read(SETUP(2) & 0x7F, n);
		reply(n);
		break;
	case 0xB2:
		EP0BUF[0] = 'S'; EP0BUF[1] = 'C'; EP0BUF[2] = 'A'; EP0BUF[3] = 'N';
		reply(4);
		break;
	case 0xB3:
		EP0BUF[0] = IOA; EP0BUF[1] = IOB; EP0BUF[2] = IOC; EP0BUF[3] = IOD; EP0BUF[4] = IOE;
		EP0BUF[5] = OEA; EP0BUF[6] = OEB; EP0BUF[7] = OEC; EP0BUF[8] = OED; EP0BUF[9] = OEE;
		reply(10);
		break;
	default:
		EP0CS |= bmSTALL;
		return;
	}
	EP0CS |= bmHSNAK;
}

void main(void)
{
	uint16_t i, j;

	/* Renumerate: disconnect, take over EP0 handling (RENUM), reconnect. */
	USBCS |= 0x0A;             /* DISCON | RENUM */
	for (i = 0; i < 1500; i++) /* ~1.5 s at 12 MHz */
		for (j = 0; j < 120; j++)
			;
	USBIRQ = 0xFF;
	USBCS &= ~0x08;            /* reconnect */
	for (;;) {
		if (USBIRQ & 0x01) { /* SUDAV */
			USBIRQ = 0x01;
			handle_setup();
		}
	}
}
