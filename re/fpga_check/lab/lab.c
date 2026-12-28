/* SLA5032 FX2 lab firmware. Runs from RAM only; unplugging restores the original.
 *
 * Polled, no interrupts, no USB setup handling: it reuses the endpoint setup that the
 * original firmware left behind (EP4 OUT = commands, EP8 IN = replies).
 * Driven pins are the same ones the original firmware drives: PA0 DIN, PA1 CCLK, PA3 PROG_B, PC0-2 high.
 * The EEPROM (I2C 0x51) is never written: the I2C scan only sends addresses.
 */
#include <stdint.h>
__sfr __at(0x80) IOA; __sfr __at(0x90) IOB; __sfr __at(0xA0) IOC; __sfr __at(0xB0) IOD; __sfr __at(0xB1) IOE;
__sfr __at(0xB2) OEA; __sfr __at(0xB3) OEB; __sfr __at(0xB4) OEC; __sfr __at(0xB5) OED; __sfr __at(0xB6) OEE;
__sfr __at(0x88) TCON_; __sfr __at(0x89) TMOD_; __sfr __at(0x8A) TL0_; __sfr __at(0x8C) TH0_;
__sfr __at(0xA8) IE_; __sfr __at(0xAA) EP2468STAT;
__sbit __at(0x80) DIN; __sbit __at(0x81) CCLK; __sbit __at(0x83) PROG;
#define X(a) (*(volatile __xdata uint8_t *)(a))
#define CPUCS X(0xE600)
#define IFCONFIG X(0xE601)
#define I2CS X(0xE678)
#define I2DAT X(0xE679)
#define EP4BCH X(0xE694)
#define EP4BCL X(0xE695)
#define EP8BCH X(0xE69C)
#define EP8BCL X(0xE69D)
#define RDYSTAT X(0xE6F4)
#define IN_ ((volatile __xdata uint8_t *)0xF400)
#define OUT_ ((volatile __xdata uint8_t *)0xFC00)
#define NOP1 __asm__("nop")
#define NOP3 do { NOP1; NOP1; NOP1; NOP1; } while(0)

static void ms(uint8_t n){ uint16_t i; while(n--) for(i=0;i<1000;i++) { NOP1; NOP1; } }
static void send(uint16_t n){ EP8BCH=n>>8; NOP3; EP8BCL=(uint8_t)n; NOP3; }
static uint16_t snap(uint16_t o){
  OUT_[o++]=IOA; OUT_[o++]=IOB; OUT_[o++]=IOC; OUT_[o++]=IOD; OUT_[o++]=IOE; OUT_[o++]=RDYSTAT; return o; }
static uint8_t wait_done(void){ uint16_t n=0; while(!(I2CS&1)) if(!++n) return 0; return 1; }
static void stop(void){ uint16_t n=0; I2CS=0x40; while(I2CS&0x40) if(!++n) return; }

static __data uint8_t sb;
#define BIT_ __asm__("rlc a\n clr _CCLK\n mov _DIN,c\n setb _CCLK");
static void shift(uint16_t from, uint16_t n){
  volatile __xdata uint8_t *p = IN_+from;
  while(n--){ sb=*p++; __asm__("mov a,_sb"); BIT_ BIT_ BIT_ BIT_ BIT_ BIT_ BIT_ BIT_ }
}

void main(void){
  uint16_t n,i,o; uint8_t c,a,v,p,k; uint8_t lo[6],hi[6],s[6];
  IE_=0; OEB=0; OED=0; OEE=0;
  IOC=0xFF; OEC=0x07; IOA=0x08; OEA=0x0B;       /* PROG_B high from the first instruction */
  CPUCS=0x10; IFCONFIG=0xC0; NOP3;              /* 48 MHz internal, plain ports: FD bus is input */
  for(;;){
    if(EP2468STAT & 0x04) continue;             /* EP4 empty */
    n=((uint16_t)EP4BCH<<8)|EP4BCL; c=IN_[0]; o=2;
    OUT_[0]=0xA5; OUT_[1]=c;
    switch(c){
    case 'P': o=snap(o); OUT_[o++]=OEA; OUT_[o++]=OEB; OUT_[o++]=OEC; OUT_[o++]=OED; OUT_[o++]=OEE; send(o); break;
    case 'S': IOA=IN_[1]; OEA=IN_[2]&0x0B; ms(IN_[3]); o=snap(o); send(o); break;
    case 'C':                                   /* PROG_B pulse, trace of all ports */
      PROG=0; for(i=0;i<8;i++){ ms(1); o=snap(o); }
      PROG=1; for(i=0;i<8;i++) o=snap(o);       /* back to back, a few us apart */
      for(i=0;i<16;i++){ ms(1); o=snap(o); }
      send(o); break;
    case 'D': shift(1,n-1); break;              /* shift config data, no reply */
    case 'K': i=((uint16_t)IN_[1]<<8)|IN_[2]; DIN=1; while(i--){ CCLK=0; CCLK=1; } o=snap(o); send(o); break;
    case 'M':                                   /* AND/OR of every port over many samples */
      for(p=0;p<6;p++){ lo[p]=0xFF; hi[p]=0; }
      for(i=0;i<20000;i++){ s[0]=IOA;s[1]=IOB;s[2]=IOC;s[3]=IOD;s[4]=IOE;s[5]=RDYSTAT;
        for(p=0;p<6;p++){ lo[p]&=s[p]; hi[p]|=s[p]; } }
      for(p=0;p<6;p++) OUT_[o++]=lo[p]; for(p=0;p<6;p++) OUT_[o++]=hi[p]; send(o); break;
    case 'I':                                   /* I2C address probes only */
      for(a=0;a<128;a++){ I2CS=0x80; I2DAT=a<<1; if(!wait_done()){ stop(); OUT_[o++]=0xEE; continue; }
        v=I2CS; stop(); OUT_[o++]=v; }
      send(o); break;
    case 'F':                                   /* drive one pin for ~2 us, release, watch it: pull-up or floating? */
      a=IN_[1]; p=IN_[2]; v=IN_[3];             /* port (0=A 1=B 3=D), pin mask, level. IN_[4]: PROG_B level */
      PROG=IN_[4]?1:0; ms(2);
      #define FT(IO,OE) c=OE; lo[0]=IO; if(v) IO=lo[0]|p; else IO=lo[0]&~p; OE=c|p; NOP3; NOP3; OUT_[2]=IO; OE=c; \
        OUT_[3]=IO; OUT_[4]=IO; NOP3; NOP3; NOP3; OUT_[5]=IO; for(i=0;i<20;i++) NOP3; OUT_[6]=IO; ms(1); OUT_[7]=IO; ms(20); OUT_[8]=IO; IO=lo[0];
      if(a==0){ lo[1]=IOA; FT(IOA,OEA) IOA=0x08|(IN_[4]?0:0); if(!IN_[4]) PROG=0; }
      else if(a==1){ FT(IOB,OEB) }
      else if(a==3){ FT(IOD,OED) }
      PROG=1; send(9); break;
    case 'Q':                                   /* pre-charge PB, PD, PA0, PA2 to 1, then to 0; release and sample at ~3, ~30, ~300 us */
      for(v=0;v<2;v++){
        c=v?0x00:0xFF; IOB=c; IOD=c; IOA=v?0x08:0x0D; OEB=0xFF; OED=0xFF; OEA=0x0D; NOP3; NOP3; NOP3;
        OEB=0; OED=0; OEA=0x08; NOP3; NOP3; NOP3; NOP3; NOP3; NOP3; NOP3; NOP3; o=snap(o);
        for(i=0;i<30;i++) NOP3; o=snap(o); for(i=0;i<300;i++) NOP3; o=snap(o); }
      send(o); break;
    case 'X':                                   /* pinfinder link: IN_[1]=bytes to read, IN_[2]=select byte sent last */
      a=IN_[1]; IOA=0x0C; OEA=0x0F; for(i=0;i<20;i++) NOP3;
      IOA=0x08; for(i=0;i<20;i++) NOP3;
      for(p=0;p<a;p++){ c=(p==a-1)?IN_[2]:0; v=0;
        for(k=8;k;k--){ CCLK=(c&0x80)?1:0; c<<=1; NOP3; v<<=1; if(RDYSTAT&1) v|=1; DIN=1; NOP3; NOP3; NOP3; DIN=0; NOP3; NOP3; NOP3; }
        OUT_[o++]=v; }
      NOP3; IOA=0x0C; for(i=0;i<20;i++) NOP3; OEA=0x08; send(o); break;
    case 'W': X(((uint16_t)IN_[1]<<8)|IN_[2])=IN_[3]; NOP3; send(o); break;   /* FX2 register write, for stimuli */
    case 'J': v=X(((uint16_t)IN_[1]<<8)|IN_[2]); X(((uint16_t)IN_[1]<<8)|IN_[2])=IN_[3]; NOP3; NOP3; NOP3; NOP3; NOP3; NOP3;
      X(((uint16_t)IN_[1]<<8)|IN_[2])=v; NOP3; send(o); break;   /* FX2 register changed for ~2 us, then restored */
    case 'B':                                   /* rising edges on RDY1 during IN_[1] timer periods of 65536*12/48 MHz = 16.384 ms */
      a=IN_[1]; TCON_=0; TMOD_=0x01; TL0_=0; TH0_=0; n=0; v=1; TCON_=0x10;
      while(a){ c=RDYSTAT&2; if(c&&!v) n++; v=c; if(TCON_&0x20){ TCON_=0x10; a--; } }
      TCON_=0; OUT_[o++]=n>>8; OUT_[o++]=(uint8_t)n; send(o); break;
    default: OUT_[1]=0xFF; send(2);
    }
    EP4BCL=0x80; NOP3;
  }
}
