# `CTRL_F4` (`0xF400_0000..0xF400_0CC0`) — Hardware JPEG / Entropy Codec Specification

## 1. Overview & Live Baseline
- **Base Address**: `0xF400_0000` (inside `mmio_f4_f5` `0xF400_0000..0xF5FF_FFFF`)
- **DB Footprint**: 12 scalar registers (`0xF400_0000..0xF400_0040`), 12 distinct accessor functions in `firmware.db`, plus 12 JPEG Quantization & Huffman LUT RAM windows at `0xF400_0400..0xF400_0CC0` (written by `0x402E06F0`).
- **Stock USB-PTP Live Readback**: `CTRL_F4` was excluded from the `/dev/sg0` read-only sweep allowlist (`docs/FINDINGS.md`), but `0xF400_0000..0xF400_00FF` is explicitly allowlisted in `firmware_sdram` (`is_safe_bridge_peek_range`) for Epoch B active-mode probing.

---

## 2. Prerequisites & Codec Lifecycle
`CTRL_F4` never operates standalone; it is always paired with `MEDIA_1B` (`0xF01B_0000`) for SDRAM DMA and `DISP_18` (`0xF018_00D0`) + `SYS_CLK` for clock/bus routing:
1. **Pipeline Routing & Clocks**:
   - `sys_clk_disp18_route_pipeline` (`0x40009104`) enables `SYS_CLK_GATE2` (`0xF000_0018`) and sets `0xF018_00D0`:
     - `0x0020_0000` for direct `mode8` JPEG decode (`0x402DB954`, `0x402DBFCC` direct).
     - `0x0030_0000` (via `0x402D17CC` -> `0x40009104`) for hardware JPEG encode (`0x402E06F0`, `0x402E20D4`).
     - `0x0124_0010` / `0x0124_0000` for banded decode / `ISP_11` rescale (`0x402D2D68`, `0x402BF670`).
2. **Reset & Enable Handshake**:
   - `0x402E2308`: Pulses `0xF01B_0040 = 0 -> 1` (enable `MEDIA_1B`).
   - `0x402E232C`: Pulses `0xF400_0004 = 0x80 -> 0` (soft-reset `CTRL_F4` state machine).
   - Program `0xF400_0000` (`0x01`/`0x11` encode, or `0x08` decode) and (for encode) `0xF400_000C..0x28` + Q/DHT LUTs (`0x402E06F0`).
   - Pulse `0xF01B_0010 = 1 -> 0`, then write `0xF400_0004 = 1` to start codec execution.
3. **Completion & Teardown**:
   - Direct encode/decode waits on `IRQ 0x20` (`irq20_media1b_done_isr` at `0x4000FA5C` -> `rtos_sig_sem(0x12)`), reads `0xF400_0040` (decode status, `0x402E23D8`) or `0xF400_002C/30/34` (24-bit encoded entropy length, `0x402E0C5C`), flushes `MEDIA_1B +0x014`, acks `+0x048 = 1`, polls `+0x0A0 == 1`, and disables `0xF01B_0040 = 0` (`0x402E0BF8` / `0x402E06A0`).

---

## 3. `mode8` (`0xF400_0000 = 8`) vs Encode (`0x01 / 0x11`) & Rescale Behavior
- **`0xF400_0000 = 0x08` (`mode8` Hardware JPEG Decode)**:
  - Used by `0x402BF670` (`jpeg_encode_frame`, actually `mode8` decode + ROI crop), `0x402D2D68` (`jpeg_decode_frame`), `0x402DB954` (`jpeg_hw_decode_init_mode8`), `0x402DBFCC` (`jpeg_hw_codec_exec_pipeline`), and `0x402DE61C`.
  - **MCU Alignment**: YUV420 (`fmt == 'U'` / `0x55`, `0xF01B_0030 = 1`) aligns width and height to `16x16`; YUV422 (`0xF01B_0030 = 0`) aligns width to `16` and height to `8` (`16x8`).
  - **Max Width**: `3280` (`0x0CD0`) checked in `0x402BF670` (falls back to banded `mode8` decode into `0x41D3_C800` if `w > 0xCD0` or `w*h > 0x79EC00`) and `0x402D2CBC`.
  - **Direct Decode vs Rescale (`0x402DBFCC`)**:
    - If target `(dst_w, dst_h)` matches source `(src_w, src_h)` (or alternate `(alt_w, alt_h)`), executes single-shot `IRQ 0x20` decode (`sem 0x12`, timeout `2000` ticks). Reads `0xF400_0040` via `0x402E23D8` and validates via `0x402E23F0` (`0, 0x0B, 0x0C, 0x0D, 0x0E` are accepted; other codes fail). If `sem 0x12` times out (`-0x55`) with `0xF01B_00B0 == 1`, retries once on the banded rescale path.
    - If scaling is needed (or in `0x402D2D68`), `CTRL_F4 = 8` decodes MCU strips into `0x41D3_C800` (`0x0074F200`) while `MEDIA_1A` (`0xF01A_0000..70`), `ISP_11` scaler (`0xF011_0400..042C`), and `DISP_18` (`0xF018_0060..E0`) rescale strip-by-strip (`0xF018_00E0 & 0x20`).
- **`0xF400_0000 = 0x01 / 0x11` (Hardware JPEG Encode)**:
  - Driven by `0x402E06F0` (`jpeg_hw_encode_init_tables`): writes `0x01` for YUV422 (`param_1[0xe] != 1`), then `ORR 0x10` -> `0x11` for YUV420 (`param_1[0xe] == 1`).
  - Programs `0xF400_000C = 0x14`, `0xF400_0010 = 0x3C`, big-endian dimensions `(h>>8, h&0xFF, w>>8, w&0xFF)` into `+0x01C..+0x028`, and loads scaled 64-entry Q-tables (`0xF400_0400/0500`) + DHT tables (`0xF400_0800..0CC0`).
  - On completion, `ctrl_f4_read_entropy_len` (`0x402E0C5C`) reads the 24-bit compressed bitstream byte count from `(+0x02C << 16) | (+0x030 << 8) | +0x034`.

---

## 4. Complete `CTRL_F4` Register & LUT Window Map

| Offset | Address | DB Name | Proposed Name | Width | Access | Accessor Functions | Function & Bitfields |
|---|---|---|---|---:|---|---|---|
| `+0x000` | `0xF400_0000` | `CTRLF4_R000_RW` | `CTRLF4_CMD_MODE` | 4 B | `rw` | `0x402BF670`, `0x402D2D68`, `0x402DB954`, `0x402DBFCC`, `0x402DE61C`, `0x402E06F0` | Codec mode: `0x01` = encode YUV422, `0x11` = encode YUV420 (`bit 4`), `0x08` = decode (`mode8`) |
| `+0x004` | `0xF400_0004` | `CTRLF4_R004_WO` | `CTRLF4_CTRL_STROBE` | 4 B | `w` | `0x402BF670`, `0x402D2D68`, `0x402DBE7C`, `0x402DBFCC`, `0x402DE61C`, `0x402E1BBC`, `0x402E20D4`, `0x402E232C` | `0x80 -> 0` = soft reset (`0x402E232C`); `0x01` = start encode/decode |
| `+0x00C` | `0xF400_000C` | `CTRLF4_R00C_WO` | `CTRLF4_ENC_CFG0` | 4 B | `w` | `0x402E06F0` | Written `0x14` (`20`) during JPEG encode table init |
| `+0x010` | `0xF400_0010` | `CTRLF4_R010_WO` | `CTRLF4_ENC_CFG1` | 4 B | `w` | `0x402E06F0` | Written `0x3C` (`60`) during JPEG encode table init |
| `+0x01C` | `0xF400_001C` | `CTRLF4_R01C_WO` | `CTRLF4_HEIGHT_HI` | 4 B | `w` | `0x402E06F0` | `[7:0]` Encode image height high byte `(h >> 8) & 0xFF` |
| `+0x020` | `0xF400_0020` | `CTRLF4_R020_WO` | `CTRLF4_HEIGHT_LO` | 4 B | `w` | `0x402E06F0` | `[7:0]` Encode image height low byte `h & 0xFF` |
| `+0x024` | `0xF400_0024` | `CTRLF4_R024_WO` | `CTRLF4_WIDTH_HI` | 4 B | `w` | `0x402E06F0` | `[7:0]` Encode image width high byte `(w >> 8) & 0xFF` |
| `+0x028` | `0xF400_0028` | `CTRLF4_R028_WO` | `CTRLF4_WIDTH_LO` | 4 B | `w` | `0x402E06F0` | `[7:0]` Encode image width low byte `w & 0xFF` |
| `+0x02C` | `0xF400_002C` | `CTRLF4_R02C_RO` | `CTRLF4_ENTROPY_LEN_HI` | 4 B | `r` | `0x402E0C5C` | `[7:0]` Encoded JPEG entropy byte count bits `[23:16]` |
| `+0x030` | `0xF400_0030` | `CTRLF4_R030_RO` | `CTRLF4_ENTROPY_LEN_MID` | 4 B | `r` | `0x402E0C5C` | `[7:0]` Encoded JPEG entropy byte count bits `[15:8]` |
| `+0x034` | `0xF400_0034` | `CTRLF4_R034_RO` | `CTRLF4_ENTROPY_LEN_LO` | 4 B | `r` | `0x402E0C5C` | `[7:0]` Encoded JPEG entropy byte count bits `[7:0]` |
| `+0x040` | `0xF400_0040` | `CTRLF4_R040_RO` | `CTRLF4_DECODE_STATUS` | 4 B | `r` | `0x402E23D8` | Decode result/error code (`0, 0x0B..0x0E` = OK/benign via `0x402E23F0`; other = fault) |

### LUT RAM Windows (`0xF400_0400..0xF400_0CC0`, written as 32-bit words in `0x402E06F0`)
- `0xF400_0400..0x04FC` (64 words): Luminance quantization table (`0x403E6444` base table scaled by `q`, clamped `1..255`).
- `0xF400_0500..0x05FC` (64 words): Chrominance quantization table (`0x403E64C4` base table scaled by `q`, clamped `1..255`).
- `0xF400_0600` / `0xF400_0700`: Additional Q-table base pointers loaded onto stack in `0x402E06F0` (not populated in standard 2-table Baseline JPEG encode).
- `0xF400_0800..0x083C` (16 words) / `0xF400_0840..0x086C` (12 words): DC Luminance Huffman counts / symbols.
- `0xF400_0880..0x08BC` (16 words) / `0xF400_08C0..0x0B44` (162 words): AC Luminance Huffman counts / symbols.
- `0xF400_0C00..0x0C3C` (16 words) / `0xF400_0C40..0x0C6C` (12 words): DC Chrominance Huffman counts / symbols.
- `0xF400_0C80..0x0CBC` (16 words) / `0xF400_0CC0..0x0F44` (162 words): AC Chrominance Huffman counts / symbols.

---

## 5. Live Silicon Verification — `CTRL_F4 = 0x11` (`YUV420`) Root Cause (Epoch D)
In Epoch C, `320x240` `CTRL_F4 = 0x11` with `MEDIA_1B +0x030 = 1` timed out at `302 ms`. Epoch D's 5-variant matrix (`ACCEL_BENCH_YUV420_ENC`, `120 ms` Timer 4 cap) isolated the exact condition:
- **`MEDIA_1B +0x030 = 1` (`v1`, `v3`)**: Stalls consistently (`hw_ok=False, timed_out=True`, `+0x090=0, +0x0A0=0, +0x0B0=1, +0x080=0x003C6700`).
- **`MEDIA_1B +0x030 = 0` (`v0`, `v2`, `v4`, matching ROM `0x402E1A44`)**: **`CTRL_F4 = 0x11` completes cleanly in HW (`+0x090=1, +0x0A0=1, +0x0B0=0`)** across `320x240` (`4,229 B`, `+0x080=0x003C0440`), `160x128` (`3,087 B`), and `640x480` (`7,986 B`). Note `mode8` round-trip decode returned `False` when encoding 4:2:2-packed YVYU input with `SOF0=0x22` headers.
