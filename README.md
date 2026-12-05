# G2 Virtual Lab v1.5-alpha

Independent behavioral simulator for a future Faceclaw extension. No vendor firmware, FFS code or hardware control is included. A limited Faceclaw packet codec and per-lens pixel simulator are available in protocol.cjs (Node only). Browser preview is approximate; ACK, delay, battery and brightness are synthetic. The model deliberately allows stale frames after disconnect to expose recovery issues. It is not a test of physical power switching, optics, Arabic glyph fidelity or firmware safety.

Open index.html beside core.js, or download standalone.html. Run `node test.cjs` and `node --test protocol.test.cjs advanced.test.cjs scene.test.cjs session.test.cjs browser-protocol.test.cjs scene-replay.test.cjs browser-replay.test.cjs animation.test.cjs drawing-extended.test.cjs compressed-session.test.cjs native-frame.test.cjs features.test.cjs browser-features.test.cjs apps.test.cjs browser-apps.test.cjs` (no npm dependencies). CI runs the behavioral tests on push and pull request. To host the browser UI, enable GitHub Pages from main / (root) in Settings > Pages.

## Development
See PLAN.md and HANDOFF.md. Preserve existing features and document actual test evidence. The public repository must never include vendor firmware, private logs, credentials or real personal recordings.

References: [Faceclaw](https://github.com/jimrandomh/faceclaw), [g2flash](https://github.com/jimrandomh/g2flash), [Blackwall](https://github.com/hmmhmmhm/blackwall), [g2emu](https://github.com/ithinkthisiscool/g2emu), [FFS OS](https://github.com/yonif8/ffs-os).

## Protocol milestone
See [docs/PROTOCOL.md](docs/PROTOCOL.md) for the pinned reference, implemented wire subset and explicit unsupported features. The browser remains the v0.1 behavioral UI; the protocol layer is currently a separate test harness.

## v0.3
Node-only persistent zlib sender/receiver, bounded image cache and strict partial recording replay. See docs/PROTOCOL.md for limits; browser preview is unchanged. No actual G2 hardware or ARM execution.

## Static scene simulator
`scene.cjs` adds static cached glyphs, writable surfaces, root lists, fixed clips and depth, and copy operations. This is an additional Node model; browser and replay retain the earlier subset. See docs/PROTOCOL.md.

## Protocol browser lab (v0.5)
Open [protocol-lab.html](protocol-lab.html) beside `protocol-browser.js`, or serve both from GitHub Pages. It uses the same SceneScreen and packet codec as the Node session, with deterministic fault injection, independent lenses, event log, raw HEX messages and explicit virtual reset. Run `node build-browser.cjs` after changing any bundled module. The legacy preview is still available. No physical BLE, compression in the browser, or firmware execution.

## Firmware emulator qualification (v0.6)
See [emulation/README.md](emulation/README.md). Pinned Blackwall/Renode profile, Python validation, and original synthetic Cortex-M55 CPU smoke workflow. Actual stock/custom firmware boot requires matching private inputs and is not claimed.

## Official stock boot attempt (v0.7)
Pinned public vendor stock 2.4 CDN source, hash checks and ephemeral ARM64 Blackwall normal-scenario workflow. See [emulation/README.md](emulation/README.md) and Actions for actual results. No proprietary artifacts published.

## Native stock evidence (v0.8)
Stock 2.4 normal virtual boot independently passed 33/33 checks. See [emulation/evidence.json](emulation/evidence.json). Negative stock and historical Faceclaw/38 main-reset workflows added; check Actions for actual outcomes. No physical hardware qualification.

## Static recording browser (v0.9)
Open [recording-lab.html](recording-lab.html) with the generated protocol-browser.js for local JSONL import or synthetic demo. Uses actual static scene interpreter and reports unsupported or unconfirmed commands. Native firmware evidence now includes stock rejection 29/29 and exact Faceclaw/38 main-reset fallback frame. Native execution and recording replay are separate; no live bridge or full Faceclaw compatibility.

## v1.0 alpha
Recorded stock glyph pixels/kerning, integer TIME expressions and explicit animation sampling; selected two-eye synthetic comparison against the pinned upstream JS reference (CI fetches it outside this repo). See docs/PROTOCOL.md. Still not full firmware bridge or full Faceclaw compatibility.

## v1.1 alpha
Typed expressions, easing, animated clipping, LUT, line and rounded rectangle support; complete pinned upstream generated recording comparison in CI. Check actual test results. Not a live firmware bridge.

## v1.2 alpha
Node-only `CompressedSession` integrates persistent zlib into the dual-eye virtual session, with fragment fault injection and measured framed byte counters. Browser remains uncompressed. v1.1 complete upstream synthetic fixture comparisons passed. See docs/PROTOCOL.md and CI.

## v1.3 alpha
Private native frame interchange and browser import (native-lab.html). Fresh native CI verifies audited frame through SceneScreen and compressed session; see actual workflow results. No live bridge or physical lens attribution. No raw firmware/capture artifacts.

## v1.4 alpha
[Feature requirements](docs/FEATURES.md) and [feature lab](feature-lab.html): virtual per-eye blanking, brightness, capture and gesture events. Native interchange verified 165888 pixels (run 47500674262). No hardware panel control or FFS wire compatibility.

## v1.5 alpha
[App lab](app-lab.html) with bounded declarative virtual apps, paired virtual lifecycle and private checkpoint import/export. ASCII test font, no native code, FFS ABI or on-device application execution. See [requirements](docs/FEATURES.md).

## v1.6 parallel development
See [cross-repository qualification](docs/CROSS_REPO.md). Pinned Faceclaw Extended regression and fresh Kotlin fixture/wire interchange; no live device bridge.

## v1.7 Arabic layout contract
Eight independent synthetic cases for contextual forms, combining marks, mixed numbers/Latin and mirrored punctuation. Both virtual lenses render UTF-8 codepoint signatures; peer CI supplies compiled RTL output for comparison. This tests order and transport, not font shape or optical legibility.

## Integration audit (2026-12-05)
See [PLAN.md](PLAN.md) for verified milestones and remaining live integration gaps. Exact fresh pair: app `5f5979aa349dda1e0c48deb0c5ffbe846efa6e33` and lab `a18f8071312f5e64bd80dee2834f29fb0e53321e`, 14/14 in [app CI](https://github.com/baghdadhost-wq/Faceclaw-Extended/actions/runs/47511830466). Offline native frame interchange and virtual sessions/apps already exist; the live SessionLink/GATT and firmware bridges are not implemented. The historical sections above describe their respective version scopes.

## Hardware fidelity priority
See [HARDWARE_FIDELITY.md](HARDWARE_FIDELITY.md). Behavioral tools are not native hardware acceptance. The board is corrected only from evidence; new system features belong in firmware/companion, not a more capable virtual board.
