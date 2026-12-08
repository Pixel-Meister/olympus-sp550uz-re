# `SYS_CLK` (`0xF000_0000..0xF000_0040`) — SoC Master Clock Tree & Gate Matrix

Target: Olympus SP-550UZ `v1.104` (Zoran COACH-8P / Sanyo EV1MSS11 / TruePic III, ARM946E-S)  
Sources: `firmware.db` (`fwtool.py clocks` / `inspect`), `docs/soc_fuzzer/live_sweep_report.md`, and clean-room cross-reference in `olympus-sp550uz-re_rust_firmware/crates/coach-soc/src/`.

---

## 1. Architecture Overview

`SYS_CLK` spans 17 documented 32-bit MMIO registers (`0xF000_0000..0xF000_0040`; `+0x44..+0x80` read back `0x00000000` live in stock USB-PTP mode). The master input reference drives a `18.0 MHz` peripheral timer base (`TIMER_CH` `0xF008_4000`: `0x00465011` = `18,000` cycles = `1.000 ms` RTOS tick, verified in `0x40005B9C` / `0x400440F0` / `0x40045020`).

Clock control in stock firmware uses four distinct mechanisms:
1. **Boot Reset Defaults (`0x40009CF8`, `sys_clk_init_plls`)**: Called from `soc_init_peripherals` (`0x40009C2C`) to program PLL/bus dividers and initial peripheral gates, followed immediately by `0x4000E604(1)` (`0xF000_002C |= 2`).
2. **Dynamic PLL / Bus Divider Switching (`0x40044F64`, `0x400087E0`, `0x40008860`)**: `0x40044F64` (`sys_clk_switch_div`) pulses `0xF000_0004` bit 8 while switching `0xF000_0008 = 0x00011802` with `300 us` / `500 us` `timer_delay_us` holds and an AFE/TG SPI latch strobe (`0x40041724` -> `0x40041C34`).
3. **Glitchless Pipeline & Display Routing (`0x40009104` + `0x40008FF0`, `0x40009A34` / `0x40009BD0`)**:
   - `0x40009104(route_mask)` OR-enables the target clocks in `0xF000_001C`, `0xF000_0020`, `0xF000_0034`, writes `0xF000_0014`, `0xF000_0018`, clears `0xF018_00E0 = 0`, sets `DISP_18` routing mux `0xF018_00D0 = route_mask`, and finally commits the exact target masks to `0xF000_001C`, `0xF000_0020`, `0xF000_0034` (gating off unused clocks after the mux switches).
   - `0x40009A34(disp_mask)` (called under semaphore by `0x40009BD0`, `sys_clk_disp_power`) synchronizes `ISP_19` (`0xF019_0000`) display/audio power bits with `0xF000_0024` and `0xF000_0028` using the same OR-then-commit pattern.
4. **Reference-Counted Bitmask Slot Allocator (`0x40008504` / `0x40008648`)**: Uses a 40-word SDRAM client-bitmask table at `0x41F9B894[slot]` (`slot = 0..39`, `client_bit = 0..31`) to enable (`1 << ((slot & 7) * 4)`) or disable (only when `0x41F9B894[slot] == 0`) the lowest bit of each nibble across five registers (`0x10, 0x1C, 0x20, 0x28, 0x30`).

---

## 2. Full Register Table (`0xF000_0000..0xF000_0080`)

| Addr | Offset | DB Name | Access | Boot Init (`0x40009CF8`) | Live Stock USB-PTP (`live_sweep_report.md`) | Role Summary |
|---|---|---|---|---|---|---|
| `0xF0000000` | `+0x00` | `SYS_CLK_ENABLE` | `w` | `0x00000001` | Not probed (`Tier B` write-only) | System clock master enable (`1` in `0x40009CF8`) |
| `0xF0000004` | `+0x04` | `SYS_PLL_CTRL` | `rw` | `0x00171011` | `0x00171011` | Master PLL / clock switch control; bit 8 (`0x100`) pulsed high during `0x40044F64` divider switch |
| `0xF0000008` | `+0x08` | `SYS_CLK_DIV_SEL` | `rw` | Not written by `0x40009CF8` | `0x00011802` | System clock divider select; set to `0x00011802` by `0x40044F64` |
| `0xF000000C` | `+0x0C` | `SYS_CLK_BUS_DIV` | `rw` | `0x00000303` | `0x00000303` | CPU/AHB/APB bus clock divider (`0/2/3` via `0x400087E0`, decoded `0/1/2` by `0x40008860`) |
| `0xF0000010` | `+0x10` | `SYS_CLK_GATE0` | `rw` | `0x00011110` | `0x00011110` | Peripheral gate/nibble bank 0 (slots `0..7` in `0x40008504`/`0x40008648`) |
| `0xF0000014` | `+0x14` | `SYS_CLK_GATE1` | `rw` | `0x00020000` | `0x11031131` | Pipeline & ISP clock gate bank 1 (driven by `0x40009104`; cleared in `0x40043870`, `0x40045860`, `0x402D0B7C`) |
| `0xF0000018` | `+0x18` | `SYS_CLK_GATE2` | `rw` (`DB: w` -> update to `rw`) | `0x00000001` | Not probed (`Tier B`) | Pipeline / codec / `ISP_11` / video timing gate bank 2 (`0x40009104`, `0x402B0998`) |
| `0xF000001C` | `+0x1C` | `SYS_CLK_PERI_DIV0` | `rw` | `0x11111111` | `0x00000001` | Peripheral nibble divider/gate bank 0 (slots `8..15`; `ISP_11`/capture/`DISP_18` mux bits) |
| `0xF0000020` | `+0x20` | `SYS_CLK_PERI_DIV1` | `rw` | `0x01111111` | `0x00000101` | Peripheral nibble divider/gate bank 1 (slots `16..23`; `ISP_11` LUT, `ISP_12` frontend, `DISP_18`, `MEDIA_1B`) |
| `0xF0000024` | `+0x24` | `SYS_CLK_PERI_DIV2` | `rw` | `0x00001111` | `0x00001114` | Display video timing & audio/pinmux nibble bank 2 (`0x402B0998`, `0x40009A34`, `0x402C8664`/`0x402C8A40`) |
| `0xF0000028` | `+0x28` | `SYS_CLK_PERI_DIV3` | `rw` | `0x00111111` | `0x01010101` | Display/LCD/VSYNC & `ISP_15` (`AUDIO_PCM`) nibble bank 3 (slots `24..31`; `0x40009A34`, `0x402B0998`, `0x402BE408`, `0x402C8664`) |
| `0xF000002C` | `+0x2C` | `SYS_CLK_MOD_GATE0` | `rw` | `0x00000000` | `0x00000002` | Module gate/reset bank 0; bit 1 (`0x2`) enabled by `0x4000E604(1)` in `soc_init_peripherals` |
| `0xF0000030` | `+0x30` | `SYS_CLK_MOD_GATE1` | `rw` | `0x00000000` | `0x00000000` | Module gate/reset bank 1 (slots `32..39` in `0x40008504`/`0x40008648`) |
| `0xF0000034` | `+0x34` | `SYS_CLK_MOD_GATE2` | `rw` | `0x00000000` | `0x00000000` | `MEDIA_1B` / `DISP_18` secondary pipeline gate bank 2 (bits `[0]` from `route_mask` `[23]\|[22]` in `0x40009104`) |
| `0xF0000038` | `+0x38` | `SYS_CLK_MOD_GATE3` | `rw` | `0x00000000` | `0x00000003` | `GP_DMA` / `USB_BUS` module gate bank 3 (`0x402E8B94(0)` sets `(r38 & ~0x13) \| 3`) |
| `0xF000003C` | `+0x3C` | `SYS_CLK_MOD_GATE4` | `w` | `0x00000000` | Not probed (`Tier B`) | Module gate/reset bank 4 (cleared to `0` at boot in `0x40009CF8`; no runtime writers) |
| `0xF0000040` | `+0x40` | `SYS_CLK_MOD_GATE5` | `rw` | `0x00000000` | `0x00000000` | `ISP_11` sub-block clock gate bank 5 (bits `16, 20, 24` controlled by `0x40008FF0`) |
| `0xF0000044..80` | `+0x44..80` | *(unreferenced)* | — | — | `0x00000000` (all 16 words) | Confirmed zero/unimplemented in stock USB-PTP live sweep |

> **Stock USB-PTP Baseline Explanation**: Calling `0x40009104(0)` (`idle_0`) with `0xF011_0008 = 0` produces `0xF000_0014 = 0x11031131`, `0xF000_001C = 0x00000001`, `0xF000_0020 = 0x00000101`, `0xF000_0034 = 0x00000000` — an exact bit-for-bit match with the live hardware readbacks in `docs/live_sweep_report.md`. Likewise, `0x40009A34(0x700D)` (LCD on, `ISP19_R000 = 0x700D`) + `0x402B0998` LCD mode (`iVar8=5`, `r24[2:0]=4`) produces `0xF000_0024 = 0x00001114` and `0xF000_0028 = 0x01010101`, `0x4000E604(1)` produces `0xF000_002C = 0x00000002`, and `0x402E8B94(0)` produces `0xF000_0038 = 0x00000003`.

---

## 3. Complete Inventory of All 34 `SYS_CLK` Accessor Functions

Every `SYS_CLK` accessor in `firmware.db` (`30` writers to `0xF000_0010..0x40` + `4` PLL/bus/read accessors) was inspected via `fwtool.py inspect`:

### 3.1 Master Init, PLL, and Bus Divider Accessors (`+0x00..+0x0C`)
| Function | DB Name / Role | Target Regs | Exact Operations & Caller Context |
|---|---|---|---|
| `0x40009CF8` | `sys_clk_init_plls` | `+0x00..+0x40` (excl. `+0x08`) | Caller: `soc_init_peripherals` (`0x40009C2C`). `MOV` boot constants: `+0x00=1`, `+0x04=0x00171011`, `+0x0C=0x00000303`, `+0x10=0x00011110`, `+0x14=0x00020000`, `+0x18=1`, `+0x1C=0x11111111`, `+0x20=0x01111111`, `+0x24=0x00001111`, `+0x28=0x00111111`, `+0x2C..+0x40=0`. |
| `0x40044F64` | `sys_clk_switch_div` | `+0x04`, `+0x08` | Callers (8): `0x40042F14`, `0x40043100`, etc. (sensor capture setup). If `*0xF0000008 != 0x00011802`: `BIC/ORR` `0xF0000004` bit 8 (`0x100`), writes `0xF0000008 = 0x00011802`, delays `300 us` (`0x400440F0`), `BIC` `0xF0000004` bit 8, calls `0x40041724` (`afe_tg_latch_strobe`), delays `500 us`. |
| `0x400087E0` | `sys_clk_set_bus_div` | `+0x0C` | Disables/restores IRQ lock (`0x40008E58`/`0x40008EA4`), writes `0xF000000C = 0` (`arg=0`), `2` (`arg=1`), or `3` (`arg=2`). |
| `0x40008860` | `sys_clk_get_bus_div` (RO) | `+0x0C` | Reads `*0xF000000C & 3` and maps `0 -> 0`, `2 -> 1`, `3 -> 2`, else `-1`. |

### 3.2 Reference-Counted Slot Allocator (`+0x10, +0x1C, +0x20, +0x28, +0x30`)
| Function | Role | Signature / Mechanism |
|---|---|---|
| `0x40008504` | Ref-counted clock-gate enable | `int fn(uint slot, uint client_bit)`: if `client_bit < 0x20`, sets `1 << client_bit` in `0x41F9B894[slot]` and executes `ORR` `(1 << ((slot & 7) << 2))` on `reg[slot >> 3]`. Returns `0` (`-2` if `client_bit >= 32`, `-1` if `slot >> 3 > 4`). |
| `0x40008648` | Ref-counted clock-gate disable | `int fn(uint slot, uint client_bit)`: clears `1 << client_bit` in `0x41F9B894[slot]`; **only if `0x41F9B894[slot] == 0`**, executes `BIC`/`AND` `~(1 << ((slot & 7) << 2))` on `reg[slot >> 3]`. Returns `0` if gated off, `1` if other clients remain active. |

**Slot-to-Register Mapping (`0x40008504` / `0x40008648`)**:
- `slot >> 3 == 0` (`slots 0..7`): `0xF000_0010` (`SYS_CLK_GATE0`)
- `slot >> 3 == 1` (`slots 8..15`): `0xF000_001C` (`SYS_CLK_PERI_DIV0`)
- `slot >> 3 == 2` (`slots 16..23`): `0xF000_0020` (`SYS_CLK_PERI_DIV1`) — **observed `slot 0x14` (`20`) -> bit 16 (`0x0001_0000`)**
- `slot >> 3 == 3` (`slots 24..31`): `0xF000_0028` (`SYS_CLK_PERI_DIV3`) — **observed `slots 0x1A/0x1C/0x1E` (`26/28/30`) -> bits 8/16/24 (`0x0000_0100`, `0x0001_0000`, `0x0100_0000`)**
- `slot >> 3 == 4` (`slots 32..39`): `0xF000_0030` (`SYS_CLK_MOD_GATE1`)

### 3.3 All Remaining Writers to `0xF000_0010..0x40` (28 additional functions = 30 total writers)

| Writer Addr | Name / Subsystem | Registers Written | Bit Ops & Purpose |
|---|---|---|---|
| `0x40008FF0` | `ISP_11` sub-block gate helper | `0xF000_0040`, returns `0x18[28,24,20]` | Called only by `0x40009104(uVar2)`. Polls `0xF011_0CA0/B44/A54/AF8` bit 0: sets/clears `0x40` bits `16/20/24` (`ORR`/`BIC`) and returns `uVar2 << 20` \| (`CA0\|B44` -> `uVar2<<24`) \| (`AF8` -> `uVar2<<28`). |
| `0x40009104` | `sys_clk_disp18_route_pipeline` | `0x14, 0x18, 0x1C, 0x20, 0x34` (+ `0x40`) | Master ISP / capture / `DISP_18` / `MEDIA_1B` router (`72` call sites). ORs `0x1C/0x20/0x34`, writes `0x14/0x18`, writes `0xF018_00E0=0`, `0xF018_00D0=route_mask`, commits `0x1C/0x20/0x34`. |
| `0x40009A34` | `sys_clk_disp_set_bits` | `0x24, 0x28` (+ `0xF019_0000`) | Called by `0x40009BD0` (`36` callers). Updates display & audio clocks from `ISP19_R000` mask: preserves `0x24 & 0x13207 \| 0x110`; updates `0x28` bits `4, 12, 16, 20, 28, 29` and always forces `0x0100_0101`. |
| `0x40009DC4` | `isp11_init_sram_luts` | `0x14, 0x1C, 0x20` | Boot LUT init (`0x40009C3C`). Saves `0x1C, 0x20`; `BIC` `0x20` bit 0, `0x1C` bit 8, `0x14` `[17:16]` (`0x30000`); `ORR` `0x20` bit 0; clears/loads `0xF300_0000`/`0xF310_0000`; restores `0x20, 0x1C` (leaves `0x14[17:16]` cleared). |
| `0x4000E604` | `system_mmio_sys_clk_4000e604` | `0x2C` | Boot caller `0x40009C34`. `param==1`: `BIC #2` then `ORR #2`; else `BIC #2` on `0xF000_002C`. |
| `0x40043870` | `osd_mmio_disp_18_40043870` | `0x14` (+ `0x40009104`) | Caller `0x40070D2C`. Calls `0x40009104(0)`; in fast-3H/RAW paths (`param_4 in 3..7`) executes `0xF000_0014 &= 0xFFEFEFEF` (clears bits 4 and 20); else calls `0x40009104(1)`. |
| `0x40043CFC` | `osd_mmio_sys_clk_40043cfc` | `0x1C, 0x20` | `arg==0`: saves `0x1C`/`0x20` to `0x41F9BCBC`/`0x41F9BCC0`, masks `0x1C &= 0xFEEEEEEF` (clears bit 0 of nibbles 1..7) and `0x20 &= 0xEEEEEFFE` (clears bit 0 of nibbles 0,3..7); `arg!=0`: restores saved `0x1C`/`0x20`. |
| `0x40045860` | `sys_clk_clear_r14_still_bits` | `0x14` | Caller `0x40070B98` (`capture_arm_raw_sdram_dma`). `AND` `0xF000_0014 &= 0xFFEFEFEF` (clears bits 4 and 20) after arming `0x10008000` still RAW DMA. |
| `0x402B0998` | `disp_config_video_timing` | `0x18, 0x24, 0x28` (+ `0x40009BD0`) | Video timing setup (LCD vs EVF vs TV). Sets `0x24[2:0]` (`0/1/2/4` via `BIC #7 \| val`), `0x28` bit 29 (`ORR`/`BIC` `0x20000000`), and `0x18 \|= 1`. |
| `0x402B5B9C` | `isp19_set_display_plane_mask` | `0x28` (+ `0x40009BD0`) | Controls `ISP_19` plane mask via `0x40009BD0`; sets `0xF000_0028 \|= 1` when `mode == 1 && *(cfg + 0x16) == 1`. |
| `0x402BF670` | `jpeg_encode_frame` | `0x20` (+ `0x40008504`, `0x40009104`) | Saves `0x20`, calls `0x40008504(0x14, 0)` (`0x20 \|= 0x10000`), drains `0xF018_00E0 == 0`, restores `0x20`, then calls `0x40009104(0x01240000)`. |
| `0x402C8664` | `ISP_15` (`AUDIO_PCM`) config A | `0x24` (+ `0x40008504`, `0x40009BD0`) | Calls `0x40008504(0x1A,0)`, `0x40008504(0x1C,0)`; if `*0x403F3E18 == 1`: calls `0x40008504(0x1E,0)` and `BIC` `0x24` bits `[13:12]` (`&= ~0x3000`); else clears `ISP19_R000` bit 15 (`0x8000`). |
| `0x402C8A40` | `ISP_15` (`AUDIO_PCM`) config B | `0x24` (+ `0x40008504`, `0x40009BD0`) | Sibling of `0x402C8664` (`0x400C9A68`): identical `0x40008504(0x1A/1C/1E, 0)` and `0x24 &= ~0x3000` gating, plus timer/beeper path (`0xF0150040..7C`). |
| `0x402C9C0C` | `ISP_12` frontend setup mode 3 | `0x20` | `BIC` `0x20` bit 8 (`0x100`), programs `ISP_12` + `ISP_11` (`0x3B4=3`), `ORR` `0x20` bit 8 (`0x100`). |
| `0x402C9DA8` | `ISP_12` frontend setup mode 0 | `0x20` | `BIC` `0x20` bit 8 (`0x100`), programs `ISP_12` + `ISP_11` (`0x3B4=0`), `ORR` `0x20` bit 8 (`0x100`). |
| `0x402C9F44` | `ISP_12` frontend setup mode 2 | `0x20` | `BIC` `0x20` bit 8 (`0x100`), programs `ISP_12` + `ISP_11` (`0x3B4=2`), `ORR` `0x20` bit 8 (`0x100`). |
| `0x402CA258` | `isp12_set_capture_gate` | `0x20` | If `enable_reset == 1`: `BIC` `0x20` bit 8, enables `0xF0120008=1` / clears `0xF01200E4=0`, `ORR` `0x20` bit 8. |
| `0x402CA2C4` | `isp12_set_frontend_clocks` | `0x20` | If `enable == 1`: `BIC` `0x20` bit 8, enables `0xF0120000=1` & `0xF0120008=1`, `ORR` `0x20` bit 8. |
| `0x402D0B7C` | `isp11_load_sram_lut` | `0x14, 0x1C, 0x20` | Saves `0x1C[8]`, `0x14`, `0x20`; clears `0x20[0]`, `0x1C[8]`, `0x14[17:16]`; sets `0x20[0] = 1`; writes `0xF300_0000`/`0xF310_0000`; restores `0x14`, `0x20`, `0x1C[8]`. |
| `0x402D0CC4` | `isp_mmio_isp_11_402d0cc4` | `0x14, 0x1C, 0x20` | Same `SYS_CLK` unlock/restore sequence as `0x402D0B7C`, but triggers `0xF0110300=0`, `0xF0110304=1` and polls `0xF0110314 == 1` with `timer_delay_us(5)`. |
| `0x402D6B58` | `osd_mmio_sys_clk_402d6b58` | `0x20` | Caller: `0x402D17CC` (`disp18_route_pipeline_masked`). `arg==0`: `0xF000_0020 \|= 0x10` (bit 4); `arg!=0`: `0xF000_0020 &= ~0x10`. |
| `0x402D72E8` | `osd_mmio_disp_18_402d72e8` | `0x20` (+ `0x40008504`, `0x40009104`) | Saves `0x20`, `0x40008504(0x14, 0)` (`0x20 \|= 0x10000`), drains `0xF018_00E0 == 0`, restores `0x20`, calls `0x40009104`. |
| `0x402D9048` | `osd_mmio_disp_18_402d9048` | `0x20` (+ `0x40008504`, `0x40009104`) | Same `0x20` save / `0x40008504(0x14, 0)` / `0xF018_00E0` drain / `0x20` restore pattern before `0x40009104`. |
| `0x402D9B50` | `osd_mmio_audio_1a_402d9b50` | `0x20` (+ `0x40008504`, `0x40009104`) | Same `0x20` save / `0x40008504(0x14, 0)` / `0xF018_00E0` drain / `0x20` restore pattern (drives `MEDIA_1A` `0xF01A` + `DISP_18` + `ISP_11` scaler). |
| `0x402DAF20` | `osd_mmio_disp_18_402daf20` | `0x20` (+ `0x40008504`, `0x40009104`) | Same `0x20` save / `0x40008504(0x14, 0)` / `0xF018_00E0` drain / `0x20` restore pattern before `0x40009104`. |
| `0x402DE61C` | `osd_mmio_disp_18_402de61c` | `0x20` (+ `0x40008504`, `0x40009104`) | Same `0x20` save / `0x40008504(0x14, 0)` / `0xF018_00E0` drain / `0x20` restore pattern before `0x40009104`. |
| `0x402E8B94` | `gp_dma_usb_fifo_transfer` | `0x38` | When `trigger == 0`: configures `GP_DMA` Ch0/Ch1 (`0xF00B8000..40`) + `USB_BUS` (`0xF00B0014=0x1D`, `0xF00B0020=1`) and writes `0xF000_0038 = (*0xF000_0038 & ~0x13) \| 3` (`BIC #0x13; ORR #3`). |

*(Note: `0x402BE408`, `disp_wait_lcd_vsync`, is a read-only consumer of `SYS_CLK`: it checks `0xF000_0028 & 0x100` (bit 8) before polling `0xF010_055C[25:16]` LCD scanline.)*

---

## 4. Register + Bit/Nibble Mask -> Peripheral Block / Mode Matrix

### 4.1 `0xF000_0010` (`SYS_CLK_GATE0`, boot=`0x00011110`, live PTP=`0x00011110`)
- Managed by `0x40008504`/`0x40008648` slots `0..7` (bits `0, 4, 8, 12, 16, 20, 24, 28`).
- Boot leaves nibbles `1..4` (`bits 4, 8, 12, 16`) enabled (`0x00011110`), active in stock USB-PTP.

### 4.2 `0xF000_0014` (`SYS_CLK_GATE1`, boot=`0x00020000`, live PTP=`0x11031131`)
Driven primarily by `0x40009104(route_mask)` (`uVar2 = (b15 | u3 | b28_zero) & (u4 == 0)` where `u3 = b25|b18|b17|b16|b13` and `u4 = b23|b14`):

| Bit(s) | Mask | `0x40009104` / Other Writers | Controlled Subsystem / Mode Meaning |
|---|---|---|---|
| `0` | `0x00000001` | `uVar2` in `0x40009104` | Core `DISP_18` / `ISP_11` pipeline enable (`1` in idle, liveview, JPEG; `0` if `route_mask` bit 28 set without `b15\|u3`, or if `b23\|b14` set) |
| `4` | `0x00000010` | `b28_zero` in `0x40009104`; cleared (`&= ~0x10`) in `0x40043870`, `0x40045860` | Clear when `route_mask` bit 28 (`0x10000000`, still RAW SDRAM DMA) is set; also explicitly cleared by `0x40045860` / `0x40043870` in still/fast-3H RAW |
| `5` | `0x00000020` | `u3 \| b28_zero` in `0x40009104` | Enabled in idle/liveview/JPEG; cleared when bit 28 set alone (`0x10008000` still RAW clears bit 5 -> `0x11031101`) |
| `8` | `0x00000100` | `u4 \| b23 \| b15 \| u3 \| b28_zero` in `0x40009104` | Enabled across all standard routes (`1` in `0x11031131` and `0x11031101`) |
| `12` | `0x00001000` | `(((isp11_r008==0) & b15) \| b28_zero) & (u4==0)` in `0x40009104` | Active in idle/liveview; cleared when `b23\|b14` is set or `b28` set with `b15==0` |
| `16` | `0x00010000` | `uVar2` in `0x40009104`; cleared in `0x40009DC4`, `0x402D0B7C`, `0x402D0CC4` | **Must be CLEARED (`&= ~0x30000`) for `ISP_11` SRAM LUT (`0xF300_0000`/`0xF310_0000`) CPU access**! |
| `17` | `0x00020000` | Fixed `0x20000` in `0x40009104`; cleared in `0x40009DC4`, `0x402D0B7C`, `0x402D0CC4` | Always `1` during normal pipeline operation (`0x40009CF8` & `0x40009104`); **must be CLEARED alongside bit 16 for `ISP_11` SRAM LUT access**! |
| `20` | `0x00100000` | `b1` (`route_mask` bit 1) in `0x40009104`; cleared (`&= ~0x100000`) in `0x40043870`, `0x40045860` | Enabled when `DISP_18` route bit 1 is active (`0x00000002`); explicitly cleared for fast-3H/still RAW |
| `24` | `0x01000000` | `(u4 \| b15 \| u3 \| b28_zero) & (b2==0)` in `0x40009104` | Gated off when `route_mask` bit 2 (`0x4`) is active |
| `28` | `0x10000000` | `(b15 \| ((u4==0) & u3) \| b28_zero) & (b2==0)` in `0x40009104` | Gated off when `route_mask` bit 2 (`0x4`) is active or `u4` masks `u3` |

### 4.3 `0xF000_0018` (`SYS_CLK_GATE2`, boot=`0x00000001`, `0x40009104` idle=`0x00100011`)
| Bit(s) | Mask | Writers | Controlled Subsystem / Mode Meaning |
|---|---|---|---|
| `0` | `0x00000001` | `0x40009CF8`, `0x40009104` (always 1), `0x402B0998` (`\|= 1`) | Master `DISP_18` / display / pipeline gate enable |
| `4` | `0x00000010` | `b15 \| b28_zero` in `0x40009104` | Enabled unless `b28` is set without `b15` |
| `8, 12` | `0x00001100` | `(b25 \| b24)` shifted `<<8` and `<<12` in `0x40009104` | **`MEDIA_1B` / `CTRL_F4` JPEG codec / rescale clock bits** (`0x0124_0000` sets bit 24 -> `0x00101111`!) |
| `20, 24, 28` | `0x11100000` | `0x40008FF0(uVar2)` called by `0x40009104` | `ISP_11` sub-block clocks: bit 20 always mirrors `uVar2`; bit 24 mirrors `uVar2` if `0xF0110CA0[0] \| 0xF0110B44[0]`; bit 28 mirrors `uVar2` if `0xF0110AF8[0]` |

### 4.4 `0xF000_001C` (`SYS_CLK_PERI_DIV0`, boot=`0x11111111`, live PTP=`0x00000001`)
Managed by `0x40008504`/`0x40008648` slots `8..15`, `0x40009104`, `0x40043CFC`, `0x40009DC4`, `0x402D0B7C`, `0x402D0CC4`:

| Bit(s) | Slot | Writers | Controlled Subsystem / Mode Meaning |
|---|---|---|---|
| `0` | `8` | Always `1` in `0x40009104`; preserved by `0x40043CFC` (`0xFEEEEEEF`) | Always-on peripheral bus nibble 0 (`0x00000001` in live PTP) |
| `4` | `9` | `b3\|b2\|b1\|b0\|b17\|b29\|b28` in `0x40009104`; cleared in `0x40043CFC` | `DISP_18` / `ISP_11` liveview & still RAW capture path (`0x1` / `0x10008000`) |
| `8` | `10` | `b17\|b29\|b28` in `0x40009104`; cleared (`&= ~0x100`) in `0x40009DC4`, `0x402D0B7C`, `0x402D0CC4`, `0x40043CFC` | Still-RAW / `ISP_11` active processing clock; **must be CLEARED (`&= ~0x100`) during `ISP_11` SRAM LUT (`0xF300_0000`/`0xF310_0000`) load/read**! |
| `12` | `11` | `b30\|b17\|b29\|b28` in `0x40009104`; cleared in `0x40043CFC` | Still-RAW / sensor-capture pipeline bit |
| `16` | `12` | `b25\|b24\|b30\|b17\|b29\|b28` in `0x40009104`; cleared in `0x40043CFC` | Enabled for both `MEDIA_1B` (`0x0124_0000` -> bit 24) and still RAW (`0x10008000` -> bit 28) |
| `20` | `13` | `b25\|b5` in `0x40009104`; cleared in `0x40043CFC` | Liveview / dual-plane route bit (`route_mask` bits 5 or 25) |
| `24` | `14` | Cleared in `0x40043CFC` (`0xFEEEEEEF`) | Peripheral slot 14 (unreferenced by `0x40009104`) |
| `28` | `15` | `b15\|b1\|b29` in `0x40009104`; cleared in `0x40043CFC` | Still RAW (`bit 15`) / display route (`bit 1` or `29`) clock |

### 4.5 `0xF000_0020` (`SYS_CLK_PERI_DIV1`, boot=`0x01111111`, live PTP=`0x00000101`)
Managed by `0x40008504`/`0x40008648` slots `16..23` (`32` read sites, `34` write sites — highest fanout in `SYS_CLK`):

| Bit(s) | Slot | Writers | Controlled Subsystem / Mode Meaning |
|---|---|---|---|
| `0` | `16` | Always `1` in `0x40009104`; toggled `0 -> 1 -> 0` in `0x40009DC4`, `0x402D0B7C`, `0x402D0CC4`; cleared in `0x40043CFC` | **`ISP_11` register/LUT access gate** (`1` in normal operation; `0x402D0B7C` pulses `0 -> 1` after clearing `0x1C[8]` and `0x14[17:16]` to unlock `0xF300_0000`/`0xF310_0000` SRAM LUT writes!) |
| `4` | `17` | `b13\|b21\|b20` in `0x40009104`; `0x402D6B58` (`param==0`: `\|= 0x10`, `param!=0`: `&= ~0x10`) | **`MEDIA_1B` / `CTRL_F4` & `DISP_18` masked-route clock** (`route_mask` bits `21:20` = `0x0030_0000` for JPEG codec, or `0x402D17CC` -> `0x402D6B58`) |
| `8` | `18` | Always `1` in `0x40009104`; toggled `0 -> 1` in `0x402C9C0C`, `0x402C9DA8`, `0x402C9F44`, `0x402CA258`, `0x402CA2C4` | **`ISP_12` front-end / capture gate clock** (`0x402CA258`/`0x402CA2C4` clear bit 8 while writing `0xF0120000/08/E4`, then set bit 8 `\|= 0x100` to latch/enable!) |
| `12` | `19` | `b15\|b3\|b2\|b1\|b0` in `0x40009104`; preserved by `0x40043CFC` | **`DISP_18` / `ISP_11` primary pixel/liveview & still RAW clock** |
| `16` | `20` | `0x40008504(0x14, 0)` in `0x402BF670`, `0x402DBFCC`, `0x402DD8FC`, `0x402D72E8..0x402DE61C`; `b23\|b2\|b7\|b6\|b5\|b4` in `0x40009104` | **`DISP_18` (`0xF018_00E0` busy/clear & `ISP_11` scaler/Plane0/1) clock** — enabled via `0x40008504(0x14, 0)` before polling/clearing `0xF018_00E0`! |
| `20` | `21` | `b15\|b14\|b22\|b2\|b11\|b10\|b8` in `0x40009104`; cleared in `0x40043CFC` | `DISP_18` / `ISP_11` secondary route & still-RAW (`bit 15`) clock |
| `24` | `22` | `b23\|(b15 & !b_disp_fmt)\|b25\|b13\|b12\|b19\|b18\|b17\|b16` in `0x40009104`; cleared in `0x40043CFC` | Extended pipeline / codec / `MEDIA_1A` / capture clock (`route_mask` bit 23/25 or `0x0124_0000` -> `0x0100_0111`) |
| `28` | `23` | Cleared in `0x40043CFC` (`0xEEEEEFFE`) | Peripheral slot 23 (unreferenced by `0x40009104`) |

### 4.6 `0xF000_0024` (`SYS_CLK_PERI_DIV2`, boot=`0x00001111`, live PTP=`0x00001114`)
| Bit(s) | Mask | Writers | Controlled Subsystem / Mode Meaning |
|---|---|---|---|
| `2:0` | `0x00000007` | `0x402B0998` (`BIC #7 \| mode_div`); preserved by `0x40009A34` (`& 7`) | **Display pixel-clock divider** (`1` = EVF/panel variant, `0`/`2` = TV/NTSC/PAL, `4` = LCD `320x240` active in live USB-PTP `0x1114`) |
| `4, 8` | `0x00000110` | Always set (`\|= 0x110`) in `0x40009A34` | Display / `ISP_19` scanout clocks (active in live PTP `0x1114`) |
| `9, 13:12, 16` | `0x00013200` | Preserved by `0x40009A34`; **`[13:12]` cleared (`BIC #0x3000`) by `0x402C8664` / `0x402C8A40`** when `*0x403F3E18 == 1` | Display/audio mux bits; `ISP_15` (`AUDIO_PCM`) pinmux/I2S mode clears bits `[13:12]` |

### 4.7 `0xF000_0028` (`SYS_CLK_PERI_DIV3`, boot=`0x00111111`, live PTP=`0x01010101`)
Managed by `0x40008504`/`0x40008648` slots `24..31`, `0x40009A34`, `0x402B0998`, `0x402B5B9C`, and read by `0x402BE408`:

| Bit(s) | Slot | Writers / Readers | Controlled Subsystem / Mode Meaning |
|---|---|---|---|
| `0` | `24` | Always `1` in `0x40009A34`; `0x402B5B9C` (`\|= 1`) | Display core / Plane 0 clock |
| `4` | `25` | `0x40009A34`: `ISP19_R000[9] \| ISP19_R000[10]` | EVF / secondary display output bit (`0` in stock LCD USB-PTP) |
| `8` | `26` | Always `1` in `0x40009A34`; `0x40008504(0x1A, 0)` in `0x402C8664`/`0x402C8A40`; **read by `0x402BE408` (`disp_wait_lcd_vsync`)** | **LCD VSYNC / Display & `ISP_15` clock** (`0x402BE408` skips VSYNC poll if bit 8 == 0!) |
| `12` | `27` | `0x40009A34`: `ISP19_R000[8]` | Display output mode bit (`0` in stock LCD USB-PTP) |
| `16` | `28` | `0x40009A34`: sticky `r28[16] \| ISP19[17] \| ISP19[16] \| ~ISP19[15]`; `0x40008504(0x1C, 0)` in `0x402C78BC`, `0x402C8664`, `0x402C8A40`; **`0x40008648(0x1C, 0)` in `0x402C9434`** | **Audio (`ISP_15` `AUDIO_PCM`) & Display sticky gate** — `0x402C7CAC` sets `ISP19_R000` bits `16:15` (`0x18000`) to lock it on; `0x402C9434` gates it off when audio stops |
| `20` | `29` | `0x40009A34`: `~ISP19[14] \| ~ISP19[13] \| ~ISP19[12]` | Inverted LCD backlight/panel gate (`0` when `ISP19_R000 & 0x7000 == 0x7000` LCD active; `1` when LCD planes off) |
| `24` | `30` | Always `1` in `0x40009A34`; `0x40008504(0x1E, 0)` in `0x402C8664`/`0x402C8A40` | Display / `ISP_15` I2S mode clock (`1` in live PTP) |
| `28` | `31` | `0x40009A34`: `ISP19_R000[27]` | Auxiliary display/3A gate (`0` in live PTP) |
| `29` | — | `0x40009A34`: `ISP19_R000[10]`; `0x402B0998`: `ORR`/`BIC` `0x20000000` | Display timing alternate clock (`0` in live LCD PTP) |

### 4.8 Module Gate Banks `0xF000_002C..0xF000_0040` (`SYS_CLK_MOD_GATE0..5`)
| Register | Boot (`0x40009CF8`) | Live PTP | Writers & Bit Mapping |
|---|---|---|---|
| `0xF000_002C` (`MOD_GATE0`) | `0` | `0x00000002` | `0x4000E604(1)` sets bit 1 (`0x2`) in `soc_init_peripherals` (`0x40009C34`) |
| `0xF000_0030` (`MOD_GATE1`) | `0` | `0x00000000` | Slots `32..39` in `0x40008504`/`0x40008648` (no direct callers in ROM; unused/gated off) |
| `0xF000_0034` (`MOD_GATE2`) | `0` | `0x00000000` | `0x40009104` sets bit 0 (`0x1`) when `route_mask` bit 22 (`0x00400000`) or bit 23 (`0x00800000`) is set (`MEDIA_1B` / `DISP_18` scaler/codec path) |
| `0xF000_0038` (`MOD_GATE3`) | `0` | `0x00000003` | **`GP_DMA` / `USB_BUS` gate**: `0x402E8B94(0)` (`gp_dma_usb_fifo_transfer`) executes `(*0xF000_0038 & ~0x13) \| 3`, enabling bits `1:0` (`0x3`) and clearing bit 4 (`0x10`) |
| `0xF000_003C` (`MOD_GATE4`) | `0` | Not probed | Cleared to `0` at boot by `0x40009CF8`; no runtime writers |
| `0xF000_0040` (`MOD_GATE5`) | `0` | `0x00000000` | **`ISP_11` sub-block gates** (`0x40008FF0`): bit 16 (`0x00010000`) enabled if `0xF0110A54[0]` (when `CA0/B44` are 0); bit 20 (`0x00100000`) enabled if `0xF0110CA0[0] \| 0xF0110B44[0]`; bit 24 (`0x01000000`) enabled if `0xF0110AF8[0]` |

---

## 5. Explicit Per-Peripheral Gate & Bringup Requirements

1. **`ISP_11` SRAM LUT Access (`0xF300_0000` / `0xF310_0000`, `0x402D0B7C` / `0x402D0CC4` / `0x40009DC4`)**:
   - **Save**: `0xF000_001C & 0x100`, `0xF000_0014`, `0xF000_0020`.
   - **Unlock**: Clear `0xF000_0020` bit 0 (`&= ~1`), clear `0xF000_001C` bit 8 (`&= ~0x100`), clear `0xF000_0014` bits `[17:16]` (`&= ~0x30000`), then set `0xF000_0020` bit 0 (`|= 1`).
   - **Pulse & Write**: Toggle `0xF011_0000 = 0 -> 1`, set `0xF011_0310 = lut_bank`, `0xF011_0300 = 1` (write) or `0` (read via `0xF011_0304=1` polling `0xF011_0314`), copy words into `0xF300_0000..07FC` / `0xF310_0000..051C`.
   - **Restore**: Clear `0xF000_0020` bit 0 (`&= ~1`), restore `0xF000_0014`, `0xF000_0020`, and `0xF000_001C |= (saved & 0x100)`.

2. **`MEDIA_1B` / `CTRL_F4` Codec (`0x402BF670`, `0x402D2D68`, `0x402DB954`, `0x402DBFCC`, `0x40009104`)**:
   - **Drain `DISP_18` (`0x402BF670`, `0x402DBFCC`)**: Enable `0xF000_0020` bit 16 (`0x0001_0000`) via `0x40008504(0x14, 0)` while clearing/polling `0xF018_00E0 == 0`, then restore `0xF000_0020` (or `0x40008648(0x14, 0)`).
   - **JPEG Route**: Call `0x40009104` with `0x0020_0000` (decode init `0x402DB954`), `0x0030_0000` (encode `0x402E2118` via `0x402D17CC`), or `0x0124_0000` (encode `0x402BF670`). `route_mask` bits `[21:20]` enable `0xF000_0020` bit 4 (`0x10`, or via `0x402D6B58(0)`); bit 22 enables `0xF000_0034` bit 0 (`0x1`) + `0xF000_0020` bit 20; bits `25:24` enable `0xF000_0018` bits `8, 12` (`0x1100`) and `0xF000_001C` bit 16 (`0x10000`).

3. **`DISP_18` & `ISP_19` Display Scanout (`0x40009A34`, `0x40009BD0`, `0x402B0998`, `0x402B5B9C`, `0x402BE408`, `0x402D17CC`, `0x402D72E8..0x402DE61C`)**:
   - `0x402B0998` configures `0xF000_0018 |= 1`, `0xF000_0024[2:0]` (`4` for LCD `320x240`), `0xF000_0028` bit 29, and calls `0x40009BD0` (`0x40009A34`) to set `0xF000_0024 |= 0x110` and `0xF000_0028` (`0x01010101` for LCD `0xF019_0000 = 0x700D`).
   - `0x402BE408` (`disp_wait_lcd_vsync`) requires `0xF000_0028` bit 8 (`0x100`) set before polling `0xF010_055C[25:16]`.
   - `0x402D72E8..0x402DE61C` require `0x40008504(0x14, 0)` (`0xF000_0020` bit 16) before clearing `0xF018_00E0`.

4. **`GP_DMA` & `USB_BUS`/`USB_DEV` (`0x402E8B94`)**:
   - `0x402E8B94(0)` enables `SYS_CLK_MOD_GATE3` (`0xF000_0038`) bits `[1:0]` (`= (*0xF000_0038 & ~0x13) | 3`) concurrently with `USB_BUS` (`0xF00B_0014 = 0x1D`, `0xF00B_0020 = 1`) and `GP_DMA` (`0xF00B_8000..40`).

5. **`AUDIO_1A` (`MEDIA_1A`), `ISP_12`, `ISP_15` (`AUDIO_PCM`), `ISP_13`, `ISP_17`, `ISP_1C`**:
   - **`AUDIO_1A` (`0xF01A_0000`)**: Note `0xF01A` is the image/codec SDRAM DMA engine (`0x402E5860`, `0x402BF670`, `0x402D9B50`) — gated by `0x40008504(0x14, 0)` (`0xF000_0020[16]`) during `DISP_18` drain and `0x40009104` pipeline routing.
   - **`ISP_12` (`0xF012_0000`)**: Frontend & capture gates (`0x402C9C0C`, `0x402C9DA8`, `0x402C9F44`, `0x402CA258`, `0x402CA2C4`) explicitly clear `0xF000_0020` bit 8 (`&= ~0x100`), write `0xF012_0000/0008/00E4`, then set `0xF000_0020` bit 8 (`|= 0x100`).
   - **`ISP_15` (`0xF015_0000`, `AUDIO_PCM` / beeper / I2S)**: Enabled via `0x40008504(0x1A, 0)`, `0x40008504(0x1C, 0)`, and (for I2S/codec mode `*0x403F3E18 == 1`) `0x40008504(0x1E, 0)` + `0xF000_0024 &= ~0x3000` (`0x402C8664`, `0x402C8A40`), plus `0x40009BD0(0xFFFFFFFF, 0x18000, 1)` in `0x402C7CAC` (`0xF000_0028` bits `8, 16, 24`). Torn down via `0x40008648(0x1C, 0)` in `0x402C9434`.
   - **`ISP_13` / `ISP_17` / `ISP_1C`**: Have no dedicated `SYS_CLK` writers of their own; they sit inside the `ISP_11` / `DISP_18` pipeline clock domain controlled by `0x40009CF8` and `0x40009104` (`0xF000_0014`, `0xF000_0018`, `0xF000_001C`, `0xF000_0020`, `0xF000_0040`).

6. **PLL & Bus Divider Configuration (`0x40009CF8`, `0x40044F64`, `0x400087E0`)**:
   - `SYS_CLK_ENABLE` (`0x00 = 1`), `SYS_PLL_CTRL` (`0x04 = 0x00171011`), `SYS_CLK_DIV_SEL` (`0x08 = 0x00011802`, switched under `0x04` bit 8 gate + `300/500 us` delays in `0x40044F64`), and `SYS_CLK_BUS_DIV` (`0x0C = 0x00000303`, selectable `0/2/3` via `0x400087E0`).
