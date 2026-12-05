# Independent feature requirements v1.4

Sources: [FFS public README](https://github.com/yonif8/ffs-os/blob/001a1eff9c60728be79ba3231a45bd13982a600d/README.md), [Apple bridge](https://github.com/yonif8/ffs-os/blob/001a1eff9c60728be79ba3231a45bd13982a600d/apple/README.md), [paired commands](https://github.com/yonif8/ffs-os/blob/001a1eff9c60728be79ba3231a45bd13982a600d/apple/docs/PAIRED_COMMANDS.md). These describe a native app catalog, local navigation, right-lens capture, paired ACK, audio and authenticated companion control. The public sources do not establish independent persistent electrical panel power control. This lab implements independent behavior, not FFS code or packet formats.

| Capability | Independent requirement | v1.4 evidence |
|---|---|---|
| Per-eye content | Preserve separate buffers and masks | existing protocol tests |
| Monocular presentation | Blank one virtual output, preserve raw framebuffer; bounded 15s lease, explicit restore | FeatureLab |
| Brightness | Per-eye 0..15 virtual intensity; no power or optical claims | FeatureLab |
| Capture | Explicit raw versus presentation, side and stale flag; copy not shared memory | FeatureLab |
| Input | Synthetic gesture events, epoch/sequence checks, bounded cursor log | FeatureLab |
| Depth | Preserve existing per-eye coordinate shift; not optical focus | existing SceneScreen |
| Paired operations | Explicit success per side; unknown blocks further deltas; no automatic ambiguous replay | existing Session; real firmware ACK pending |
| Local apps | Catalog, version, ABI, bounded code/state, explicit launch/exit; design safe virtual app runtime before any native execution | pending |
| Audio/RPC | Separate authenticated companion service and explicit permissions; no generic shell or raw mic logs | pending |

Brightness and blanking are local presentation policy over Session, not transmitted firmware commands. 15 seconds is our lab safety policy, not an FFS feature claim. Epoch change resets policy and invalidates old timers. Offline capture can be stale; no inference of panel illumination or electrical state. Synthetic touch never controls real hardware. Browser controls advance virtual time explicitly. Native firmware extension, physical power savings, optical testing and actual touch transport remain unverified. No copying FFS source, no flash. Future device implementation must identify supported Faceclaw firmware hooks and validate safe restore and recovery on hardware.
