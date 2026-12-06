#include <stdint.h>
#define REG(x) (*(volatile uint32_t *)(0x50000000u+(x)))
static volatile uint32_t *const result=(void*)0x20000000;
void reset(void){
 volatile uint32_t *ring=(void*)0x20001000,*list=(void*)0x20003000;
 uint32_t n=REG(0);
 if(n==0||n>900){result[0]=0xbad;for(;;){}}
 list[0]=0x110;list[1]=0;list[2]=0x114;list[3]=0x10001;
 ring[n]=0xf0;ring[n+1]=0x20003000;ring[n+2]=0x200f4;ring[n+3]=4;
 uint32_t end=0x20001000+4*(n+12);
 ring[n+4]=0x148;ring[n+5]=1;ring[n+6]=0xf8;ring[n+7]=1;
 ring[n+8]=0xff0000f0;ring[n+9]=end;ring[n+10]=0xff0000f4;ring[n+11]=4096;
 REG(4)=end|2;result[1]=REG(8);result[2]=REG(4);
 REG(4)=end|4;result[3]=REG(4);result[4]=REG(12);result[5]=REG(16);
 REG(16)=1;result[6]=REG(16);
 REG(4)=end|4;result[7]=REG(8);result[8]=REG(4);
 result[0]=0x1234;for(;;)__asm__ volatile("wfi");
}
__attribute__((section(".vectors"),used)) const void *vectors[]={ (void*)0x2007f000, reset };
