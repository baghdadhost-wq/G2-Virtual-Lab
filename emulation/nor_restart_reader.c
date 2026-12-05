/* Fresh synthetic guest reads two retained chunks through MSPI RX FIFO.
 * No guest writes to storage. Host supplies only explicit ready fixture.
 */
#include <stdint.h>
#define WORD(a) (*(volatile uint32_t *)(a))
#define MAIL ((volatile uint32_t *)0x20000100)
#define REG(o) WORD(0x40061000u+(o))
static void wait(unsigned p){while(MAIL[0]!=p)__asm volatile("nop");}
static void done(unsigned p){__asm volatile("dsb":::"memory");MAIL[1]=p;}
static void start(uint32_t address,unsigned len){
    REG(0x84)=0x1010861;REG(4)=5;REG(0x88)=0x3820;REG(0x0c)=0x6c;
    REG(8)=address;REG(0)=(len<<16)|0x461;
}
void reset(void){
    for(unsigned i=1;i<7;i++)MAIL[i]=0;
    done(1);
    wait(2);start(0x1fc1000,5);done(2);
    wait(3);MAIL[2]=REG(0x14);MAIL[3]=REG(0x14);done(3);
    wait(4);start(0x1fc10fe,2);done(4);
    wait(5);MAIL[4]=REG(0x14);done(5);
    for(;;)__asm volatile("nop");
}
void fault(void){uint32_t v;__asm volatile("mrs %0, ipsr":"=r"(v));MAIL[5]=v;for(;;)__asm volatile("wfi");}
__attribute__((section(".vectors"),used))
const uintptr_t vectors[16]={0x2007fb00,(uintptr_t)reset,(uintptr_t)fault,(uintptr_t)fault,
(uintptr_t)fault,(uintptr_t)fault,(uintptr_t)fault,0,0,0,0,(uintptr_t)fault,(uintptr_t)fault,0,(uintptr_t)fault,(uintptr_t)fault};
