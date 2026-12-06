#include <stdint.h>
#define REG(x) (*(volatile uint32_t *)(0x50000000u+(x)))
static volatile uint32_t *const result=(void*)0x20000000;
void reset(void){
 volatile uint32_t *ring=(void*)0x20001000,*list=(void*)0x20003000;
 volatile uint8_t *pixels=(void*)0x20004000;
 uint32_t n=REG(0);
 if(n==0||n>900){result[0]=0xbad;for(;;){}}
 const uint32_t commands[]={0,0x20004000,4,0x09000004,8,0x00010004,0x110,0,0x114,0x00010004,0x1d0,0x504,0x118,0x90000000,0x11c,0x141f001f,0x12c,0x80ffffff,0x104,0,0x108,0x00010004,0xff000100,2};
 for(unsigned i=0;i<24;i++)list[i]=commands[i];
 for(unsigned i=0;i<8;i++)pixels[i]=64;
 ring[n]=0xf0;ring[n+1]=0x20003000;ring[n+2]=0x200f4;ring[n+3]=24;
 uint32_t end=0x20001000+4*(n+12);
 ring[n+4]=0x148;ring[n+5]=1;ring[n+6]=0xf8;ring[n+7]=1;
 ring[n+8]=0xff0000f0;ring[n+9]=end;ring[n+10]=0xff0000f4;ring[n+11]=4096;
 list[15]=0xdeadbeef; REG(4)=end|4;result[1]=REG(8);
 result[2]=*(volatile uint32_t*)pixels;
 list[15]=0x141f001f; REG(4)=end|4;result[3]=REG(4);result[4]=REG(12);result[5]=REG(16);
 REG(16)=1;result[6]=REG(16);
 REG(4)=end|4;result[7]=REG(8);result[8]=REG(4);
 result[9]=*(volatile uint32_t*)pixels;result[10]=*(volatile uint32_t*)(pixels+4);
 result[0]=0x1234;for(;;)__asm__ volatile("wfi");
}
__attribute__((section(".vectors"),used)) const void *vectors[]={ (void*)0x2007f000, reset };
