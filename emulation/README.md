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
