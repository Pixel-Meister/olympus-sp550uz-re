# `ISP_15` (`0xF015_0000..0xF015_0108`) — Audio PCM / I2S DMA Engine & 4-Channel 10-bit SAR ADC Specification

Target: Olympus SP-550UZ `v1.104` (Zoran COACH-8P / Sanyo EV1MSS11 / TruePic III, ARM946E-S)  
Sources: `firmware.db` (`fwtool.py inspect` across all 26 accessor functions), `docs/soc_fuzzer/live_sweep_report.md`, `SOC Fuzzer out/sweep_results.jsonl`, `olympus-sp550uz-re_rust_firmware/crates/coach-soc/src/audio.rs`

---

## 1. Architecture Overview & Live Baseline
- **Base Address**: `0xF015_0000` (inside `mmio_f0` `0xF000_0000..0xF01F_FFFF`; peekable via `firmware_sdram` bridge).
- **DB Footprint**: **45 registers** (`0xF015_0000..0xF015_0108`: 43 static + 2 live Tier U `+0x100, +0x108`), **26 accessor functions** in `firmware.db`.
- **Two Hardware Sub-Engines Inside `ISP_15`**:
  1. **Audio PCM / I2S Codec + Ring-Buffer DMA Engine (`AUDIO_PCM`)**:
     - `+0x000..+0x01C`: 8-word (16 x 16-bit) **PCM Playback FIFO** (`0x402C8020`).
     - `+0x020..+0x03C`: Control, format, slot config, BCLK/frame dividers derived from `48.0 MHz` (`0x02DC6C00`, `0x400089C8`).
     - `+0x040..+0x080`: SDRAM ring-buffer DMA engine (`+0x04C` start word, `+0x050` end word, `+0x054` chunk words, `+0x05C` watermark, `+0x070..+0x07C` gain/mixer/codec flags, `+0x080` IRQ status -> **IRQ `0x26`**, `0x40102834`).
     - `+0x090..+0x0AC`: 8-word (16 x 8/16-bit) **PCM Capture/Record FIFO** (`0x402C8308`).
     - `+0x0C0..+0x0C8`: Busy status (`+0x0C0`), A/V sync word pointer (`+0x0C4`), current DMA word pointer (`+0x0C8`).
  2. **4-Channel 10-bit SAR ADC**:
     - `+0x024[19:17]` (`0x000E_0000`) & `+0x030[4:0]` (`0x10`/`0x17`): ADC clock/channel enable (`0x40008964`, `0x40008A5C`).
     - `+0x0B0` (`ch0 = [9:0]`, `ch1 = [25:16]`) & `+0x0B4` (`ch2 = [9:0]`, `ch3 = [25:16]`): 10-bit ADC sample readback (`0x400088B0`, `0x40008A34`).
- **Stock USB-PTP Live Readback (`docs/live_sweep_report.md`, 2026-12-05)**:
  - **Tier A (`13 / 25` non-zero)** across `0xF015_0020..0xF015_00C8`:
    - `+0x020 = 0x00000011` (reset/idle bit 4 + enable bit 0)
    - `+0x024 = 0x000E1010` (ADC bits `[19:17]` + audio format `0x1010`)
    - `+0x030 = 0x1CE70010` (audio/ADC divider + bit 4)
    - `+0x034 = 0x1193176F` (**`48 MHz / (0x176F + 1) = 48,000,000 / 6000 = 8,000 Hz`**; `[28:16] = 0x1193 = 4499 = 6000*3/4 - 1`)
    - `+0x04C = 0x00772600` (SDRAM `0x41DC_9800` ring start)
    - `+0x050 = 0x00776480` (SDRAM `0x41DD_9200` ring end; `0x3E80` words = `64,000` B)
    - `+0x054 = 0x000007D0` (`2,000` words = `8,000` B per DMA chunk)
    - `+0x058 = 0x02000000` (bit 25 mode/enable)
    - `+0x07C = 0x00001011` (codec flags)
    - `+0x080 = 0x00000801` (IRQ status/flags; bit 20 `0x00100000` = `0`)
    - `+0x0B0 = 0x03ED03ED`, `+0x0B4 = 0x03ED03ED` (all 4 10-bit ADC channels reading `0x03ED = 1005 / 1023`)
    - `+0x0C8 = 0x00772694` (SDRAM `0x41DC_9A50`, active/latched DMA word pointer inside `[0x41DC_9800..0x41DD_9200]`)
  - **Tier U (`2 / 24` non-zero)** across `+0x064..+0x06C, +0x084..+0x08C, +0x0B8..+0x0BC, +0x0CC..+0x108`:
    - `0xF015_0100` (`+0x100`): **`0x00001000`**
    - `0xF015_0108` (`+0x108`): **`0x0EA51675`**

---

## 2. Complete Inventory of All 26 `ISP_15` Accessor Functions

### 2.1 Boot Init & SAR ADC Subsystem (`5` functions)
| Addr | DB Name / Role | Size | Target Regs | Exact Behavior & Callers |
|---|---|---:|---|---|
| `0x4000D51C` | `isp15_init_regs` | 372 B | `+0x000..+0x060`, `+0x070..+0x080` (30 writes) | Caller: `soc_init_peripherals` (`0x40009CA4`). Sets `+0x020=0x10`, `+0x024=0x60010`, `+0x028=0x100`, `+0x030=0x1B3`, `+0x034=0x11DF17D4`, `+0x038=0x05F40BE9`, `+0x044=0x04000000`, `+0x05C=0x01FFFFFF`, `+0x074=0x00808080`, `+0x07C=0x1011`, all others `0`. |
| `0x40008964` | `adc_power_and_start` | 88 B | `+0x030`, `+0x024` | Caller: `0x400347F8` (`0x400347D4`). Calls `sys_clk_disp_power(0xFFFFFFFF, ((ch & 7) << 17) \| 0x300000, 1)`, sets `+0x030 = (r30 & ~0x1FFF) \| 0x10`, sets `+0x024 \|= 0x000E0000`. |
| `0x40008A5C` | `adc_ensure_enabled` | 88 B | `+0x030`, `+0x024` | Callers: `0`. Calls `sys_clk_disp_power(0xFFCDFFFF, 0x120000, 1)`, writes `+0x030 = 0x17` if `0`, `+0x024 \|= 0x000E0000` if `0`. |
| `0x400088B0` | `adc_read_channel` | 180 B | `+0x0B0`, `+0x0B4` | Caller: `0x40034818` (`0x400347D4`). Reads 10-bit SAR ADC channel by bitmask: `0` -> `+0xB0[9:0]`, `bit0` -> `+0xB0[25:16]`, `bit1` -> `+0xB4[9:0]`, `bit2` -> `+0xB4[25:16]`. |
| `0x40008A34` | `adc_read_ch1` | 40 B | `+0x0B0` | Callers: `0`. Returns `(*0xF01500B0 >> 16) & 0x3FF`. |

### 2.2 Audio Sample-Rate Clock, FIFOs & DMA Primitives (`9` functions)
| Addr | DB Name / Role | Size | Target Regs | Exact Behavior & Callers |
|---|---|---:|---|---|
| `0x400089C8` | `audio_set_sample_rate_div` | 108 B | `+0x034`, `+0x038` | Callers: `11` (`0x402C78BC`, `0x402C8664`, `0x402C8A40`, `0x402C8F28`, `0x402C91BC`). Computes `div = 48,000,000 / sample_rate` (`rt_sdiv64`); writes `+0x034[28:16] = (div*3/4)-1` and `+0x038 = ((div>>2)-1)<<16 \| ((div>>1)-1)`. |
| `0x402C8020` | `audio_write_pcm_fifo16` | 744 B | `+0x000..+0x01C` | Caller: `0x402F120C` (`0x402F0278`, `"3F_AGC="`). Packs 16 signed 16-bit PCM samples (`(s_even << 2) \| (s_odd << 18)`) into 8 FIFO words `+0x000..+0x01C`. |
| `0x402C8308` | `audio_read_pcm_fifo16` | 524 B | `+0x090..+0x0AC` | Caller: `0x402F13D4` (`0x402F13C8`). Unpacks 16 bytes/samples (`(w >> 2) & 0xFF`, `(w >> 18) & 0xFF`) from 8 RO FIFO words `+0x090..+0x0AC`. |
| `0x402C8514` | `audio_is_dma_busy` | 24 B | `+0x0C0` | Callers: `13` (`0x402C78BC`, `0x402C7F50`, `0x402C8664`, `0x402C8A40`, `0x402C8EC0`, `0x402C9434`, etc.). Returns `*0xF01500C0 & 1`. |
| `0x402C852C` | `audio_clear_dma_busy` | 64 B | `+0x0C0` | Caller: `0x4012B2DC`. If `*0xF01500C0 & 1`, clears bit 0 (`&= ~1`). |
| `0x402C962C` | `audio_set_dma_ring_buf` | 212 B | `+0x04C..+0x054`, `+0x05C` | Callers: `5` (`0x400C8698`, `0x400C981C`, `0x400C9AA4`, `0x402F1D44/E80`). Validates `chunk_words` (`(n & 7) == 0`, `0x28 <= n <= 0x1F40`), sets `+0x04C=start_word`, `+0x050=end_word`, `+0x054=chunk_words`, `+0x05C=end_word - 0x10`, flushes/invalidates DCache (`0x400C8E1C/44`). |
| `0x402C9700` | `audio_get_dma_word_ptr` | 20 B | `+0x0C8` | Callers: `2` (`0x400C9EAC`, `0x400CC194`). Returns `*0xF01500C8`. |
| `0x402C9714` | `audio_get_sync_word_ptr` | 20 B | `+0x0C4` | Callers: `6` (incl. `irq19_handler_401026f4` at `0x40102780` for A/V sync drift). Returns `*0xF01500C4`. |
| `0x402C8E78` | `audio_soft_reset_pulse` | 72 B | `+0x020`, `+0x040` | Caller: `0x400C9BAC`. Calls `0x402C8EC0`, pulses `+0x040 = 0 -> 1` with `rtos_dly_tsk(2)`/`(7)`, clears `+0x020` bit 4 (`0x10`). |

### 2.3 Audio Mode Config, Start/Stop & External vs Internal Codec Dispatch (`11` functions)
Notice how `*0x403F3E14 == 1` selects the **external/alternate codec path** (`0x402C8664`, `0x402C8F28`, `0x402C91BC`, `0x402C9434`) while `*0x403F3E14 != 1` uses the **internal path** (`0x402C78BC`, `0x402C7A78`, `0x402C7CAC`, `0x402C7F50`), and `*0x403F3E18 == 1` selects external I2S/pinmux mode (`SYS_CLK` slot `0x1E`, `0xF0000024 &= ~0x3000`, `GPIO_PINMUX` `0xF0080060`):

| Addr | Size | Role | Clock / IRQ / MMIO Operations |
|---|---:|---|---|
| `0x402C8EC0` | 104 B | `audio_halt_and_wait_idle` | Sets `+0x020 \|= 0x10`, `+0x040 = 0`, polls `0x402C8514() == 0` up to 1000 x 10 ticks (`0x4000225C`). |
| `0x402C78BC` | 444 B | `audio_init_rate_and_mode` | If `*0x403F3E14==1` tail-calls `0x402C8664`. Else enables `SYS_CLK` slot `0x1C` (`0x40008504(0x1C, 0)`), sets `+0x020=(r20&0x1000)\|0x11`, `+0x024=0xE0010`/`0xE0311`, stops `+0x040=0`, waits idle, `+0x044=1`, `+0x048=3`/`7`, sets `+0x034`/`+0x038`/`+0x030`. |
| `0x402C8664` | 988 B | `audio_init_ext_codec` | Enables `SYS_CLK` slots `0x1A, 0x1C` (and `0x1E` + `0xF0000024 &= ~0x3000` + `0xF0080060` if `*0x403F3E18==1`), sets `+0x020/24/58`, waits `+0x0C0` idle, writes `+0x044=1`, `+0x048=3/7`, `+0x070=1`, `+0x074=0x00808080`, `+0x07C \|= 0x1001`, configures `0x400089C8`, clears ring/codec state via 14 helpers. |
| `0x402C8A40` | 1080 B | `audio_setup_record_or_tone` | Sibling of `0x402C8664`: identical `SYS_CLK` (`0x1A/1C/1E`, `0xF0000024 &= ~0x3000`) & `GPIO_PINMUX` (`0xF0080060`) setup, configures `+0x028=0x01100100` (if `r1==1` else `0x20`), masks `+0x02C[15:0]`, programs `+0x030`/`+0x034`/`+0x038` under `cpu_disable_interrupts(0xC0)`. |
| `0x402C7A78` | 564 B | `audio_start_playback` | If `*0x403F3E14==1` calls `0x402C8F28`. Else writes `+0x04C`/`+0x050`, `+0x044=1`, `+0x020\|=1`, `+0x070=0`, `+0x028=0`, `+0x030`, clears `ISP19_R000[15]` via `0x40009BD0`, enables IRQ `0x26` (`0x4000EA2C(0x26)`), pulses `+0x040 = 0 -> 1`. |
| `0x402C8F28` | 660 B | `audio_start_playback_ext` | Validates `+0x054/+0x04C/+0x050 != 0`, enables IRQ `0x26`, sets `+0x028/30/34/44=1`, `+0x020=(r20&0x1010)\|0x100001`, pulses `+0x040 = 0 -> 1`, sets record/play state (`0x400C94E8(1)`), clears `+0x020` bit 4 (`0x10`). |
| `0x402C7CAC` | 596 B | `audio_start_capture` | If `*0x403F3E14==1` calls `0x402C91BC`. Else enables `ISP19_R000[16:15]`, enables IRQ `0x26`, sets `+0x028=1`, `+0x044=0`, pulses `+0x040 = 0 -> 1` (microphone/ADC capture path). |
| `0x402C91BC` | 632 B | `audio_start_capture_ext` | Validates `+0x054/+0x04C/+0x050 != 0`, enables IRQ `0x26`, sets `+0x028=0x01000141` (or `1`), `+0x030/34`, `+0x044=0`, `+0x020=(r20&0x1000)\|0x100001`, pulses `+0x040 = 0 -> 1`, clears `+0x020` bit 4. |
| `0x402C7F00` | 80 B | `audio_enable_mic_bias_path` | Callers: `0`. Sets `+0x020=(r20&0x1000)\|1`, `+0x028=1`, updates `ISP19_R000` (`&= ~0x8000 \| 0x10000`) via `0x40009BD0`. |
| `0x402C7F50` | 208 B | `audio_stop_stream` | Callers: `13` (incl. `0x400CA278` from `irq26_handler_40102834` and `0x402F0278`). If `*0x403F3E14==1` calls `0x402C9434`. Else acks/disables IRQ `0x26` (`0x4000EA48(0x26)`), stops `+0x040=0`, waits `+0x0C0` idle, sets `+0x020` reset, clears `ISP19_R000[16]` / sets `[15]`. |
| `0x402C9434` | 412 B | `audio_stop_stream_ext` | Sets `+0x020 \|= 0x10`, writes `+0x040=0`, polls `+0x0C0` idle, gates off `SYS_CLK` slot `0x1C` (`0x40008648(0x1C, 0)`) if `ISP19_R000[21:15]` idle, clears `ISP19_R000[15]`. |

### 2.4 Interrupt Path: `0x40102834` (`irq26_handler_40102834`, 432 B)
- **Registration**: Installed for **IRQ `0x26` (38)** by `sys_init_all_rtos_objects` at `0x40123D70` (`rtos_def_inh(0x26, ...)` with literal `DAT_401247A8 = 0x40102834`, overriding `drv_register_core_irqs`).
- **ISR Execution Flow**:
  1. Reads `0xF015_0080` and checks **bit 20 (`0x0010_0000`)**.
  2. If bit 20 is set:
     - Checks `0x403EA318 == 1` (`0x400C96A4()`): signals semaphore `0x33` (`rtos_sig_sem(0x33)`), checks `rtos_ref_sem(0x33).cnt == 8` (buffer underrun/overrun threshold), and if reached halts audio via `0x400CA278 -> 0x402C7F50`.
     - Reads playback/record active flags (`0x400C9470 -> 0x41F8DEB8`, `0x400C9518 -> 0x41F8DEBC`). If either is `1`, increments chunk counter (`0x400C9660` / `0x400C964C`), compares against `ring_words / chunk_words` (`rt_udiv32(0x403F3E24, 0x403F3E20)` via `0x402C973C`/`0x402C9750`), and on wrap accumulates 64-bit sample total (`0x400C9634` / `0x400C961C`) and resets chunk counter to `0`.
     - If any stream/flag remains active (`== 1`), returns without signaling `sem 0x1E`.
  3. Otherwise (bit 20 == 0 or stream finished): clears `0x41F98C07` if `== 1`, else calls **`rtos_sig_sem(0x1E)`** to wake the waiting audio task.
- *(Note: Video VSYNC `irq19_handler_401026f4` (`0x401026F4`, IRQ `0x19`) also reads `0xF015_00C4` via `0x402C9714` every 25/30 frames for A/V sync drift correction.)*

---

## 3. Explanation of Tier U Discoveries `0xF015_0100` (`0x00001000`) & `0xF015_0108` (`0x0EA51675`)

- Static `ISP_15` references end at `0xF015_00C8` (`+0x0C8`, `audio_get_dma_word_ptr`). Tier U probed `+0x0CC..+0x108` (`+0x40` bytes past `+0x0C8`), finding all slots zero except:
  - **`0xF015_0100` (`+0x100`) = `0x00001000`** (`4096`, single bit 12 set — consistent with an unreferenced audio/ADC sub-block status/config flag or FIFO depth/threshold).
  - **`0xF015_0108` (`+0x108`) = `0x0EA51675`** (`hi16 = 0x0EA5 = 3749`, `lo16 = 0x1675 = 5749`).
- **Numerical Correlation with `0xF015_0034` (`0x1193176F`)**:
  - In stock USB-PTP mode, `0xF015_0034` is configured for `8,000 Hz` (`48 MHz / 8000 Hz = 6000 = 0x1770`, programmed as `lo13 = 0x176F = 5999` and `hi13 = 0x1193 = 4499`).
  - Both halfwords of `0xF015_0108` (`0x0EA5 = 3749` and `0x1675 = 5749`) lie strictly inside `[0..5999]` (`< 0x1770`), matching either a **live running dual-phase divider down-counter** clocked by the `48 MHz` audio/ADC timebase or a pair of **hardware-defaulted sub-block timing thresholds**. Epoch B `--temporal` (`t0` vs `t100` vs `t550`) snapshots will immediately distinguish whether `+0x108` ticks continuously or stays static.

---

## 4. Register Map (`0xF015_0000..0xF015_0108`)

| Offset | Address | DB Name | Access | Boot (`0x4000D51C`) | Live PTP | Role & Bitfields |
|---|---|---|---|---|---|---|
| `+0x000..+0x01C` | `0xF015_0000..001C` | `ISP15_R000_WO..R01C_WO` | `w` | `0` | Tier A skipped | 8-word (16x16-bit) PCM playback FIFO (`(s0<<2)\|(s1<<18)`, `0x402C8020`) |
| `+0x020` | `0xF015_0020` | `ISP15_R020_RW` | `rw` | `0x00000010` | `0x00000011` | Audio control: `[0]` en, `[4]` idle/reset, `[8]`, `[12]`, `[20]` ext |
| `+0x024` | `0xF015_0024` | `ISP15_R024_RW` | `rw` | `0x00060010` | `0x000E1010` | ADC `[19:17]` enables (`0xE0000`) + audio serial format (`0x1010`/`12`/`13`) |
| `+0x028` | `0xF015_0028` | `ISP15_R028_RW` | `rw` | `0x00000100` | `0x00000000` | I2S/codec channel slot mode (`0x1`, `0x20`, `0x100`, `0x01100100`) |
| `+0x02C` | `0xF015_002C` | `ISP15_R02C_RW` | `rw` | `0x00000000` | `0x00000000` | Secondary audio mode (`[15:0]` masked in `0x402C8A40`) |
| `+0x030` | `0xF015_0030` | `ISP15_R030_RW` | `rw` | `0x000001B3` | `0x1CE70010` | `[12:0]` ADC/audio clk (`0x10`/`0x17`); `[30:16]` 3x 5-bit BCLK dividers |
| `+0x034` | `0xF015_0034` | `ISP15_R034_RW` | `rw` | `0x11DF17D4` | `0x1193176F` | `48 MHz` sample-rate divider: `[12:0]=div-1`, `[28:16]=(div*3/4)-1` (`8 kHz` live) |
| `+0x038` | `0xF015_0038` | `ISP15_R038_WO` | `w` | `0x05F40BE9` | Tier A skipped | Frame sync thresholds: `[15:0]=(div>>1)-1`, `[31:16]=(div>>2)-1` |
| `+0x03C` | `0xF015_003C` | `ISP15_R03C_WO` | `w` | `0x00000000` | Tier A skipped | Cleared at boot |
| `+0x040` | `0xF015_0040` | `ISP15_R040_WO` | `w` | `0x00000000` | Tier A skipped | Audio DMA enable/trigger (`0` stop/reset, `1` start) |
| `+0x044` | `0xF015_0044` | `ISP15_R044_WO` | `w` | `0x04000000` | Tier A skipped | Audio DMA direction (`1` playback, `0` capture) |
| `+0x048` | `0xF015_0048` | `ISP15_R048_WO` | `w` | `0x00000000` | Tier A skipped | Audio DMA burst/channel config (`3` or `7`) |
| `+0x04C` | `0xF015_004C` | `ISP15_R04C_RW` | `rw` | `0x00000000` | `0x00772600` | Audio DMA ring start word offset (`0x41DC_9800` live) |
| `+0x050` | `0xF015_0050` | `ISP15_R050_RW` | `rw` | `0x00000000` | `0x00776480` | Audio DMA ring end word offset (`0x41DD_9200` live) |
| `+0x054` | `0xF015_0054` | `ISP15_R054_RW` | `rw` | `0x00000000` | `0x000007D0` | Audio DMA chunk/period words (`2000` words = `8 KB` live) |
| `+0x058` | `0xF015_0058` | `ISP15_R058_RW` | `rw` | `0x00000000` | `0x02000000` | Audio DMA mode (`[25:16]` updated in `0x402C8664`/`0x402C8A40`) |
| `+0x05C` | `0xF015_005C` | `ISP15_R05C_WO` | `w` | `0x01FFFFFF` | Tier A skipped | Audio DMA ring wrap/watermark word (`end_word - 0x10` in `0x402C962C`) |
| `+0x060` | `0xF015_0060` | `ISP15_R060_WO` | `w` | `0x00000000` | Tier A skipped | Cleared at boot |
| `+0x070` | `0xF015_0070` | `ISP15_R070_WO` | `w` | `0x00000000` | Tier A skipped | Audio gain/AGC enable (`0`/`1`) |
| `+0x074` | `0xF015_0074` | `ISP15_R074_WO` | `w` | `0x00808080` | Tier A skipped | Audio mixer/volume (`0x00808080`) |
| `+0x078` | `0xF015_0078` | `ISP15_R078_WO` | `w` | `0x00000000` | Tier A skipped | Cleared at boot |
| `+0x07C` | `0xF015_007C` | `ISP15_R07C_RW` | `rw` | `0x00001011` | `0x00001011` | Codec flags (`\|= 0x1001` in `0x402C8664`/`0x402C8A40`) |
| `+0x080` | `0xF015_0080` | `ISP15_R080_RW` | `rw` | `0x00000000` | `0x00000801` | Audio DMA IRQ status (`[20] = 0x00100000` checked by `irq26_handler_40102834`) |
| `+0x090..+0x0AC` | `0xF015_0090..00AC` | `ISP15_R090_RO..R0AC_RO` | `r` | — | `0x00000000` | 8-word (16x8-bit) PCM capture FIFO (`0x402C8308`) |
| `+0x0B0` | `0xF015_00B0` | `ISP15_R0B0_RO` | `r` | — | `0x03ED03ED` | 10-bit SAR ADC Ch0 `[9:0]` & Ch1 `[25:16]` (`1005, 1005` live) |
| `+0x0B4` | `0xF015_00B4` | `ISP15_R0B4_RO` | `r` | — | `0x03ED03ED` | 10-bit SAR ADC Ch2 `[9:0]` & Ch3 `[25:16]` (`1005, 1005` live) |
| `+0x0C0` | `0xF015_00C0` | `ISP15_R0C0_RW` | `rw` | — | `0x00000000` | Audio DMA busy/active bit 0 (`0x402C8514`, cleared by `0x402C852C`) |
| `+0x0C4` | `0xF015_00C4` | `ISP15_R0C4_RO` | `r` | — | `0x00000000` | A/V sync word pointer (`0x402C9714`, read by `irq19_handler_401026f4`) |
| `+0x0C8` | `0xF015_00C8` | `ISP15_R0C8_RO` | `r` | — | `0x00772694` | Current audio DMA word pointer (`0x41DC_9A50` live, `0x402C9700`) |
| `+0x100` | `0xF015_0100` | `ISP15_R100_LIVE` | `r` | — | `0x00001000` | Tier U discovery (`bit 12`, unreferenced audio/ADC sub-block status) |
| `+0x108` | `0xF015_0108` | `ISP15_R108_LIVE` | `r` | — | `0x0EA51675` | Tier U discovery (`3749, 5749` `< 6000` audio clk period; counter or threshold) |

---

## 5. Epoch B Probing Guidance
- Peek span `0xF015_0000..0xF015_0108` (`67` words, `1` chunk) + `--boundary` `+0x10C..+0x208`.
- Note per `SPEC.md`: `firmware_sdram` does not drive `AUDIO_1A` (`0xF01A`), and `AudioPcmDriver` defaults `hw_output_enabled = false`; however, `--temporal` (`t0` vs `t100` vs `t550`) on `0xF015_0108` and `0xF015_00B0/B4` will reveal live ADC noise and whether `+0x108` is a free-running divider counter.

---

## 6. Live Silicon Verification (Epoch D, Strictly Read-Only)
Verified via `32`-sample `100 µs`-spaced read-only burst (`ACCEL_BENCH_MYSTERY_PROBE`, `block_id = 1`, `docs/epoch_d_isp_fuzz_report.md`):
- **SAR ADC Mirror Correlation**: `+0x160` / `+0x164` (`0x03690369` at `bat=80%`) matched `+0x0B0` / `+0x0B4` (`0x03690369`) on **`32 / 32`** samples (`adc_chg_mask = 0x00000000`), confirming the Epoch B boundary discovery `+0x160/+0x164` mirrors the 4-channel 10-bit SAR ADC readout.
- **Tier U Slots**: `+0x100 = 0x00001000`, `+0x108 = 0x0EA51675` (`span = 0` over `3.1 ms` -> static divider/threshold config rather than free-running counter), `+0x10C = 0x02ED08C9`, `+0x13C = 0x01FFFFFF`.
