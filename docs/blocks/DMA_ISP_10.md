# DMA_ISP_10 — Sensor Timing Generator (TG), SG Pulse Engine & Video Timing Controller (`0xF010_0000..0xF010_0564`)

- **Base Address**: `0xF010_0000`
- **Mapped Window**: `+0x000..+0x564` (`71` mapped MMIO registers in `firmware.db`, `89` accessor functions, `0` orphan xrefs)
- **Live Sweep Summary (`docs/live_sweep_report.md`, stock USB PTP idle)**:
  - Tier A non-zero: `21 / 27`
  - Tier U non-zero: `2 / 291` (`+0x560 = 0x0007C000`, `+0x564 = 0x00000002`)
- **Hardware Role**: Despite the legacy block name `DMA_ISP_10` in early register maps, static analysis of all `89` accessor functions shows this block is the **Sensor Timing Generator (TG / SG pulse generator), electronic shutter (`SUB`) line/frame counter, sensor readout windowing engine, display/video encoder timing generator, and live VD/HD/LCD scanline counter** (`coach_pac` / Olympus CCD/AFE timing engine).

---

## Register Cluster Summary (`Sum = 71 registers`)

| # | Cluster Name | Offset Range | Regs | Primary Accessor Functions | Live PTP Readbacks |
|---|---|---|---:|---|---|
| 1 | Master TG/AFE Control, H/V Windows & Shutter SUB | `+0x000..+0x054` | 22 | `0x40041730`, `0x4004312C`, `0x400435CC`, `0x40044F1C`, `0x40046BB0`, `0x40046F00`, `0x40047B64` | `8` non-zero (see details) |
| 2 | Literal-Pool Disassembly Artifact (Non-Register) | `+0x0D0` | 1 | `0x400435CC` (`0x40043648` dead ARM opcode) | `0x00000000` |
| 3 | SG / Sensor Transfer Pulse & Exposure Line-Gate Bank | `+0x100..+0x180` | 31 | `0x400442F8`, `0x40045884`, `0x40046F00`, `0x400471E4`, `0x40047B64` | `8` non-zero (see details) |
| 4 | SG Field/Channel Mask & Clamp Bank | `+0x200..+0x210` | 5 | `0x400448E8`, `0x40044EBC`, `0x4004583C` | `+0x200/+0x204 = 0x000FFFFF` |
| 5 | Display / Video Encoder Timing Output | `+0x500..+0x524` | 6 | `0x402B0998` (`disp_config_video_timing`) | `+0x500 = 0x0861020C` |
| 6 | Live TG & LCD Scanline/Field Counters (RO) | `+0x550..+0x55C` | 4 | `0x40044764`, `0x4004479C`, `0x40044808`, `0x400448B0`, `0x402BE3D0` | `+0x550 = 0x00010045`, `+0x55C = 0x005F02E4` |
| 7 | Live Telemetry Tail (`Tier U` RO) | `+0x560..+0x564` | 2 | Unreferenced directly by static ROM xrefs (hardware tail of `+0x550..+0x55C`) | `+0x560 = 0x0007C000`, `+0x564 = 0x00000002` |
| **Total** | | **`+0x000..+0x564`** | **71** | **89 unique accessor functions** | **`21` Tier A + `2` Tier U non-zero** |

`22 + 1 + 31 + 5 + 6 + 4 + 2 = 71 registers.`

---

## Detailed Cluster Breakdown

### Cluster 1: Master TG/AFE Control, H/V Windows & Shutter SUB (`+0x000..+0x054`, 22 registers)
Contiguous range `+0x000..+0x054` (every 4-byte word).
- **`+0x000` (`DMAISP10_R000_RW`, live `0x00700170`)**: Master Timing Generator control register.
  - Bit `12` (`0x1000`): `TG_EN` — cleared (`0`) in stock USB PTP idle (`0x00700170`), set (`0x00701170`) when sensor TG runs (`0x40041730`).
  - Bit `15` (`0x8000`): `SG_3FIELD` — 3-field readout mode gate (configured by `dma_isp10_cfg_still_fullres_3field` @ `0x40047B64` vs `dma_isp10_cfg_monitor_30fps` @ `0x40046F00`).
  - Bit `21` (`0x00200000`): Sensor timing sync/polarity bit set alongside bits `[22:20]` (`0x00700170`).
- **`+0x004` (`DMAISP10_R004_RW`, live `0x112F112F`)**: Dual 16-bit horizontal total / period (`[31:16] = 0x112F`, `[15:0] = 0x112F`, 4399+1 = 4400 clocks/line).
- **`+0x008..+0x01C` (6 regs)**: Horizontal active / OB / clamp / H-blank window bounds.
  - Live readbacks: `+0x008 = 0x05401110`, `+0x010 = 0x05401110`, `+0x014 = 0x05401110`.
  - `0x400435CC` reads `+0x008` and computes active horizontal span `(hi - lo)` (`0x1110 - 0x0540 = 0x0BD0` = 3024 px).
- **`+0x020` (`DMAISP10_R020_RW`, live `0x01100000`)**: Vertical total / frame height control (`0x40046BB0` updates V-total / line period).
- **`+0x024..+0x038` (6 regs)**: Vertical active / OB / readout window bounds.
  - Live readback: `+0x024 = 0x00020104` (used by `disp18_config_still_raw_dma` @ `0x4004312C` to derive capture geometry).
- **`+0x03C..+0x044` (3 regs)**: Field/line offset and sub-sampling timing.
- **`+0x048` (`DMAISP10_R048_RW`, live `0x00000000`)**: Electronic shutter (`SUB`) register — `[15:0]` shutter line count, `[27:16]` frame skip / multi-frame integration count (programmed by `0x40044F1C`).
- **`+0x04C..+0x054` (3 regs)**: Vertical sync / strobe delay (`+0x04C` live `0x000000F0`).

### Cluster 2: Literal-Pool Disassembly Artifact (`+0x0D0`, 1 register)
- **`+0x0D0` (`DMAISP10_R0D0_RO`, live `0x00000000`)**: **Not a real hardware register.**
  - Single xref in `firmware.db`: `0x400435CC` at instruction `0x40043648` (`ldrhmi fp, [sb, #0xc8]!`), immediately following an unconditional branch `0x40043644: b #0x40043724`.
  - Ghidra's pseudo-C omits `0x40043648` completely because it sits in an inline ARM literal pool inside `0x400435CC` that was mis-decoded as Thumb/ARM instructions during automated xref extraction. Preserved in the cluster count (`1`) so the DB total (`71`) reconciles exactly.

### Cluster 3: SG / Sensor Transfer Pulse & Exposure Line-Gate Bank (`+0x100..+0x180`, 31 registers)
Two contiguous sub-runs (`+0x100..+0x158` = 23 regs; `+0x164..+0x180` = 8 regs) forming the CCD vertical/horizontal transfer (`SG`) pulse bank:
- **`+0x100..+0x130` (13 regs)**: SG vertical clock & reset/drain pulse timing (`+0x104` live `0x00004002`). Programmed across monitor (`0x40046F00`) and 3-field full-res (`0x40047B64`) modes, plus `0x400471E4` and `0x40045884`.
- **`+0x134..+0x144` (5 regs)**: Five exposure / SG pulse line-gate slots (`[27:16]` end/upper, `[11:0]` start/lower), read and averaged by `0x400442F8`:
  - `+0x134 = 0x0FFF00FF` (`[27:16] == 0xFFF` marks slot disabled in `0x400442F8`)
  - `+0x138 = 0x0910006C`, `+0x13C = 0x0910006C`
  - `+0x140 = 0x09E2006C`, `+0x144 = 0x09E2006C`
- **`+0x148..+0x150` (3 regs)**: Auxiliary SG transfer line boundaries.
- **`+0x154..+0x158` (2 regs)**: SG pulse mode / 3-field control (`+0x154` live `0x01010000`, `+0x158` live `0x03C3E03C`).
- **`+0x164..+0x180` (8 regs)**: Extended multi-field SG pulse / H-gate timing slots (`0x40047B64`, `0x400471E4`).

### Cluster 4: SG Field/Channel Mask & Clamp Bank (`+0x200..+0x210`, 5 registers)
- **`+0x200..+0x204` (2 regs, live `0x000FFFFF` each)**: Packed 3-bit per-channel/field pulse mux fields (`[6:4]`, `[10:8]`, `[14:12]`, `[22:20]`, `[26:24]`, `[30:28]`), read-modify-written by `0x400448E8` and `0x40044EBC`.
- **`+0x208..+0x20C` (2 regs, live `0`)**: Field mask registers cleared by `0x4004583C`.
- **`+0x210` (1 reg, live `0`)**: Tail mask/enable register in the `+0x200` SG mux bank.

### Cluster 5: Display / Video Encoder Timing Output (`+0x500..+0x524`, 6 registers)
Mapped offsets: `+0x500, +0x504, +0x508, +0x510, +0x518, +0x524`.
- Programmed by `disp_config_video_timing` (`0x402B0998`) when switching between LCD panel, EVF, and NTSC/PAL TV-out:
  - **`+0x500` (live `0x0861020C`)**: Display H/V timing total (`0x0861020C` for LCD vs `0x0359020C` for EVF — matches `524`-line LCD frame in `DISP_18`/`SYS_CLK` liveview).
  - **`+0x504, +0x508, +0x510, +0x518, +0x524`**: Display sync pulse widths, active window start/end, and interlaced/progressive output timing parameters.

### Cluster 6: Live TG & LCD Scanline/Field Counters (`+0x550..+0x55C`, 4 registers, RO)
Hardware read-only status counters polled by RTOS tasks and `disp_wait_vsync`:
- **`+0x550` (`DMAISP10_R550_RO`, live `0x00010045`)**: TG / frame phase counter (`[9:0]` debounced to equality in `0x40044808`).
- **`+0x554` (`DMAISP10_R554_RO`, live `0`)**: TG field state (`[26:24]` extracted by `0x4004479C`).
- **`+0x558` (`DMAISP10_R558_RO`, live `0`)**: Sensor VD line counter (`[26:16]` read by `dma_isp10_read_vd_line` @ `0x40044764`) and HD pixel counter (`[11:0]` read by `0x400448B0`). Reads `0` when sensor `TG_EN` (`+0x000[12]`) is `0` in PTP idle.
- **`+0x55C` (`DMAISP10_R55C_RO`, live `0x005F02E4`)**: Active LCD timing counter (`[25:16]` = `0x05F` = line 95 read by `disp_read_lcd_vline` @ `0x402BE3D0`, `[11:0]` = `0x2E4` pixel count). Active in PTP because the LCD timing generator remains running.

### Cluster 7: Live Telemetry Tail (`+0x560..+0x564`, 2 registers, `Tier U` RO)
Two contiguous `Tier U` registers (no static ROM xrefs in `firmware.db`, verified non-zero via live `0x9119` USB PTP memory dump) sitting immediately after the Cluster 6 scanout counters (`+0x550..+0x55C`):
- **`+0x560` (live `0x0007C000`)** & **`+0x564` (live `0x00000002`)**: Live status/telemetry extension registers of the `+0x550..+0x55C` timing/LCD scanout monitor bank. Because sensor TG (`+0x000[12]=0`, `+0x558=0`) is halted in USB PTP idle while the LCD scanout (`+0x500=0x0861020C`, `+0x55C=0x005F02E4`) is active, `+0x560` (`0x0007C000`, bitfield `[18:14] = 0x1F`) and `+0x564` (`0x00000002`) reflect active display/TG FIFO/sync state rather than sensor capture activity.
