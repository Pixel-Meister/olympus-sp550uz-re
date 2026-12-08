# SOC Fuzzer: findings (2026-12-06)

Target: Olympus SP-550UZ `v1.104`, Sanyo EV1MSS11 / TruePic III (COACH-8P, ARM946E-S).
**Baseline**, **Epoch A** (static accelerator atlas & `firmware.db` merge), **Epoch B** (serialized read-only 5-state active-mode differential, temporal, and boundary probing), **Epoch C** (live core accelerator write harnesses, CP15 D-cache & `GP_DMA` fallback fixes, and `hw_test` DB merge), **Epoch D** (live M2M `MEDIA_1A -> ISP_11 -> DISP_18` bench, mystery block proofs, 38-reg bounded bitfield fuzzing, and `CTRL_F4` `YUV420` root-cause), and **Epoch E** (clean-room COACH-8P PRM, `coach_soc::m2m_scaler` HAL parity + `isp.rs:1907` UVC fix, and automated 10-check HIL regression suite) are **complete and live-verified**.

## Pipeline (all scripts in `scripts/`, outputs in `out/`)
| Stage | Script / Artifacts | Result |
|---|---|---|
| 1. Static MMIO extraction | `mmio_scan.py` | 1,018,824 ARM words swept; 6,453 resolved accesses; **1,382 distinct registers** (literal-pool + const-propagation) |
| 1b. Diff vs RE DB | `gap_report.py` | **196 registers** missing from `firmware.db` (`docs/gap_report.md`); 10 DB registers found only by other methods |
| 2. Boot emulation | `emu_boot.py` (Unicorn, ARM946 model, CP15 shim, MMIO trace, polling heuristic, timer-IRQ injection) | Cold boot from `0x40000000` runs; **1,139 distinct registers touched** in init order (`out/emu_mmio_trace.jsonl`); only 2 not seen statically, validating the static scan |
| 3. DB merge (static) | `db_update.py` | **197 registers added** to `mmio_registers` (`source=scan`, `confidence=inferred`) with `disasm` evidence rows; backup in `out/firmware.db.pre_socfuzzer.bak`; `fwtool check` passes |
| 4. Live plan & probe | `probe_plan.py`, `mmio_sweep_probe/`, `test_probe_emu.py` | Read-only 644 B `IRQ 0x04` probe (`0x41F9B6B4` -> `0x4060F80C`, self-disarming, tail-chains `0x4000F740`); passes 9/9 Unicorn safety/ABI checks; `324` aligned Tier A + `1,335` Tier U slots |
| 5. Live MMIO sweep (USB-PTP) | `run_mmio_sweep.py` | **1,659 / 1,659 live 32-bit reads succeeded** on `/dev/sg0` (`0` denied, `0` faults/timeouts, factory serial restored): **159 / 324** Tier A non-zero; **22 / 1,335** Tier U non-zero discoveries |
| 6. DB merge (live baseline) | `analyze_live_sweep.py` | **324** Tier A `hw_test` evidence rows + **22** new non-zero Tier U registers (`source=dynamic`, `confidence=verified`, `hw_test` evidence) merged into `firmware.db`; `fwtool check` passes (`failures=0`); full tables in `docs/live_sweep_report.md` |
| 7. Epoch A (`M-A1..M-A5`) | `docs/blocks/*.md`, `out/epoch_a_db_patches/*.json`, `merge_epoch_a_db.py` | **12 per-block specs** written (`SYS_CLK`, `ISP_1C`, `ISP_13`, `ISP_17`, `ISP_15`, `PERI_1F`, `MEDIA_1B`, `CTRL_F4`, `MEM_FILL`, `ISP_11`, `DMA_ISP_10`, `ISP_12`); `157` MMIO & `87` symbol updates, `247` evidence entries (`disasm`/`decompile`), `14` claims merged into `firmware.db` (`1,415` MMIO regs, `11,729` symbols, `2,574` evidence rows incl. `360` `hw_test`, `34` claims; backup `out/firmware.db.pre_epoch_a.bak`; `fwtool check` = `0` failures) |
| 8. Epoch B (`M-B1..M-B3`) | `bridge_mmio_snapshot.py`, `test_bridge_snapshot.py`, `analyze_epoch_b_diff.py`, `test_epoch_b_diff.py`, `out/epoch_b_snapshots/*.json` | `9/9` snapshot tests + `6/6` diff tests pass; **5 live states** captured serially (`idle_usb_ptp`, `standalone_idle_display`, `live_view`, `still_capture_develop`, `media1b_movie_audio`; `3,268` words/sample across `t0`/`t100`/`t550` + `+256 B` boundary slack, `0` crashes); reports in `docs/epoch_b_differential_report.md` & `docs/epoch_b_temporal_boundary_report.md` |
| 9. Epoch C (`M-C1..M-C4`) | `docs/EPOCH_C_SPEC.md`, `docs/blocks/GP_DMA.md`, `run_epoch_c_bench.py`, `analyze_epoch_c.py`, `merge_epoch_c_db.py`, `test_epoch_c_bench.py`, `docs/epoch_c_accelerator_report.md` | `3/3` Epoch C tests pass; live `BRIDGE_CMD_ACCEL_BENCH` (`0x16`) verified on `/dev/sp550uz_bridge` (`0` crashes, `0` new SIO errors): **`MEM_FILL` `7/7` exact (`291.95 MB/s` = `12.86x` CPU)** after CP15 D-cache invalidation fix, **`GP_DMA` `0/72` SDRAM-to-SDRAM** (peripheral-DREQ-paced -> eliminated `200k`-spin timeout in `isp.rs`), **`MEDIA_1B` `11/11` YUV422 HW encode+decode** (`Q=50..95`, `%32` boundary proof), **`DISP_18`/`ISP_19`/`ISP_11` `4/4` save-restore**; `11` `hw_test` rows merged (`firmware.db` `hw_test=371`, backup `out/firmware.db.pre_epoch_c.bak`, `fwtool.py check` = `0` failures) |
| 10. Epoch D (`M-D1..M-D4`) | `docs/EPOCH_D_SPEC.md`, `run_epoch_d_bench.py`, `analyze_epoch_d.py`, `merge_epoch_d_db.py`, `test_epoch_d_bench.py`, `docs/epoch_d_isp_fuzz_report.md` | `3/3` Epoch D tests pass; live `BRIDGE_CMD_ACCEL_BENCH` (`0x16`, sub-ops `5..8`) verified on `/dev/sp550uz_bridge` (`0` crashes, `0` SIO errors): **M2M YUV422 `4/4` (`3.50 ms` = `17.2x` CPU, `MAD=0`) & RAW12 `2/2`**, **`ISP_13`/`15`/`17`/`1C`** empirical bitmasks & `32/32` ADC mirror proof, **`38/38` fuzzed regs restored cleanly (`8/8` forbidden rejected)**, **`CTRL_F4=0x11` `YUV420` root-caused (`MEDIA_1B +0x030=0` completes `320x240`/`160x128`/`640x480` in HW; `+0x030=1` times out)**; `14` `hw_test` rows merged (`firmware.db` `evidence=2599`, `hw_test=385`, backup `out/firmware.db.pre_epoch_d.bak`, `fwtool.py check` = `0` failures); live regression `verify_live_modes.py` **PASS** |

## What was learned

### Baseline Static & USB-PTP Sweep
* Combining static extraction (`1,382`), Unicorn boot emulation (`+1`), and live USB-PTP probing (`+22` undocumented Tier U registers) brought `firmware.db` from `1,196` to **1,415 MMIO registers**.
* **Static scan discoveries (`197`)**: nearly all in **ISP_11** (`0xF0110000`, `649` regs total — contiguous write-only word arrays consistent with LUT/coefficient banks) and **ISP_19** (`0xF0190180..0x1AC`, 12 RW words), plus `DMA_ISP_10 +0x524` and `PERI_01_02 +0x00c/+0x010`.
* **USB-PTP live sweep (`1,659` reads, `0` faults)**: confirmed `SYS_CLK` live init state (`SYS_PLL_CTRL=0x00171011`, `SYS_CLK_DIV_SEL=0x00011802`, `SYS_CLK_BUS_DIV=0x00000303`, `SYS_CLK_GATE0=0x00011110`, `SYS_CLK_GATE1=0x11031131`) and discovered **22 undocumented non-zero Tier U registers** (`docs/live_sweep_report.md`) across `PERI_01_02` (`+0x020`), `MEM_FILL` (`+0x000/+0x010/+0x054/+0x084/+0x09C`), `DMA_ISP_10` (`+0x560/+0x564`), `ISP_11` (`+0x3FC`), `ISP_12` (`+0x0E0`), `ISP_15` (`+0x100/+0x108`), `ISP_17` (`+0x050/+0x068`), `DISP_18` (`+0x05C`), `MEDIA_1B` (`+0x080 = 0x004F2200`), and `ISP_1C` (`+0x6D4..+0x6E8`).
* **Instruction-level CPU fuzzing is not worth doing.** The core is a standard ARM946E-S, and CP15 usage is already decoded.

### Epoch A Highlights (`docs/blocks/`)
* **Clock Tree (`SYS_CLK.md`)**: Mapped all 17 `SYS_CLK` registers (`0xF000_0000..0x40`) and all 30 writers to `+0x10..+0x40`, including ref-counted module gates (`0x40008504`/`0x40008648`), `ISP_11` SRAM LUT gate (`0x402D0B7C`), and `MEDIA_1B`/`DISP_18` routing (`0x40009104`/`0x40009A34`).
* **Untouched Blocks (`ISP_1C.md`, `ISP_13.md`, `ISP_17.md`, `ISP_15.md`, `PERI_1F.md`)**: Traced stock accessors (`isp1c_init_regs`, `isp13_init_regs`, `isp17_init_regs`, `isp15_init_regs` + `irq26_handler_40102834`, `sys_read_peri_1f_status`) and tied them to the Tier U live discoveries (`ISP_1C +0x6D4..+0x6E8`, `ISP_17 +0x050/+0x068`, `ISP_15 +0x100/+0x108`, `PERI_1F` `0xF01F0008`).
* **Codec & `MEM_FILL` (`MEDIA_1B.md`, `CTRL_F4.md`, `MEM_FILL.md`)**: Traced `0x402BF670` (`mode8` decode + ROI crop vs. true hardware JPEG encode path `0x402E06F0`/`0x402E1A44`/`0x402E20D4`), `0x402D2D68`, `0x402DB954`, `0x402DBFCC`, and `0x402B5534`; documented `MEDIA_1B +0x080 = 0x004F2200` and corrected `MEM_FILL +0x020..+0x030` register semantics + the 5 Tier U arbiter slots.
* **ISP Pipeline Clustering (`ISP_11.md`, `DMA_ISP_10.md`, `ISP_12.md`)**: Clustered all 649 `ISP_11` registers into 17 pipeline sub-blocks (including `0xF300`/`0xF310` SRAM LUT windows and `+0x3FC`), `DMA_ISP_10` (71 regs across 7 clusters + `+0x560/+0x564`), and `ISP_12` (40 regs across 6 clusters + `+0x0E0`).

### Epoch B Highlights (`docs/epoch_b_differential_report.md`, `docs/epoch_b_temporal_boundary_report.md`)
* **Multi-state differential probing (`3,358` tracked slots across 5 states, `0` crashes)**:
  * **170** cross-state value diffs (`>= 2` distinct `ok` values) and **63** idle `0x00000000` -> active non-zero wake-ups.
  * **294** newly visible non-zero registers in standalone `firmware_sdram` states (previously `NOT_PROBED` in USB-PTP Tier B/unprobed `CTRL_F4`/`SENSOR_F5`).
  * **10** PTP-only non-zero registers (`PERI_01`, `PERI_02`, `MEM_FILL`, which return `ERR_FORBIDDEN_ADDR` under `firmware_sdram` bridge `is_safe_bridge_peek_range`), and `AUDIO_1A` remained unexercised by `firmware_sdram`.
* **Epoch B — Temporal & Boundary Probing (`t0 / t0+100ms / t0+550ms`, `+256 B` slack)**:
  * **45** temporal register mutations across the 4 standalone states (`1` in `standalone_idle_display`, `21` in `live_view`, `1` in `still_capture_develop`, `22` in `media1b_movie_audio`) plus **294** latched active-state configs (`t0 == t100 == t550`, changed vs. idle).
  * **9** new boundary discoveries beyond prior block extents: `ISP_15 +0x10C..+0x164` (`8` slots, including `+0x160/+0x164 = 0x03ED03ED` matching SAR ADC channel readbacks) and `ISP_17 +0x0C0 = 0x0FFF0000`.

### Epoch C Highlights (`docs/epoch_c_accelerator_report.md`, `docs/blocks/GP_DMA.md`)
* **CP15 Write-Through D-Cache Coherency Fix (`synthetic_isp.rs`)**: Epoch C `MEM_FILL` and `160x120` `MEDIA_1B` verification uncovered that `is_uncached_sdram_region1` skipped D-cache invalidation across `0x4040_0000..=0x417F_FFFF`, even though `Cp15Configuration::standalone_cached_sdram()` maps `0x4000_0000..=0x417F_FFFF` write-through D-cacheable (`bufferable = 0x00`). Updating `dcache_invalidate_range` to invalidate (`c7,c6,#0` for `>= 4 KiB`, `c7,c6,#1` MVA for `< 4 KiB`) across `0x4000_0000..=0x417F_FFFF` while keeping `dcache_clean_range` fast fixed all stale readbacks (`MEM_FILL` `7/7`, `MEDIA_1B` `11/11` `decode_ok=True`).
* **`MEM_FILL` (`0xF003_0000`) Burst DMA**: Verified `7/7` sizes (`16 B..1,048,560 B`) with `0` mismatches and intact guard words, peaking at **`291.95 MB/s`** (`12.86x` over `22.70 MB/s` CPU burst fill).
* **`GP_DMA` (`0xF00B_8000`) Peripheral-DREQ Proof**: `0/72` SDRAM-to-SDRAM matrix combinations (`ch ∈ {0,1}`, `gctl ∈ 0..5`, `mode ∈ {0x13,0x10}`, `cfg_flags ∈ {0x0600,0x0400,0x0000}`) completed (`cfg_after = 0x10000xxx`), confirming `GP_DMA` is strictly peripheral-DREQ-paced (`USB_DEV` FIFOs / OneNAND); removed the `200k`-spin timeout in `copy_sdram_gp_dma_or_cpu` (`services/isp.rs`).
* **`MEDIA_1B` (`0xF01B_0000`) + `CTRL_F4` (`0xF400_0000`) & `DISP_18`/`ISP_19`/`ISP_11`**: Verified `160x120..640x480` HW YUV422 encode+decode (`1.96–9.11 ms`, `0` luma MAD for `w % 32 == 0` at `Q >= 75`), `Q=50..95` size curve (`3621..5916 B`), `% 32 != 0` distortion (`176x120` `MAD=12.61`, `720x240` `MAD=5.15`), and `4/4` non-destructive `ISP_19`/`ISP_11` save-restore checks.

### Epoch D Highlights (`docs/epoch_d_isp_fuzz_report.md`, `docs/EPOCH_D_SPEC.md`)
* **Memory-to-Memory `MEDIA_1A -> ISP_11 -> DISP_18` (`sub_op = 5`, CCD rails OFF)**:
  * **YUV422 2D Scaler**: `4/4` modes passed (`320x240 1:1`, `320x240 -> 160x120`, `160x120 -> 320x240`, `640x480 -> 320x240`), completing `320x240` in **`3.50 ms`** (`43.90 MB/s`, **`17.2x`** over `60.20 ms` CPU NN scaler) with **`MAD = 0`** on `1:1` and both `2x` downscales (upscale `160x120 -> 320x240` measured `MAD = 0.61` due to polyphase interpolation vs CPU NN).
  * **12-bit Packed RAW M2M**: `2/2` passed (`320x240` in `3.48 ms` = `33.12 MB/s`, `640x240` in `6.20 ms` = `37.16 MB/s`, `guard_ok=True`, `0` timeouts).
  * **Quiescent Sensor Telemetry**: Confirmed `TG_EN == 0` (`+0x000 = 0x00700170`, `VD_HD = 0`) and `ISP_12 +0x0E4 = 1` while `LCD_LINE` (`+0x55C`) ticks cleanly (`0x00F803F5 -> 0x00110162`).
* **Mystery Block Isolation & Bounded Bitfield Fuzzing (`sub_op = 6, 7`, `8/8` forbidden rejected, `38/38` restored, `0` anomalies)**:
  * **`ISP_13` (`0xF013_0000`)**: Empirically mapped exact writable masks across Bank 0/1/tail (`+0x000/+0x050 = 0x1FFF`, `+0x004/+0x054 = 0x0FFF0FFF`, `+0x00C/+0x05C = 0x07FF07FF`, `+0x014/+0x064 = 0x1FFF1FFF` around `0x01000100`, `+0x018 = 0xFFFFFFFF`, `+0x098 = 0xFF`).
  * **`ISP_15` (`0xF015_0000`)**: Read-only `32x @ 100 us` sampling proved `32/32` exact correlation between `+0x160/+0x164` and SAR ADC `+0x0B0/+0x0B4` (`0x03690369`), while `+0x108 = 0x0EA51675` stayed constant (`span = 0`).
  * **`ISP_17` (`0xF017_0000`) & `ISP_1C` (`0xF01C_0000`)**: Proved `ISP_17 +0x050/+0x068/+0x080/+0x098/+0x0C0` (`0x0FFF0000`) and `ISP_1C +0x6D4..+0x6E8` (`0x1FFF, 0x0FFF, 0x047E, 0x0FFF, 0x0080, 0x0002`) are strictly read-only (`RW = 0`, `RAO/WI` = reset default), while `ISP_17 +0x000/+0x004/+0x038` and `ISP_1C +0x000/+0x600` are writable and restore cleanly. Also measured `ISP_11` WB (`0x07FF07FF`), CSC (`0x1FF` signed 9-bit), `+0x3FC = 0x1`, `ISP_12 +0x0E0 = 0x11`, and `MEDIA_1B +0x01C/+0x038` (`0x1 RW`), `+0x04C` (`0x1 RAO/WI`).
* **`CTRL_F4 = 0x11` (`YUV420`) Hardware Encode Root Cause (`sub_op = 8`)**:
  * **Root cause proved**: Setting `MEDIA_1B +0x030 = 1` during encode (`v1`, `v3`) unconditionally stalls `MEDIA_1B` at the `120 ms` timeout (`+0x090=0, +0x0A0=0, +0x0B0=1, +0x080=0x003C6700`). Keeping **`MEDIA_1B +0x030 = 0`** (`v0`, `v2`, `v4`, matching ROM `0x402E1A44`) allows `CTRL_F4 = 0x11` to complete in hardware (`+0x090=1, +0x0A0=1, +0x0B0=0`) across `320x240` (`4,229 B`), `160x128` (`3,087 B`), and `640x480` (`7,986 B`). Note `mode8` decode still returned `False` when fed 4:2:2-packed YVYU under `SOF0=0x22`, which remains open if planar/repacked 4:2:0 input is needed later.

## Live probe implementation notes
* **USB-PTP sweep probe (`mmio_sweep_probe/`)**: Self-contained `no_std` crate (`out/mmio_sweep_probe.bin`, 644 B, staged at `0x4060F80C`, padded to 8 KiB for D-cache eviction safety). Hooks `IRQ 0x04` (`0x41F9B6B4` -> `0x4060F80C`), self-disarms back to `0x4000F740` *before* reading MMIO, preserves `r0-r12, lr, SP, APSR_nzcvq`, writes `SERIAL+12=0` first, and enforces embedded `DENY`/`ALLOW` tables.
* **Standalone bridge snapshot (`scripts/bridge_mmio_snapshot.py`)**: Uses chunked `peek_u32` over High-Speed USB (`07B4:5510`, `/dev/sp550uz_bridge`) with `SingleOwnerDeviceLock` and explicit `--live --i-confirm-live` gating, pausing `>400 ms` before `t550` so `bridge_busy` clears cleanly.

## Known Regressions & Open Follow-Ups (Post-Epoch D)
1. **Cold-boot-into-`PLAY` UVC `AnimatedBars` latch (`olympus_rust_firmware`) — RESOLVED in Epoch E**: Removed the `(!cam_ready || ...)` gate at `services/isp.rs:1907`; live-verified in `M-E4` via `verify_live_modes.py` started directly with `from_playback=True` (`0.0%` stripe / `0.0%` purple, `0` manual warmup, `30.5 fps`). See `olympus_rust_firmware/docs/HANDOFF.md` (Quirk 14).
2. **`CTRL_F4 = 0x11` (`YUV420`) `mode8` decode mismatch**: Keeping `MEDIA_1B +0x030 = 0` resolves the `120 ms` HW encode timeout (`320x240`, `160x128`, `640x480` complete cleanly), but `media1b_decode_jpeg_hw` (`mode8`) still returned `decode_ok=False` on `SOF0 = 0x22` output generated from 4:2:2-packed YVYU input. Needs bitstream inspection and planar/4:2:0 input packing tests before enabling `YUV420` in production `synthetic_isp.rs`.
3. **12-bit RAW M2M `DISP_18_RAW_STRIDE` field interleaving**: `MEDIA_1A -> DISP_18` RAW12 M2M (`route 0x0002_0002`) finishes cleanly in hardware (`3.48 ms` `320x240`, `guard_ok=True`, `0` timeouts), but copying `0x402d2908`'s `DISP_18_RAW_STRIDE = stride_words << 1` interleaves dual fields (`120/28800` linear word matches = line 0). Testing non-interleaved `stride_words` or per-field comparison remains open in `services/epoch_d_bench.rs`.
4. **Hardware scaling offload opportunity**: Wire silicon-proven `MEDIA_1A -> ISP_11 -> DISP_18` (`0x0101_0010`, `17.2x` CPU, `MAD=0`) into `olympus_rust_firmware` (`services/isp.rs`, `services/storage.rs`, `services/still_capture.rs`) for UVC/LCD downscaling, playback zoom/thumbnails, and panorama strips.

## Epoch E (`M-E1..M-E4` — COMPLETE & LIVE-VERIFIED)
* **Generated PRM & PAC Audit (`M-E1`):** Deterministic clean-room COACH-8P Programmer's Reference Manual ([`docs/COACH8P_PRM.md`](../COACH8P_PRM.md), `252,401 B`, `1,415` registers) + Rust `coach-pac` parity audit (`out/epoch_e_prm/pac_parity.json`, `242/254` matched, `122` `hw_test`-backed) via `scripts/generate_coach8p_prm.py --check`.
* **Rust HAL Parity & UVC Fix (`M-E2`):** Promoted `MEDIA_1A -> ISP_11 -> DISP_18` YUV422 2D polyphase scaler into `coach_soc::m2m_scaler` (extending `epoch_d_bench.rs` Mode 0 to `720px` width) and removed the `isp.rs:1907` `(!cam_ready || ...)` gate (`firmware_sdram.bin` = `382,800 B`, `crc32=0xF1225590`).
* **Automated HIL Accelerator Suite (`M-E3` & `M-E4` LIVE-VERIFIED):** `scripts/run_epoch_e_hil_suite.py` (in companion `SOC Fuzzer`) (`--live --i-confirm-live`) passed **`10/10` checks** on `/dev/sp550uz_bridge` (`crash_delta=0`, `sio_err_delta=0`, `media1b_timeout_delta=0`, `docs/epoch_e_hil_report.md`):
  * `MEM_FILL`: `64 KiB` (`13.61x`), `256 KiB` (`12.74x`), `0` mismatches.
  * `MEDIA_1B` YUV422 (`320x240 Q=85`): `4,927 B`, `3.44 ms`, `decode_ok=True`, `MAD=0.00`.
  * `M2M 2D Scaler` (`coach_soc::m2m_scaler`): `320x240 1:1` (`3.50 ms`, `17.21x`, `MAD=0.0`), `320x240->160x120` (`3.48 ms`, `4.43x`, `MAD=0.0`), and **`720x240 -> 320x240` (`6.26 ms`, `10.92x` vs `68.31 ms` CPU, `MAD=0.0`)**.
  * Quiescent `DMA_ISP_10`/`ISP_12` telemetry, `ISP_15` `32/32` ADC mirror, `4/4` forbidden fuzz guards, and `CTRL_F4 = 0x11` `YUV420` (`+0x030=0`, `4,229 B`, `1.77 ms`) all passed.
  * Followed directly from `PLAY` (`from_playback=True`, zero manual UVC warmup) by `verify_live_modes.py` -> **PASS** (`0.0%` stripe / `0.0%` purple across all 8 photo modes, `seq`, `movie`, `.JPG`/`.AVI` playback, `30.5 fps`, `0` crashes).

## Reproduce & Verify
* Offline baseline pipeline: `scripts/run_all.sh`
* USB-PTP probe build + Unicorn safety check:
  `cd mmio_sweep_probe && cargo build --release --target armv5te-none-eabi -Z build-std=core,compiler_builtins` -> `llvm-objcopy -O binary` -> `.venv/bin/python scripts/test_probe_emu.py`
* Epoch A DB merge dry-run & `fwtool` check:
  `.venv/bin/python scripts/merge_epoch_a_db.py --dry-run` && `(cd "$OLYMPUS_RE_DIR" && python3 tools/fwtool.py check)`
* Epoch B offline test suites & deterministic diff regen:
  `.venv/bin/python -m unittest scripts/test_bridge_snapshot.py scripts/test_epoch_b_diff.py`
  `.venv/bin/python scripts/analyze_epoch_b_diff.py`
* Epoch C offline test suite, report regen & DB merge check:
  `.venv/bin/python -m unittest scripts/test_epoch_c_bench.py`
  `.venv/bin/python scripts/analyze_epoch_c.py` && `(cd "$OLYMPUS_RE_DIR" && python3 tools/fwtool.py check)`
* Epoch D offline test suite, report regen & DB merge check:
  `.venv/bin/python -m unittest scripts/test_epoch_d_bench.py`
  `.venv/bin/python scripts/analyze_epoch_d.py` && `(cd "$OLYMPUS_RE_DIR" && python3 tools/fwtool.py check)`
* Epoch E PRM check, mock HIL suite & offline test suite:
  `.venv/bin/python scripts/generate_coach8p_prm.py --check`
  `.venv/bin/python scripts/run_epoch_e_hil_suite.py --mock`
  `.venv/bin/python -m unittest scripts/test_epoch_e_hil.py`
