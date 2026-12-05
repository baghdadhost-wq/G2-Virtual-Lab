# Development plan
- [x] Initial independent behavioral simulator and Arabic browser UI.
- [x] Pin Faceclaw revision; document first wire subset, lens targeting, compression limits and ACK structure.
- [ ] Extend independent protocol adapter and pixel-level reference tests (uncompressed and compressed transport, clear/RLE/PRESENT and image cache implemented; static cached fonts/surfaces/root lists implemented; static scene recording replay and browser import implemented; recorded stock glyphs, integer TIME expressions and selected differential reference tests added; float/easing/animated clips and remaining static opcodes implemented; full upstream fixture comparisons verified (v1.1 run 47500161423); private native framebuffer interchange added; live bridge pending). Distinguish simulated results from hardware evidence.
- [ ] Simulate GATT/session transport (deterministic record-level session, per-lens epochs, ACKs, reconnect and browser view implemented; persistent compression integrated with per-lens decoders in Node; actual GATT handshake, pipelining and upstream session comparisons pending).
- [ ] Qualify pinned stock/custom firmware in Renode with Blackwall/g2emu (profile pins, preflight and synthetic Cortex-M55 CI added; official stock source pinned; stock normal boot verified 33/33; negative stock verified 29/29 and exact Faceclaw/38 main-reset fallback frame verified). Verify real boot/resource bounds separately.
- [ ] Run integration and fault injection CI (native framebuffer interchange verified 165888/165888 pixels in run 47500674262). Record supported/unsupported operations and reports.
- [ ] Design FFS-inspired features from behavioral requirements; no copied FFS implementation (v1.4 independent requirements and virtual monocular/brightness/capture/input prototype; declarative app runtime and paired virtual display lifecycle implemented in v1.5; native app execution and physical transport pending).
- [ ] Develop separate Faceclaw extension branches; preserve upstream functions, use explicit opt-in controls, test rollback. First companion overlay on `faceclaw-extended` (v1.6); native build and hardware pending.
- [ ] Physical hardware acceptance, optical/thermal/battery tests and recovery validation before any flash.

Never flash hardware from CI. No vendor images or secrets in the public repository. Simulated success is not hardware qualification.

- [ ] Reciprocal cross-repository qualification: compare pinned peer committed fixtures and source constants in lab CI, freshly generated Kotlin fixtures and wire vectors in Extended CI. Verify runs, then update peer pins deliberately. Continue native/GATT emulation separately.

- [ ] H004 evidence hardening: validate wrap contract in standalone mode and require exact-checkout compiled modules in fresh cross-check; await fresh pair CI before marking qualification.

- [ ] H007: independent bounded virtual ACK window and per-lane failure/rebuild model added; verify CI and compare actual companion session policy before integration.

- [ ] H006: six additional mark ordering cases; verify compiled peer and inspect actual font coverage before claiming readable Arabic.

- [ ] H007 companion-policy differential contract: standalone tests and fresh Kotlin ACK outcome comparisons; actual relay ingress/ordered recovery still separate.

- [ ] Teleprompter contextual line and logical token position comparison, fresh peer CI required.

- [ ] H007 ordered retirement/replay differential evidence; fresh producer and ingress tests required.
