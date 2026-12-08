# Epoch D ISP M2M, Mystery Block & Bounded Fuzz Report (`LIVE SILICON`)

- **Mode**: `live` | **Timestamp**: `2026-12-08T03:30:02.400719+00:00`
- **Health Gate**: `crash_ring` `0 -> 0` (delta=`0`), `sio_err` `0 -> 0` (delta=`0`), `temp` `27C -> 27C`

## 1. Memory-to-Memory `MEDIA_1A -> ISP_11 -> DISP_18` Bench

| Case | Mode | In -> Out | Bytes | HW µs | CPU µs | HW MB/s | Written / Total | Guard | MAD/Mismatch | Outcome |
|---|---|---|---:|---:|---:|---:|---|---|---:|---|
| `yuv422_320x240_1to1` | `0` | `320x240 -> 320x240` | 153600 | 3498.78 | 60195.67 | 43.901 | 38400/38400 | `True` | 0 | `PASS` |
| `yuv422_320x240_to_160x120` | `0` | `320x240 -> 160x120` | 38400 | 3482.06 | 15400.28 | 11.028 | 9600/9600 | `True` | 0 | `PASS` |
| `yuv422_160x120_to_320x240` | `0` | `160x120 -> 320x240` | 153600 | 3517.94 | 53377.67 | 43.662 | 38400/38400 | `True` | 61 | `PASS` |
| `yuv422_640x480_to_320x240` | `0` | `640x480 -> 320x240` | 153600 | 12420.83 | 66490.11 | 12.366 | 38400/38400 | `True` | 0 | `PASS` |
| `raw12_320x240` | `1` | `320x240 -> 320x240` | 115200 | 3477.83 | 6765.44 | 33.124 | 28800/28800 | `True` | 28680 | `PASS` |
| `raw12_640x240` | `1` | `640x240 -> 640x240` | 230400 | 6200.83 | 13502.67 | 37.156 | 57600/57600 | `True` | 57360 | `PASS` |

- **Quiescent `DMA_ISP_10`/`ISP_12` Telemetry (CCD Rails OFF)**: `tg_ctrl=0x00700170` (`tg_off=True`), `lcd=0x00F803F5->0x00110162` (`lcd_ticked=True`), `isp12_e0=0x00000011`, `isp12_e4=0x00000001` (`quiesced=True`).

## 2. Mystery Block Isolation & Empirical Characterization (`ISP_13`/`15`/`17`/`1C`)

### `ISP_13` (`save_write_readback_restore`)

- **Restore Check**: `restored_ok=True` (`mismatch=0`), `mask_or=0xFFFFFFFF`, `orig_a=0x01000100`, `orig_b=0x01000100`.

| Register | Empirical Writable Mask (`ones ^ zeros`) |
|---|---|
| `0xF0130000` | `0x00001FFF` |
| `0xF0130004` | `0x0FFF0FFF` |
| `0xF013000C` | `0x07FF07FF` |
| `0xF0130014` | `0x1FFF1FFF` |
| `0xF0130018` | `0xFFFFFFFF` |
| `0xF0130050` | `0x00001FFF` |
| `0xF0130064` | `0x1FFF1FFF` |
| `0xF0130098` | `0x000000FF` |

### `ISP_15` (`read_only_32x_100us`)

- **SAR ADC Mirror Correlation (`32x @ 100 us`, RO)**: `mirror_matches=32/32` (`+0x160=0x03690369` vs `+0x0B0=0x03690369`, `+0x164=0x03690369` vs `+0x0B4=0x03690369`), `adc_chg_mask=0x00000000`, `+0x100=0x00001000`, `+0x108=0x0EA51675` (`span=0`), `+0x10C=0x02ED08C9`, `+0x13C=0x01FFFFFF`.

### `ISP_17` (`save_write_readback_restore`)

- **Restore Check**: `restored_ok=True` (`mismatch=0`), `mask_or=0x003FFFFF`, `orig_a=0x0FFF0000`, `orig_b=0x0FFF0000`.

| Register | Empirical Writable Mask (`ones ^ zeros`) |
|---|---|
| `0xF0170000` | `0x00003111` |
| `0xF0170004` | `0x003FFFFF` |
| `0xF0170038` | `0x0003333F` |
| `0xF0170050` | `0x00000000` |
| `0xF0170068` | `0x00000000` |
| `0xF0170080` | `0x00000000` |
| `0xF0170098` | `0x00000000` |
| `0xF01700C0` | `0x00000000` |

### `ISP_1C` (`save_write_readback_restore`)

- **Restore Check**: `restored_ok=True` (`mismatch=0`), `mask_or=0x0000FFFF`, `orig_a=0x0000047E`, `orig_b=0x00000080`.

| Register | Empirical Writable Mask (`ones ^ zeros`) |
|---|---|
| `0xF01C0000` | `0x0000FFFF` |
| `0xF01C0600` | `0x00000FFF` |
| `0xF01C06D4` | `0x00000000` |
| `0xF01C06D8` | `0x00000000` |
| `0xF01C06DC` | `0x00000000` |
| `0xF01C06E0` | `0x00000000` |
| `0xF01C06E4` | `0x00000000` |
| `0xF01C06E8` | `0x00000000` |

## 3. Bounded Bitfield Fuzzing & Negative Safety Guard

- **Forbidden Address Rejection**: `8 / 8` rejected with `ERR_FORBIDDEN_ADDR`
- **Allowlisted Probes Restored Cleanly**: `38 / 38`

| Addr | Orig | Eff Mask | RW Mask | RAZ/WI Mask | RAO/WI Mask | Anomaly Mask | Restored |
|---|---|---|---|---|---|---|---|
| `0xF0110148` | `0x02000200` | `0xFFFFFFFF` | `0x07FF07FF` | `0xF800F800` | `0x00000000` | `0x00000000` | `OK` |
| `0xF011014C` | `0x02000200` | `0xFFFFFFFF` | `0x07FF07FF` | `0xF800F800` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0110158` | `0x00000FFF` | `0xFFFFFFFF` | `0x00000FFF` | `0xFFFFF000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF01103FC` | `0x00000001` | `0x000000FF` | `0x00000001` | `0x000000FE` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0110468` | `0x00000026` | `0x000003FF` | `0x000001FF` | `0x00000200` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0120090` | `0x00000000` | `0x0FFF0FFF` | `0x03FF0FFF` | `0x0C000000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF01200B0` | `0x5A0F3C5A` | `0xFFFFFFFF` | `0xFFFFFFFF` | `0x00000000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF01200E0` | `0x00000011` | `0x000000FF` | `0x00000011` | `0x000000EE` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0130000` | `0x00000000` | `0xFFFFFFFF` | `0x00001FFF` | `0xFFFFE000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0130004` | `0x00000000` | `0xFFFFFFFF` | `0x0FFF0FFF` | `0xF000F000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0130008` | `0x00000000` | `0xFFFFFFFF` | `0x0001FFFF` | `0xFFFE0000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF013000C` | `0x00000000` | `0xFFFFFFFF` | `0x07FF07FF` | `0xF800F800` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0130014` | `0x01000100` | `0xFFFFFFFF` | `0x1FFF1FFF` | `0xE000E000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0130018` | `0x00000000` | `0xFFFFFFFF` | `0xFFFFFFFF` | `0x00000000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0130044` | `0x00000000` | `0xFFFFFFFF` | `0x00030000` | `0xFFFCFFFF` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0130050` | `0x00000000` | `0xFFFFFFFF` | `0x00001FFF` | `0xFFFFE000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0130054` | `0x00000000` | `0xFFFFFFFF` | `0x0FFF0FFF` | `0xF000F000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF013005C` | `0x00000000` | `0xFFFFFFFF` | `0x07FF07FF` | `0xF800F800` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0130064` | `0x01000100` | `0xFFFFFFFF` | `0x1FFF1FFF` | `0xE000E000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0130098` | `0x00000000` | `0xFFFFFFFF` | `0x000000FF` | `0xFFFFFF00` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0170000` | `0x00000001` | `0xFFFFFFFF` | `0x00003111` | `0xFFFFCEEE` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0170004` | `0x0002A000` | `0xFFFFFFFF` | `0x003FFFFF` | `0xFFC00000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0170038` | `0x0003301B` | `0xFFFFFFFF` | `0x0003333F` | `0xFFFCCCC0` | `0x00000000` | `0x00000000` | `OK` |
| `0xF0170050` | `0x0FFF0000` | `0xFFFFFFFF` | `0x00000000` | `0xF000FFFF` | `0x0FFF0000` | `0x00000000` | `OK` |
| `0xF0170068` | `0x0FFF0000` | `0xFFFFFFFF` | `0x00000000` | `0xF000FFFF` | `0x0FFF0000` | `0x00000000` | `OK` |
| `0xF01700C0` | `0x0FFF0000` | `0xFFFFFFFF` | `0x00000000` | `0xF000FFFF` | `0x0FFF0000` | `0x00000000` | `OK` |
| `0xF01B001C` | `0x00000000` | `0xFFFFFFFF` | `0x00000001` | `0xFFFFFFFE` | `0x00000000` | `0x00000000` | `OK` |
| `0xF01B0038` | `0x00000000` | `0xFFFFFFFF` | `0x00000001` | `0xFFFFFFFE` | `0x00000000` | `0x00000000` | `OK` |
| `0xF01B004C` | `0x00000001` | `0xFFFFFFFF` | `0x00000000` | `0xFFFFFFFE` | `0x00000001` | `0x00000000` | `OK` |
| `0xF01B0050` | `0x00000000` | `0xFFFFFFFF` | `0x00000000` | `0xFFFFFFFF` | `0x00000000` | `0x00000000` | `OK` |
| `0xF01C0000` | `0x000F0000` | `0xFFFFFFFF` | `0x0000FFFF` | `0xFFF00000` | `0x000F0000` | `0x00000000` | `OK` |
| `0xF01C0600` | `0x00000000` | `0xFFFFFFFF` | `0x00000FFF` | `0xFFFFF000` | `0x00000000` | `0x00000000` | `OK` |
| `0xF01C06D4` | `0x00001FFF` | `0xFFFFFFFF` | `0x00000000` | `0xFFFFE000` | `0x00001FFF` | `0x00000000` | `OK` |
| `0xF01C06D8` | `0x00000FFF` | `0xFFFFFFFF` | `0x00000000` | `0xFFFFF000` | `0x00000FFF` | `0x00000000` | `OK` |
| `0xF01C06DC` | `0x0000047E` | `0xFFFFFFFF` | `0x00000000` | `0xFFFFFB81` | `0x0000047E` | `0x00000000` | `OK` |
| `0xF01C06E0` | `0x00000FFF` | `0xFFFFFFFF` | `0x00000000` | `0xFFFFF000` | `0x00000FFF` | `0x00000000` | `OK` |
| `0xF01C06E4` | `0x00000080` | `0xFFFFFFFF` | `0x00000000` | `0xFFFFFF7F` | `0x00000080` | `0x00000000` | `OK` |
| `0xF01C06E8` | `0x00000002` | `0xFFFFFFFF` | `0x00000000` | `0xFFFFFFFD` | `0x00000002` | `0x00000000` | `OK` |

## 4. `CTRL_F4 = 0x11` (`YUV420`) Hardware JPEG Encode Root-Cause Matrix

| Case | Size | `R030` | `R008` Div | `R03C` | `HW` | `TimedOut` | Bytes | `Decode` | `MADx100` | `+0x080` | `+0x090`/`+0x0A0`/`+0x0B0` |
|---|---|---:|---:|---:|---|---|---:|---|---:|---|---|
| `v0_stock_r030_0_div16` | `320x240` | 0 | >>16 | 0 | `True` | `False` | 4229 | `False` | 0 | `0x003C0440` | `1/1/0` |
| `v1_r030_1_div16` | `320x240` | 1 | >>16 | 0 | `False` | `True` | 0 | `False` | 0 | `0x003C6700` | `0/0/1` |
| `v2_r030_0_div8` | `320x240` | 0 | >>8 | 0 | `True` | `False` | 4301 | `False` | 0 | `0x003C0440` | `1/1/0` |
| `v3_epoch_c_r030_1_div8` | `320x240` | 1 | >>8 | 0 | `False` | `True` | 0 | `False` | 0 | `0x003C6700` | `0/0/1` |
| `v4_r030_0_div16_r03c_1` | `320x240` | 0 | >>16 | 1 | `True` | `False` | 4229 | `False` | 0 | `0x003C0440` | `1/1/0` |
| `v0_160x128_q80_420` | `160x128` | 0 | >>16 | 0 | `True` | `False` | 3087 | `False` | 0 | `0x003C0340` | `1/1/0` |
| `v0_640x480_q80_420` | `640x480` | 0 | >>16 | 0 | `True` | `False` | 7986 | `False` | 0 | `0x003C0800` | `1/1/0` |

