# Development plan
- [x] Initial independent behavioral simulator and Arabic browser UI.
- [x] Pin Faceclaw revision; document first wire subset, lens targeting, compression limits and ACK structure.
- [ ] Extend independent protocol adapter and pixel-level reference tests (uncompressed and compressed transport, clear/RLE/PRESENT and image cache implemented; static cached fonts/surfaces/root lists implemented; animations, wider drawing coverage and upstream trace comparison pending). Distinguish simulated results from hardware evidence.
- [ ] Simulate GATT/session transport and deterministic clock, partial failures, duplicate/out-of-order ACKs, reconnects and resource cache.
- [ ] Qualify pinned stock/custom firmware in Renode with Blackwall/g2emu; verify image hashes, boot and resource bounds; use lawfully acquired local firmware only.
- [ ] Run integration and fault injection CI. Record supported/unsupported operations and reports.
- [ ] Design FFS-inspired features from behavioral requirements; no copied FFS implementation.
- [ ] Develop separate Faceclaw extension branches; preserve upstream functions, use feature flags, test rollback.
- [ ] Physical hardware acceptance, optical/thermal/battery tests and recovery validation before any flash.

Never flash hardware from CI. No vendor images or secrets in the public repository. Simulated success is not hardware qualification.
