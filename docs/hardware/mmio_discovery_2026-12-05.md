# SoC MMIO Discovery & Hardware Characterization Log (2026-12-05 .. 2026-12-07)

Summary of the offline static, Unicorn-emulated, USB-PTP live read-only, and standalone volatile-SDRAM accelerator characterization campaign conducted in the companion `SOC Fuzzer` workbench and merged into [`firmware.db`](../../firmware.db) / [`db/`](../../db).

## Campaign Phases (Baseline + Epochs A–E)

1. **Offline Static & Boot Emulation Baseline (`2026-12-05`)**
   - Swept `1,018,824` ARM words in `sp550uz_v1.1_section1_code.bin` via literal-pool and constant-propagation analysis: **`1,382` distinct MMIO registers** resolved across `6,453` accesses (`+1` additional register observed during Unicorn ARM946E-S cold-boot emulation, which touched `1,139` registers in init order).
   - Added `197` previously uncataloged registers (`source=scan`, `confidence=inferred`, `disasm` evidence) — predominantly `ISP_11` write-only LUT/coefficient banks and `ISP_19 +0x180..+0x1AC`.
   - Detailed methodology & reports: [`docs/soc_fuzzer/FINDINGS.md`](../soc_fuzzer/FINDINGS.md), [`docs/soc_fuzzer/gap_report.md`](../soc_fuzzer/gap_report.md), [`docs/soc_fuzzer/probe_plan_stats.md`](../soc_fuzzer/probe_plan_stats.md).

2. **Live Read-Only USB-PTP Sweep (`IRQ 0x04` Hook, `v1.104` `/dev/sg0`)**
   - Executed a self-disarming, read-only 644 B `IRQ 0x04` probe (`0x41F9B6B4` -> `0x4060F80C`, tail-chaining `0x4000F740`): **`1,659 / 1,659` 32-bit reads succeeded** with `0` faults/timeouts and factory serial preserved (`324` Tier A stock-read registers: `159` non-zero; `1,335` Tier U unreferenced slots inside known extents: `22` non-zero discoveries).
   - Added `324` `hw_test` evidence rows for Tier A and inserted the **`22` newly discovered non-zero Tier U registers** (`source=dynamic`, `confidence=verified`, `hw_test` evidence) across `PERI_01_02`, `MEM_FILL`, `DMA_ISP_10`, `ISP_11`, `ISP_12`, `ISP_15`, `ISP_17`, `DISP_18`, `MEDIA_1B`, and `ISP_1C`, bringing `firmware.db` to **`1,415` total MMIO registers**.
   - Full readback tables: [`docs/soc_fuzzer/live_sweep_report.md`](../soc_fuzzer/live_sweep_report.md).

3. **Epoch A — Static Accelerator Atlas (`2026-12-06`)**
   - Authored **12 per-block specification documents** under [`docs/blocks/`](../blocks) (`SYS_CLK`, `ISP_1C`, `ISP_13`, `ISP_17`, `ISP_15`, `PERI_1F`, `MEDIA_1B`, `CTRL_F4`, `MEM_FILL`, `ISP_11`, `DMA_ISP_10`, `ISP_12`).
   - Merged `157` MMIO updates, `87` symbol updates, `247` `disasm`/`decompile` evidence entries, and `14` claims (`#21..#34`) into `firmware.db`.

4. **Epoch B — 5-State Active-Mode Differential, Temporal & Boundary Probing (`2026-12-06`)**
   - Captured 5 serialized read-only camera states (`idle_usb_ptp`, `standalone_idle_display`, `live_view`, `still_capture_develop`, `media1b_movie_audio`) over the high-speed USB debug bridge (`07B4:5510`, `3,268` words/sample across `t0`, `t0+100ms`, `t0+550ms` + `+256 B` boundary slack, `0` crashes).
   - Analyzed `3,358` tracked slots across [`docs/soc_fuzzer/epoch_b_differential_report.md`](../soc_fuzzer/epoch_b_differential_report.md) (`170` cross-state diffs, `63` `0 -> nz` wake-ups, `294` newly visible non-zero registers) and [`docs/soc_fuzzer/epoch_b_temporal_boundary_report.md`](../soc_fuzzer/epoch_b_temporal_boundary_report.md) (`45` temporal mutations, `9` boundary discoveries in `ISP_15 +0x10C..+0x164` and `ISP_17 +0x0C0`).

5. **Epoch C — Live Core Accelerator Write Harnesses (`2026-12-06`)**
   - **`MEM_FILL` (`0xF003_0000`) Burst DMA**: Verified `7/7` buffer sizes (`16 B..1,048,560 B`) with `0` mismatches, peaking at **`291.95 MB/s`** (`12.86x` CPU burst fill), after uncovering and fixing a CP15 write-through D-cache coherency bug (`0x4000_0000..=0x417F_FFFF` requires `c7` D-cache invalidation before CPU reads after DMA writes).
   - **`GP_DMA` (`0xF00B_8000`)**: Exhaustive `0/72` SDRAM-to-SDRAM matrix proved `GP_DMA` is strictly peripheral-DREQ-paced (`USB_DEV` FIFOs / OneNAND; see [`docs/blocks/GP_DMA.md`](../blocks/GP_DMA.md)).
   - **`MEDIA_1B` (`0xF01B_0000`) + `CTRL_F4` (`0xF400_0000`)**: Verified `11/11` YUV422 hardware JPEG encode+decode (`Q=50..95`, `MAD = 0` for `w % 32 == 0` at `Q >= 75`) plus `4/4` non-destructive `DISP_18`/`ISP_19`/`ISP_11` save-restore checks (`11` `hw_test` evidence rows merged).
   - Details: [`docs/soc_fuzzer/EPOCH_C_SPEC.md`](../soc_fuzzer/EPOCH_C_SPEC.md), [`docs/soc_fuzzer/epoch_c_accelerator_report.md`](../soc_fuzzer/epoch_c_accelerator_report.md).

6. **Epoch D — M2M ISP Pipeline, Mystery Blocks & Bounded Bitfield Fuzzing (`2026-12-07`)**
   - **M2M `MEDIA_1A -> ISP_11 -> DISP_18` (`0x0101_0010`, CCD rails OFF)**: Verified `4/4` YUV422 2D polyphase scaler modes (`320x240` in **`3.50 ms` = `17.2x` CPU**, `MAD = 0` on `1:1` and `2x` downscales) and `2/2` 12-bit packed RAW M2M transfers (`3.48 ms` `320x240`, `6.20 ms` `640x240`).
   - **Mystery Blocks & Bounded Fuzzing**: Empirically mapped `ISP_13` Bank 0/1 writable masks, proved `32/32` correlation between `ISP_15 +0x160/+0x164` and SAR ADC `+0x0B0/+0x0B4`, proved `ISP_17 +0x050..+0x0C0` and `ISP_1C +0x6D4..+0x6E8` are strictly read-only (`RAO/WI`), and cleanly restored `38/38` fuzzed registers (`8/8` forbidden guards rejected).
   - **`CTRL_F4 = 0x11` (`YUV420`) Root Cause**: Proved `MEDIA_1B +0x030 = 1` stalls encode (`120 ms` timeout), whereas `MEDIA_1B +0x030 = 0` completes `320x240`, `160x128`, and `640x480` in hardware (`14` `hw_test` rows merged; total `2,599` evidence rows including `385` `hw_test`).
   - Details: [`docs/soc_fuzzer/EPOCH_D_SPEC.md`](../soc_fuzzer/EPOCH_D_SPEC.md), [`docs/soc_fuzzer/epoch_d_isp_fuzz_report.md`](../soc_fuzzer/epoch_d_isp_fuzz_report.md).

7. **Epoch E — Clean-Room COACH-8P PRM & Automated HIL Suite (`2026-12-07`)**
   - Synthesized the deterministic Programmer's Reference Manual ([`docs/COACH8P_PRM.md`](../COACH8P_PRM.md), `1,415` registers, `242/254` `coach-pac` parity), promoted `MEDIA_1A -> ISP_11 -> DISP_18` into `coach_soc::m2m_scaler` (verified up to `720x240 -> 320x240` at `10.92x` CPU, `MAD = 0`), and passed **`10/10` automated HIL checks** with zero crashes or SIO errors.
   - Details: [`docs/soc_fuzzer/EPOCH_E_SPEC.md`](../soc_fuzzer/EPOCH_E_SPEC.md), [`docs/soc_fuzzer/epoch_e_hil_report.md`](../soc_fuzzer/epoch_e_hil_report.md).
