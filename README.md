# G2 Virtual Lab v0.4

Independent behavioral simulator for a future Faceclaw extension. No vendor firmware, FFS code or hardware control is included. A limited Faceclaw packet codec and per-lens pixel simulator are available in protocol.cjs (Node only). Browser preview is approximate; ACK, delay, battery and brightness are synthetic. The model deliberately allows stale frames after disconnect to expose recovery issues. It is not a test of physical power switching, optics, Arabic glyph fidelity or firmware safety.

Open index.html beside core.js, or download standalone.html. Run `node test.cjs` and `node --test protocol.test.cjs advanced.test.cjs scene.test.cjs` (no npm dependencies). CI runs the behavioral tests on push and pull request. To host the browser UI, enable GitHub Pages from main / (root) in Settings > Pages.

## Development
See PLAN.md and HANDOFF.md. Preserve existing features and document actual test evidence. The public repository must never include vendor firmware, private logs, credentials or real personal recordings.

References: [Faceclaw](https://github.com/jimrandomh/faceclaw), [g2flash](https://github.com/jimrandomh/g2flash), [Blackwall](https://github.com/hmmhmmhm/blackwall), [g2emu](https://github.com/ithinkthisiscool/g2emu), [FFS OS](https://github.com/yonif8/ffs-os).

## Protocol milestone
See [docs/PROTOCOL.md](docs/PROTOCOL.md) for the pinned reference, implemented wire subset and explicit unsupported features. The browser remains the v0.1 behavioral UI; the protocol layer is currently a separate test harness.

## v0.3
Node-only persistent zlib sender/receiver, bounded image cache and strict partial recording replay. See docs/PROTOCOL.md for limits; browser preview is unchanged. No actual G2 hardware or ARM execution.

## Static scene simulator
`scene.cjs` adds static cached glyphs, writable surfaces, root lists, fixed clips and depth, and copy operations. This is an additional Node model; browser and replay retain the earlier subset. See docs/PROTOCOL.md.
