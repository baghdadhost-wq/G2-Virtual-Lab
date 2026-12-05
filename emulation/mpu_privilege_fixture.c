/* Isolated Armv8-M unprivileged store permission comparison.
 * All regions non-overlapping, same fixture and guest except target AP field.
 * Not the production board or G2 firmware.
 * Reference: https://arm-software.github.io/CMSIS_6/latest/Core/group__mpu8__functions.html
 */
#include <stdint.h>
#define WORD(a) (*(volatile uint32_t *)(a))
#define MAIL ((volatile uint32_t *)0x20000000)
#define TARGET 0x20001000u
#define OLD 0x12345678u
#define NEW 0x87654321u
#ifndef PRIVILEGED_ONLY
#error PRIVILEGED_ONLY must be selected
#endif
static void sync(void) { __asm volatile("dsb\nisb" ::: "memory"); }
static void idle(void) { for (;;) { __asm volatile("wfi"); } }
static void region(unsigned index,uint32_t base,uint32_t last,unsigned flags) {
    WORD(0xe000ed98)=index;
    WORD(0xe000ed9c)=base|flags;
    WORD(0xe000eda0)=(last&~31u)|1u;
}
void fault(void) {
    uint32_t ipsr;
    __asm volatile("mrs %0, ipsr":"=r"(ipsr));
    MAIL[4]=ipsr; MAIL[5]=WORD(0xe000ed28); MAIL[6]=WORD(0xe000ed2c);
    MAIL[7]=WORD(0xe000ed34); MAIL[8]=WORD(TARGET);
    MAIL[0]=0xfa17; idle();
}
void reset(void) {
    for(unsigned i=0;i<10;i++) MAIL[i]=0;
    WORD(TARGET)=OLD;
    MAIL[9]=(WORD(0xe000ed90)>>8)&255u;
    WORD(0xe000ed94)=0; sync();
    WORD(0xe000edc0)=0x44;
    region(0,0,0xffff,6); /* RO any privilege, executable */
    region(1,0x20000000,0x20000fff,3); /* mailbox, RW any privilege, XN */
    region(2,TARGET,TARGET+31,PRIVILEGED_ONLY ? 1u : 3u);
    region(3,0x20001020,0x2000ffff,3); /* stack, RW any privilege, XN */
    WORD(0xe000ed24)|=1u<<16;
    WORD(0xe000ed94)=5; sync();
    MAIL[1]=WORD(0xe000ed94)&7;
    MAIL[2]=WORD(TARGET); /* privileged read must work in both cases */
    /* Enter unprivileged thread mode, retaining MSP. No host register edits. */
    uint32_t control=1;
    __asm volatile("msr control, %0\nisb"::"r"(control):"memory");
    __asm volatile("mrs %0, control":"=r"(control));
    MAIL[3]=0x50|(control&3u);
    WORD(TARGET)=NEW;
    sync();
    MAIL[8]=WORD(TARGET); MAIL[0]=0x600d; idle();
}
__attribute__((section(".vectors"),used))
const uintptr_t vectors[16]={0x20010000,(uintptr_t)reset,
    (uintptr_t)fault,(uintptr_t)fault,(uintptr_t)fault,(uintptr_t)fault,
    (uintptr_t)fault,0,0,0,0,(uintptr_t)fault,(uintptr_t)fault,0,
    (uintptr_t)fault,(uintptr_t)fault};
