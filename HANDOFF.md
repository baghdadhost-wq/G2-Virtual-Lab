# Handoff
v0.2 protocol milestone: independently authored limited Faceclaw wire adapter in protocol.cjs, 19 new tests in protocol.test.cjs, and pinned specification in docs/PROTOCOL.md. The v0.1 browser and 14 existing tests are retained. CI is the evidence of actual execution; inspect Actions for this commit rather than assuming a pass.

Next: implement persistent zlib stream reset and golden tests; add supported resource-cache operations and screen recording replay, then connect protocol console to browser. Expand fake GATT session with deterministic event ordering, ACK correlation/deduplication and reconnection. Firmware emulation is still pending. No upstream or physical device changes. Never commit vendor firmware or personal captures.
