# Epoch D Specification — Memory-to-Memory ISP Bench, Mystery Block Proofs, Bounded Bitfield Fuzzing & `CTRL_F4` `YUV420` Investigation

Target: Olympus SP-550UZ `v1.104` (Zoran COACH-8P / TruePic III, ARM946E-S)  
Primary Workspace: `SOC Fuzzer` (companion workbench)  
Firmware Workspace: `olympus-sp550uz-re_rust_firmware`  
RE Knowledge Base: `firmware.db` (`tools/fwtool.py`)

---

## 1. Scope & Safety Preconditions

1. **Zero Non-Volatile Writes**: Never emit or invoke OneNAND (`0xC04C_0000`), EEPROM, PTP `UpdateInitiate` (`0x9123`), or `CARD_HOST` write/erase opcodes.
2. **Volatile SDRAM Only & Single-Owner Hardware**: All live probes execute out of volatile SDRAM via `BRIDGE_CMD_ACCEL_BENCH` (`0x16`) over `/dev/sp550uz_bridge` under `SingleOwnerDeviceLock` and explicit `--live --i-confirm-live` gating.
3. **Parked / Non-Liveview Precondition (CCD Rails OFF)**: Live execution parks the camera in `Playback` (`PLAY`) so the lens is retracted, `hw_isp30` continuous liveview DMA is inactive, and CCD/AFE power rails remain powered off. Firmware explicitly rejects all Epoch D sub-ops (`5..=8`) with `BRIDGE_STATUS_ERR_NOT_READY` (`0x05`) if `is_liveview_hw_isp30_active()` or `usb.uvc.streaming` is true.
4. **Save-Before-Write & Unconditional Restore**: Every MMIO register touched during M2M routing, mystery-block bitmask probing, bounded bitfield fuzzing, or `YUV420` probing is saved prior to mutation and unconditionally restored before returning (including on timeout).
5. **No Mock Data in RE Database**: `analyze_epoch_d.py` and `merge_epoch_d_db.py` refuse to generate or commit `hw_test` DB patches unless input `mode == "live"`.

---

## 2. Disjoint Volatile SDRAM Scratch Arena (`memory_arena.rs`)

Reuses the verified 3 MiB disjoint scratch arena inside `RAW_CAPTURE` (`0x40C0_0000..=0x417F_FFFF`), cached write-through under `standalone_cached_sdram()`:

| Partition | Address Range | Size | Role |
|---|---|---|---|
| `ACCEL_BENCH_SRC_BASE` | `0x40E0_0000 ..= 0x40EF_FFFF` | `1 MiB` (`0x0010_0000`) | Synthetic YUV422 / 12-bit RAW / YUV input buffer |
| `ACCEL_BENCH_DST_BASE` | `0x40F0_0000 ..= 0x40FF_FFFF` | `1 MiB` (`0x0010_0000`) | HW M2M output / JPEG encode output + `0xCAFE_BEEF`/`0xDEAD_C0DE` guard words |
| `ACCEL_BENCH_DEC_BASE` | `0x4100_0000 ..= 0x410F_FFFF` | `1 MiB` (`0x0010_0000`) | CPU reference scaler output / `mode8` JPEG decode round-trip destination |

All DMA handoffs obey CP15 D-cache coherency (`dcache_clean_range` before DMA reads; `dcache_invalidate_range` after DMA writes).

---

## 3. Wire Protocol (`BRIDGE_CMD_ACCEL_BENCH = 0x16`, Sub-Ops `5..=8`)

Extends the existing `BRIDGE_CMD_ACCEL_BENCH` (`0x16`) packet with sub-ops `5..=8`, keeping Epoch C sub-ops `1..=4` intact:
- **Request (20 B `"OLY7"`)**: `cmd = 0x16`, `flags = sub_op (5..=8)`, `arg0 = param0`, `arg1 = param1`.
- **Response (`BridgeAccelBenchReport`, `WIRE_LEN = 64` bytes, `16 x u32` LE)**:
  `sub_op_flags`, `bytes_processed`, `hw_ticks` (18 MHz Timer 4), `cpu_ticks`, `mismatch_count`, `crc32`, `extra[0..10]`.

---

## 4. Four Epoch D Suites

### Suite 1 — Memory-to-Memory ISP Bench (`ACCEL_BENCH_ISP_M2M = 5`)
Grounded in ROM routines `0x402d6ecc` (`MEDIA_1A + ISP_11 scaler + DISP_18`, route `0x0101_0010`), `0x402d19bc`, `0x402d86bc`, and `0x402d2908` (12-bit packed RAW M2M, route `0x0002_0002`), running with **CCD rails OFF** and strict **250 ms** (`4_500_000` Timer 4 ticks) hardware timeout:
- **Parameters**: `param0 = (in_w << 16) | in_h`, `param1 = ((mode & 0xF) << 28) | ((out_w & 0xFFF) << 16) | out_h`.
- **`mode = 0` (YUV422 M2M 2D Scaler)**: `MEDIA_1A` (`0xF01A_0000..004C`) reads synthetic YUV422 colorbars from `ACCEL_BENCH_SRC_BASE` -> `ISP_11` (`0xF011_0008/0140/03C0/0400..0430`) scales -> `DISP_18` (`0xF018_0064..0084/00BC/00D0/00E0`) writes scaled YUV422 to `ACCEL_BENCH_DST_BASE + 8`, compared against pure-CPU nearest-neighbor YUV422 scaler in `ACCEL_BENCH_DEC_BASE`:
  - Cases: `320x240 -> 320x240`, `320x240 -> 160x120`, `160x120 -> 320x240`, `640x480 -> 320x240`.
- **`mode = 1` (12-bit Packed RAW M2M)**: `MEDIA_1A` (`0xF01A_0000..0074`) reads synthetic 12-bit packed Bayer RAW from `ACCEL_BENCH_SRC_BASE` (`stride_words = (w * 3) >> 3`) -> `DISP_18` RAW writer (`0xF018_0000..0058`, route `0x0002_0002`) writes to `ACCEL_BENCH_DST_BASE + 8`:
  - Cases: `320x240 -> 320x240`, `640x240 -> 640x240`.
- **`mode = 2` (Quiescent `DMA_ISP_10` / `ISP_12` Telemetry Snapshot)**: Samples `DMA_ISP_10` (`+0x000, +0x550, +0x558, +0x55C, +0x560, +0x564`) and `ISP_12` (`+0x0E0, +0x0E4, +0x0F4, +0x0FC`) before and after a `2 ms` Timer 4 delay to confirm LCD scanline ticks (`+0x55C`) while `TG_EN == 0` (`+0x558 == 0`) and `ISP_12` stays quiesced (`+0x0E4 == 1`).

### Suite 2 — Mystery Block Isolation & RW Mask Proof (`ACCEL_BENCH_MYSTERY_PROBE = 6`)
Empirically characterizes the 4 least-understood `0xF01x` peripherals in isolation (`param0 = block_id 0..=3`, `param1 = submode`):
- **`block_id = 0` (`ISP_13`, `0xF013_0000..0xBC`)**: Grounded in unreferenced HAL `0x402e7850` / `0x402e7dd4`. Save -> write `0xFFFF_FFFF` -> read -> write `0x0000_0000` -> read -> restore -> verify across 8 key registers: `+0x000, +0x004, +0x00C, +0x014, +0x018, +0x050, +0x064, +0x098`, empirically proving the writable bitfield widths of Bank 0 (`+0x014`), Bank 1 (`+0x064`), and shared tail (`+0x098`).
- **`block_id = 1` (`ISP_15`, `0xF015_0000..0x164`, STRICTLY READ-ONLY)**: Never touches Audio I2S playback/DMA controls! Collects `32` samples spaced by `100 µs` across `+0x0B0, +0x0B4` (SAR ADC), Epoch B boundary `+0x160, +0x164` (`0x03ED03ED` mirror), and Tier U `+0x100, +0x108, +0x10C, +0x13C`, quantifying mirror correlation and LSB jitter.
- **`block_id = 2` (`ISP_17`, `0xF017_0000..0xC0`)**: Grounded in `0x4000D690` (`isp17_init_regs`) and `+0x18`-byte stride (`+0x038/+0x050/+0x068/+0x080/+0x098/+0x0C0` = `0x0FFF0000`). Save-write-readback-restore across `+0x000, +0x004, +0x038, +0x050, +0x068, +0x080, +0x098, +0x0C0`.
- **`block_id = 3` (`ISP_1C`, `0xF01C_0000..0x6FC`)**: Grounded in `0x4000E244` / `0x4000E2E0`. Save-write-readback-restore across `+0x000, +0x600` and the 6 hardware-defaulted limit/threshold words `+0x6D4..+0x6E8` (`0x1FFF, 0x0FFF, 0x0FAD, 0x0FFF, 0x0080, 0x0002`).

### Suite 3 — Bounded Bitfield Fuzzing (`ACCEL_BENCH_BITFIELD_FUZZ = 7`)
- **Compile-Time Allowlist (`EPOCH_D_FUZZ_ALLOWLIST` in `camera-core`)**: Only `38` explicitly vetted, side-effect-free config/threshold/reserved registers across `ISP_13`, `ISP_17`, `ISP_1C`, `ISP_11` (WB/clip/pre-scaler gate/CSC), `ISP_12` (OB clamp/`+0x0E0`), and `MEDIA_1B` boot-zeroed reserved slots (`+0x01C/+0x038/+0x04C/+0x050`, gated on `MEDIA_1B` idle) are permitted, each capped by an explicit `safe_write_mask`.
- **Negative Safety Gate**: Any address outside `EPOCH_D_FUZZ_ALLOWLIST` (`SYS_CLK`, `INTC`, `SIO_SUBCPU`, `GPIO`, `CARD_HOST`, `OneNAND`, `DMA_ISP_10`, `ISP_15`, `MEDIA_1B +0x040`) immediately returns `BRIDGE_STATUS_ERR_FORBIDDEN_ADDR` (`0x02`) without touching hardware.
- **Per-Register Protocol**: Save `orig` -> write `(orig & !eff_mask) | eff_mask` -> `rb_ones` -> write `(orig & !eff_mask)` -> `rb_zeros` -> write `(orig & !eff_mask) | (0x5555_5555 & eff_mask)` -> `rb_alt` -> restore `orig` -> verify `rb_restore == orig`.
- **Classification (`classify_bitfield_probe`)**: Per bit within `eff_mask`: `RW` (`ones==1, zeros==0, alt==0x5555_5555`), `RAZ_WI` (`ones==0, zeros==0, alt==0`), `RAO_WI` (`ones==1, zeros==1, alt==1`), or `ANOMALY` (any unexpected bit response).

### Suite 4 — `CTRL_F4` `YUV420` (`0x11`) Root-Cause Investigation (`ACCEL_BENCH_YUV420_ENC = 8`)
- **Hypothesis from Epoch C & ROM `0x402E06F0` / `0x402E1A44` / `0x402E0C90`**: In Epoch C, YUV422 encoded in HW (`0` timeouts), whereas `320x240_q80_420` (`CTRL_F4 = 0x11`, `MEDIA_1B +0x030 = 1`, `R008` `align128_w >> 3`) timed out at `302 ms`. Yet stock `media1b_configure_encode_dma` (`0x402E1A44`) ALWAYS writes `MEDIA_1B +0x030 = 0` and `(align128_w >> 4) - 1`, even when `0x402E06F0` sets `CTRL_F4 +0x000 = 0x11`!
- **5-Variant Experiment Matrix** (`320x240`, `Q=80`, `timeout_ms = 120`, Timer 4 bounded):
  - `variant = 0`: `MEDIA_1B +0x030 = 0`, `R008 >> 4`, `R03C = 0` (exact `0x402E1A44` stock behavior)
  - `variant = 1`: `MEDIA_1B +0x030 = 1`, `R008 >> 4`, `R03C = 0`
  - `variant = 2`: `MEDIA_1B +0x030 = 0`, `R008 >> 3`, `R03C = 0`
  - `variant = 3`: `MEDIA_1B +0x030 = 1`, `R008 >> 3`, `R03C = 0` (Epoch C failing baseline)
  - `variant = 4`: `MEDIA_1B +0x030 = 0`, `R008 >> 4`, `R03C = 1` (`0x402E0C90` stream mode)
- Any variant that succeeds in HW additionally executes `160x128` (`16x16` MCU height-aligned) and `640x480` round-trip encodes + `mode8` (`CTRL_F4 = 8`) hardware decode with luma MAD verification.

---

## 5. Offline & Live Pass/Fail Criteria

- **Offline Pass Criteria**:
  1. `firmware_sdram.bin` builds cleanly (`0` warnings, ELF footprint `< 50%` of `960 KiB`).
  2. `audit_safety_nonvolatile.py` (`0` violations), `verify_sdram_runtime_elf.py` (`PASS`), `OLYMPUS_MOCK=1 unittest` (`0` failures), `cargo test --workspace --quiet` (`0` failures).
  3. In the companion `SOC Fuzzer` workbench: `test_bridge_snapshot.py`, `test_epoch_b_diff.py`, `test_epoch_c_bench.py`, and `test_epoch_d_bench.py` pass; `run_epoch_d_bench.py --mock` + `analyze_epoch_d.py` succeed with zero DB patch export.
- **Live Pass Criteria** (deferred pending explicit user confirmation):
  1. `run_epoch_d_bench.py --live --i-confirm-live` completes all 4 suites with `crash_delta == 0` and `sio_err_delta == 0`.
  2. Suite 3 negative rejection test rejects all forbidden MMIO bases with `BRIDGE_STATUS_ERR_FORBIDDEN_ADDR`, and all allowlisted fuzz probes restore `mismatch_count == 0`.
  3. `analyze_epoch_d.py` + `merge_epoch_d_db.py --apply` + `fwtool.py export && fwtool.py check` pass with `0` failures.
  4. `verify_live_modes.py` passes across all 8 photo modes, SEQ, movie, and playback, then camera parks cleanly in `PLAY`.
