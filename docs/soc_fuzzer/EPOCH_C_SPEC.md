# Epoch C Specification (`M-C1`) — Core Accelerator Write Harnesses & CPU-Fallback Elimination

Target: Olympus SP-550UZ `v1.104` (Zoran COACH-8P / TruePic III, ARM946E-S)  
Primary Workspace: `SOC Fuzzer` (companion workbench)  
Firmware Workspace: `olympus-sp550uz-re_rust_firmware`  
RE Knowledge Base: `firmware.db` (`tools/fwtool.py`)

---

## 1. Scope & Safety Preconditions

1. **Zero Non-Volatile Writes**: Never write OneNAND (`0xC04C_0000`), EEPROM, PTP `UpdateInitiate` (`0x9123`), or `CARD_HOST` write/erase opcodes.
2. **Volatile SDRAM Only & Single-Owner Hardware**: All live tests execute out of volatile SDRAM via `BRIDGE_CMD_ACCEL_BENCH` (`0x16`) over `/dev/sp550uz_bridge` under `SingleOwnerDeviceLock` and explicit `--live --i-confirm-live` gating.
3. **Parked / Non-Liveview Precondition**: Live execution parks the camera in `Playback` (`PLAY`) so the lens is retracted and `hw_isp30` continuous liveview DMA is inactive. Firmware explicitly refuses `BRIDGE_CMD_ACCEL_BENCH` with `BRIDGE_STATUS_ERR_NOT_READY` (`0x05`) if `is_liveview_hw_isp30_active()` is true, and cancels any pending async UVC `MEDIA_1B` job before running codec benchmarks.
4. **No Mock Data in RE Database**: `analyze_epoch_c.py` and `merge_epoch_c_db.py` refuse to generate or commit `hw_test` patches unless input `mode == "live"`.

---

## 2. Disjoint Volatile SDRAM Scratch Arena (`memory_arena.rs`)

Allocated strictly inside `RAW_CAPTURE` (`0x40C0_0000..=0x417F_FFFF`), disjoint from code/stack (`0x4060_F80C..0x406F_FFFF`), IRQ stack/crash ring/OSD scratch (`0x4070_0000..0x407F_FFFF`), `YUV_FRAME` (`0x4080_0000..0x409F_FFFF`), `JPEG_OUTPUT` (`0x40A0_0000..0x40BF_FFFF`), liveview `fast-3h` RAW ping-pong (`0x40C0_0000..0x40DF_FFFF`), liveview Plane 0 ring (`0x4168_0000..0x417F_FFFF`), `CAMERA_ROLL` (`0x4180_0000..0x41EF_FFFF`), `OSD_FB` (`0x41F0_0000..0x41F7_FFFF`), and Blackboard (`0x41F8_0000..0x41FF_FFFF`):

| Partition | Address Range | Size | Role |
|---|---|---|---|
| `ACCEL_BENCH_SRC_BASE` | `0x40E0_0000 ..= 0x40EF_FFFF` | `1 MiB` (`0x0010_0000`) | Source pattern / YUV input + sentinel guard words |
| `ACCEL_BENCH_DST_BASE` | `0x40F0_0000 ..= 0x40FF_FFFF` | `1 MiB` (`0x0010_0000`) | DMA fill / copy / JPEG encode output + sentinel guard words |
| `ACCEL_BENCH_DEC_BASE` | `0x4100_0000 ..= 0x410F_FFFF` | `1 MiB` (`0x0010_0000`) | `mode8` hardware JPEG decode round-trip destination |

---

## 3. Four Accelerator Characterization Suites

### Suite 1 — `MEM_FILL` (`0xF003_0000`, `sub_op = 1`)
- **MMIO Scope**: Writes ONLY burst fill operational registers (`+0x020` `DST_WORD_ADDR`, `+0x024` `BURST_COUNT`, `+0x028` `BURST_LEN`, `+0x02C` `TRIGGER`, `+0x030` `PATTERN`) and polls `+0x080` (`MEM_FILL_STATUS == 1`). NEVER writes arbiter configuration registers (`+0x000..+0x018`, `+0x040..+0x078`).
- **Sweep**: `word_count ∈ [4, 128, 1024, 10800, 16384, 86400, 262140]` (`16 B .. ~1 MiB`, covering remainder-only, mid-bursts, and `256 K`-word super-chunk decomposition) with `2` guard words (`0xCAFE_BEEF` / `0xDEAD_C0DE`) before and after destination span in `ACCEL_BENCH_DST_BASE`.
- **Metrics**: Timer 4 ticks (`18 ticks/µs`) for `mem_fill_sdram_words` vs. CPU 8-word burst fill, verified word mismatch count (`0` required), guard integrity (`1` required), and readback of the 7 arbiter/status registers (`+0x000, +0x010, +0x020, +0x054, +0x080, +0x084, +0x09C`) before and after fill.

### Suite 2 — `GP_DMA` (`0xF00B_8000`, `sub_op = 2`)
- **USB Coexistence**: Calls `usb.abort_usb_gpdma_ep2()` and `usb.reset_uvc_dma_binding()` before starting, and unconditionally calls `gp_dma.bind_usb_fifos()` on exit so UVC EP2 DMA rebinds cleanly.
- **Empirical Matrix**: Probes `GpDmaChannel::Ch0` and `Ch1` across `global_ctrl ∈ [0, 1, 2, 3, 4, 5]`, `mode_reg ∈ [0x13, 0x10]`, and `cfg_flags ∈ [0x0600, 0x0400, 0x0000]` on `4096 B` SDRAM-to-SDRAM transfers (plus `65024 B` when any configuration succeeds) with a strict `50_000`-iteration (~`3 ms`) timeout and `abort_channel()` recovery.
- **Purpose**: Empirically resolve why `copy_sdram_gp_dma_or_cpu` (`cfg=0xFE000601, gctl=0`) timed out on hardware while `USB_DEV` EP2 `GP_DMA` (`gctl=5`) succeeded, and compare throughput against CPU 8-word burst copy.

### Suite 3 — `MEDIA_1B` (`0xF01B_0000`) + `CTRL_F4` (`0xF400_0000`, `sub_op = 3`)
- **Parameters**: `param0 = (width << 16) | height`, `param1 = (flags << 8) | quality`, where `flags` bits are `bit 0 = yuv420` (`CTRL_F4 = 0x11`, `MEDIA_1B +0x030 = 1`), `bit 1 = allow_mod16_width`, `bit 2 = roundtrip_decode` (`CTRL_F4 = 8` `mode8`).
- **Sweep**:
  1. YUV422 `Q=80` + round-trip decode: `160x120`, `320x240`, `640x240`, `640x480`.
  2. `% 32 != 0` width boundary probe (`allow_mod16=1`): `176x120`, `720x240`.
  3. Quality scaling (`320x240` YUV422 + round-trip decode): `Q ∈ [50, 75, 80, 90, 95]`.
  4. Chroma subsampling (`320x240` YUV420 + round-trip decode).
- **Metrics**: Encode Timer 4 ticks, `used_hw_media1b`, `hw_irq20_fired`, `hw_r0a0_done`, `hw_raw_len`, `MEDIA_1B +0x080` (`CH1_PTR_STATUS`) before/after delta, JFIF `SOI`/`EOI` & CRC32, and `mode8` decode status (`CTRL_F4 +0x40`), decode ticks, and luma MAD (`mismatch_count = mad_x100`).

### Suite 4 — `DISP_18` (`0xF018_0000`) + `ISP_19` (`0xF019_0000`) + `ISP_11` Scaler (`sub_op = 4`)
- **Test Cases** (all save exact original MMIO/SDRAM state and restore before returning):
  - `case 0`: Non-destructive readback of `ISP19_R000`, `ISP19_R010`, `ISP19_OSD1_BASE`, `ISP19_OSD2_BASE`, `DISP18_R0D0`, `DISP18_R0E0`, `ISP11_R400`.
  - `case 1`: Multi-plane OSD2 (`0xF019_00B0` / `OSD_PLANE2_BASE`) + `ISP19_R000` toggle + commit (`0xF019_0028 = 1`) readback & restore.
  - `case 2`: Plane 0 H/V flip (`0xF019_0010` ^= `0x11`) + commit readback & restore.
  - `case 3`: `ISP_11` scaler (`0xF011_0400..=0xF011_042C`) programming for `720x240 -> 320x240` readback & restore.

---

## 4. Bridge Wire Protocol (`BRIDGE_CMD_ACCEL_BENCH = 0x16`)

- **Request (20 B `"OLY7"`)**: `cmd = 0x16`, `flags = sub_op (1..=4)`, `arg0 = param0`, `arg1 = param1`.
- **Response (`BridgeAccelBenchReport`, `WIRE_LEN = 64` bytes, `16 × u32` LE)**:
  - `[0]` `sub_op_flags` (`[7:0]=sub_op`, `[15:8]=ok_mask`, `[31:16]=detail`)
  - `[1]` `bytes_processed`
  - `[2]` `hw_ticks` (`Timer 4 @ 18 ticks/µs`)
  - `[3]` `cpu_ticks` (`Timer 4 @ 18 ticks/µs`)
  - `[4]` `mismatch_count` (or `mad_x100` for `MEDIA_1B` round-trip)
  - `[5]` `crc32`
  - `[6..16]` `extra[0..10]` (suite-specific hardware register/status readbacks)
- **Peek Allowlist Update (`is_safe_bridge_peek_range`)**: Permits read-only `BRIDGE_CMD_PEEK_U32` over `0xF003_0000..=0xF003_00FF` (`MEM_FILL`) and `0xF00B_8000..=0xF00B_80FF` (`GP_DMA`), keeping `0xF001_0000..0xF002_FFFF`, `0xF00B_0000` (`USB_BUS`), `0xF700_0000`, and `0xC04C_0000` forbidden.

---

## 5. Offline & Live Pass/Fail Criteria

- **Offline Pass Criteria**:
  1. `firmware_sdram.bin` builds cleanly (`0` warnings, ELF `< 50%` of `960 KiB` arena).
  2. `audit_safety_nonvolatile.py` (`0` violations), `verify_sdram_runtime_elf.py` (`PASS`), `OLYMPUS_MOCK=1 unittest` (`0` failures), `cargo test --workspace --quiet` (`0` failures).
  3. In the companion `SOC Fuzzer` workbench: `test_bridge_snapshot.py`, `test_epoch_b_diff.py`, and `test_epoch_c_bench.py` pass; `run_epoch_c_bench.py --mock` + `analyze_epoch_c.py` succeed with `[MOCK]` banner and zero DB patch emission.
- **Live Pass Criteria** (deferred pending explicit user confirmation):
  1. `run_epoch_c_bench.py --live --i-confirm-live` completes all 4 suites with `crash_ring_count == 0` and `sio_err_count == 0`.
  2. All `MEM_FILL` sizes match `0` word errors and `guard_ok == 1`; `GP_DMA` matrix cleanly diagnoses memory-burst behavior without hanging USB; `MEDIA_1B` produces valid HW-encoded JPEGs across Q-factors and cleanly passes `mode8` round-trips; `DISP_18`/`ISP_19` restores identical MMIO state.
  3. `merge_epoch_c_db.py` + `fwtool.py check` pass with `0` failures.
