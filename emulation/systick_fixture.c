/* Synthetic timer test, not a measured physical oscillator. */
#include <stdint.h>
#define WORD(a) (*(volatile uint32_t *)(a))
#define MAIL ((volatile uint32_t *)0x20000100)
void tick(void) { MAIL[1]++; }
void fault(void) { MAIL[2]=1; for(;;) __asm volatile("wfi"); }
void reset(void) {
    MAIL[0]=0; MAIL[1]=0; MAIL[2]=0;
    WORD(0xe000e014)=999; /* nominal 1 MHz / 1000 ticks */
    WORD(0xe000e018)=0;
    WORD(0xe000e010)=7; /* enable, interrupt, CPU clock selection */
    MAIL[0]=42;
    for(;;) { __asm volatile("nop"); }
}
__attribute__((section(".vectors"),used))
const uintptr_t vectors[16]={0x2007fb00,(uintptr_t)reset,(uintptr_t)fault,(uintptr_t)fault,
(uintptr_t)fault,(uintptr_t)fault,(uintptr_t)fault,0,0,0,0,(uintptr_t)fault,(uintptr_t)fault,0,(uintptr_t)fault,(uintptr_t)tick};
