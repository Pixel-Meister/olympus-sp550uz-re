# ISP_12 — Frontend Pre-ISP, OB Clamp, AE/AF Window & 3A Ping-Pong DMA Statistics Engine (`0xF012_0000..0xF012_00FC`)

- **Base Address**: `0xF012_0000`
- **Mapped Window**: `+0x000..+0x0FC` (`40` mapped MMIO registers in `firmware.db`, `86` accessor functions, `0` orphan xrefs)
- **Live Sweep Summary (`docs/live_sweep_report.md`, stock USB PTP idle)**:
  - Tier A non-zero: `5 / 20` (`+0x0C0 = 0x007BBE00`, `+0x0D0 = 0x007BC000`, `+0x0E4 = 0x00000001`, `+0x0F4 = 0x007BBE00`, `+0x0FC = 0x007BC000`)
  - Tier U non-zero: `1 / 41` (`+0x0E0 = 0x00000011`)
- **Hardware Role**: Frontend pre-ISP statistics & Optical Black (OB) clamp block sitting directly between the sensor input / `DMA_ISP_10` timing and `ISP_11` main pipeline. Boot-initialized (`34` registers) by `isp12_init_regs` (`0x4000D204`), which notably omits `+0x0E0`, `+0x0E8`, and `+0x0F0..+0x0FC`. Coupled to `ISP_11` (`+0x3B4`, `+0x3B8`, `+0x43C` via `0x402CB2FC`, `0x402CB324`, `0x402CB310`) during mode switches (`0x402C9C0C`, `0x402C9DA8`, `0x402C9F44`, `0x402CA0E4`).

---

## Register Cluster Summary (`Sum = 40 registers`)

| # | Cluster Name | Offset Range | Regs | Primary Accessor Functions | Live PTP Readbacks |
|---|---|---|---:|---|---|
| 1 | Frontend Timing, Mode & Bitfield Control | `+0x000..+0x030` | 11 | `0x4000D204`, `0x402C9C0C..0x402CA0E4`, `0x402CA258`, `0x402CA2C4`, `0x402CA884..0x402CAEBC` | All `0` |
| 2 | AE / Metering Window Arrays A & B (WO) | `+0x040..+0x064` | 10 | `0x402CA324`, `0x402CA5C4`, `0x402CA5EC`, `0x402CA668` | All `0` (WO) |
| 3 | Histogram / Window Gain & Threshold Config | `+0x090..+0x098` | 3 | `0x4000D204`, `0x402CAE08..0x402CAEB0` | All `0` |
| 4 | Optical Black (OB) Clamp & AF/Stats Config | `+0x0B0..+0x0B8` | 3 | `0x4007971C`, `0x402CAEE8`, `0x402CAF28`, `0x402CAF6C` | All `0` |
| 5 | 3A Ping/Pong SDRAM DMA Channels 0 & 1 | `+0x0C0..+0x0DC` | 6 | `0x402CA7EC`, `0x402CA808`, `0x402CAF98..0x402CB11C` | `+0x0C0 = 0x007BBE00`, `+0x0D0 = 0x007BC000` |
| 6 | Capture Gate, Trigger & Live DMA Status (incl. `Tier U` `+0x0E0`) | `+0x0E0..+0x0FC` | 7 | `0x402CA258`, `0x402CA85C`, `0x402CA874`, `0x402CB16C..0x402CB2CC` | `+0x0E0 = 0x00000011`, `+0x0E4 = 0x00000001`, `+0x0F4 = 0x007BBE00`, `+0x0FC = 0x007BC000` |
| **Total** | | **`+0x000..+0x0FC`** | **40** | **86 unique accessor functions** | **`5` Tier A + `1` Tier U non-zero** |

`11 + 10 + 3 + 3 + 6 + 7 = 40 registers.`

---

## Clock & Capture Gate Functions (`0x402CA258`, `0x402CA2C4`, `0x402C9C0C..0x402CA0E4`)

All four mode configurators (`0x402C9C0C`, `0x402C9DA8`, `0x402C9F44`, `0x402CA0E4`) and both gate functions bracket `ISP_12` configuration inside a `SYS_CLK 0xF000_0020[8]` clock-gate pulse (saving prior bit 8, clearing bit 8 during register updates, and restoring bit 8 on exit) and sync companion `ISP_11` registers (`+0x3B4`, `+0x43C`, `+0x3B8`):
- **`isp12_set_capture_gate` (`0x402CA258`)** — called by `sensor_power_on_sequence` and `capture_still_exposure_readout`:
  - Saves `0xF000_0020[8]` and clears bit `8`.
  - If `param == 1` (enable capture/stats): sets `+0x008[0] = 1` via `0x402CA9BC` and clears `+0x0E4[0] = 0` via `0x402CB184`.
  - If `param == 0` (idle/quiesce): clears `+0x008[0] = 0` via `0x402CA9BC` and **sets `+0x0E4[0] = 1`** via `0x402CB184`.
  - Restores `0xF000_0020[8]`. This directly explains why live PTP idle reads **`+0x0E4 = 0x00000001`**.
- **`isp12_set_frontend_clocks` (`0x402CA2C4`)** — called by `sensor_power_down_teardown`:
  - Under `0xF000_0020[8]` clear/restore, sets/clears `+0x000[0]` (via `0x402CA884`) and `+0x008[0]` (via `0x402CA9BC`) to tear down frontend clocks cleanly.

---

## Detailed Cluster Breakdown

### Cluster 1: Frontend Timing, Mode & Bitfield Control (`+0x000..+0x030`, 11 registers)
Mapped offsets: `+0x000..+0x024` (10 contiguous regs) and `+0x030` (1 reg).
- **`+0x000`**: Master frontend clock/enable bitfields `[0]` (`0x402CA884`), `[8]` (`0x402CA8CC`), `[22:20]`, `[24]`, `[28]`.
- **`+0x004`**: Input channel/format mux bitfields `[2:0]`, `[6:4]`, `[30:28]`.
- **`+0x008`**: Capture/statistics path gate (`[0]` toggled by `isp12_set_capture_gate` & `isp12_set_frontend_clocks`) plus packed sub-fields `[5:4]`, `[9:8]`, `[14:12]`, `[22:20]`, `[24]`, `[27:26]`, `[30:28]`.
- **`+0x00C`**: Output/sync control (`[0]`, `[4]`, `[9:8]`, `[14]`, `[31:16]`).
- **`+0x010..+0x024, +0x030` (7 regs)**: Input crop, line/frame geometry, and frontend window boundaries configured by `0x402C9C0C..0x402CA0E4`.

### Cluster 2: AE / Metering Window Arrays A & B (`+0x040..+0x064`, 10 registers, WO)
- **`+0x040..+0x050` (5 regs, Array A)** and **`+0x054..+0x064` (5 regs, Array B)**: Packed metering/AE window geometry and weight descriptors.
- Both banks are programmed via **`0x402CA324`** (14-entry jump/switch table `0..13`), dispatched through **`0x402CA668`** (using RAM state `0x41F9FD58`) for Array A and **`0x402CA5C4`/`0x402CA5EC`** (using RAM state `0x41F9FD5C`) for Array B.

### Cluster 3: Histogram / Window Gain & Threshold Config (`+0x090..+0x098`, 3 registers, RW)
- **`+0x090`, `+0x094`**: Packed 12-bit / 10-bit gain & clip fields (`[11:0]`, `[25:16]`).
- **`+0x098`**: Dual 9-bit thresholds (`[8:0]`, `[24:16]`).

### Cluster 4: Optical Black (OB) Clamp & AF/Stats Config (`+0x0B0..+0x0B8`, 3 registers, RW)
- **`+0x0B0`**: Packed 4x 8-bit Optical Black (OB) clamp thresholds written by `isp12_write_r0b0_ob_clamp` (`0x402CAEE8`), called by `0x4007971C` based on sensor gain / ISO mode.
- **`+0x0B4`, `+0x0B8`**: Packed `[11:0]` and `[27:16]` AF/edge-stats thresholds (`0x402CAF28`, `0x402CAF6C`).

### Cluster 5: 3A Ping/Pong SDRAM DMA Channels 0 & 1 (`+0x0C0..+0x0DC`, 6 registers, RW)
Two identical 3-register DMA descriptor engines writing 3A statistics to uncached SDRAM buffers (`addr >> 2` word-shifted physical/bus addresses relative to SDRAM `0x4000_0000`? Note `(0x41EEF800 - 0x40000000) >> 2 = 0x007BBE00` and `(0x41EF0000 - 0x40000000) >> 2 = 0x007BC000`!):
- **Channel 0 (`+0x0C0..+0x0C8`, 3 regs)**:
  - **`+0x0C0` (`ISP12_R0C0_RW`, live `0x007BBE00`)**: Word-indexed SDRAM destination address (`0x41EEF800` via `0x402CA7EC`: `(addr - 0x40000000) >> 2`, 2 KiB buffer before Ch1).
  - **`+0x0C4`**: Transfer burst/stride & buffer size (`0x100` / `0x100000`).
  - **`+0x0C8`**: Channel 0 DMA control bits.
- **Channel 1 (`+0x0D0..+0x0D8`, 3 regs)**:
  - **`+0x0D0` (`ISP12_R0D0_RW`, live `0x007BC000`)**: Word-indexed SDRAM destination address (`0x41EF0000` via `0x402CA808`, 2 KiB ping/pong ring).
  - **`+0x0D4`**: Transfer burst/stride & buffer size (`0x200` / `0x100000 | 0x200000`).
  - **`+0x0D8`**: Channel 1 DMA control bits.

### Cluster 6: Capture Gate, Trigger & Live DMA Status (`+0x0E0..+0x0FC`, 7 registers)
Mapped offsets: `+0x0E0` (`Tier U`), `+0x0E4` (RW), `+0x0E8` (WO), `+0x0F0..+0x0FC` (4 RO status regs).
- **`+0x0E0` (`Tier U`, live `0x00000011`)**: Unreferenced by static ROM xrefs and explicitly skipped by the 34-write `isp12_init_regs` (`0x4000D204`). Sitting directly between DMA Channel 1 (`+0x0D8`) and the capture gate (`+0x0E4`), its live value `0x00000011` (`(1 << 4) | (1 << 0)`) represents **dual-channel (Ch1 nibble `[7:4]=1`, Ch0 nibble `[3:0]=1`) hardware idle/ready or buffer-status flags** active whenever both 3A DMA rings (`+0x0C0 = 0x007BBE00`, `+0x0D0 = 0x007BC000`) are armed/idle.
- **`+0x0E4` (`ISP12_R0E4_RW`, live `0x00000001`)**: Capture/stats quiesce gate — bit `0` is set to `1` by `isp12_set_capture_gate(0)` (`0x402CA258`) during power-on/idle and cleared to `0` during active capture/metering.
- **`+0x0E8` (`ISP12_R0E8_WO`, live `0`)**: One-shot trigger / clear strobe (`isp12_init_regs` skips `+0x0E8`).
- **`+0x0F0..+0x0FC` (`RO` DMA Status & Current Write Pointers)**:
  - **`+0x0F0`**: Ch0 DMA status (`[0]`, `[4]`, `[12:8]`).
  - **`+0x0F4` (live `0x007BBE00`)**: Ch0 current SDRAM word write pointer (`0x402CA85C` reconstructs CPU address `(reg << 2) + 0x40000000` -> `0x41EEF800`), matching `+0x0C0`.
  - **`+0x0F8`**: Ch1 DMA status (`[0]`, `[4]`, `[12:8]`).
  - **`+0x0FC` (live `0x007BC000`)**: Ch1 current SDRAM word write pointer (`0x402CA874` reconstructs `(reg << 2) + 0x40000000` -> `0x41EF0000`), matching `+0x0D0`.
