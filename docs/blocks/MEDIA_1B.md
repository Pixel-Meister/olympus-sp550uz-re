# `MEDIA_1B` (`0xF01B_0000..0xF01B_00B0`) — Hardware Media / JPEG DMA Engine Specification

## 1. Overview & Live Baseline
- **Base Address**: `0xF01B_0000` (32-bit word-aligned MMIO inside `mmio_f0` `0xF000_0000..0xF01F_FFFF`)
- **DB Footprint**: 22 registers (`0xF01B_0000..0xF01B_00B0`, 21 static + 1 live Tier U `+0x080`), 17 distinct accessor functions in `firmware.db`
- **Role**: Bidirectional SDRAM DMA & tile/MCU-band sequencer paired with `CTRL_F4` (`0xF400_0000`) for hardware JPEG encode (`0xF400_0000 = 0x01 / 0x11`), hardware JPEG decode (`mode8`, `0xF400_0000 = 8`), and YUV-to-YUV/display rescale (`ISP_11` scaler + `DISP_18` + `MEDIA_1A` `0xF01A`).
- **Stock USB-PTP Live Readback (`docs/live_sweep_report.md`, 2026-12-05)**:
  - Tier A read-only/RW probes (`+0x010`, `+0x014`, `+0x090`, `+0x0A0`, `+0x0B0`): `0 / 5` non-zero (`0x00000000`) because `MEDIA_1B` is idle/clock-gated in stock USB-PTP mode.
  - **Tier U discovery**: `0xF01B_0080` (`+0x080`) returned **`0x004F2200`** live.

---

## 2. Context Around `MEDIA_1B +0x080` (`0xF01B_0080 = 0x004F2200`)
In `firmware.db`, `0xF01B_0000..0x0050` are write-only control/address registers (`r=0` in static xrefs for `+0x000..+0x008`, `+0x018..+0x050`), while `+0x090`, `+0x0A0`, and `+0x0B0` are read-only status/busy registers spaced at `0x10`-byte intervals (`+0x080, +0x090, +0x0A0, +0x0B0`):
- `0xF01B_0004` (`MEDIA1B_R004_SRC`) holds the 25-bit SDRAM word offset `(sdram_addr - 0x4000_0000) >> 2` of the JPEG bitstream buffer (`cfg[1] & 0x01FF_FFFF` in `0x402E7620`).
- In `0x402BF670` (`0x402BF790` / `0x402BF94C..0x402BF954`), the hardware JPEG decoder writes literal `0x013C_8800 >> 2` = **`0x004F2200`** (SDRAM byte address `0x413C_8800`) directly to `0xF01B_0004`!
- Therefore, **`0xF01B_0080` (`MEDIA1B_R080_LIVE`) is the read-only Channel-1 / bitstream DMA address readback register** mirroring the last latched `0xF01B_0004` pointer (`0x004F2200` -> `0x413C_8800`) from boot/PTP thumbnail activity, sitting at the head of the `+0x080..+0x0B0` read-only status/pointer bank (`+0x080` DMA ptr, `+0x090` stage ready, `+0x0A0` transfer done, `+0x0B0` engine/band busy).

---

## 3. Prerequisites, Clock Gates, Routing, IRQ & Timeouts

1. **Boot Initialization (`media1b_init_regs`, `0x4000E160`, called by `soc_init_peripherals` at `0x40009CCC`)**:
   - Clears `0xF01B_0000, 0x04, 0x08, 0x10, 0x14, 0x1C, 0x20, 0x24, 0x2C, 0x30, 0x38, 0x3C, 0x40, 0x48, 0x4C, 0x50` to `0`.
   - Sets `0xF01B_0018 = 1` (DMA channel enable) and `0xF01B_0028 = 0x00FFFFFF` (transfer limit).
2. **Clock Gating & `DISP_18` Pipeline Routing (`0x40009104`, `0x402D17CC`, `0x40008504`)**:
   - `sys_clk_disp18_route_pipeline(route_mask)` (`0x40009104`) derives `SYS_CLK_GATE1` (`0xF000_0014`), `SYS_CLK_GATE2` (`0xF000_0018`), `SYS_CLK_PERI_DIV0` (`0xF000_001C`), `SYS_CLK_PERI_DIV1` (`0xF000_0020`), and `SYS_CLK_MOD_GATE2` (`0xF000_0034`), clears `0xF018_00E0 = 0`, and writes `0xF018_00D0 = route_mask`:
     - **`route_mask = 0x0020_0000`** (bit 21): Direct `MEDIA_1B` <-> `CTRL_F4` JPEG decode (`0x402DB954` at `0x402DBE58`, `0x402DBFCC` direct path at `0x402DC550` preserving `(old & 0x1400_0000) | 0x0020_0000`). Note `0x40009104` checks `bit 21` (`uVar13 = param_1 >> 0x15 & 1`) to enable `SYS_CLK_GATE2` nibble `[7:4]`.
     - **`route_mask = 0x0030_0000`** (bits `[21:20]`): `MEDIA_1B` hardware JPEG encode (`0x402E20D4` via `0x402D17CC`, preserving or clearing Plane 0 `[7:4]` and Plane 1 `[11:8]` via `0x402D17CC` + `0x402D6B58` bit 4 of `0xF000_0020`; `0x402E1BBC` also sets `0x0030_0010` + ISP/scaler bits).
     - **`route_mask = 0x0124_0010` / `0x0124_0000`**: Combined `MEDIA_1B` + `ISP_11` scaler + `DISP_18` + `MEDIA_1A` (`0xF01A`) banded decode/rescale path (`0x402D2D68` at `0x402D33C0` uses `0x0124_0010` with `0xF018_00BC = 0x10`; `0x402BF670` at `0x402BFB18` uses `0x0124_0000` with `0xF018_00BC = 0x10`).
   - `osd_mmio_sys_clk_40008504(0x14, 0)` (`0x40008504`): Sets bit 0 in shadow table `0x41F9_B894 + 0x14*4` and sets bit 16 (`0x0001_0000`) in `SYS_CLK_PERI_DIV1` (`0xF000_0020`) prior to polling `0xF018_00E0 == 0` in `0x402BF670` (`0x402BF808`) and `0x402DBFCC` (`0x402DC7F4`). `0x40008648(0x14, 0)` clears it in `0x402DBFCC` (`0x402DC848`).
   - `0xF011_03C0`: Saved on entry and cleared to `0` (`0x10` in `0x402DBFCC` rescale path), then restored on exit/error (`0x402BF670`, `0x402D2D68`, `0x402DB954`/`0x402DBFCC`, `0x402DBE7C`, `0x402DBF2C`, `0x402E06A0`).
3. **Reset, Clear & Enable Sequence**:
   - Clear `0xF018_00E0` loop: `while (*0xF018_00E0 != 0) { *0xF018_00E0 = 0; }` up to `0x004C_4B40` (`5,000,000`) iterations (`0x402BF670`, `0x402D2D68`, `0x402DBFCC`).
   - `osd_mmio_media_1b_402e2308` (`0x402E2308`): Writes `0xF01B_0040 = 0` -> `1` to reset/enable `MEDIA_1B`.
   - `osd_mmio_ctrl_f4_402e232c` (`0x402E232C`): Writes `0xF400_0004 = 0x80` -> `0` to reset `CTRL_F4`.
4. **Interrupt & Polling Synchronization**:
   - **IRQ `0x20` (`irq20_media1b_done_isr`, `0x4000FA5C`)**: Writes `0xF01B_0048 = 1` to acknowledge completion and calls `rtos_sig_sem(0x12)`.
   - Armed by `0x402E20D4` (encode) and `0x402DBFCC` (direct decode): polls `rtos_pol_sem(0x12)` (`0x400045B4`), enters critical/IRQ enable `0x4000EA2C(0x20)`, pulses `0xF01B_0010` (`1 -> 0`), writes `0xF400_0004 = 1`, waits on `sem 0x12` (`rtos_wai_sem(0x12)` in `0x402E20D4`, or `rtos_fn_400045c0(0x12, 2000)` 2000-tick timeout in `0x402DBFCC`), then acks/disables IRQ `0x20` via `0x4000EA48(0x20)`.
   - **Polling Timeouts**:
     - `0x004C_4B40` (`5,000,000` iters): `0xF018_00E0` clear/wait (`0x402BF670`, `0x402D2D68`, `0x402DBFCC`), `0xF01B_00A0 == 1` (`0x402D2D68`, `0x402DBF2C`, `0x402DBFCC`), `0xF01B_00B0 & 1 == 0` (`0x402DBE7C`, `0x402DBFCC`).
     - `0x0007_A120` (`500,000` iters): `0xF01B_00A0 == 1` in `0x402E20D4` (`0x402E21C0`) and `0xF01B_0090 == 1` / `0xF01B_00A0 == 1` in `0x402E1BBC` -> `0x402E2350`.
     - `2000` RTOS ticks (`-0x55` / `E_TMOUT`): Semaphore `0x12` wait in `0x402DBFCC` (`0x402DC5A8`).

---

## 4. `mode8` (`0xF400_0000 = 8`) Decode vs Encode vs Rescale Paths

### Key Architectural Discovery on `0x402BF670`
- Although `0x402BF670` is named `jpeg_encode_frame` in `firmware.db` (`review/verified`), disassembly proves it actually executes **`mode8` (`0xF400_0000 = 8`, `MEDIA_1B +0x008` bit 12 = `0`) JPEG decode + ROI crop**:
  - Reads header geometry `(w, h, fmt)` from `0x41F9_4C24` (`+0x00` u16 `w`, `+0x02` u16 `h`, `+0x0A` u8 `fmt`).
  - **Software fast path**: If `w * h <= 0x79EC00` (`7,990,272` px) AND `w <= 0x0CD0` (`3280` px), calls `0x402BE510` to copy the requested ROI directly in software from decoded frame buffer `DAT_402c0da0`.
  - **Hardware banded decode path**: If `w * h > 0x79EC00` OR `w > 0x0CD0` (`3280`), decodes bitstream `0x413C_8800` (`0x004F2200` -> `+0x004`) strip-by-strip via `MEDIA_1B` + `MEDIA_1A` (`0xF01A`) + `CTRL_F4 = 8` into scratch buffer `0x41D3_C800` (`0x0074F200` -> `+0x000`) and copies the cropped ROI lines to `param_1 * 4 + 0x4000_0000`.
- **True Hardware JPEG Encode** is implemented by `0x402E06F0` (`jpeg_hw_encode_init_tables`, setting `0xF400_0000 = 0x01` YUV422 or `0x11` YUV420) + `0x402E1A44` (`media1b_configure_encode_dma`, setting `MEDIA_1B +0x008` bit 12 = `1` `0x1000`, `+0x000` = YUV src, `+0x004` = JPEG dst) + `0x402E20D4` / `0x402E1BBC` + `0x402E0BF8` (cleanup).

### Path Comparison (`mode8` Decode vs Encode vs Rescale)

| Feature | Direct `mode8` Decode (`0x402DBFCC` direct) | Banded `mode8` Decode (`0x402DB954`, `0x402BF670`, `0x402D2D68`) | `mode8` + Rescale (`0x402DBFCC` rescale, `0x402D2D68`) | Hardware JPEG Encode (`0x402E06F0` + `0x402E1A44` + `0x402E20D4`) |
|---|---|---|---|---|
| `0xF400_0000` | `8` | `8` | `8` | `0x01` (YUV422) / `0x11` (YUV420) |
| `0xF01B_0000` (`DST/YUV`) | `dst_yuv >> 2` | `0x0074F200` (`0x41D3C800`) | `0x0074F200` (`0x41D3C800`) | `yuv_src >> 2` |
| `0xF01B_0004` (`SRC/JPEG`) | `src_jpeg >> 2` | `0x004F2200` (`0x402BF670`) or `src >> 2` | `src_jpeg >> 2` | `jpeg_dst >> 2` |
| `0xF01B_0008` bit 12 (`0x1000`) | `1` (one-shot full-frame) | `0` (strip/band mode) | `0` (strip/band mode) | `1` (direct encode) or `0` (`0x402E0C90`) |
| `0xF01B_0024` | `0` | `0` | `((w*4+255)>>8)<<8` | `((w*4+255)>>8)<<8` |
| `0xF01B_0030` (`FMT`) | `1` (YUV420 `'U'`) / `0` (YUV422) | `1` (`'U'`) / `0` (YUV422) | `1` (`'U'`) / `0` (YUV422) | `1` (`0x402E06F0` `param+0xe==1`) / `0` |
| `DISP_18` `0xF018_00D0` | `(old & 0x14000000) \| 0x00200000` | `0x00200000` (`0x402DB954`) / `0x01240000` (`0x402BF670`) | `0x01240010` (`0x402D2D68`) / `DAT_402dd984` (`0x402DBFCC`) | `0x00300000` (`0x402E20D4`) / `0x00300010+` (`0x402E1BBC`) |
| `ISP_11` Scaler (`+0x400..430`) | Unused | Unused (`0x402DB954`, `0x402BF670`) | Active (`0x402E641C` + `0x402D35CC`) | Active in `0x402E1BBC` rescale-encode |
| `MEDIA_1A` (`0xF01A`) | Unused | `0x402BF670` (`+0x00..0x2C`, `+0x34/38/3C=0`) | `0x402E5860` (`0x402DBFCC`) / `+0x34/38/3C=0` (`0x402D2D68`) | `0x402E0C90` (`+0x34/38/3C` when rescaling) |
| Sync Mechanism | `IRQ 0x20` (`sem 0x12`, `2000` ticks) + `0xF4000040` check | Poll `0xF01B00B0 & 1 == 0` (`0x402DBE7C`) or `0xF01800E0 & 0x20` (`0x402D2D68`) | Strip loop `0xF01800E0 & 0x20` + `0xF01B0048=1`, poll `0xF01B00A0==1` | `IRQ 0x20` (`sem 0x12`) + `+0x014` flush + `+0x048=1` + poll `+0x0A0==1` |

### MCU Alignment & Dimension Limits
- **YUV420 (`fmt == 0x55` `'U'`, `0xF01B_0030 = 1`)**: Width aligned to 16 (`(w + 15) & ~15`), Height aligned to 16 (`(h + 15) & ~15`). Strip count = `aligned_h >> 4`; row tile count (`0xF01B_0008[9:0]`) = `(align128(aligned_w) >> 3) - 1`.
- **YUV422 (`fmt != 0x55`, `0xF01B_0030 = 0`)**: Width aligned to 16 (`(w + 15) & ~15`), Height aligned to 8 (`(h + 7) & ~7`). Strip count = `aligned_h >> 3`; row tile count (`0xF01B_0008[9:0]`) = `(align128(aligned_w) >> 4) - 1`.
- **Max Direct/Hardware Width**: `3280` pixels (`0x0CD0`), checked explicitly in `0x402BF670` (`0x402BF698`, `0x402BF7BC`) and `0x402D2CBC` (`media1a_setup_codec_window`).

---

## 5. Complete `MEDIA_1B` Register Map (All 22 DB Registers)

| Offset | Address | DB Name | Proposed / Functional Name | Width | Access | Boot Init (`0x4000E160`) | Live PTP | Function & Bitfields |
|---|---|---|---|---:|---|---|---|---|
| `+0x000` | `0xF01B_0000` | `MEDIA1B_R000_WO` | `MEDIA1B_CH0_WORD_ADDR` | 4 B | `w` | `0x00000000` | — | `[24:0]` Channel 0 SDRAM word offset `(addr - 0x40000000) >> 2` (YUV out in decode, YUV in in encode); `[30:25]` alignment/stripe high bits (`0x402E7620`, `0x402DB954`) |
| `+0x004` | `0xF01B_0004` | `MEDIA1B_R004_WO` | `MEDIA1B_CH1_WORD_ADDR` | 4 B | `w` | `0x00000000` | — | `[24:0]` Channel 1 SDRAM word offset `(addr - 0x40000000) >> 2` (JPEG bitstream in decode, JPEG out in encode; `0x004F2200` in `0x402BF670`) |
| `+0x008` | `0xF01B_0008` | `MEDIA1B_R008_WO` | `MEDIA1B_TILE_GEOM` | 4 B | `w` | `0x00000000` | — | `[27:16]` `(w/2)-1`; `[12]` `0x1000` (one-shot/encode mode vs `0` banded strip mode); `[9:0]` `(align128(w) >> (3 if 420 else 4)) - 1` |
| `+0x010` | `0xF01B_0010` | `MEDIA1B_R010_RW` | `MEDIA1B_STRIP_STROBE` | 4 B | `rw` | `0x00000000` | `0x00000000` | `[0]` Strip/DMA start strobe (`1 -> 0` pulse per MCU strip or before `0xF4000004=1`) |
| `+0x014` | `0xF01B_0014` | `MEDIA1B_R014_RW` | `MEDIA1B_FLUSH_STROBE` | 4 B | `rw` | `0x00000000` | `0x00000000` | `[0]` Post-IRQ DMA flush strobe (`1 -> 0` pulse in `0x402E20D4`, `0x402E2350`) |
| `+0x018` | `0xF01B_0018` | `MEDIA1B_R018_WO` | `MEDIA1B_DMA_EN` | 4 B | `w` | `0x00000001` | — | `[0]` DMA channel enable (`1` during active encode/decode) |
| `+0x01C` | `0xF01B_001C` | `MEDIA1B_R01C_WO` | `MEDIA1B_R01C_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` by `0x4000E160` only (reserved/unused channel ctrl) |
| `+0x020` | `0xF01B_0020` | `MEDIA1B_R020_WO` | `MEDIA1B_TILE_COUNT` | 4 B | `w` | `0x00000000` | — | `[17:0]` Total 128-byte blocks minus 1: `((align128(w) * h) >> 7) - 1` |
| `+0x024` | `0xF01B_0024` | `MEDIA1B_R024_WO` | `MEDIA1B_LINE_BYTES_ALIGN` | 4 B | `w` | `0x00000000` | — | `[15:0]` `((w*4 + 255) >> 8) << 8` in encode/rescale (`0x402E1A44`, `0x402DBFCC` rescale), `0` in direct/banded decode |
| `+0x028` | `0xF01B_0028` | `MEDIA1B_R028_WO` | `MEDIA1B_XFER_LIMIT` | 4 B | `w` | `0x00FFFFFF` | — | `[23:0]` Max transfer/burst count (`0x00FFFFFF` direct, masked `& 0x3FFFF` in `0x402E7620`) |
| `+0x02C` | `0xF01B_002C` | `MEDIA1B_R02C_WO` | `MEDIA1B_STRIDE_HALF_W` | 4 B | `w` | `0x00000000` | — | `[12:0]` `w >> 1` (half-width stride); `[25:20]` alignment upper bits via `0x402E7620` |
| `+0x030` | `0xF01B_0030` | `MEDIA1B_R030_WO` | `MEDIA1B_CHROMA_FMT` | 4 B | `w` | `0x00000000` | — | `[0]` Subsampling format (`1` = YUV420 `'U'` 16x16 MCU, `0` = YUV422 16x8 MCU) |
| `+0x038` | `0xF01B_0038` | `MEDIA1B_R038_WO` | `MEDIA1B_R038_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` by `0x4000E160` only |
| `+0x03C` | `0xF01B_003C` | `MEDIA1B_R03C_WO` | `MEDIA1B_STREAM_CFG` | 4 B | `w` | `0x00000000` | — | `[0]` Stream/secondary mode (`1` in `0x402E0C90`, `0` in `0x402E1A44`, `0x402E7620` decode) |
| `+0x040` | `0xF01B_0040` | `MEDIA1B_R040_WO` | `MEDIA1B_MASTER_EN` | 4 B | `w` | `0x00000000` | — | `[0]` Master block enable (`0 -> 1` via `0x402E2308`, `0` on teardown/abort) |
| `+0x048` | `0xF01B_0048` | `MEDIA1B_R048_WO` | `MEDIA1B_IRQ_ACK` | 4 B | `w` | `0x00000000` | — | `[0]` Write `1` to acknowledge `MEDIA_1B` IRQ 0x20 (`0x4000FA5C`) / arm `+0x0A0` done check |
| `+0x04C` | `0xF01B_004C` | `MEDIA1B_R04C_WO` | `MEDIA1B_R04C_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` by `0x4000E160` only |
| `+0x050` | `0xF01B_0050` | `MEDIA1B_R050_WO` | `MEDIA1B_R050_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` by `0x4000E160` only |
| `+0x080` | `0xF01B_0080` | `MEDIA1B_R080_LIVE` | `MEDIA1B_CH1_PTR_STATUS` | 4 B | `r` | — | `0x004F2200` | Read-only Channel-1 (JPEG bitstream) DMA word address readback (`0x004F2200` = `0x413C8800`) |
| `+0x090` | `0xF01B_0090` | `MEDIA1B_R090_RO` | `MEDIA1B_FIFO_READY` | 4 B | `r` | — | `0x00000000` | Polled `== 1` before `+0x014` flush in `0x402E2350` |
| `+0x0A0` | `0xF01B_00A0` | `MEDIA1B_R0A0_RO` | `MEDIA1B_DONE_STATUS` | 4 B | `r` | — | `0x00000000` | Polled `== 1` after `+0x048 = 1` ack for DMA/codec completion |
| `+0x0B0` | `0xF01B_00B0` | `MEDIA1B_R0B0_RO` | `MEDIA1B_BUSY_STATUS` | 4 B | `r` | — | `0x00000000` | `[0]` Strip/engine busy flag (`1` = active/stalled, `0` = strip complete/idle; `0x402DBE7C`, `0x402DBFCC`) |

---

## 6. Live Silicon Verification (Epoch D)
- **`CTRL_F4 = 0x11` (`YUV420`) Encode Root Cause (`ACCEL_BENCH_YUV420_ENC`)**: Proved that `MEDIA_1B +0x030 = 1` is ONLY for decode (`mode8`) or causes encode stalls (`v1`/`v3` timeout `120 ms` with `+0x0B0=1`). Setting **`+0x030 = 0`** (matching ROM `0x402E1A44`) lets `CTRL_F4 = 0x11` finish HW encode cleanly (`+0x090=1, +0x0A0=1, +0x0B0=0`) at `320x240`, `160x128`, and `640x480`.
- **Reserved Boot-Zeroed Slot Bitfield Fuzzing (`ACCEL_BENCH_BITFIELD_FUZZ`, while `MEDIA_1B` idle)**:
  - `+0x01C`: orig `0x0`, **`RW = 0x00000001`** (1-bit RW)
  - `+0x038`: orig `0x0`, **`RW = 0x00000001`** (1-bit RW)
  - `+0x04C`: orig `0x1`, **`RW = 0x0`, `RAO/WI = 0x00000001`** (read-only status bit)
  - `+0x050`: orig `0x0`, **`RW = 0x0`, `RAZ/WI = 0xFFFFFFFF`** (non-writable / RAZ)
