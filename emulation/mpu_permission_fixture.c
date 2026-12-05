/* Synthetic Armv8-M MPU permission test; not G2 firmware.
 * Arm CMSIS MPU Functions for Armv8-M: RBAR AP[2:1], XN, RLAR limit/enable.
 * https://arm-software.github.io/CMSIS_6/latest/Core/group__mpu8__functions.html
 */
#include <stdint.h>
#define WORD(a) (*(volatile uint32_t *)(a))
#define MAIL ((volatile uint32_t *)0x20000000)
#define TARGET 0x20001000u
#define OLD 0x12345678u
#define NEW 0x87654321u
#ifndef READ_ONLY
#error READ_ONLY must be explicitly selected
#endif
static void sync(void) { __asm volatile("dsb\nisb" ::: "memory"); }
static void idle(void) { for (;;) { __asm volatile("wfi"); } }
void fault(void) {
    uint32_t ipsr;
    __asm volatile("mrs %0, ipsr" : "=r"(ipsr));
    MAIL[4]=ipsr; MAIL[5]=WORD(0xe000ed28); MAIL[6]=WORD(0xe000ed2c);
    MAIL[7]=WORD(0xe000ed34); MAIL[8]=WORD(TARGET);
    MAIL[0]=0xfa17; idle();
}
void reset(void) {
    for(unsigned i=0;i<10;i++) MAIL[i]=0;
    WORD(TARGET)=OLD;
    MAIL[9]=(WORD(0xe000ed90)>>8)&255u;
    WORD(0xe000ed94)=0; sync();
    WORD(0xe000edc0)=0x44; /* normal, non-cacheable Attr0 */
    WORD(0xe000ed98)=0;
    WORD(0xe000ed9c)=TARGET | (READ_ONLY ? 7u : 3u); /* AP=RO/RW, any privilege, XN */
    WORD(0xe000eda0)=TARGET | 1u; /* 32-byte region, attr0, enabled */
    WORD(0xe000ed24)|=1u<<16; /* MemManage enabled */
    WORD(0xe000ed94)=5; /* MPU enabled, privileged background map */
    sync();
    MAIL[1]=WORD(0xe000ed94)&7;
    MAIL[2]=WORD(TARGET);
    MAIL[3]=0x51;
    WORD(TARGET)=NEW;
    sync();
    MAIL[8]=WORD(TARGET);
    MAIL[0]=0x600d; idle();
}
__attribute__((section(".vectors"),used))
const uintptr_t vectors[16]={0x20010000,(uintptr_t)reset,
    (uintptr_t)fault,(uintptr_t)fault,(uintptr_t)fault,(uintptr_t)fault,
    (uintptr_t)fault,0,0,0,0,(uintptr_t)fault,(uintptr_t)fault,0,
    (uintptr_t)fault,(uintptr_t)fault};
