/* Synthetic guest MMIO only. Not an original firmware replacement.
 * Host supplies a local controller power/clock-ready mock and mailbox triggers.
 * All MSPI command, address and FIFO writes below execute on the guest CPU.
 */
#include <stdint.h>
#define WORD(a) (*(volatile uint32_t *)(a))
#define MAIL ((volatile uint32_t *)0x20000100)
#define REG(o) WORD(0x40061000u+(o))
static void wait(unsigned phase) { while(MAIL[0]!=phase) { __asm volatile("nop"); } }
static void done(unsigned phase) { __asm volatile("dsb" ::: "memory"); MAIL[1]=phase; }
void reset(void) {
    MAIL[1]=0; MAIL[2]=0; MAIL[3]=0; done(1);
    wait(2); REG(0x84)=0x3010061; REG(0x0c)=0xb7; REG(0)=0xc1; done(2);
    wait(3); REG(0x0c)=6; REG(0)=0xc1; done(3);
    wait(4); REG(4)=0; REG(8)=0x1fc10fe; REG(0x0c)=2;
    REG(0)=(7u<<16)|0xe1; REG(0x10)=0x04030201; done(4);
    wait(5); REG(0x10)=0xa9070605; done(5);
    wait(6); REG(0x0c)=5; REG(0)=0x10441; done(6);
    wait(7); MAIL[2]=REG(0x14); done(7);
    wait(8); REG(0x0c)=6; REG(0)=0xc1; done(8);
    wait(9); REG(4)=0; REG(8)=0x1fc0ffc; REG(0x0c)=2; REG(0)=(4u<<16)|0xe1; REG(0x10)=0x44332211; done(9);
    wait(10); REG(0x0c)=6; REG(0)=0xc1; done(10);
    wait(11); REG(4)=0; REG(8)=0x1fc2000; REG(0x0c)=2; REG(0)=(4u<<16)|0xe1; REG(0x10)=0x88776655; done(11);
    wait(12); REG(0x0c)=6; REG(0)=0xc1; done(12);
    wait(13); REG(4)=0; REG(8)=0x1fc1123; REG(0x0c)=0x20; REG(0)=0xe1; done(13);
    for(;;) __asm volatile("nop");
}
void fault(void) {
    uint32_t ipsr; __asm volatile("mrs %0, ipsr":"=r"(ipsr));
    MAIL[3]=ipsr; for(;;) __asm volatile("wfi");
}
__attribute__((section(".vectors"),used))
const uintptr_t vectors[16]={0x2007fb00,(uintptr_t)reset,(uintptr_t)fault,(uintptr_t)fault,
(uintptr_t)fault,(uintptr_t)fault,(uintptr_t)fault,0,0,0,0,(uintptr_t)fault,(uintptr_t)fault,0,(uintptr_t)fault,(uintptr_t)fault};
