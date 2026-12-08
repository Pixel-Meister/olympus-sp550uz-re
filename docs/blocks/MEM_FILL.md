# `MEM_FILL` (`0xF003_0000..0xF003_009C`) — SDRAM Memory Arbiter & Burst Fill DMA Specification

## 1. Overview & Live Baseline
- **Base Address**: `0xF003_0000` (inside `mmio_f0` `0xF000_0000..0xF01F_FFFF`; **denied** by `firmware_sdram` bridge `is_safe_bridge_peek_range` because `0xF001_0000..=0xF003_FFFF` is restricted).
- **DB Footprint**: 25 registers (`0xF003_0000..0xF003_009C`, 20 static + 5 live Tier U), **2 accessor functions**:
  - `0x4000A014` (`mem_fill_init_regs`, 240 B): Boot-time SDRAM arbiter & fill engine initializer called from `soc_init_peripherals` (`0x40009C50`).
  - `0x402B5534` (`mem_fill_sdram_burst`, 760 B): Runtime semaphore-guarded SDRAM burst fill driver (with an embedded CPU fallback fill routine at `0x402B5774`).
- **Stock USB-PTP Live Readback (`docs/live_sweep_report.md`, 2026-12-05)**:
  - Tier A (`2 / 2` non-zero): `0xF003_0020 = 0x00138200` (matches `DISP_PLANE0_BASE0 = 0x00138200` / `ISP19_PLANE0_BASE0 = 0x00138200`, SDRAM `0x404E_0800` cleared by `0x402B5A50`), `0xF003_0080 = 0x00000001` (idle/done status).
  - Tier U (`5` newly discovered non-zero slots): `+0x000 = 0x00000050`, `+0x010 = 0x311C0001`, `+0x054 = 0x0000121D`, `+0x084 = 0x00000180`, `+0x09C = 0x00000001`.

---

## 2. Critical Correction to Legacy Register Naming (`+0x020..+0x030`)
Disassembly of `mem_fill_sdram_burst` (`0x402B5534`) and `mem_fill_init_regs` (`0x4000A014`) proves that the legacy names on `+0x020..+0x030` in `firmware.db` were shifted/swapped relative to actual hardware usage:
- **`0xF003_0020`** (`MEM_FILL_CTRL` in DB) actually receives **`dst_word_addr`** (`word_offset + (chunk_idx << 18)`)! Live USB-PTP readback `0x00138200` (`(0x404E_0800 - 0x4000_0000) >> 2`) confirms this directly.
- **`0xF003_0024`** (`MEM_FILL_DST_ADDR` in DB) actually receives **`burst_count - 1`** (`0x07FF` max = 2048 bursts per transfer, `0` = 1 burst; init `0x200`).
- **`0xF003_0028`** (`MEM_FILL_PATTERN` in DB) actually receives **`burst_len - 1`** (`0x7F` max = 128 words = 512 B per burst; `rem_words - 1` for tail).
- **`0xF003_002C`** (`MEM_FILL_COUNT` in DB) actually receives the **trigger pulse** (`1 -> 0`).
- **`0xF003_0030`** (`MEMFILL_R030_WO` in DB) actually receives the **32-bit fill pattern word** (`param_3` in `0x402B5534`, initialized to `0x88888888` in `0x4000A014`).
- **`0xF003_0080`** (`MEM_FILL_GLOBAL_CFG` in DB) is the **completion/ready status** polled for `== 1` in `0x402B5534`.

---

## 3. Prerequisites, Semaphore, Chunking & Polling Timeout (`0x402B5534`)
1. **RTOS Semaphore `0x1A`**:
   - Entry calls `rtos_wai_sem(0x1A)` (`0x400045A8` at `0x402B555C`); every return path (including `size == 0` -> `-1` and timeout -> `-2`) releases `rtos_sig_sem(0x1A)` (`0x40004608` at `0x402B5764`).
2. **No Dynamic Clock Gating**:
   - `MEM_FILL` is initialized once at cold boot by `0x4000A014` (`soc_init_peripherals`) and requires no per-transfer `SYS_CLK` or `DISP_18` routing changes.
3. **Transfer Decomposition (`int mem_fill_sdram_burst(uint32_t word_off, uint32_t word_count, uint32_t val)`)**:
   - Note: `word_off` is already a 32-bit word offset relative to `0x4000_0000` (e.g. `0x00138200` passed by `isp_util_402b5a50` `0x402B5A50` with `word_count = 0x2D000` = 720x512 YUV422 frame).
   - Writes `0xF003_0030 = val` once before splitting `word_count` into up to 3 hardware phases:
     1. **256 K-word super-chunks (`word_count >> 18`)**: Each iteration programs `burst_len = 0x7F` (128 words), `burst_cnt = 0x07FF` (2048 bursts = `262,144` words = 1 MiB), `dst = word_off + i * 0x40000`, pulses `0xF003_002C = 1 -> 0`, and polls `0xF003_0080 == 1`.
     2. **128-word bursts (`(word_count >> 7) & 0x7FF`)**: Programs `burst_len = 0x7F`, `burst_cnt = mid_bursts - 1`, `dst = word_off + (chunks << 18)`, pulses `0xF003_002C = 1 -> 0`, and polls `0xF003_0080 == 1`.
     3. **Remainder words (`word_count & 0x7F`)**: Programs `burst_len = rem_words - 1`, `burst_cnt = 0`, `dst = word_off + (chunks << 18) + (mid_bursts << 7)`, pulses `0xF003_002C = 1 -> 0`, and polls `0xF003_0080 == 1`.
4. **Polling Timeout & Return Codes**:
   - Timeout cap loaded at `0x402B5584`: **`0x004C_4B40`** (`5,000,000` loop iterations).
   - Returns `0` on success, `-1` (`0xFFFFFFFF`) if `word_count == 0`, `-2` (`0xFFFFFFFE`) on `0xF003_0080` polling timeout.
   - Note: `0x402B5774..0x402B5828` (embedded within `0x402B5534` size `760`) is a CPU `STMIA` 4-word/tail fallback fill routine (`(word_off << 2) + 0x4000_0000`).

---

## 4. Context Around the 5 New Tier U Registers (`+0x000, +0x010, +0x054, +0x084, +0x09C`)
`0xF003_0000..0x009C` houses the **SDRAM Memory Controller / Bus Arbiter + Burst Fill Engine** (which is why `firmware_sdram` and the stock `mmio_sweep_probe` classify `0xF003` alongside SDRAM timing blocks `PERI_01_02` `0xF001/F002`):
1. **`0xF003_0000` (`+0x000`, live `0x00000050`)**: Sits directly ahead of `0xF003_000C = 0x14` (`0x4000A014`). Represents the SDRAM arbiter / refresh / FIFO threshold configuration (`0x50` = 80 cycles/entries, hardware-latched or boot-ROM configured).
2. **`0xF003_0010` (`+0x010`, live `0x311C0001`)**: Sits between `+0x00C = 0x14` and `+0x018 = 0`. Bit 0 = `1` with upper bits `0x311C` (SDRAM arbiter/controller status or bus-port ready/revision word).
3. **`0xF003_0054` (`+0x054`, live `0x0000121D`)**: Sits immediately after the **5-word byte-packed bus-master arbitration / priority ID LUT** programmed by `0x4000A014`:
   - `+0x040 = 0x04030605` (client IDs `05, 06, 03, 04`)
   - `+0x044 = 0x02010007` (client IDs `07, 00, 01, 02`)
   - `+0x048 = 0x0B0F0908` (client IDs `08, 09, 0F, 0B`)
   - `+0x04C = 0x180A0D0C` (client IDs `0C, 0D, 0A, 18`)
   - `+0x050 = 0x11101A19` (client IDs `19, 1A, 10, 11`)
   - **`+0x054 = 0x0000121D`** (byte-packed client IDs **`1D, 12, 00, 00`**): The 6th slot of the 22-entry SDRAM bus-master arbitration table, retaining its hardware reset value (`0x12`, `0x1D`) because `0x4000A014` only overwrote the first 5 words (`+0x040..+0x050`).
4. **`0xF003_0084` (`+0x084`, live `0x00000180`)**: Sits immediately after `+0x080 = 1` (`MEM_FILL_STATUS`); arbiter/DMA bandwidth or burst water-mark status (`0x180` = 384).
5. **`0xF003_009C` (`+0x09C`, live `0x00000001`)**: Trailing arbiter/port enable/status flag (`1`) at the upper boundary of the `0xF003` register bank.

---

## 5. Complete `MEM_FILL` Register Map (All 25 DB Registers)

| Offset | Address | DB Name | Functional Name | Width | Access | Boot Init (`0x4000A014`) | Live PTP | Function & Context |
|---|---|---|---|---:|---|---|---|---|
| `+0x000` | `0xF003_0000` | `MEMFILL_R000_LIVE` | `MEMFILL_ARBITER_CFG0` | 4 B | `r` | — | `0x00000050` | Tier U: Arbiter/refresh/FIFO threshold config (`0x50`) |
| `+0x00C` | `0xF003_000C` | `MEMFILL_R00C_WO` | `MEMFILL_ARBITER_TIMING` | 4 B | `w` | `0x00000014` | — | Arbiter timing/limit (`20`) set in `0x4000A014` |
| `+0x010` | `0xF003_0010` | `MEMFILL_R010_LIVE` | `MEMFILL_ARBITER_ID_STAT` | 4 B | `r` | — | `0x311C0001` | Tier U: Arbiter/SDRAM controller status/ID (`0x311C0001`) |
| `+0x018` | `0xF003_0018` | `MEMFILL_R018_WO` | `MEMFILL_R018_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` at boot (`0x4000A014`) |
| `+0x020` | `0xF003_0020` | `MEM_FILL_CTRL` *(legacy)* | `MEM_FILL_DST_WORD_ADDR` | 4 B | `rw` | `0x00000000` | `0x00138200` | SDRAM destination word offset `(addr - 0x40000000) >> 2` (`0x404E0800` live) |
| `+0x024` | `0xF003_0024` | `MEM_FILL_DST_ADDR` *(legacy)* | `MEM_FILL_BURST_COUNT` | 4 B | `w` | `0x00000200` | — | Burst count minus 1 (`0..0x7FF`; `0x7FF` = 2048 bursts) |
| `+0x028` | `0xF003_0028` | `MEM_FILL_PATTERN` *(legacy)* | `MEM_FILL_BURST_LEN` | 4 B | `w` | `0x0000007F` | — | Burst length in 32-bit words minus 1 (`0..0x7F`; `0x7F` = 128 words) |
| `+0x02C` | `0xF003_002C` | `MEM_FILL_COUNT` *(legacy)* | `MEM_FILL_TRIGGER` | 4 B | `w` | `0x00000000` | — | Transfer start strobe (`1 -> 0` pulse in `0x402B5534`) |
| `+0x030` | `0xF003_0030` | `MEMFILL_R030_WO` | `MEM_FILL_PATTERN_WORD` | 4 B | `w` | `0x88888888` | — | 32-bit SDRAM fill pattern written by `0x402B5534` |
| `+0x034` | `0xF003_0034` | `MEMFILL_R034_WO` | `MEMFILL_R034_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` at boot |
| `+0x038` | `0xF003_0038` | `MEMFILL_R038_WO` | `MEMFILL_R038_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` at boot |
| `+0x03C` | `0xF003_003C` | `MEMFILL_R03C_WO` | `MEMFILL_R03C_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` at boot |
| `+0x040` | `0xF003_0040` | `MEMFILL_R040_WO` | `MEMFILL_ARB_PRIO0` | 4 B | `w` | `0x04030605` | — | Arbiter client ID/priority slot `[0..3]` (`05, 06, 03, 04`) |
| `+0x044` | `0xF003_0044` | `MEMFILL_R044_WO` | `MEMFILL_ARB_PRIO1` | 4 B | `w` | `0x02010007` | — | Arbiter client ID/priority slot `[4..7]` (`07, 00, 01, 02`) |
| `+0x048` | `0xF003_0048` | `MEMFILL_R048_WO` | `MEMFILL_ARB_PRIO2` | 4 B | `w` | `0x0B0F0908` | — | Arbiter client ID/priority slot `[8..11]` (`08, 09, 0F, 0B`) |
| `+0x04C` | `0xF003_004C` | `MEMFILL_R04C_WO` | `MEMFILL_ARB_PRIO3` | 4 B | `w` | `0x180A0D0C` | — | Arbiter client ID/priority slot `[12..15]` (`0C, 0D, 0A, 18`) |
| `+0x050` | `0xF003_0050` | `MEMFILL_R050_WO` | `MEMFILL_ARB_PRIO4` | 4 B | `w` | `0x11101A19` | — | Arbiter client ID/priority slot `[16..19]` (`19, 1A, 10, 11`) |
| `+0x054` | `0xF003_0054` | `MEMFILL_R054_LIVE` | `MEMFILL_ARB_PRIO5` | 4 B | `r` | — | `0x0000121D` | Tier U: Arbiter client ID/priority slot `[20..21]` (`1D, 12, 00, 00`) |
| `+0x060` | `0xF003_0060` | `MEMFILL_R060_WO` | `MEMFILL_R060_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` at boot |
| `+0x070` | `0xF003_0070` | `MEMFILL_R070_WO` | `MEMFILL_ARB_EN` | 4 B | `w` | `0x00000001` | — | Arbiter global enable (`1` at boot) |
| `+0x074` | `0xF003_0074` | `MEMFILL_R074_WO` | `MEMFILL_R074_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` at boot |
| `+0x078` | `0xF003_0078` | `MEMFILL_R078_WO` | `MEMFILL_R078_WO` | 4 B | `w` | `0x00000000` | — | Cleared to `0` at boot |
| `+0x080` | `0xF003_0080` | `MEM_FILL_GLOBAL_CFG` *(legacy)* | `MEM_FILL_STATUS` | 4 B | `r` | — | `0x00000001` | Poll `== 1` for burst fill idle/completion (`0x402B5534`) |
| `+0x084` | `0xF003_0084` | `MEMFILL_R084_LIVE` | `MEMFILL_ARB_STATUS1` | 4 B | `r` | — | `0x00000180` | Tier U: Arbiter/FIFO watermark or status (`0x180`) |
| `+0x09C` | `0xF003_009C` | `MEMFILL_R09C_LIVE` | `MEMFILL_ARB_READY` | 4 B | `r` | — | `0x00000001` | Tier U: Trailing arbiter ready/active flag (`1`) |
