# Faceclaw protocol profile — first executable subset
Reference revision: [9d8d25092fed24c700c5b55da09f3251a8a2090e](https://github.com/jimrandomh/faceclaw/tree/9d8d25092fed24c700c5b55da09f3251a8a2090e). Independently implemented from observed wire format; no imported upstream implementation or firmware.

Sources: CfwTransport.kt, DrawProtocol.kt, CfwMessageType.kt, tools/screen-recording-visualizer/FORMAT.md, emulator.js (wire behavior only), GlassesSessionCoreTest.kt. The GATT interface is represented by a fake link upstream; this milestone is a narrower record-level transport simulator, not a replacement for SessionLink.

- Private SID F0. Lens mask 1 left, 2 right, 3 both. Packet header AA 21, sequence, length, 01 01 F0 00, options; fragment then CRC16-CCITT-FALSE (initial FFFF, polynomial 1021). Start bit 80, end 40. Length is fragment+3. Record flags, little-endian wire length, decoded CRC16, payload. Encoder uses uncompressed record with reset flag; persistent zlib not implemented.
- ACK parser validates primary and up to three preceding success entries, length, lens and CRC. Synthetic ACK generator uses laboratory message identifiers; does not model firmware allocation or retry window.
- Drawing: 640x480 by default, 4-bit grayscale values stored in byte arrays. Mode 26: u16 call count, each u16 call length, opcode and flags, args. Clear opcode 9; bounding box opcode 1 with compact or u16 dimensions and exact RLE. Mode 28 bare PRESENT copies staging to visible buffer. Root 65535 only. Other commands/flags are explicitly rejected, including resource uploads, text, root lists, expressions, compressed records, and real hardware commands. Pixel fixtures are hand-derived synthetic vectors, not captured physical results.
- Pair simulator distinguishes offline, dropped delivery, NACK, and unknown outcome when ACK is lost after execution. No automatic retry, deduplication, timing fidelity, actual GATT handshake or stock firmware. Packet CRC failure aborts before either screen changes.
- Physical BLE, optical appearance, boot and actual performance remain unverified.

Next: persistent stream compression with golden fixtures, resource handling, actual frame replay, deterministic event queue with ACK identities and fault injection. Integrate browser protocol console after coverage expands.
