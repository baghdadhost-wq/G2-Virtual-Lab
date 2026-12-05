# Hardware fidelity contract — 2026-12-05

The primary product is an Even G2 hardware emulator independent of firmware version, not a host UI that mimics a particular release. Feature changes belong in the actual firmware or its companion, not in the native board model. Only evidence-backed corrections of the board model are allowed. Never add RAM, flash, CPU speed, peripherals or successful responses merely to pass a firmware test.

## Strict boundary
- Behavioral browser, SceneScreen, FeatureLab, AppLab, synthetic ACK, battery, optical preview, timers, reduced screen sizes and host fixtures are developer tools ONLY. Their success is never hardware acceptance. Do not remove useful regression fixtures or call the behavioral model a faithful board.
- The behavioral resource budget now rejects values over 320 KiB, the /45 reference data cache in upstream g2flash f6fdd42389563af9954c4e5321cdeaa02d9ff286 patches/ram_layout.h (2 KiB additional ID table). This is a conservative laboratory ceiling, NOT total RAM, a universal firmware limit, or allocator equivalence. Smaller test budgets remain permitted. Actual firmware allocators, fragmentation and address maps must be exercised inside the native board.
- The native board must reproduce physical CPU/ISA, clocks, address map, memory capacities, flash, MMIO, interrupts, GPU/display, both temples, radio, sensors, power, boot and update behavior. Maintain source/provenance, uncertainty and negative tests for each. Unknown behavior is unqualified, not auto-success. No candidate-specific board patch or bypass, no guest bytes/register edits to force success, no omitted faults. A version-specific observation profile may select/read observations only; it does not change the board.
- Verify exact firmware image identity, boot, real runtime/frame/input, resource exhaustion, reset/update/interruption/stock restoration. Compare with physical reference measurements before claiming parity. Absolute compatibility with arbitrary firmware is not promised.
- H016/H017 native qualification is the current priority; H020-H022 actual custom firmware only after prerequisite evidence. Separate physical safety gate; never flash from CI.

## Known fidelity gaps
Synthetic ACK and 3500 ms/4-message window; 64x32 host integration fixture; synthetic battery, brightness and depth; virtual app limits and 15-second presentation policy; host resource accounting lacks actual allocator overhead. These are excluded from native acceptance. Stock and /38 and /45 use different qualified execution scopes; initial startup is not full boot. Future work: inventory every board peripheral and compare measured behavior, qualify full native boot and live dual-temple I/O. Do not assert complete fidelity until evidence exists.

## Pinned native board inventory (H017)
The pinned Blackwall stock24 and faceclaw38 REPL files are distinct, not interchangeable. A read-only byte-exact Git blob audit is now part of check_upstream and the native preflight. It reports mapped regions and changed declaration names without publishing fixture bytes. Physical/shared-board qualification remains blocked even if declaration equality is observed. The stock model has a separate boot region; firmware-dependent PC hooks and model response settings must be replaced by measured peripheral semantics before claiming a single hardware board. The model's ITCM 256 KiB, SRAM 512 KiB and system SRAM 3 MiB are virtual mapped regions, not measured installed capacity; activationWork is a separate model window and must not be counted as verified RAM. Ambiq describes Apollo510 as up to 3.75 MB TCM/system RAM (https://ambiq.com/product/apollo510/); Even's SDK describes a 576x288 per-eye interface (https://hub.evenrealities.com/docs/getting-started/architecture), not proof of physical panel size. No firmware, board or capability changes in this audit. Next: eliminate firmware-PC-conditioned peripheral behavior only with independent hardware evidence; verify both temples, real memory/flash, clocks, display, sensors, radio, reset and recovery. CI pending.

## H017 — datasheet-backed reserved memory diagnostic
Ambiq Apollo510B DS-A510B-1p1p0 (June 2026), pp.2,34, table 4: https://contentportal.ambiq.com/documents/20123/4530417/Apollo510B-SoC-Datasheet.pdf . Canonical ITCM/DTCM/system SRAM are 256/512/3072 KiB; 0x20380000–0x2fffffff is reserved. Both pinned board models expose a 64 KiB writable activationWork at 0x21000000. This is not documented RAM. New isolated native diagnostic replaces only that declaration with existing strict abort-on-access model for both exact /38 and /45, preserving immutable baseline, firmware bytes, startup path and prior guard checks. No claim that diagnostic abort reproduces physical bus fault; physical chip identity/configuration, aliases, timing, memory protection and all other reserved windows still require qualification. Six host tests and native workflow added; results pending. Manufacturer support https://support.evenrealities.com/hc/en-us/articles/13499229138959-Specifications lists 640x350 optical display and BLE 5.4; SDK https://hub.evenrealities.com/docs/guides/display lists 576x288 logical per-eye and BLE 5.2. Keep these separate; verify hardware and transport, do not silently change framebuffer/radio. No guest or app change.

The reserved-window startup diagnostic passed on both exact images (47521540205); the new isolated strict-display diagnostic checks the same window through native touch/wake/fallback rendering with a separate mandatory guard count. This extends coverage, not a claim of silicon bus-fault equivalence. Native board reference and firmware remain unchanged.

The independent GPIO candidate now has a separate native negative diagnostic for unknown, partially known and reset-cleared inputs and writes. It must reject, not silently return success. Diagnostic semantics remain distinct from silicon bus faults; do not integrate without verified board input and electrical contracts.

Strict reserved-window native display passed for both exact /38 and /45 (47523899143; 11/11 checks each, zero reserved access, 165888 pixels each). This only qualifies the tested fallback scenario in the isolated diagnostic. GPIO negative diagnostic harness failure retained separately; no physical parity claim.

GPIO diagnostics passed all four negative cases in actual Renode (47525046571); this verifies strict diagnostic rejection, not the silicon or full GPIO integration. A new stock v1 comparison extends the reserved-window diagnostic to official bootloader/main; exact inputs and original semantic gates remain, separate from prior timed v2 proof.

Official stock v1 control and strict reserved-window bootloader-to-frame both passed 30/30 checks (47525384665), with explicit zero reserved accesses. Added isolated canonical RAM endpoint probe; no whole-board or physical claim.

S01 canonical RAM endpoints passed native synthetic diagnostic (47525902778). MRAM direct-store protection is now a separate reproduction of the pinned upstream isolated model, not a change to the full board. Exact physical MRAM capacity, ROM, persistence, NOR geometry and timing remain open.

Isolated MRAM protection passed six pinned tests (47526189273). Added frozen NOR storage component qualification; it deliberately excludes physical geometry and controller timing or fresh-process retention. No full-board change.

Frozen NOR storage component passed 37 checks (47526569224); component-only, not fresh-process or guest-controller qualification. A pinned M55 architectural smoke reproduction is next; MPU control is distinct from access-permission qualification.

M55 architectural synthetic smoke passed (47526859034). New MPU read-only/write diagnostic checks actual guest access and exception; it is separate from physical MPU, full G2 protection and board timing.

MPU data permissions passed both isolated native cases (47527136822). Added separate guest execute-allowed/XN comparison; no full-board or physical qualification.

MPU XN passed native synthetic cases (47527385531). NOR snapshot candidate now explicitly uses later public upstream class from same pinned revision, separate from frozen board class. Fresh-process component tests do not establish physical persistence or guest controller behavior.

Isolated candidate NOR restored 8192/8192 synthetic bytes across fresh Renode processes (47527752885, 74 component checks). Added separate stock boot comparison with same board, guard, images and one reviewed NOR class substitution; not a full-board promotion or actual guest persistence proof.

Parallel S01 diagnostics and physical evidence ledger added; reference aliases share backing, security state and physical timing remain unqualified. Stock NOR comparison retry fixes duplicate control and incorrect public counter name only.

Parallel timing/alias/identity CI passed 47529095014. Stock NOR read comparison passed 47528779271. New independent full stock boot alias diagnostic and frozen controller host-MMIO program/reset diagnostic are evidence-only, not production changes or measured physical parity.

Stock shared alias boot and host-driven frozen MSPI completion/reset passed (47530523375, 47530523382). Guest-driven synthetic MSPI and SysTick ISR timing probes added independently; physical timing, TrustZone and original guest persistence remain open.

Synthetic guest NOR restart passed full two-window byte equality and real guest FIFO readback (47532275705); six guest jobs passed including pending erase cancellation (47532275696). Added official stock boot restart diagnostic, no claim of complete original application persistence or physical power loss.
