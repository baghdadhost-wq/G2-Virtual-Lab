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
| Local apps | Catalog, version, ABI, bounded code/state, explicit launch/exit | virtual declarative AppLab implemented v1.5; native execution pending |
| Audio/RPC | Separate authenticated companion service and explicit permissions; no generic shell or raw mic logs | pending |

Brightness and blanking are local presentation policy over Session, not transmitted firmware commands. 15 seconds is our lab safety policy, not an FFS feature claim. Epoch change resets policy and invalidates old timers. Offline capture can be stale; no inference of panel illumination or electrical state. Synthetic touch never controls real hardware. Browser controls advance virtual time explicitly. Native firmware extension, physical power savings, optical testing and actual touch transport remain unverified. No copying FFS source, no flash. Future device implementation must identify supported Faceclaw firmware hooks and validate safe restore and recovery on hardware.

## v1.5 declarative app runtime
Independent `g2-lab-app/1` JSON ABI 1, max 32 installed packages / 12 listed, 6144 serialized bytes per package, 4096 per checkpoint, max 16 pages, ASCII labels and levels. Limits are laboratory design choices, not measured native RAM or FFS ABI compatibility. No arbitrary executable code, native C, networking or hardware. One foreground app; tap increments counter, double-tap resets, swipe pages, hold returns home; home swipe selects and tap opens. App checkpoints are companion state, not background apps. Version upgrade invalidates the prior checkpoint; unlisting retains it; removal deletes it. Explicit local export/import validates complete snapshot atomically. No automatic persistence; user must save exported file. Raster home/app pages sent via actual virtual Session RLE DRAW and PRESENT; only both ACKs and matching pixels commit lifecycle/page state. On any unknown or rejected display transaction stop; no automatic replay, both virtual epochs must change and both lenses be ready before rendering home in explicit recovery. This conservative policy is not FFSQ, hardware ACK, or atomic physical presentation; staging may have partly changed. Browser interface is local only. Actual Faceclaw application extension and native firmware runtime still pending.

Audit: latest behavioral CI 47511773516 passed for the exact lab code candidate; virtual feature/app milestones are closed within their stated scope. Real companion and native runtime remain separate.
