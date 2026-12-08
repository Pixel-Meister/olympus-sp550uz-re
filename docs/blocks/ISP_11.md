# ISP_11 — Main TruePic III Bayer-to-YCbCr Image Signal Processing Pipeline (`0xF011_0000..0xF011_0E0C`)

- **Base Address**: `0xF011_0000`
- **Mapped Window**: `+0x000..+0xE0C` (`649` mapped MMIO registers in `firmware.db`, `121` non-null `src_func` accessors + `0x402D0F54` owning `12` orphan xrefs at `0x402D0FB0..0x402D1034`)
- **Live Sweep Summary (`docs/live_sweep_report.md`, stock USB PTP idle)**:
  - Tier A non-zero: `20 / 53` (`+0x004`, `+0x148`, `+0x14C`, `+0x158`, `+0x21C`, scaler `+0x404..+0x424`, BT.601 CSC `+0x468..+0x488`)
  - Tier U non-zero: `1 / 268` (`+0x3FC = 0x00000001`)
- **Hardware Role**: Complete Bayer RAW to YCbCr/RGB hardware ISP pipeline: lens shading / defect pixel compensation, optical black (OB) & white balance (WB) gains, Bayer CFA demosaicing, dual-SRAM tone/chroma LUTs (`0xF300_0000` / `0xF310_0000`), gamma & edge/NR filtering, post-processing crop, 2D dual-channel display/codec scaler, BT.601 RGB-to-YCbCr CSC matrix, chroma/hue curve, and secondary multi-band 2D detail/NR/3A stages.
- **Boot & Master Sequencer**:
  - Boot initialization: `isp11_init_regs` (`0x4000A710`) zeroes/defaults `640+` words (`+0x024 = 0xFF010000`, `+0x134 = 0x0FFF0FFF`, `+0x138 = 0x00E00020`).
  - Master pipeline configurator: **`0x40081904`** dispatches **`57` sequential stage wrappers** (`0x40081B50..0x40081FBC`) across the full pipeline (`+0x00C..+0xC54` / `+0xE0C`).
  - Indirect table base accessors: Three leaf functions return base pointers into large contiguous tables (which explains why `firmware.db` xrefs saw only `0x4000A710` inside those spans):
    - `0x40045FC0` -> `0xF011_0030` (`64` words `+0x030..+0x12C`, written by `0x40076F64`)
    - `0x40045FE0` -> `0xF011_06A4` (`32` words starting at `+0x6A4`, written by `0x4007A318`)
    - `0x40045FD0` -> `0xF011_0770` (`64` words `+0x770..+0x86C`, written by `0x40076F64`)
  - `SYS_CLK` feedback gate (`0x40008FF0`, called by `sys_clk_disp18_route_pipeline` @ `0x400099A8`): reads bit `0` of `+0xA54`, `+0xAF8`, `+0xB44`, and `+0xCA0` to dynamically gate clock/module mask bits (`0x10000`, `0x100000`, `0x1000000`) in `SYS_CLK 0xF000_0040`.

---

## Register Cluster Summary (`Sum = 649 registers`)

| # | Pipeline Stage / Sub-Block | Offset Range | Regs | Key Accessor Functions | Live PTP Non-Zero |
|---|---|---|---:|---|---|
| 1 | Master Control, Mode, Crop & Timing | `+0x000..+0x02C` | 11 | `0x4004312C`, `0x40044588`, `0x40045F5C`, `0x402CE2CC`, `0x402CFC58`, `0x402D0B7C` | `+0x004 = 0xF1000000` |
| 2 | Lens Shading / Chromatic Table A (64w) | `+0x030..+0x12C` | 64 | `0x4000A710`, `0x40045FC0 -> 0x40076F64 <- 0x40076B9C <- 0x40075880` | `0` |
| 3 | Frame Size, ROI & Pipeline Input Geometry | `+0x130..+0x140` | 5 | `0x402D2D68`, `0x402D39F8`, `0x402D435C`, `0x402E0C90`, `0x402E3C2C` | `0` |
| 4 | Optical Black (OB), WB Gains & R/G/B Pre-Gain Bank | `+0x144..+0x1CC` | 35 | `0x40045AE4`, `0x402CE388..418`, `0x402D0E44`, `0x402D11C4`, `0x402D1328` | `+0x148/14C = 0x02000200`, `+0x158 = 0x00000FFF` |
| 5 | DPC / Bad-Pixel & Lens/Clip Controls | `+0x1D0..+0x21C` | 12 | `0x4004284C`, `0x40046588`, `0x402CE42C`, `0x402CFAB4` | `+0x21C = 0x00000008` |
| 6 | Bayer / CFA Interpolation, DPC & Demosaic | `+0x220..+0x2FC` | 52 | `0x402CE530`, `0x402CEE1C`, `0x402CEF20`, `0x402CEFA8..0x402CF3BC` | `0` |
| 7 | SRAM LUT Window Gates (`0xF300`/`0xF310`) & Tone Gain | `+0x300..+0x31C` | 8 | `0x40009DC4`, `0x402D0B7C`, `0x402D0CC4`, `0x402CF6A8` | `0` |
| 8 | Gamma / Tone-Map, Edge/NR & Chroma Filter | `+0x320..+0x3BC` | 38 | `0x402CB2FC`, `0x402CB324`, `0x402CE688`, `0x402CECD8`, `0x402CF3D0..0x402CF5C4` | `0` |
| 9 | Post-Proc Crop, Trim & Pre-Scaler Gate (`Tier U +0x3FC`) | `+0x3C0..+0x3FC` | 16 | `0x402CE688`, `0x402CFAC8`, `0x402E6184`, `0x402D19BC` | `+0x3FC = 0x00000001` (`Tier U`) |
| 10 | 2D Dual-Channel Display/Codec Scaler & Filter Taps | `+0x400..+0x464` | 25 | `0x402D2D68`, `0x402D39F8`, `0x402DA538`, `0x402E3C2C`, `0x402E641C` | `6` non-zero (`+0x404..+0x424`) |
| 11 | RGB->YCbCr BT.601 CSC Matrix & Chroma/Hue LUTs | `+0x468..+0x520` | 45 | `0x402E832C`, `0x402CF670`, `0x402CF784`, `0x402CFA34`, `0x402D0CC4` | `9` non-zero (`+0x468..+0x488`) |
| 12 | Secondary Edge/Chroma & Misc Pipeline Control | `+0x5C0..+0x5FC` | 8 | `0x402CE42C`, `0x402CED7C`, `0x402CEF7C`, `0x4000A710` | `0` |
| 13 | Dynamic Defect-Pixel List Table (`0x40045FE0`) | `+0x6A0..+0x740` | 25 | `0x40045F70`, `0x40045FE0 -> 0x4007A318 <- 0x40075880` | `0` |
| 14 | Lens Shading / Chromatic Table B (64w, `0x40045FD0`) | `+0x764..+0x870` | 68 | `0x40045F84/F98`, `0x40045FD0 -> 0x40076F64`, `0x402CF5C4` | `0` |
| 15 | Luma/Chroma 2D Detail, NR & Matrix/Window Bank | `+0x878..+0xA44` | 109 | `0x402CE688`, `0x402CF2E4`, `0x402CF8DC`, `0x402CFB78`, `0x402D1580` | `0` |
| 16 | Module-Gated Filter Stages (`0x40008FF0`) & Secondary NR | `+0xA50..+0xCB4` | 124 | `0x40008FF0`, `0x402CFCA8`, `0x402CFEB4`, `0x402D0368`, `0x402D05F8`, `0x402D0918/95C`, `0x402D161C` | `0` |
| 17 | Pipeline Tail Control & Sync | `+0xE00..+0xE0C` | 4 | `0x4000A710`, `0x402CFCA8` | `0` |
| **Total** | | **`+0x000..+0xE0C`** | **649** | **124 accessor functions (121 named/fn + orphan block)** | **`20` Tier A + `1` Tier U non-zero** |

`11 + 64 + 5 + 35 + 12 + 52 + 8 + 38 + 16 + 25 + 45 + 8 + 25 + 68 + 109 + 124 + 4 = 649 registers.`

---

## Detailed Pipeline Clusters & Key Hardware Mechanisms

### Cluster 1: Master Control, Mode, Crop & Timing (`+0x000..+0x02C`, 11 regs)
- **`+0x000`**: Master ISP control / strobe trigger. Pulsed `0 -> 1` by `isp11_load_sram_lut` (`0x402D0B7C`) and cleared/enabled by scaler/mode drivers (`0x402D2D68..0x402E416C`, `0x4004312C`, `0x40043870`).
- **`+0x004` (`ISP11_R004_RW`, live `0xF1000000`)**: Pipeline input format/status (`0x40044588`). High nibble `0xF1` active after boot init.
- **`+0x008`**: Bayer pattern / mode / bypass control (`0x40009104`, `0x40043EA4`, `0x402D6ECC`, `0x402E0C90`).
- **`+0x00C..+0x020` (6 regs)**: Sensor input crop & frame start/size packed by `0x402CE2CC` (`0x40081938 -> 0x40081B50`).
- **`+0x024`**, **`+0x02C`**: `+0x024` initialized to `0xFF010000` by `0x4000A710` and paired with `+0xA44` in `0x402CFC58`; `+0x02C` gated (`0`/`1`) by `0x40045F5C` inside `0x40075880` before loading defect/shading tables.

### Cluster 2: Lens Shading / Chromatic Table A (`+0x030..+0x12C`, 64 regs)
- Contiguous 64-word array (`+0x030..+0x12C`) returned by base pointer accessor `0x40045FC0` (`0xF011_0030`).
- Populated by `0x40076F64` (called from `0x40076B9C <- 0x40075880`): packs two signed 16-bit lens-calibrated correction arrays (`param_1[0..63]` in `[15:0]` and `param_2[0..63]` in `[31:16]`), with the upper 64 entries (`[64..127]`) written to Cluster 14 (`0xF011_0770`).

### Cluster 3: Frame Size, ROI & Pipeline Input Geometry (`+0x130..+0x140`, 5 regs)
- `+0x130, +0x134, +0x138, +0x13C, +0x140`: Active frame width/height and pipeline stride/clip bounds.
- Boot init (`0x4000A710`): `+0x134 = 0x0FFF0FFF`, `+0x138 = 0x00E00020`. Updated alongside scaler setup by `0x402D435C`, `0x402E0C90`, `0x402D2D68`, `0x402D39F8`, `0x402E3C2C`, and `0x402DBFCC`.

### Cluster 4: Optical Black (OB), WB Gains & R/G/B Pre-Gain Bank (`+0x144..+0x1CC`, 35 regs)
- **`+0x144`..`+0x160` (8 regs)**: OB offsets & white balance gains:
  - **`+0x148`, `+0x14C` (live `0x02000200` each)**: Q9 (`0x200 = 1.0x`) R/Gr and Gb/B white-balance gains written by `isp11_set_wb_gains_q9` (`0x402D0E44`) and read/saved during RAW bypass by `isp11_set_still_raw_bypass` (`0x40045AE4`).
  - **`+0x150`**: Pipeline RAW-bypass / gain mode flag (`0x40045AE4`, `0x40042C78..0x4004351C`).
  - **`+0x158` (`ISP11_R158_RW`, live `0x00000FFF`)**: Clamp/saturation ceiling (`12-bit = 0xFFF`), also saved/restored by `0x40045AE4`.
- **`+0x164..+0x1CC` (27 regs)**: 27-word R/G/B pre-gain / shading matrix written sequentially by `0x402D11C4` (called by `0x40080930`) and selectively updated alongside `+0x148/+0x14C/+0x160` by `0x402D1328`.

### Cluster 5: DPC / Bad-Pixel & Lens/Clip Controls (`+0x1D0..+0x21C`, 12 regs)
- Contiguous `+0x1D0..+0x1DC` (4 regs) + `+0x200..+0x21C` (8 regs).
- **`+0x1D0..+0x1DC`**: Written by `0x402CE42C` (stage 6 of `0x40081904`).
- **`+0x208..+0x210`**: Dynamic threshold/clip parameters (`0x4004284C`).
- **`+0x218`**: Mode/sync bitfield paired with `+0x150` (`0x40042C78..0x4004351C`, `0x402DA538`).
- **`+0x21C` (`ISP11_R21C_RW`, live `0x00000008`)**: Defect/bypass gate read/modified by `0x40045AE4`, `0x40046588`, and `0x402CFAB4` (final stage of `0x40081904`).

### Cluster 6: Bayer / CFA Interpolation, DPC & Demosaic (`+0x220..+0x2FC`, 52 regs)
- Sub-runs `+0x220..+0x228` (3 regs), `+0x230..+0x274` (18 regs), `+0x27C..+0x2E4` (27 regs), `+0x2F0..+0x2FC` (4 regs).
- Programmed sequentially by `0x40081904` stages `7..23`:
  - `0x402CE530` (`+0x220..+0x250`, `+0x9F4`) — CFA edge-directed demosaic thresholds.
  - `0x402CEFA8` (`+0x254..+0x260`), `0x402CF01C` (`+0x264..+0x270`), `0x402CF090` (`+0x27C, +0x518`), `0x402CF0C8` (`+0x280..+0x294`).
  - `0x402CF2E4` (`+0x298..+0x2A8` + `+0xA20..+0xA28`), `0x402CF388/3A8/3BC` (`+0x2AC..+0x2B4`), `0x402CEF20` (`+0x2B8..+0x2C0`), `0x402CEE1C` (`+0x2C4..+0x2E0`, `+0x2F0..+0x2F4`).
  - `0x4004284C` (`+0x2F8..+0x2FC`).

### Cluster 7: SRAM LUT Window Gates (`0xF300_0000` / `0xF310_0000`) & Tone Gain (`+0x300..+0x31C`, 8 regs)
- **`+0x300` (`ISP11_LUT_WIN_EN`)**, **`+0x304`**, **`+0x310` (`ISP11_LUT_BANK_SEL`)**, **`+0x314`**:
  - Gated by **`isp11_load_sram_lut` (`0x402D0B7C`)**, **`0x402D0CC4`**, and **`0x40009DC4`**.
  - **Exact Hardware Unlock Sequence (`0x402D0B7C`)**:
    1. Save `SYS_CLK 0xF000_001C[8]`, `0xF000_0014`, `0xF000_0020`.
    2. Clear `0xF000_0020[0]=0`, clear `0xF000_001C[8]=0`, clear `0xF000_0014[17:16]=0`, set `0xF000_0020[0]=1`.
    3. Pulse `ISP_11 +0x000 = 0` then `1`.
    4. Write **`+0x310 = bank`** and **`+0x300 = 1`** to map the LUT SRAM windows into CPU address space:
       - **`0xF300_0000..0xF300_07FC`**: 511/512-word **Gamma / Tone Curve LUT** (`0x40346D1C` ROM table via `isp11_select_color_luts` @ `0x400886D0`, matching `coach-soc/src/isp11_luts.rs` `ISP11_LUT0_DEFAULT`).
       - **`0xF310_0000..0xF310_051C`**: 327/328-word **Chroma / Color LUT** (`0x4034751C` ROM table, matching `ISP11_LUT1_DEFAULT`).
    5. Clear `+0x300[0] = 0` and restore `SYS_CLK` registers (`0xF000_0014`, `0xF000_0020`, `0xF000_001C`).
- **`+0x308, +0x30C, +0x318, +0x31C` (4 regs)**: Tone/LUT slope and knee controls written by `0x402CF6A8` (`0x40081A3C -> 0x40088798`).

### Cluster 8: Gamma / Tone-Map, Edge/NR & Chroma Filter (`+0x320..+0x3BC`, 38 regs)
- Programmed by `0x40081904` stages `8, 12, 24..31`:
  - `0x402CEDF0` (`+0x320`), `0x402CF3D0` (`+0x324..+0x32C`), `0x402CF42C` (`+0x330..+0x338`), `0x402CE42C` (`+0x33C..+0x340`), `0x402CECD8` (`+0x344..+0x358`), `0x402CF488/49C` (`+0x35C..+0x360`), `0x402CF4B0` (`+0x364..+0x380`), `0x402CF584/598/5C4` (`+0x384..+0x38C`), `0x402CE688` (`+0x390..+0x3A4`).
  - **`+0x3B0`**: Read/written by `0x40046588`.
  - **`+0x3B4` & `+0x3B8`**: Coupled directly to `ISP_12` mode configurators (`0x402C9C0C..0x402CA0E4`) via `0x402CB2FC` and `0x402CB324`.

### Cluster 9: Post-Proc Crop, Trim & Pre-Scaler Gate (`+0x3C0..+0x3FC`, 16 regs)
- **`+0x3C0..+0x3F0` (13 regs)**: Post-ISP crop/format window written by `0x402CFAC8` and `0x402E6184` (and `+0x3C0` mode/trigger updated by `0x402D2D68`, `0x402D6ECC`, `0x402E0C90`, `0x402DA538`).
- **`+0x3F4`, `+0x3F8` (2 regs)**: Chroma/edge trim tail written by `0x402CE688`.
- **`+0x3FC` (`Tier U`, live `0x00000001`)**: Sits in the final word slot of `+0x3C0..+0x3FC` immediately preceding `ISP11_SCALER_CTRL` (`+0x400`), with no static ROM xrefs outside `0x4000A710` indirect/skip paths. Given that the downstream scaler (`+0x404..+0x424`) and BT.601 CSC (`+0x468..+0x488`) are active in PTP idle for LCD liveview/OSD scaling, `+0x3FC = 1` acts as the **post-proc / scaler input path enable gate** (holding `1` during active scaler readout).

### Cluster 10: 2D Dual-Channel Display/Codec Scaler & Filter Taps (`+0x400..+0x464`, 25 regs)
- **`+0x400..+0x430` (13 regs)**: Programmed by `disp_set_scaler_cfg` (`0x402E3C2C`) and `isp11_set_dual_scaler_regs` (`0x402E641C`). Active in live PTP idle (`6` non-zero regs):
  - `+0x404` (`ISP11_SCALER_IN_SIZE`): `0x01E002D0` (`720 x 480` input)
  - `+0x408` (`ISP11_SCALER_OUT_SIZE`): `0x00020002` (2x2 / downsample / phase ratio)
  - `+0x410` (`ISP11_R410_RW`): `0x007F0071`
  - `+0x414` (`ISP11_R414_RW`): `0x01000100` (1:1 H/V scale step `0x100`)
  - `+0x418` (`ISP11_R418_RW`): `0x00AF00D0`
  - `+0x424` (`ISP11_R424_RW`): `0x000001FF`
- **`+0x438, +0x43C` (2 regs)**: `+0x43C` synced with `ISP_12` mode switches via `0x402CB310` and `0x402E1BBC`.
- **`+0x440..+0x464` (10 regs)**: 2D polyphase scaler tap coefficients programmed by `0x402DA538` (`+0x444..+0x464`).

### Cluster 11: RGB->YCbCr BT.601 CSC Matrix & Chroma/Hue LUTs (`+0x468..+0x520`, 45 regs)
- **`+0x468..+0x488` (9 regs, live PTP ALL non-zero!)**: Signed 9-bit **3x3 RGB-to-YCbCr BT.601 Color Space Conversion (CSC) Matrix** written by `0x402E832C` (scaled by `256` / `128`):
  - Row 0 (`Y`  = `0.299 R + 0.587 G + 0.114 B`): `0x026` (`+38`), `0x04B` (`+75`), `0x00F` (`+15`) -> sum = `128`
  - Row 1 (`Cb` = `-0.169 R - 0.331 G + 0.500 B`): `0x1EA` (`-22`), `0x1D6` (`-42`), `0x040` (`+64`) -> sum = `0`
  - Row 2 (`Cr` = `0.500 R - 0.419 G - 0.081 B`): `0x040` (`+64`), `0x1CA` (`-54`), `0x1F6` (`-10`) -> sum = `0`
- **`+0x48C..+0x520` (36 regs)**: Chroma/Hue gain & 14-step piecewise curve tables:
  - `+0x48C, +0x4FC`: Written by `0x402CF670`.
  - `+0x490..+0x4C4` (14 regs): 14-point piecewise chroma/gamma gain curve (`[0x80..0x2000]`) written by `0x402CF784` (`0x40081A44`).
  - `+0x4C8..+0x4F0` (11 regs): Written alongside SRAM LUT loads by `0x402D0CC4`.
  - `+0x4F4`: Written by `0x402CE688`; `+0x518` by `0x402CF090`; `+0x520` by `0x4000A710`.
  - `+0x500..+0x514` (6 regs): 3x3 post-CSC color/hue adjust matrix (`[0x200, 0, 0]` unity) written by `0x402CFA34` (`0x40081A60`).

### Cluster 12: Secondary Edge/Chroma & Misc Pipeline Control (`+0x5C0..+0x5FC`, 8 regs)
Mapped offsets: `+0x5C0..+0x5D4` (6 regs), `+0x5F0` (1 reg), `+0x5FC` (1 reg).
- Written during early `0x40081904` stages: `+0x5C0..+0x5C8` by `0x402CE42C`, `+0x5CC..+0x5D4` by `0x402CED7C`, `+0x5F0` by `0x402CEF7C`, and `+0x5FC` by `0x4000A710`.

### Cluster 13: Dynamic Defect-Pixel List Table (`+0x6A0..+0x740`, 25 regs)
Mapped offsets: `+0x6A0..+0x6E0` (17 regs) and `+0x724..+0x740` (8 regs).
- **`+0x6A0`**: Defect-pixel table control/count written by `0x40045F70` (`0x4007A318` sets `0x00011001`, `0x40075880` clears to `0`).
- **`+0x6A4..+0x740`**: Accessed via base pointer `0x40045FE0` (`0xF011_06A4`) in `0x4007A318` (`0x40075880`), which writes up to `32` defect coordinate entries (`(coord - 7) | 0x10000`, unused slots filled with `0xFFFFFFFF`).

### Cluster 14: Lens Shading / Chromatic Table B (`+0x764..+0x870`, 68 regs)
Mapped offsets: `+0x764..+0x870` (every 4-byte word).
- **`+0x764` (`0x40045F98`) & `+0x768` (`0x40045F84`)**: Table B control (`0`) & gain scale (`0x40`) programmed by `0x4007A318`.
- **`+0x76C`**: Initialized by `0x4000A710`.
- **`+0x770..+0x86C` (64 regs)**: Upper half (`[64..127]`) of the signed 2x16-bit lens shading/chromatic array written via base pointer `0x40045FD0` (`0xF011_0770`) by `0x40076F64 <- 0x40076B9C`.
- **`+0x870`**: Paired with `+0x38C` in `0x402CF5C4` (`0x40081A28`).

### Cluster 15: Luma/Chroma 2D Detail, NR & Matrix/Window Bank (`+0x878..+0xA44`, 109 regs)
Sub-runs: `+0x878..+0x8CC` (22 regs), `+0x8D4..+0x9F4` (73 regs), `+0x9FC..+0xA28` (12 regs), `+0xA40..+0xA44` (2 regs).
- Programmed by the latter half of `0x40081904` and auxiliary table writers:
  - `+0x88C..+0x8CC` (17 regs): `0x402CFB78` (`0x40081A68`).
  - `+0x8D4..+0x8FC` (11 regs): `0x402D1580` (`0x4008A244` caller?).
  - `+0x900..+0x98C` (36 regs): Static init LUT (`0x4000A710`).
  - `+0x990..+0x99C`, `+0x9D8..+0x9EC`, `+0xA00..+0xA1C` (18 regs): Multi-band NR/edge filter parameters written by `0x402CE688` (`0x40081970 -> 0x40083968`).
  - `+0x9A0..+0x9D4` (14 regs): Packed 16-bit threshold pairs written by `0x402CF8DC` (`0x40081A4C`).
  - `+0x9F0..+0x9F4`: `0x402CE530`; `+0xA20..+0xA28`: `0x402CF2E4`; `+0xA44`: `0x402CFC58` (`0x40081AE0`).

### Cluster 16: Module-Gated Filter Stages (`0x40008FF0`) & Secondary NR/Sharpen (`+0xA50..+0xCB4`, 124 regs)
Sub-runs: `+0xA50..+0xA7C` (12), `+0xAA0..+0xAB8` (7), `+0xAC0..+0xB00` (17), `+0xB10..+0xB4C` (16), `+0xB60..+0xBE8` (35), `+0xBF0..+0xC2C` (16), `+0xC40..+0xC54` (6), `+0xC74..+0xC94` (9), `+0xCA0..+0xCB4` (6).
- Four sub-modules expose bit `0` enable flags checked by `0x40008FF0` to drive `SYS_CLK 0xF000_0040`:
  - **`+0xA54..+0xA7C` (11 regs, + `+0xE04..+0xE0C`)**: Packed 4-bit nibble LUTs and `[15:0]` thresholds written by `0x402CFCA8` (`0x40081A70`). **`+0xA54[0]`** gated by `0x40008FF0`.
  - **`+0xAA0..+0xAB8` (7 regs)**: Written by `0x402D161C` (`0x40081A80`); `+0xAA0` also accessed by `0x40045AE4` / `0x40046588`.
  - **`+0xAC0..+0xB00` (17 regs)**: 12x 11-bit signed (`0x7FF`) filter taps + 5 control words written by `0x402CFEB4` (`0x40081A78`). **`+0xAF8[0]`** gated by `0x40008FF0`.
  - **`+0xB10..+0xB4C` (16 regs)**: 4x3 = 12 signed 11-bit (`0x7FF`) matrix/filter taps + 4 control words written by `0x402D0368` (`0x40081A88`). **`+0xB44[0]`** gated by `0x40008FF0`.
  - **`+0xB60..+0xBE8` (35 regs)**: 4-channel piecewise curve/threshold bank (`8 + 9 + 9 + 9` packed 16-bit words) written by `0x402D05F8` (`0x40081A90`).
  - **`+0xBF0..+0xC2C` (16 regs) & `+0xC74..+0xC94` (9 regs)**: Static init (`0x4000A710`) filter/window banks.
  - **`+0xC40..+0xC48` (3 regs) & `+0xC4C..+0xC54` (3 regs)**: Paired 3-word trailing stages written by `0x402D0918` (`0x40081A98`) and `0x402D095C` (`0x40081AA0`).
  - **`+0xCA0..+0xCB4` (6 regs)**: Final gated stage; **`+0xCA0[0]`** checked first by `0x40008FF0`.

### Cluster 17: Pipeline Tail Control & Sync (`+0xE00..+0xE0C`, 4 regs)
- **`+0xE00`**: Initialized by `0x4000A710`.
- **`+0xE04, +0xE08, +0xE0C`**: Packed 16-bit tail configuration words written at the end of `0x402CFCA8` (`0x40081A70`).
