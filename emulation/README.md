# Firmware emulator qualification v0.6

The public lab remains MIT and includes no vendor binaries or private captures. Blackwall is invoked as an external tool, not vendored. The pinned source is [Blackwall f8f632a](https://github.com/hmmhmmhm/blackwall/tree/f8f632ae0a8e6146dfbbe6279b440ac8c82ccefa). [Upstream validation](https://github.com/hmmhmmhm/blackwall/blob/f8f632ae0a8e6146dfbbe6279b440ac8c82ccefa/docs/project/clean-main-validation-2026-12-02.md) was performed on macOS ARM64 with private stock inputs; it is not a result from this lab. g2emu is a reference only.

## Public CI
- Validate pinned source profile, image digest, sizes and vector checks.
- On native ARM64 GitHub runner, pull the exact published Renode container; verify image ID, then execute a 24-byte original synthetic vector table and Thumb program on minimal Cortex-M55, NVIC, mapped SRAM/flash model. Expected SRAM words 42, 85; CFSR/HFSR zero. Container is network-isolated, no physical hardware or privileged devices. This is an ARM CPU smoke test, not G2 peripheral or firmware execution.
- No stock/custom input in CI; report blocked explicitly. No firmware artifacts are published.
- Inspect Actions for observed success/failure; checked-in code is not execution evidence.

## Private firmware path (not yet executed by this project)
For a lawfully supplied stock 2.4.0.24 boot/main pair kept outside all repositories:
```sh
python3 emulation/lab.py preflight --boot /private/boot.bin --main /private/main.bin
python3 emulation/lab.py check-upstream /private/blackwall
```
Use the exact pinned Blackwall checkout and follow its [quickstart](https://github.com/hmmhmmhm/blackwall/blob/f8f632ae0a8e6146dfbbe6279b440ac8c82ccefa/docs/getting-started/emulator-report-quickstart.md) to pull the image, create a fresh Docker volume, validate and run the normal scenario. Keep logs, volume and report output private: upstream output contains firmware copies. Do not store these inputs in Actions variables/artifacts or publish captures. Do not flash physical glasses. Faceclaw 38 supports only the exact main-reset input, not bootloader/custom HUD. Newer Faceclaw images need separate model qualification.

Actual G2 boot, peripherals, custom display and physical device remain unverified. No automatic download of proprietary images or claim that any arbitrary firmware works.

## v0.7 official stock acquisition and boot attempt
The exact stock 2.4 bundle source is documented by [Blackwall workspace restoration](https://github.com/hmmhmmhm/blackwall/blob/f8f632ae0a8e6146dfbbe6279b440ac8c82ccefa/docs/getting-started/restore-after-cleanup.md). Public vendor CDN URL and expected hash are pinned in pins.json. stock.py downloads over HTTPS without redirects, verifies SHA-256, extracts using pinned upstream parser (component CRCs and main preamble), and verifies exact extracted sizes/hashes/vectors. The official public download is not redistributed. The new dedicated ARM64 workflow attempts stock normal scenario using a fresh disposable volume and ephemeral owner-only files, with stdout restricted to checks and aggregate results. No firmware, screenshot, private report, raw trace or artifact is uploaded. Runner is hosted by GitHub (not a personal private machine); no private user files or secrets are supplied. Upstream runs under root on the disposable runner to support its no-DAC-override containers; no privileged Docker mode is used. No physical flash. Local runs should use an isolated dedicated Linux environment, not a personal privileged shell. `--acquire-only` checks the official bundle without boot.
A workflow submission is not boot evidence; only a successful returned audited result supports the bounded normal scenario. Firmware licenses/availability remain vendor-controlled. Faceclaw 38 and later remain separately qualified.

## v0.8
Stock normal scenario independently passed on GitHub ARM64 (run 47498450209, 33/33 semantic checks; official bundle 4,482,361 bytes). See evidence.json. New workflow tests the upstream unknown-marker rejection scenario and reconstructs a historical Faceclaw/38 candidate using pinned public g2flash source 845f665. The source advertises Faceclaw/38, but the resulting main binary must match Blackwall's separate exact size/SHA/vector pins before execution. No relaxed hash checks or flashing. Faceclaw audit accepts only versioned fresh execution, frame-to-stopped-SRAM equality and recorded zero fault/guard values. Scope is main-reset-to-stock-fallback frame, not full boot, custom HUD, or physical testing. No raw report/firmware is published. Check workflow logs for outcomes.

## v0.9 verified results
Run 47499071791 verified stock unknown boot marker rejection (29/29) and reconstructed exact Faceclaw/38 main image (3829832 bytes), executed main-reset fallback screen and confirmed stopped SRAM frame equality. See evidence.json. Not full boot, custom HUD or physical verification.

## v1.3 private native framebuffer interchange
After a fresh passing pinned Faceclaw/38 audit, export only the audited 576x288 unpacked gray4 frame and the four verified touch counters to an owner-only temporary g2frame JSON. Cross-check SHA-256, nonzero count, provenance and bounds; Node converts it to 18 bounded RLE band commands plus PRESENT, compares all pixels in SceneScreen and again through CompressedSession. The single native frame is unassigned to a physical lens; the left virtual slot is a test target only. CI prints aggregate counts, no pixels or artifacts. Private browser import uses Web Crypto and the same scene renderer. This is offline post-run interchange, not live Renode control, native custom HUD or hardware GATT. The envelope checksum detects corruption, not proof of origin on an independently supplied file. See Actions for actual results.
