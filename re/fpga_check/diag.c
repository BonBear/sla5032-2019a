/* FX2 RAM-only diagnostic. No USB handling: results are left in RAM at 0x1800 and
 * read by the host with vendor request 0xA0. Pins are only read, never driven
 * (except PROG_B, held high as the original firmware does). I2C: address probes only. */
#include <stdint.h>
__sfr __at(0x80) IOA; __sfr __at(0x90) IOB; __sfr __at(0xA0) IOC; __sfr __at(0xB0) IOD; __sfr __at(0xB1) IOE;
__sfr __at(0xB2) OEA; __sfr __at(0xB3) OEB; __sfr __at(0xB4) OEC; __sfr __at(0xB5) OED; __sfr __at(0xB6) OEE;
__sfr __at(0xA8) IE_;
#define X(a) (*(volatile __xdata uint8_t *)(a))
#define CPUCS X(0xE600)
#define IFCONFIG X(0xE601)
#define REVID X(0xE60A)
#define I2CS X(0xE678)
#define I2DAT X(0xE679)
#define RDYSTAT X(0xE6F4)
volatile __xdata __at(0x1800) uint8_t R[256];
static uint8_t wait_done(void){ uint16_t n=0; while(!(I2CS&1)) if(!++n) return 0; return 1; }
static void stop(void){ uint16_t n=0; I2CS=0x40; while(I2CS&0x40) if(!++n) return; }
void main(void){
  uint16_t i; uint8_t a,v,p;
  IE_=0; OEB=OEC=OED=OEE=0; IOA=0x08; OEA=0x08;   /* only PROG_B driven, high */
  CPUCS=0x10; IFCONFIG=0xC0;                      /* 48 MHz, ports mode */
  for(i=0;i<256;i++) R[i]=0;
  R[1]=REVID; R[2]=CPUCS; R[3]=I2CS;
  for(p=0;p<6;p++){ R[16+p]=0xFF; R[24+p]=0; R[32+p]=0; }
  for(i=0;i<60000;i++){
    uint8_t s[6]; s[0]=IOA;s[1]=IOB;s[2]=IOC;s[3]=IOD;s[4]=IOE;s[5]=RDYSTAT;
    for(p=0;p<6;p++){ v=s[p]; R[16+p]&=v; R[24+p]|=v; if(i==0) R[40+p]=v; }
  }
  R[4]=1;
  for(a=0;a<128;a++){
    I2CS=0x80; I2DAT=a<<1;
    if(!wait_done()){ R[128+a]=0xEE; stop(); continue; }
    v=I2CS; stop(); R[128+a]=v;                   /* bit1=ACK, bit2=BERR */
  }
  R[0]=0xA5; while(1);
}
