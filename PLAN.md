# Development plan — audited scope (2026-12-05)

Do not rebuild verified milestones. Exact evidence is retained in emulation/evidence.json and the hub Integration Audit. A check mark closes only the stated scope, not real hardware or a complete emulator.

## Verified existing components
- [x] Independent behavioral simulator and browser UI.
- [x] Pinned wire subset, lens targeting, compression limits and ACK structure; protocol, SceneScreen, image and glyph caches, surfaces, root lists, drawing, expressions, animation, recorded scene replay and browser import. Full pinned upstream fixture comparisons passed in 47500161423. Latest behavioral 47511773516 (201/204, 3 peer-only skips; 4/4 reference), no failures.
- [x] Record-level virtual session, per-lens epochs, ACK, deterministic faults and reconnect; persistent zlib via CompressedSession. This does not implement a Bluetooth GATT server.
- [x] Cortex-M55 CPU smoke and pinned stock 2.4.0.24 normal boot (33/33, 47498450209), unknown marker rejection (29/29, 47499071791); exact Faceclaw/38 main-reset fallback frame (47499071791). Not full custom boot or arbitrary firmware.
- [x] Private offline native framebuffer interchange (165888/165888 pixels, 47500674262) via SceneScreen and CompressedSession. No live link or physical lens identity.
- [x] Lab-only FeatureLab virtual independent blanking, brightness, depth coordinates, capture and gestures; AppLab bounded declarative ABI/lifecycle, recovery/checkpoint. No electrical/optical or native app claim.
- [x] Fresh reciprocal contract against app 5f5979aa349dda1e0c48deb0c5ffbe846efa6e33 with lab a18f8071312f5e64bd80dee2834f29fb0e53321e: 14/14, zero skips/failures in 47511830466 / 145648636456. Covers fresh Kotlin recordings, packet framing, compressed decoding, Arabic order/wrap/teleprompter visual spans and companion logical ACK/window policy including ordered replay. Direct app ingress test passed as part of Kotlin; no real radio proof.
- [x] Original Faceclaw overlay migrated to separate app repo; do not reapply branch faceclaw-extended (only one old overlay commit beyond common base, already integrated).

## Open, nonduplicative tasks
- [ ] H015: live host virtual SessionLink adapter to lab record/session engine. Reuse real Kotlin SessionLink interface, existing FakeLink tests and Session/CompressedSession rather than inventing another codec. Explicit bounded discovery, GATT service/characteristic/notification and handshake state, disconnect/fault recovery; no real BLE impersonation or bypass of auth. Validate real companion session exchanging frames with lab. A host adapter is not full RF or a phone peripheral.
- [ ] H016: live firmware bridge. Reuse Blackwall/Renode pinned scenarios and native-frame parser; determine supported execution/control and framebuffer readback APIs, then bounded synchronous bidirectional live commands/events with provenance and reset. No unverified arbitrary firmware or private artifact publication. Offline snapshot parity stays verified.
- [ ] H017: identify and qualify missing virtual peripherals/resource bounds and custom firmware boot scenarios; use documented supported interfaces and measured evidence, not assumed full electronics.
- [ ] H006: native Arabic mark positioning and actual font raster/bitmap parity (not synthetic signatures).
- [ ] H007: verified device capability handshake; integrate companion-policy semantics in live adapter where appropriate. ACK model and ordered policy differential already verified, not proof of physical independent eye control.
- [ ] H008/H009/H010: companion opt-in per-eye presentation and restore, depth/brightness, Slides and native local app runtime; existing virtual feature and declarative app prototypes must be reused.
- [ ] H012/H013: remaining capture/audio/RPC privacy, native/GATT, signed install, physical acceptance, optical/thermal/battery and recovery tests.
- [ ] H014 deferred: two-phone emulator, only after core complete and explicit user direction.

No automatic flash, release, vendor images, secrets or private captures in public repositories. Simulated success is not hardware qualification. Keep peer pins exact; historical committed-recording mode and fresh mode have distinct scopes. 

H015 first live host endpoint: host-link.cjs accepts original external CFW packets over local stdin/stdout, decodes per ingress with existing CompressedReceiver, applies display commands to existing Session lens SceneScreens, returns real codec ACK/NACK with original stream and message ID zero. Lifecycle gates connect/discover/subscribe, disconnect clears ingress context. Explicit non-display fixture responses are not firmware execution or proof of auth. No new encoder, renderer, BLE advertising or sockets. Four focused tests included; actual Kotlin-to-live endpoint integration and native firmware path still pending.

H016: audited pinned upstream native ATT ingress, execution lifetime and paused snapshot interfaces; existing upstream scenarios are bounded, not a ready general live GATT server. Added original synthetic live M55 mailbox probe over a single interactive Renode console (3 dependent requests, actual CPU output and fault checks, fixed commands/addresses, isolated container, timeout/cleanup) with 3 host tests and ARM64 execution step. CI pending. This is a prerequisite only; stock/custom firmware live bridge and fresh native framebuffer integration remain open.
