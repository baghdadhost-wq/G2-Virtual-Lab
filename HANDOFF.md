# Handoff
v1.5 adds independent bounded declarative app packages/catalog, one foreground app, gesture navigation, versioned checkpoints, local import/export, two-eye RLE rendering and conservative paired ACK/recovery policy. 20 runtime tests + 2 browser tests; inspect CI. No actual C app runtime, FFS packet compatibility or physical firmware control. Next: inspect pinned Faceclaw app shell and firmware hooks, establish separate extension branch or repository with feature flags, implement first companion-side feature and compare upstream tests. Keep vendor firmware/private captures out of public Git. No flash.

## Extension branch checkpoint
v1.6 development moved to `faceclaw-extended`, starting at 358ad01346cf73588b973c16e7f287b2dec2e888. Read the latest HANDOFF.md on that branch before continuing Faceclaw Extended. This main branch preserves the independent simulator. The overlay is GPL-3.0, applied to a clean exact upstream checkout, not a fork or installable IPA. CI run 47501876391; verify results directly. Do not change upstream or flash hardware.

## Parallel development checkpoint
Faceclaw-Extended now lives in https://github.com/baghdadhost-wq/Faceclaw-Extended. Lab v1.6 adds cross-check.cjs, cross-contract.test.cjs and peer compatibility workflow; exact peer pin 34ee941f75a55dfdde31b78dd58006f7e6de177a. Fresh Kotlin fixtures and wire vectors are intended to run in peer CI; inspect actual runs before claiming success. No hardware bridge or firmware changes. Next lab: actual per-eye routing compatibility and transport ACK/window model, alongside Extended Arabic and iOS work.

Lab v1.7 adds independent Arabic order fixtures and synthetic UTF-8 signature rendering via Session for both eyes; peer compiled RTL comparison enabled only when FACECLAW_RTL_MODULE supplied. Previous reciprocal fresh Kotlin comparison passed 6/6 in Extended run 47505575193. Inspect new CI. No actual font/physical proof.

Added Arabic cluster-wrap contract (five cases, synthetic widths) for compiled peer textwrap module. Verify fresh peer CI before claiming success; local lab standalone mode skips peer module checks. Two-phone remote emulator deferred until core features complete, per user direction.

H002 parallel contract: added five independent extended Arabic, Hebrew, Indic, supplementary-plane and variation selector cases to preserve original Unicode Mark semantics while removing ICU dependency from peer application. Peer execution pending; synthetic widths only. Existing peer pin retained until new peer results are reviewed.

H004 evidence hardening: standalone wrap fixture validation now checks unique IDs, preservation of non-whitespace text, intact combining marks and width bounds (only a single oversized cluster is allowed); includes four intentional corruptions. Fresh cross-check refuses missing or out-of-checkout compiled RTL/wrap modules instead of silently skipping those tests. Standalone validation checked in JS; full CI pending. No physical capability change or downstream protocol work started.
