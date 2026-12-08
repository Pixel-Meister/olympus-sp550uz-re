# Epoch B Temporal & Boundary Probing Report

Generated: `2026-12-07 03:19 UTC` by `scripts/analyze_epoch_b_diff.py`

## 1. Executive Summary

- **States with temporal samples (`t0`/`t100`/`t550`)**: 4 / 5
- **Total temporal register mutations observed**: **45**
- **Total latched active-state configs (`t0 == t100 == t550`, changed vs idle)**: **294**
- **Boundary slack regions analyzed**: **19** blocks (`+0x40..+0x100` clamped to `is_safe_bridge_peek_range`)
- **Boundary discoveries (non-zero, cross-state diff, or temporally volatile)**: **9**

## 2. Temporal Sampling & `bridge_busy` (400 ms) Window Audit

| State | Samples | `offset_ms` Timeline | Pre-`t550` Quiet Gap (ms) | `bridge_busy` Cleared (>=400 ms)? | Volatile | Latched Active |
|---|---|---|---|---|---|---:|---:|
| `idle_usb_ptp` | `t0` only | `0.0` | `N/A` | `N/A` | 0 | 0 |
| `standalone_idle_display` | t0, t100, t550 | t0@0.0ms (dur 243.2ms), t100@243.2ms (dur 236.5ms), t550@929.8ms (dur 241.9ms) | 450.1 | YES | 1 | 12 |
| `live_view` | t0, t100, t550 | t0@0.0ms (dur 242.4ms), t100@242.4ms (dur 245.9ms), t550@938.4ms (dur 236.9ms) | 450.1 | YES | 21 | 114 |
| `still_capture_develop` | t0, t100, t550 | t0@0.0ms (dur 239.5ms), t100@239.6ms (dur 243.2ms), t550@932.9ms (dur 241.7ms) | 450.1 | YES | 1 | 56 |
| `media1b_movie_audio` | t0, t100, t550 | t0@0.0ms (dur 248.0ms), t100@248.0ms (dur 237.9ms), t550@936.0ms (dur 262.1ms) | 450.1 | YES | 22 | 112 |

## 3. Temporal Diff Matrix (`t0` vs `t100` vs `t550`) — Volatile Status & Counters

### State `standalone_idle_display` (1 volatile, 12 latched)

| Address | Block | Name | Classification | `t0` | `t100` | `t550` |
|---|---|---|---|---|---|---|
| `0xF010055C` | `DMA_ISP_10` | `DMAISP10_LCD_LINE_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00F007B9` | `0x008C03BB` | `0x00AB01FF` |

**Latched active-state configs in `standalone_idle_display` (`t0 == t100 == t550`, differs from idle — 12 registers)**:

| Address | Block | Name | Latched Value |
|---|---|---|---|
| `0xF000001C` | `SYS_CLK` | `SYS_CLK_PERI_DIV0` | `0x00000011` |
| `0xF0000020` | `SYS_CLK` | `SYS_CLK_PERI_DIV1` | `0x00001101` |
| `0xF0000028` | `SYS_CLK` | `SYS_CLK_PERI_DIV3` | `0x21011111` |
| `0xF0180004` | `DISP_18` | `DISP18_WIN_CTRL1` | `0x00000078` |
| `0xF01800D0` | `DISP_18` | `DISP18_CLK_PWR_CTRL` | `0x00020001` |
| `0xF0190000` | `ISP_19` | `ISP19_R000_RW` | `0x0000770D` |
| `0xF0190020` | `ISP_19` | `ISP19_PLANE0_BASE0` | `0x00200000` |
| `0xF0190024` | `ISP_19` | `ISP19_PLANE0_BASE1` | `0x00200000` |
| `0xF0190044` | `ISP_19` | `ISP19_R044_RW` | `0x00000100` |
| `0xF0190144` | `ISP_19` | `ISP19_OSD1_ALPHA_HI` | `0x88488888` |
| `0xF01C06DC` | `ISP_1C` | `ISP1C_R6DC_LIVE` | `0x00000399` |
| `0xF01C06E4` | `ISP_1C` | `ISP1C_R6E4_LIVE` | `0x00000010` |

### State `live_view` (21 volatile, 114 latched)

| Address | Block | Name | Classification | `t0` | `t100` | `t550` |
|---|---|---|---|---|---|---|
| `0xF0100550` | `DMA_ISP_10` | `DMAISP10_TG_PHASE_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x000100E4` | `0x00010020` | `0x000100EF` |
| `0xF0100558` | `DMA_ISP_10` | `DMAISP10_VD_HD_CNT_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00C40946` | `0x00000E20` | `0x00CF0ED5` |
| `0xF010055C` | `DMA_ISP_10` | `DMAISP10_LCD_LINE_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00040384` | `0x00990274` | `0x001B0402` |
| `0xF0100560` | `DMA_ISP_10` | `DMAISP10_R560_LIVE` | `transient_pulse (t100 spike)` | `0x000C8000` | `0x0A07C000` | `0x000C8000` |
| `0xF0100564` | `DMA_ISP_10` | `DMAISP10_R564_LIVE` | `transient_pulse (t100 spike)` | `0x00000061` | `0x00000002` | `0x00000061` |
| `0xF0110A80` | `ISP_11` | `ISP_11+0xA80` | `volatile_continuous (t0!=t100!=t550)` | `0x0010029D` | `0x0076007E` | `0x00320A25` |
| `0xF01200F0` | `ISP_12` | `ISP12_R0F0_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00001001` | `0x00000600` | `0x00000100` |
| `0xF01200F4` | `ISP_12` | `ISP12_DMA3A_CH0_WPTR_RO` | `transient_pulse (t100 spike)` | `0x001CC100` | `0x001CC000` | `0x001CC100` |
| `0xF01200F8` | `ISP_12` | `ISP12_R0F8_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00001001` | `0x00000600` | `0x00000100` |
| `0xF01200FC` | `ISP_12` | `ISP12_DMA3A_CH1_WPTR_RO` | `transient_pulse (t100 spike)` | `0x001CC400` | `0x001CC600` | `0x001CC400` |
| `0xF0180078` | `DISP_18` | `DISP_PLANE0_BASE0` | `bridge_busy_gated (>400ms quiet)` | `0x005E0000` | `0x005E0000` | `0x005A0000` |
| `0xF018007C` | `DISP_18` | `DISP_PLANE0_BASE1` | `bridge_busy_gated (>400ms quiet)` | `0x005E0000` | `0x005E0000` | `0x005A0000` |
| `0xF0180090` | `DISP_18` | `DISP18_R090_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x0000001A` | `0x0000008A` | `0x0000002F` |
| `0xF01800B4` | `DISP_18` | `DISP_PLANE1_BASE0` | `bridge_busy_gated (>400ms quiet)` | `0x002E4000` | `0x002E4000` | `0x00200000` |
| `0xF01800B8` | `DISP_18` | `DISP_PLANE1_BASE1` | `bridge_busy_gated (>400ms quiet)` | `0x002E4000` | `0x002E4000` | `0x00200000` |
| `0xF01800C8` | `DISP_18` | `DISP18_R0C8_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x0000001A` | `0x0000008A` | `0x0000002F` |
| `0xF0190014` | `ISP_19` | `ISP19_R014_RO` | `transient_pulse (t100 spike)` | `0x00000000` | `0x00000001` | `0x00000000` |
| `0xF0190020` | `ISP_19` | `ISP19_PLANE0_BASE0` | `bridge_busy_gated (>400ms quiet)` | `0x00200000` | `0x00200000` | `0x001D0000` |
| `0xF0190024` | `ISP_19` | `ISP19_PLANE0_BASE1` | `bridge_busy_gated (>400ms quiet)` | `0x00200000` | `0x00200000` | `0x001D0000` |
| `0xF0190080` | `ISP_19` | `ISP19_OSD1_BASE` | `bridge_busy_gated (>400ms quiet)` | `0x007DD000` | `0x007DD000` | `0x007C0000` |
| `0xF01A0058` | `AUDIO_1A` | `AUDIO1A_R058_RO` | `bridge_busy_gated (>400ms quiet)` | `0x00000007` | `0x00000007` | `0x00000003` |

**Latched active-state configs in `live_view` (`t0 == t100 == t550`, differs from idle — 114 registers)**:

| Address | Block | Name | Latched Value |
|---|---|---|---|
| `0xF0000014` | `SYS_CLK` | `SYS_CLK_GATE1` | `0x00020000` |
| `0xF0000018` | `SYS_CLK` | `SYS_CLK_GATE2` | `0x00000001` |
| `0xF000001C` | `SYS_CLK` | `SYS_CLK_PERI_DIV0` | `0x00011111` |
| `0xF0000020` | `SYS_CLK` | `SYS_CLK_PERI_DIV1` | `0x00110101` |
| `0xF0000028` | `SYS_CLK` | `SYS_CLK_PERI_DIV3` | `0x21011111` |
| `0xF0000040` | `SYS_CLK` | `SYS_CLK_MOD_GATE5` | `0x00110000` |
| `0xF00800BC` | `GPIO_PINMUX` | `GPIOPINMUX_R0BC_RW` | `0x00FDE000` |
| `0xF0100000` | `DMA_ISP_10` | `DMAISP10_TG_CTRL` | `0x00701170` |
| `0xF0100048` | `DMA_ISP_10` | `DMAISP10_SUB_SHUTTER` | `0x00000018` |
| `0xF0110148` | `ISP_11` | `ISP11_WB_GAIN_RG` | `0x02000148` |
| `0xF011014C` | `ISP_11` | `ISP11_WB_GAIN_GB` | `0x022E0200` |
| `0xF0110150` | `ISP_11` | `ISP11_R150_RW` | `0x00000003` |
| `0xF01101D0` | `ISP_11` | `ISP11_R1D0_WO` | `0x00000001` |
| `0xF01101D4` | `ISP_11` | `ISP11_R1D4_WO` | `0x0002000A` |
| `0xF01101D8` | `ISP_11` | `ISP11_R1D8_WO` | `0x000C0032` |
| `0xF01101DC` | `ISP_11` | `ISP11_R1DC_WO` | `0x00000020` |
| `0xF0110208` | `ISP_11` | `ISP11_R208_WO` | `0x04000000` |
| `0xF011020C` | `ISP_11` | `ISP11_R20C_WO` | `0x09DD05DD` |
| `0xF0110210` | `ISP_11` | `ISP11_R210_WO` | `0x04C80000` |
| `0xF0110218` | `ISP_11` | `ISP11_R218_WO` | `0x00000003` |
| `0xF011021C` | `ISP_11` | `ISP11_DPC_BYPASS_GATE` | `0x00010008` |
| `0xF0110220` | `ISP_11` | `ISP11_R220_WO` | `0x02000064` |
| `0xF0110230` | `ISP_11` | `ISP11_R230_WO` | `0x00000003` |
| `0xF0110234` | `ISP_11` | `ISP11_R234_WO` | `0x00000020` |
| `0xF0110238` | `ISP_11` | `ISP11_R238_WO` | `0x01000040` |
| `0xF011023C` | `ISP_11` | `ISP11_R23C_WO` | `0x00200000` |
| `0xF0110240` | `ISP_11` | `ISP11_R240_WO` | `0x00080080` |
| `0xF0110248` | `ISP_11` | `ISP11_R248_WO` | `0x00200000` |
| `0xF011024C` | `ISP_11` | `ISP11_R24C_WO` | `0x00080080` |
| `0xF0110274` | `ISP_11` | `ISP11_R274_WO` | `0x00000C0C` |
| `0xF0110280` | `ISP_11` | `ISP11_R280_WO` | `0x00000305` |
| `0xF0110284` | `ISP_11` | `ISP11_R284_WO` | `0x000002FB` |
| `0xF0110288` | `ISP_11` | `ISP11_R288_WO` | `0x000002E6` |
| `0xF011028C` | `ISP_11` | `ISP11_R28C_WO` | `0x036A03B0` |
| `0xF0110290` | `ISP_11` | `ISP11_R290_WO` | `0x00000296` |
| `0xF0110294` | `ISP_11` | `ISP11_R294_WO` | `0x03560014` |
| `0xF01102A4` | `ISP_11` | `ISP11_R2A4_WO` | `0x012F03A0` |
| `0xF01102A8` | `ISP_11` | `ISP11_R2A8_WO` | `0x03E300EF` |
| `0xF01102B4` | `ISP_11` | `ISP11_R2B4_WO` | `0x00000004` |
| `0xF01102F8` | `ISP_11` | `ISP11_R2F8_WO` | `0x0FBB0BBB` |
| `0xF0110300` | `ISP_11` | `ISP11_R300_WO` | `0x00000001` |
| `0xF0110308` | `ISP_11` | `ISP11_R308_WO` | `0x0102605A` |
| `0xF011030C` | `ISP_11` | `ISP11_R30C_WO` | `0x0100D05A` |
| `0xF011031C` | `ISP_11` | `ISP11_R31C_WO` | `0x00000018` |
| `0xF0110330` | `ISP_11` | `ISP11_R330_WO` | `0x00010352` |
| `0xF0110334` | `ISP_11` | `ISP11_R334_WO` | `0x000403B6` |
| `0xF0110338` | `ISP_11` | `ISP11_R338_WO` | `0x001F03E8` |
| `0xF0110364` | `ISP_11` | `ISP11_R364_WO` | `0x001001FF` |
| `0xF0110368` | `ISP_11` | `ISP11_R368_WO` | `0x001001FF` |
| `0xF011036C` | `ISP_11` | `ISP11_R36C_WO` | `0x0008012C` |
| `0xF0110370` | `ISP_11` | `ISP11_R370_WO` | `0x001001FF` |
| `0xF0110374` | `ISP_11` | `ISP11_R374_WO` | `0x001001FF` |
| `0xF0110378` | `ISP_11` | `ISP11_R378_WO` | `0x001001FF` |
| `0xF011037C` | `ISP_11` | `ISP11_R37C_WO` | `0x00080140` |
| `0xF0110380` | `ISP_11` | `ISP11_R380_WO` | `0x001001FF` |
| `0xF01103B4` | `ISP_11` | `ISP11_R3B4_WO` | `0x00000003` |
| `0xF01103C0` | `ISP_11` | `ISP11_R3C0_RW` | `0x00000001` |
| `0xF01103C8` | `ISP_11` | `ISP11_R3C8_WO` | `0x00000001` |
| `0xF01103CC` | `ISP_11` | `ISP11_R3CC_WO` | `0x01000000` |
| `0xF01103D4` | `ISP_11` | `ISP11_R3D4_WO` | `0x00000001` |
| `0xF01103D8` | `ISP_11` | `ISP11_R3D8_RW` | `0x01010101` |
| `0xF01103E0` | `ISP_11` | `ISP11_R3E0_WO` | `0x00020000` |
| `0xF01103E4` | `ISP_11` | `ISP11_R3E4_RW` | `0x00010006` |
| `0xF0110404` | `ISP_11` | `ISP11_SCALER_IN_SIZE` | `0x00F00140` |
| `0xF0110408` | `ISP_11` | `ISP11_SCALER_OUT_SIZE` | `0x00F002D0` |
| `0xF0110410` | `ISP_11` | `ISP11_R410_RW` | `0x010A0968` |
| `0xF0110414` | `ISP_11` | `ISP11_SCALER_HV_STEP` | `0x010A042C` |
| `0xF0110420` | `ISP_11` | `ISP11_R420_RW` | `0x0BB90000` |
| `0xF0110424` | `ISP_11` | `ISP11_R424_RW` | `0x00000080` |
| `0xF01109F0` | `ISP_11` | `ISP11_R9F0_WO` | `0x00000020` |
| `0xF01109F4` | `ISP_11` | `ISP11_R9F4_WO` | `0x01000040` |
| `0xF0110A24` | `ISP_11` | `ISP11_RA24_WO` | `0x03A003A0` |
| `0xF0110A28` | `ISP_11` | `ISP11_RA28_WO` | `0x03E303E3` |
| `0xF0120000` | `ISP_12` | `ISP12_FE_CTRL` | `0x00000001` |
| `0xF0120004` | `ISP_12` | `ISP12_R004_RW` | `0x00000070` |
| `0xF0120008` | `ISP_12` | `ISP12_CAP_GATE_CTRL` | `0x00000001` |
| `0xF0120010` | `ISP_12` | `ISP12_R010_WO` | `0x059F0012` |
| `0xF0120014` | `ISP_12` | `ISP12_R014_WO` | `0x14002C0D` |
| `0xF0120024` | `ISP_12` | `ISP12_R024_WO` | `0x000F000F` |
| `0xF0120030` | `ISP_12` | `ISP12_R030_WO` | `0x000F000F` |
| `0xF01200B0` | `ISP_12` | `ISP12_OB_CLAMP_THRESH` | `0x5A0F3C5A` |
| `0xF01200C0` | `ISP_12` | `ISP12_DMA3A_CH0_ADDR` | `0x001CC000` |
| `0xF01200C4` | `ISP_12` | `ISP12_R0C4_RW` | `0x00100100` |
| `0xF01200D0` | `ISP_12` | `ISP12_DMA3A_CH1_ADDR` | `0x001CC400` |
| `0xF01200D4` | `ISP_12` | `ISP12_R0D4_RW` | `0x00100200` |
| `0xF01200D8` | `ISP_12` | `ISP12_R0D8_RW` | `0x00020000` |
| `0xF0180004` | `DISP_18` | `DISP18_WIN_CTRL1` | `0x00000180` |
| `0xF0180008` | `DISP_18` | `DISP18_WIN_XSTART` | `0x00000303` |
| `0xF0180010` | `DISP_18` | `DISP18_WIN_XEND` | `0x00000004` |
| `0xF0180018` | `DISP_18` | `DISP18_WIN_OFFSET_X` | `0x00300000` |
| `0xF018001C` | `DISP_18` | `DISP18_WIN_OFFSET_Y` | `0x00300000` |
| `0xF0180068` | `DISP_18` | `DISP_PLANE0_WIDTH` | `0x000000A0` |
| `0xF018006C` | `DISP_18` | `DISP_PLANE0_HEIGHT` | `0x000000F0` |
| `0xF0180074` | `DISP_18` | `DISP18_R074_RW` | `0x00000001` |
| `0xF0180080` | `DISP_18` | `DISP_PLANE0_POS` | `0x00000001` |
| `0xF0180084` | `DISP_18` | `DISP_PLANE0_BLEND_FLAGS` | `0x000001CF` |
| `0xF01800A4` | `DISP_18` | `DISP_PLANE1_WIDTH` | `0x00000168` |
| `0xF01800A8` | `DISP_18` | `DISP_PLANE1_HEIGHT` | `0x000000F0` |
| `0xF01800B0` | `DISP_18` | `DISP_PLANE1_ALPHA_XOFF` | `0x00000002` |
| `0xF01800C0` | `DISP_18` | `DISP_PLANE1_POS` | `0x000001CF` |
| `0xF01800D0` | `DISP_18` | `DISP18_CLK_PWR_CTRL` | `0x10000110` |
| `0xF01800E0` | `DISP_18` | `DISP18_COMMIT_LATCH` | `0x00000110` |
| `0xF0190000` | `ISP_19` | `ISP19_R000_RW` | `0x0000770D` |
| `0xF0190044` | `ISP_19` | `ISP19_R044_RW` | `0x00000100` |
| `0xF0190144` | `ISP_19` | `ISP19_OSD1_ALPHA_HI` | `0x88488888` |
| `0xF01B0000` | `MEDIA_1B` | `MEDIA1B_CH0_WORD_ADDR` | `0x00240000` |
| `0xF01B0004` | `MEDIA_1B` | `MEDIA1B_CH1_WORD_ADDR` | `0x002D0000` |
| `0xF01B0008` | `MEDIA_1B` | `MEDIA1B_TILE_GEOM` | `0x013F1027` |
| `0xF01B0020` | `MEDIA_1B` | `MEDIA1B_TILE_COUNT` | `0x000000EF` |
| `0xF01B0024` | `MEDIA_1B` | `MEDIA1B_LINE_BYTES_ALIGN` | `0x00000A00` |
| `0xF01B002C` | `MEDIA_1B` | `MEDIA1B_STRIDE_HALF_W` | `0x00000140` |
| `0xF01B0080` | `MEDIA_1B` | `MEDIA1B_CH1_PTR_STATUS` | `0x002D0000` |
| `0xF01C06DC` | `ISP_1C` | `ISP1C_R6DC_LIVE` | `0x00000399` |
| `0xF01C06E4` | `ISP_1C` | `ISP1C_R6E4_LIVE` | `0x00000010` |

### State `still_capture_develop` (1 volatile, 56 latched)

| Address | Block | Name | Classification | `t0` | `t100` | `t550` |
|---|---|---|---|---|---|---|
| `0xF010055C` | `DMA_ISP_10` | `DMAISP10_LCD_LINE_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00F8010F` | `0x004F0669` | `0x00E3044E` |

**Latched active-state configs in `still_capture_develop` (`t0 == t100 == t550`, differs from idle — 56 registers)**:

| Address | Block | Name | Latched Value |
|---|---|---|---|
| `0xF000001C` | `SYS_CLK` | `SYS_CLK_PERI_DIV0` | `0x00010011` |
| `0xF0000020` | `SYS_CLK` | `SYS_CLK_PERI_DIV1` | `0x01011111` |
| `0xF0000028` | `SYS_CLK` | `SYS_CLK_PERI_DIV3` | `0x21011111` |
| `0xF0100000` | `DMA_ISP_10` | `DMAISP10_TG_CTRL` | `0x00700160` |
| `0xF0100004` | `DMA_ISP_10` | `DMAISP10_TG_HTOTAL` | `0x11991199` |
| `0xF0100008` | `DMA_ISP_10` | `DMAISP10_TG_HWIN0` | `0x05921198` |
| `0xF0100010` | `DMA_ISP_10` | `DMAISP10_R010_RW` | `0x05921198` |
| `0xF0100014` | `DMA_ISP_10` | `DMAISP10_R014_RW` | `0x05921198` |
| `0xF0100018` | `DMA_ISP_10` | `DMAISP10_R018_WO` | `0x05921198` |
| `0xF0100020` | `DMA_ISP_10` | `DMAISP10_TG_VTOTAL` | `0x01270000` |
| `0xF0100024` | `DMA_ISP_10` | `DMAISP10_TG_VWIN0` | `0x00230125` |
| `0xF0100104` | `DMA_ISP_10` | `DMAISP10_R104_RW` | `0x80000021` |
| `0xF0100108` | `DMA_ISP_10` | `DMAISP10_R108_WO` | `0x4022FFFF` |
| `0xF0100134` | `DMA_ISP_10` | `DMAISP10_SG_EXPGATE0` | `0x0AE9006C` |
| `0xF0100138` | `DMA_ISP_10` | `DMAISP10_R138_RW` | `0x0945006C` |
| `0xF010013C` | `DMA_ISP_10` | `DMAISP10_R13C_RW` | `0x0945006C` |
| `0xF0100140` | `DMA_ISP_10` | `DMAISP10_R140_RW` | `0x0C8D006C` |
| `0xF0100144` | `DMA_ISP_10` | `DMAISP10_R144_RW` | `0x0C8D006C` |
| `0xF0100154` | `DMA_ISP_10` | `DMAISP10_SG_PULSE_MODE` | `0x11111000` |
| `0xF0100158` | `DMA_ISP_10` | `DMAISP10_R158_RW` | `0x03A4003A` |
| `0xF0100170` | `DMA_ISP_10` | `DMAISP10_R170_WO` | `0x0072063F` |
| `0xF010017C` | `DMA_ISP_10` | `DMAISP10_R17C_WO` | `0x008A008A` |
| `0xF0100180` | `DMA_ISP_10` | `DMAISP10_R180_WO` | `0x0065063F` |
| `0xF0100208` | `DMA_ISP_10` | `DMAISP10_R208_WO` | `0x00200022` |
| `0xF010020C` | `DMA_ISP_10` | `DMAISP10_R20C_WO` | `0x0CCF096F` |
| `0xF0100550` | `DMA_ISP_10` | `DMAISP10_TG_PHASE_RO` | `0x00010026` |
| `0xF0100560` | `DMA_ISP_10` | `DMAISP10_R560_LIVE` | `0x0807C000` |
| `0xF0110008` | `ISP_11` | `ISP11_R008_RW` | `0x00000003` |
| `0xF0110150` | `ISP_11` | `ISP11_R150_RW` | `0x00000002` |
| `0xF0110208` | `ISP_11` | `ISP11_R208_WO` | `0x04000000` |
| `0xF011020C` | `ISP_11` | `ISP11_R20C_WO` | `0x09DD05DD` |
| `0xF0110210` | `ISP_11` | `ISP11_R210_WO` | `0x04C80000` |
| `0xF0110218` | `ISP_11` | `ISP11_R218_WO` | `0x00000002` |
| `0xF01102F8` | `ISP_11` | `ISP11_R2F8_WO` | `0x0FBB0BBB` |
| `0xF011042C` | `ISP_11` | `ISP11_R42C_RW` | `0x00000001` |
| `0xF0110A80` | `ISP_11` | `ISP_11+0xA80` | `0x00000FFF` |
| `0xF0180004` | `DISP_18` | `DISP18_WIN_CTRL1` | `0x00000180` |
| `0xF0180008` | `DISP_18` | `DISP18_WIN_XSTART` | `0x00000303` |
| `0xF0180010` | `DISP_18` | `DISP18_WIN_XEND` | `0x00000004` |
| `0xF0180018` | `DISP_18` | `DISP18_WIN_OFFSET_X` | `0x00300000` |
| `0xF018001C` | `DISP_18` | `DISP18_WIN_OFFSET_Y` | `0x00300000` |
| `0xF0190000` | `ISP_19` | `ISP19_R000_RW` | `0x0000770D` |
| `0xF0190020` | `ISP_19` | `ISP19_PLANE0_BASE0` | `0x00200000` |
| `0xF0190024` | `ISP_19` | `ISP19_PLANE0_BASE1` | `0x00200000` |
| `0xF0190044` | `ISP_19` | `ISP19_R044_RW` | `0x00000100` |
| `0xF0190080` | `ISP_19` | `ISP19_OSD1_BASE` | `0x007DD000` |
| `0xF0190144` | `ISP_19` | `ISP19_OSD1_ALPHA_HI` | `0x88488888` |
| `0xF01B0000` | `MEDIA_1B` | `MEDIA1B_CH0_WORD_ADDR` | `0x00240000` |
| `0xF01B0004` | `MEDIA_1B` | `MEDIA1B_CH1_WORD_ADDR` | `0x002D0000` |
| `0xF01B0008` | `MEDIA_1B` | `MEDIA1B_TILE_GEOM` | `0x013F1027` |
| `0xF01B0020` | `MEDIA_1B` | `MEDIA1B_TILE_COUNT` | `0x000000EF` |
| `0xF01B0024` | `MEDIA_1B` | `MEDIA1B_LINE_BYTES_ALIGN` | `0x00000A00` |
| `0xF01B002C` | `MEDIA_1B` | `MEDIA1B_STRIDE_HALF_W` | `0x00000140` |
| `0xF01B0080` | `MEDIA_1B` | `MEDIA1B_CH1_PTR_STATUS` | `0x002D0000` |
| `0xF01C06DC` | `ISP_1C` | `ISP1C_R6DC_LIVE` | `0x00000399` |
| `0xF01C06E4` | `ISP_1C` | `ISP1C_R6E4_LIVE` | `0x00000010` |

### State `media1b_movie_audio` (22 volatile, 112 latched)

| Address | Block | Name | Classification | `t0` | `t100` | `t550` |
|---|---|---|---|---|---|---|
| `0xF0100550` | `DMA_ISP_10` | `DMAISP10_TG_PHASE_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00010034` | `0x00010069` | `0x000100E2` |
| `0xF0100558` | `DMA_ISP_10` | `DMAISP10_VD_HD_CNT_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00140964` | `0x004902FA` | `0x00C2067D` |
| `0xF010055C` | `DMA_ISP_10` | `DMAISP10_LCD_LINE_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00D40792` | `0x00330452` | `0x00170518` |
| `0xF0100560` | `DMA_ISP_10` | `DMAISP10_R560_LIVE` | `transient_pulse (t100 spike)` | `0x000C8000` | `0x3001E002` | `0x000C8000` |
| `0xF0100564` | `DMA_ISP_10` | `DMAISP10_R564_LIVE` | `transient_pulse (t100 spike)` | `0x00000061` | `0x00000018` | `0x00000061` |
| `0xF0110148` | `ISP_11` | `ISP11_WB_GAIN_RG` | `bridge_busy_gated (>400ms quiet)` | `0x0200015E` | `0x0200015E` | `0x02000156` |
| `0xF011014C` | `ISP_11` | `ISP11_WB_GAIN_GB` | `bridge_busy_gated (>400ms quiet)` | `0x01680200` | `0x01680200` | `0x015E0200` |
| `0xF0110A80` | `ISP_11` | `ISP_11+0xA80` | `volatile_continuous (t0!=t100!=t550)` | `0x0074022B` | `0x00A70DFE` | `0x000F0FFF` |
| `0xF01200F0` | `ISP_12` | `ISP12_R0F0_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00000600` | `0x00000900` | `0x00000000` |
| `0xF01200F4` | `ISP_12` | `ISP12_DMA3A_CH0_WPTR_RO` | `volatile_fast (<=100ms, latched)` | `0x001CC000` | `0x001CC100` | `0x001CC100` |
| `0xF01200F8` | `ISP_12` | `ISP12_R0F8_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00000600` | `0x00000A00` | `0x00000000` |
| `0xF01200FC` | `ISP_12` | `ISP12_DMA3A_CH1_WPTR_RO` | `volatile_fast (<=100ms, latched)` | `0x001CC600` | `0x001CC400` | `0x001CC400` |
| `0xF0180078` | `DISP_18` | `DISP_PLANE0_BASE0` | `bridge_busy_gated (>400ms quiet)` | `0x005E0000` | `0x005E0000` | `0x005A0000` |
| `0xF018007C` | `DISP_18` | `DISP_PLANE0_BASE1` | `bridge_busy_gated (>400ms quiet)` | `0x005E0000` | `0x005E0000` | `0x005A0000` |
| `0xF0180090` | `DISP_18` | `DISP18_R090_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00000075` | `0x000000A4` | `0x00000010` |
| `0xF01800B4` | `DISP_18` | `DISP_PLANE1_BASE0` | `bridge_busy_gated (>400ms quiet)` | `0x002E4000` | `0x002E4000` | `0x00200000` |
| `0xF01800B8` | `DISP_18` | `DISP_PLANE1_BASE1` | `bridge_busy_gated (>400ms quiet)` | `0x002E4000` | `0x002E4000` | `0x00200000` |
| `0xF01800C8` | `DISP_18` | `DISP18_R0C8_RO` | `volatile_continuous (t0!=t100!=t550)` | `0x00000075` | `0x000000A4` | `0x00000011` |
| `0xF0190014` | `ISP_19` | `ISP19_R014_RO` | `volatile_fast (<=100ms, latched)` | `0x00000001` | `0x00000000` | `0x00000000` |
| `0xF0190020` | `ISP_19` | `ISP19_PLANE0_BASE0` | `bridge_busy_gated (>400ms quiet)` | `0x001D0000` | `0x001D0000` | `0x002E4000` |
| `0xF0190024` | `ISP_19` | `ISP19_PLANE0_BASE1` | `bridge_busy_gated (>400ms quiet)` | `0x001D0000` | `0x001D0000` | `0x002E4000` |
| `0xF0190080` | `ISP_19` | `ISP19_OSD1_BASE` | `bridge_busy_gated (>400ms quiet)` | `0x007C0000` | `0x007C0000` | `0x007DD000` |

**Latched active-state configs in `media1b_movie_audio` (`t0 == t100 == t550`, differs from idle — 112 registers)**:

| Address | Block | Name | Latched Value |
|---|---|---|---|
| `0xF0000018` | `SYS_CLK` | `SYS_CLK_GATE2` | `0x00000001` |
| `0xF000001C` | `SYS_CLK` | `SYS_CLK_PERI_DIV0` | `0x00011111` |
| `0xF0000020` | `SYS_CLK` | `SYS_CLK_PERI_DIV1` | `0x01110111` |
| `0xF0000028` | `SYS_CLK` | `SYS_CLK_PERI_DIV3` | `0x21011111` |
| `0xF0000040` | `SYS_CLK` | `SYS_CLK_MOD_GATE5` | `0x00110000` |
| `0xF00800BC` | `GPIO_PINMUX` | `GPIOPINMUX_R0BC_RW` | `0x00FDE000` |
| `0xF0100000` | `DMA_ISP_10` | `DMAISP10_TG_CTRL` | `0x00701170` |
| `0xF0100048` | `DMA_ISP_10` | `DMAISP10_SUB_SHUTTER` | `0x00000028` |
| `0xF0110150` | `ISP_11` | `ISP11_R150_RW` | `0x00000003` |
| `0xF01101D0` | `ISP_11` | `ISP11_R1D0_WO` | `0x00000001` |
| `0xF01101D4` | `ISP_11` | `ISP11_R1D4_WO` | `0x0002000A` |
| `0xF01101D8` | `ISP_11` | `ISP11_R1D8_WO` | `0x000C0032` |
| `0xF01101DC` | `ISP_11` | `ISP11_R1DC_WO` | `0x00000020` |
| `0xF0110208` | `ISP_11` | `ISP11_R208_WO` | `0x04000000` |
| `0xF011020C` | `ISP_11` | `ISP11_R20C_WO` | `0x09DD05DD` |
| `0xF0110210` | `ISP_11` | `ISP11_R210_WO` | `0x04C80000` |
| `0xF0110218` | `ISP_11` | `ISP11_R218_WO` | `0x00000003` |
| `0xF011021C` | `ISP_11` | `ISP11_DPC_BYPASS_GATE` | `0x00010008` |
| `0xF0110220` | `ISP_11` | `ISP11_R220_WO` | `0x02000064` |
| `0xF0110230` | `ISP_11` | `ISP11_R230_WO` | `0x00000003` |
| `0xF0110234` | `ISP_11` | `ISP11_R234_WO` | `0x00000020` |
| `0xF0110238` | `ISP_11` | `ISP11_R238_WO` | `0x01000040` |
| `0xF011023C` | `ISP_11` | `ISP11_R23C_WO` | `0x00200000` |
| `0xF0110240` | `ISP_11` | `ISP11_R240_WO` | `0x00080080` |
| `0xF0110248` | `ISP_11` | `ISP11_R248_WO` | `0x00200000` |
| `0xF011024C` | `ISP_11` | `ISP11_R24C_WO` | `0x00080080` |
| `0xF0110274` | `ISP_11` | `ISP11_R274_WO` | `0x00000C0C` |
| `0xF0110280` | `ISP_11` | `ISP11_R280_WO` | `0x00000305` |
| `0xF0110284` | `ISP_11` | `ISP11_R284_WO` | `0x000002FB` |
| `0xF0110288` | `ISP_11` | `ISP11_R288_WO` | `0x000002E6` |
| `0xF011028C` | `ISP_11` | `ISP11_R28C_WO` | `0x036A03B0` |
| `0xF0110290` | `ISP_11` | `ISP11_R290_WO` | `0x00000296` |
| `0xF0110294` | `ISP_11` | `ISP11_R294_WO` | `0x03560014` |
| `0xF01102A4` | `ISP_11` | `ISP11_R2A4_WO` | `0x012F03A0` |
| `0xF01102A8` | `ISP_11` | `ISP11_R2A8_WO` | `0x03E300EF` |
| `0xF01102B4` | `ISP_11` | `ISP11_R2B4_WO` | `0x00000004` |
| `0xF01102F8` | `ISP_11` | `ISP11_R2F8_WO` | `0x0FBB0BBB` |
| `0xF0110300` | `ISP_11` | `ISP11_R300_WO` | `0x00000001` |
| `0xF0110308` | `ISP_11` | `ISP11_R308_WO` | `0x0102605A` |
| `0xF011030C` | `ISP_11` | `ISP11_R30C_WO` | `0x0100D05A` |
| `0xF011031C` | `ISP_11` | `ISP11_R31C_WO` | `0x00000018` |
| `0xF0110330` | `ISP_11` | `ISP11_R330_WO` | `0x00010352` |
| `0xF0110334` | `ISP_11` | `ISP11_R334_WO` | `0x000403B6` |
| `0xF0110338` | `ISP_11` | `ISP11_R338_WO` | `0x001F03E8` |
| `0xF0110364` | `ISP_11` | `ISP11_R364_WO` | `0x001001FF` |
| `0xF0110368` | `ISP_11` | `ISP11_R368_WO` | `0x001001FF` |
| `0xF011036C` | `ISP_11` | `ISP11_R36C_WO` | `0x0008012C` |
| `0xF0110370` | `ISP_11` | `ISP11_R370_WO` | `0x001001FF` |
| `0xF0110374` | `ISP_11` | `ISP11_R374_WO` | `0x001001FF` |
| `0xF0110378` | `ISP_11` | `ISP11_R378_WO` | `0x001001FF` |
| `0xF011037C` | `ISP_11` | `ISP11_R37C_WO` | `0x00080140` |
| `0xF0110380` | `ISP_11` | `ISP11_R380_WO` | `0x001001FF` |
| `0xF01103B4` | `ISP_11` | `ISP11_R3B4_WO` | `0x00000003` |
| `0xF01103C0` | `ISP_11` | `ISP11_R3C0_RW` | `0x00000001` |
| `0xF01103C8` | `ISP_11` | `ISP11_R3C8_WO` | `0x00000001` |
| `0xF01103CC` | `ISP_11` | `ISP11_R3CC_WO` | `0x01000000` |
| `0xF01103D4` | `ISP_11` | `ISP11_R3D4_WO` | `0x00000001` |
| `0xF01103D8` | `ISP_11` | `ISP11_R3D8_RW` | `0x01010101` |
| `0xF01103E0` | `ISP_11` | `ISP11_R3E0_WO` | `0x00020000` |
| `0xF01103E4` | `ISP_11` | `ISP11_R3E4_RW` | `0x00010006` |
| `0xF0110404` | `ISP_11` | `ISP11_SCALER_IN_SIZE` | `0x00F00140` |
| `0xF0110408` | `ISP_11` | `ISP11_SCALER_OUT_SIZE` | `0x00F002D0` |
| `0xF0110410` | `ISP_11` | `ISP11_R410_RW` | `0x010A0968` |
| `0xF0110414` | `ISP_11` | `ISP11_SCALER_HV_STEP` | `0x010A042C` |
| `0xF0110420` | `ISP_11` | `ISP11_R420_RW` | `0x0BB90000` |
| `0xF0110424` | `ISP_11` | `ISP11_R424_RW` | `0x00000080` |
| `0xF01109F0` | `ISP_11` | `ISP11_R9F0_WO` | `0x00000020` |
| `0xF01109F4` | `ISP_11` | `ISP11_R9F4_WO` | `0x01000040` |
| `0xF0110A24` | `ISP_11` | `ISP11_RA24_WO` | `0x03A003A0` |
| `0xF0110A28` | `ISP_11` | `ISP11_RA28_WO` | `0x03E303E3` |
| `0xF0120000` | `ISP_12` | `ISP12_FE_CTRL` | `0x00000001` |
| `0xF0120004` | `ISP_12` | `ISP12_R004_RW` | `0x00000070` |
| `0xF0120008` | `ISP_12` | `ISP12_CAP_GATE_CTRL` | `0x00000001` |
| `0xF0120010` | `ISP_12` | `ISP12_R010_WO` | `0x059F0012` |
| `0xF0120014` | `ISP_12` | `ISP12_R014_WO` | `0x14002C0D` |
| `0xF0120024` | `ISP_12` | `ISP12_R024_WO` | `0x000F000F` |
| `0xF0120030` | `ISP_12` | `ISP12_R030_WO` | `0x000F000F` |
| `0xF01200B0` | `ISP_12` | `ISP12_OB_CLAMP_THRESH` | `0x5A0F3C5A` |
| `0xF01200C0` | `ISP_12` | `ISP12_DMA3A_CH0_ADDR` | `0x001CC000` |
| `0xF01200C4` | `ISP_12` | `ISP12_R0C4_RW` | `0x00100100` |
| `0xF01200D0` | `ISP_12` | `ISP12_DMA3A_CH1_ADDR` | `0x001CC400` |
| `0xF01200D4` | `ISP_12` | `ISP12_R0D4_RW` | `0x00100200` |
| `0xF01200D8` | `ISP_12` | `ISP12_R0D8_RW` | `0x00020000` |
| `0xF0180004` | `DISP_18` | `DISP18_WIN_CTRL1` | `0x00000180` |
| `0xF0180008` | `DISP_18` | `DISP18_WIN_XSTART` | `0x00000303` |
| `0xF0180010` | `DISP_18` | `DISP18_WIN_XEND` | `0x00000004` |
| `0xF0180018` | `DISP_18` | `DISP18_WIN_OFFSET_X` | `0x00300000` |
| `0xF018001C` | `DISP_18` | `DISP18_WIN_OFFSET_Y` | `0x00300000` |
| `0xF0180068` | `DISP_18` | `DISP_PLANE0_WIDTH` | `0x000000A0` |
| `0xF018006C` | `DISP_18` | `DISP_PLANE0_HEIGHT` | `0x000000F0` |
| `0xF0180074` | `DISP_18` | `DISP18_R074_RW` | `0x00000001` |
| `0xF0180080` | `DISP_18` | `DISP_PLANE0_POS` | `0x00000001` |
| `0xF0180084` | `DISP_18` | `DISP_PLANE0_BLEND_FLAGS` | `0x000001CF` |
| `0xF01800A4` | `DISP_18` | `DISP_PLANE1_WIDTH` | `0x00000168` |
| `0xF01800A8` | `DISP_18` | `DISP_PLANE1_HEIGHT` | `0x000000F0` |
| `0xF01800B0` | `DISP_18` | `DISP_PLANE1_ALPHA_XOFF` | `0x00000002` |
| `0xF01800C0` | `DISP_18` | `DISP_PLANE1_POS` | `0x000001CF` |
| `0xF01800D0` | `DISP_18` | `DISP18_CLK_PWR_CTRL` | `0x10000110` |
| `0xF01800E0` | `DISP_18` | `DISP18_COMMIT_LATCH` | `0x00000330` |
| `0xF0190000` | `ISP_19` | `ISP19_R000_RW` | `0x0000770D` |
| `0xF0190044` | `ISP_19` | `ISP19_R044_RW` | `0x00000100` |
| `0xF0190144` | `ISP_19` | `ISP19_OSD1_ALPHA_HI` | `0x88488888` |
| `0xF01A0058` | `AUDIO_1A` | `AUDIO1A_R058_RO` | `0x00000003` |
| `0xF01B0000` | `MEDIA_1B` | `MEDIA1B_CH0_WORD_ADDR` | `0x00240000` |
| `0xF01B0004` | `MEDIA_1B` | `MEDIA1B_CH1_WORD_ADDR` | `0x00280000` |
| `0xF01B0008` | `MEDIA_1B` | `MEDIA1B_TILE_GEOM` | `0x013F1027` |
| `0xF01B0020` | `MEDIA_1B` | `MEDIA1B_TILE_COUNT` | `0x000004AF` |
| `0xF01B0024` | `MEDIA_1B` | `MEDIA1B_LINE_BYTES_ALIGN` | `0x00000A00` |
| `0xF01B002C` | `MEDIA_1B` | `MEDIA1B_STRIDE_HALF_W` | `0x00000140` |
| `0xF01B0080` | `MEDIA_1B` | `MEDIA1B_CH1_PTR_STATUS` | `0x00280000` |
| `0xF01C06DC` | `ISP_1C` | `ISP1C_R6DC_LIVE` | `0x00000399` |
| `0xF01C06E4` | `ISP_1C` | `ISP1C_R6E4_LIVE` | `0x00000010` |


## 4. Boundary Probing Coverage (`+0x40..+0x100` Clamped Slack)

| Block | Std End | Clamped Boundary Range | Words | Allowlist Ceiling | `idle_usb_ptp` | `standalone_idle_display` | `live_view` | `still_capture_develop` | `media1b_movie_audio` |
|---|---|---|---:|---|---|---|---|---|---|
| `SYS_CLK` | `0xF0000044` | `0xF0000044..0xF0000100` | 47 | `0xF00000FF` | 0/16 nz | 0/47 nz | 0/47 nz | 0/47 nz | 0/47 nz |
| `PERI_01` | `0xF0010010` | `0xF0010010..0xF0010110` | 64 | `PTP_ONLY (SDRAM denied)` | 0/16 nz | `FORBIDDEN` | `FORBIDDEN` | `FORBIDDEN` | `FORBIDDEN` |
| `PERI_02` | `0xF0020024` | `0xF0020024..0xF0020124` | 64 | `PTP_ONLY (SDRAM denied)` | 0/12 nz | `FORBIDDEN` | `FORBIDDEN` | `FORBIDDEN` | `FORBIDDEN` |
| `MEM_FILL` | `0xF00300A0` | `0xF00300A0..0xF00301A0` | 64 | `PTP_ONLY (SDRAM denied)` | 0/9 nz | `FORBIDDEN` | `FORBIDDEN` | `FORBIDDEN` | `FORBIDDEN` |
| `GPIO_PINMUX` | `0xF0080124` | `0xF0080124..0xF0080224` | 64 | `0xF008EFFF` | 0/16 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `DMA_ISP_10` | `0xF0100568` | `0xF0100568..0xF0100668` | 64 | `0xF01FFFFF` | 0/14 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `ISP_11` | `0xF0110E10` | `0xF0110E10..0xF0110F10` | 64 | `0xF01FFFFF` | 0/16 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `ISP_12` | `0xF0120100` | `0xF0120100..0xF0120200` | 64 | `0xF01FFFFF` | 0/16 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `ISP_13` | `0xF01300C0` | `0xF01300C0..0xF01301C0` | 64 | `0xF01FFFFF` | 0/16 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `ISP_15` | `0xF015010C` | `0xF015010C..0xF015020C` | 64 | `0xF01FFFFF` | `NOT_PROBED` | 8/64 nz | 8/64 nz | 8/64 nz | 8/64 nz |
| `ISP_17` | `0xF017006C` | `0xF017006C..0xF017016C` | 64 | `0xF01FFFFF` | 0/7 nz | 1/64 nz | 1/64 nz | 1/64 nz | 1/64 nz |
| `DISP_18` | `0xF01800E4` | `0xF01800E4..0xF01801E4` | 64 | `0xF01FFFFF` | 0/16 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `ISP_19` | `0xF01901F4` | `0xF01901F4..0xF01902F4` | 64 | `0xF01FFFFF` | 0/16 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `AUDIO_1A` | `0xF01A00A4` | `0xF01A00A4..0xF01A01A4` | 64 | `0xF01FFFFF` | 0/16 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `MEDIA_1B` | `0xF01B00B4` | `0xF01B00B4..0xF01B01B4` | 64 | `0xF01FFFFF` | 0/16 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `ISP_1C` | `0xF01C0700` | `0xF01C0700..0xF01C0800` | 64 | `0xF01FFFFF` | 0/16 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `PERI_1F` | `0xF01F000C` | `0xF01F000C..0xF01F010C` | 64 | `0xF01FFFFF` | 0/16 nz | 0/64 nz | 0/64 nz | 0/64 nz | 0/64 nz |
| `CTRL_F4` | `0xF4000044` | `0xF4000044..0xF4000100` | 47 | `0xF40000FF` | `NOT_PROBED` | 0/47 nz | 0/47 nz | 0/47 nz | 0/47 nz |
| `SENSOR_F5` | `0xF5000090` | `0xF5000090..0xF5000100` | 28 | `0xF50000FF` | `NOT_PROBED` | 0/28 nz | 0/28 nz | 0/28 nz | 0/28 nz |

## 5. Boundary Slack Discoveries (9 active/changing slots)

| Address | Block | Offset | In DB? | Flags | `idle_usb_ptp` | `standalone_idle_display` | `live_view` | `still_capture_develop` | `media1b_movie_audio` |
|---|---|---|---|---|---|---|---|---|---|
| `0xF015010C` | `ISP_15` | `+0x10C` | **NEW** | `nonzero` | `NOT_PROBED` | `0x02ED08C9` | `0x02ED08C9` | `0x02ED08C9` | `0x02ED08C9` |
| `0xF0150114` | `ISP_15` | `+0x114` | **NEW** | `nonzero` | `NOT_PROBED` | `0x00002000` | `0x00002000` | `0x00002000` | `0x00002000` |
| `0xF0150120` | `ISP_15` | `+0x120` | **NEW** | `nonzero` | `NOT_PROBED` | `0x11111111` | `0x11111111` | `0x11111111` | `0x11111111` |
| `0xF0150130` | `ISP_15` | `+0x130` | **NEW** | `nonzero` | `NOT_PROBED` | `0x00000001` | `0x00000001` | `0x00000001` | `0x00000001` |
| `0xF015013C` | `ISP_15` | `+0x13C` | **NEW** | `nonzero` | `NOT_PROBED` | `0x01FFFFFF` | `0x01FFFFFF` | `0x01FFFFFF` | `0x01FFFFFF` |
| `0xF0150158` | `ISP_15` | `+0x158` | **NEW** | `nonzero` | `NOT_PROBED` | `0x00010000` | `0x00010000` | `0x00010000` | `0x00010000` |
| `0xF0150160` | `ISP_15` | `+0x160` | **NEW** | `nonzero` | `NOT_PROBED` | `0x03ED03ED` | `0x03ED03ED` | `0x03ED03ED` | `0x03ED03ED` |
| `0xF0150164` | `ISP_15` | `+0x164` | **NEW** | `nonzero` | `NOT_PROBED` | `0x03ED03ED` | `0x03ED03ED` | `0x03ED03ED` | `0x03ED03ED` |
| `0xF01700C0` | `ISP_17` | `+0x0C0` | **NEW** | `nonzero` | `NOT_PROBED` | `0x0FFF0000` | `0x0FFF0000` | `0x0FFF0000` | `0x0FFF0000` |

### Boundary Discovery Notes

- `ISP_15` (`+0x10C..+0x164`) sits immediately past the Epoch A `0xF015_0108` extent (`NOT_PROBED` in `idle_usb_ptp` because PTP Tier U stopped at `+0x108`); note `+0x160`/`+0x164` (`0x03ED03ED`) match `+0x0B0`/`+0x0B4` SAR ADC channel readbacks (`+0xB0` stride), and `+0x13C` (`0x01FFFFFF`) matches `+0x05C` boot constant (`docs/blocks/ISP_15.md`).
- `ISP_17` (`+0x0C0 = 0x0FFF0000`) matches the `0x0FFF0000` hardware reset default observed at `+0x050` and `+0x068` (`docs/blocks/ISP_17.md`), extending the uninitialized upper channel/bank past `+0x084`.
