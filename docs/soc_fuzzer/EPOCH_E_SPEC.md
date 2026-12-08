# Epoch E — Clean-Room COACH-8P PRM, Rust HAL Parity & Automated HIL Regression Suite

> **Scope:** Synthesize five epochs of static, emulated, and live silicon research into:
> 1. **`M-E1`**: A deterministic clean-room COACH-8P Programmer's Reference Manual (`docs/COACH8P_PRM.md`) generated directly from `firmware.db` (`?mode=ro`) paired with an automated Rust `coach-pac` parity audit (`out/epoch_e_prm/pac_parity.json`).
> 2. **`M-E2`**: Clean-room Rust HAL parity in `olympus-sp550uz-re_rust_firmware`: promote the silicon-verified `MEDIA_1A -> ISP_11 -> DISP_18` (`0x0101_0010`) YUV422 2D polyphase scaler into `coach_soc::m2m_scaler`, refactor `services/epoch_d_bench.rs` Mode 0 to call it (extending max width from `640` to `720` so `720x240 -> 320x240` is live-testable), and fix the Epoch D cold-boot-into-`PLAY` UVC `AnimatedBars` latch bug (`services/isp.rs:1907`).
> 3. **`M-E3`**: Automated HIL accelerator regression suite (`scripts/run_epoch_e_hil_suite.py` + `scripts/test_epoch_e_hil.py`) verifying Epoch C + D accelerators, M2M `720x240 -> 320x240`, quiescent sensor telemetry, mystery block ADC mirror invariants, forbidden-address negative guards, `YUV420` `+0x030=0` encode, and stack/crash/SIO health deltas.
> 4. **`M-E4`**: Live hardware confirmation gate (requires explicit operator permission before hot-reloading `firmware_sdram.bin` onto `/dev/sp550uz_bridge`, running `--live --i-confirm-live` HIL regression, and verifying parked-in-`PLAY` `verify_live_modes.py` without manual UVC warmup).

---

## Hard Safety & Invariant Contract

1. **Zero Non-Volatile Writes:** Never emit, generate, or invoke OneNAND (`0xC04C_0000`), EEPROM, PTP `0x9123`, or `CARD_HOST` xD write/erase sequences. `generate_coach8p_prm.py` opens `firmware.db` strictly read-only (`?mode=ro`).
2. **Volatile SDRAM & Bounded HAL Contracts:** `coach_soc::m2m_scaler::validate_m2m_yuv422_config` rejects unaligned addresses, non-multiple dimensions (`w % 16 != 0` or `h % 8 != 0`), width `> 720`, height `> 480`, out-of-SDRAM buffers (`0x4000_0000..=0x41FF_FFFF`), or overlapping source/destination slices before touching any MMIO register, and `m2m_scale_yuv422_hw` unconditionally restores all 57 touched MMIO registers (even on timeout).
3. **Mock-First Offline CI & Explicit Live Gate:** `run_epoch_e_hil_suite.py` defaults to `--mock`; `--live` fails closed (exit `2`) unless `--i-confirm-live` is supplied and uses `SingleOwnerDeviceLock`.

---

## Deliverable Acceptance Criteria

| Milestone | Deliverable | Pass / Fail Criteria |
|---|---|---|
| **M-E1** | `scripts/generate_coach8p_prm.py`, `docs/COACH8P_PRM.md`, `out/epoch_e_prm/pac_parity.json` | `--check` exits `0`, byte-identical across repeated runs, renders all DB peripherals (`>= 1,400` MMIO regs) & claims, matches `>= 50` `coach-pac` `MMIO_*` constants with `0` OneNAND write-op leakage |
| **M-E2** | `crates/coach-soc/src/m2m_scaler.rs`, `services/epoch_d_bench.rs`, `services/isp.rs` | `cargo check` (`armv5te-none-eabi`), `llvm-objcopy`, `audit_safety_nonvolatile.py`, `verify_sdram_runtime_elf.py`, `cargo test --workspace --quiet`, and `OLYMPUS_MOCK=1 unittest` all pass with `0` warnings/failures |
| **M-E3** | `scripts/run_epoch_e_hil_suite.py`, `scripts/test_epoch_e_hil.py`, `docs/epoch_e_hil_report.md` | Mock run (`--mock`) executes all `10` checks cleanly (`exit 0`), `--live` without `--i-confirm-live` returns `2`, negative threshold test fails non-zero |
| **M-E4** | Live hardware sign-off (`07B4:5510`) — **Gated on user confirmation** | Hot-reload new `firmware_sdram.bin`, `run_epoch_e_hil_suite.py --live --i-confirm-live` = `10/10` pass (`crash_delta = 0`, `sio_err_delta = 0`), and `verify_live_modes.py` passes directly from parked `PLAY` with `0` manual UVC warmup |
