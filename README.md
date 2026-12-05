# G2 Virtual Lab v0.1

Independent behavioral simulator for a future Faceclaw extension. No vendor firmware, FFS code, BLE packet codec or hardware control is included. Browser preview is approximate; ACK, delay, battery and brightness are synthetic. The model deliberately allows stale frames after disconnect to expose recovery issues. It is not a test of physical power switching, optics, Arabic glyph fidelity or firmware safety.

Open index.html beside core.js, or download standalone.html. Run `node test.cjs` (no npm dependencies). CI runs the behavioral tests on push and pull request. To host the browser UI, enable GitHub Pages from main / (root) in Settings > Pages.

## Development
See PLAN.md and HANDOFF.md. Preserve existing features and document actual test evidence. The public repository must never include vendor firmware, private logs, credentials or real personal recordings.

References: [Faceclaw](https://github.com/jimrandomh/faceclaw), [g2flash](https://github.com/jimrandomh/g2flash), [Blackwall](https://github.com/hmmhmmhm/blackwall), [g2emu](https://github.com/ithinkthisiscool/g2emu), [FFS OS](https://github.com/yonif8/ffs-os).
