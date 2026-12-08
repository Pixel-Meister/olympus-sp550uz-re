# `ISP_13` (`0xF013_0000..0xF013_00BC`) — Dual-Bank ISP Geometry / Gain Sub-Block Specification

Target: Olympus SP-550UZ `v1.104` (Zoran COACH-8P / Sanyo EV1MSS11 / TruePic III, ARM946E-S)  
Sources: `firmware.db` (`fwtool.py inspect 0x4000D3A8`, `0x402E7770`, `0x402E7850`, `0x402E7DD4`), `docs/soc_fuzzer/live_sweep_report.md`, `SOC Fuzzer out/sweep_results.jsonl`

---

## 1. Overview & Live Baseline
- **Base Address**: `0xF013_0000` (inside `mmio_f0` `0xF000_0000..0xF01F_FFFF`; peekable via `firmware_sdram` bridge).
- **DB Footprint**: **45 registers** (`0xF013_0000..0xF013_00BC`), **3 MMIO accessor functions** (`0x4000D3A8`, `0x402E7850`, `0x402E7DD4`) plus companion `0x30`-byte struct initializer `0x402E7770`.
- **Architecture**: Two symmetric processing banks — **Bank 0** (`+0x000..+0x04C`, managed by `0x402E7850`) and **Bank 1** (`+0x050..+0x094`, managed by `0x402E7DD4`) — sharing a common tail control/enable bank (`+0x098..+0x0BC`).
- **Stock USB-PTP Live Readback (`docs/live_sweep_report.md`, 2026-12-05)**:
  - **Tier A (`2 / 23` non-zero)**:
    - `0xF013_0014` (`+0x014`, Bank 0): **`0x01000100`** (`(0x100 << 16) | 0x100` — unity Q8 `1.0x` pair)
    - `0xF013_0064` (`+0x064`, Bank 1): **`0x01000100`** (`(0x100 << 16) | 0x100` — unity Q8 `1.0x` pair)
    - All other 21 Tier A RW registers (`+0x000..+0x00C`, `+0x044..+0x05C`, `+0x098..+0x0BC`) read `0x00000000`.
  - **Tier U (`0 / 19` non-zero)**: All unreferenced slots (`+0x010, +0x040, +0x060, +0x0C0..+0x0FC`) read `0x00000000`.

---

## 2. Accessor Functions & Callers (`3` Accessors + `1` Struct Helper)

### 2.1 Boot Initializer: `0x4000D3A8` (`isp13_init_regs`, 372 B)
- **Caller**: `soc_init_peripherals` (`0x40009C9C`), executed once at cold boot.
- **Behavior**: Writes `0x00000000` to **30** registers:
  - Bank 0 zeroed: `+0x000..+0x008` (3 words), `+0x018..+0x03C` (10 words).
  - Bank 1 zeroed: `+0x050..+0x054` (2 words), `+0x068..+0x094` (12 words).
  - Shared tail zeroed: `+0x0B4..+0x0BC` (3 words).
- **Crucial Exclusion**: `isp13_init_regs` deliberately **skips** all **15** RW configuration/gain/window registers used by `0x402E7850` / `0x402E7DD4` (`+0x00C, +0x014, +0x044..+0x04C, +0x058..+0x064, +0x098..+0x0B0`), including `+0x014` and `+0x064`!

### 2.2 Bidirectional HAL Drivers: `0x402E7850` (Bank 0, 1412 B) & `0x402E7DD4` (Bank 1, 1356 B)
- **Callers in `firmware.db`**: **0 static callers**. Exhaustive query of `xrefs` (`bl`, `b`, `ldr_pc`, `ghidra`, `table_scan`), `data_tables`, `table_entries`, and `call_args` confirms zero direct or table references to `0x402E7850`, `0x402E7DD4`, or their struct initializer `0x402E7770` (`memset(r0, 0, 0x30)` + clear `[r0+0x0C][31:30]` and `[r0+0x2C][26]`) anywhere in Section 1 (`0x40000000..0x403F50A7`).
- **Sibling Context**: Both functions belong to the Zoran COACH-8P HAL driver cluster (`0x402E6168..0x402E8554`), sharing the exact same ABI as `0x402E641C` (`isp11_set_dual_scaler_regs`), `0x402E6A18` (`disp_set_plane0_cfg`), `0x402E707C` (`disp_set_plane1_osd_cfg`), and `0x402E7620` (`osd_mmio_media_1b_402e7620`):
  - Argument `r0` points to a **`0x30`-byte (12-word) configuration descriptor** (`u32 cfg[12]`).
  - `cfg[11]` (`[r0, #0x2C]`) bit 25 (`0x0200_0000`, `tst r1, #128, #12`) selects direction:
    - **Bit 25 == 1 (Readback)**: Reads `ISP_13` Bank 0 (`0x402E7850`) or Bank 1 (`0x402E7DD4`) + shared tail registers into packed bitfields of `cfg[0..11]`.
    - **Bit 25 == 0 (Commit)**: Unpacks `cfg[0..11]` bitfields and writes them to `ISP_13` Bank 0 or Bank 1 + shared tail registers.

---

## 3. Active vs Idle State (`2 / 23` Tier A Non-Zero in USB-PTP)

In stock USB-PTP mode (`idle_usb_ptp`), `ISP_13` is **idle** (`0x402E7850`/`0x402E7DD4` are never invoked), yet **2 of 23** Tier A registers read back non-zero:
- `0xF013_0014` (`+0x014`, Bank 0) = **`0x01000100`** (`lo13 = 0x0100`, `hi13 = 0x0100`)
- `0xF013_0064` (`+0x064`, Bank 1) = **`0x01000100`** (`lo13 = 0x0100`, `hi13 = 0x0100`)

**Why only `+0x014` and `+0x064` are non-zero**:
1. Symmetrical register pairing: `+0x014` is Bank 0's twin of Bank 1's `+0x064` (offset delta `+0x50` across `+0x000..+0x014` vs `+0x050..+0x064`). Each packs two 13-bit fields `[12:0]` and `[28:16]` (`0x1FFF` masks in `0x402E7850` / `0x402E7DD4`).
2. `0x0100` (`256`) is the standard COACH-8P **Q8 unity `1.0x` fixed-point scale/step/gain** default (identical to `ISP_11 +0x414 = 0x01000100` scaler unity ratio and `DISP_18` stride `0x100`).
3. Because `isp13_init_regs` (`0x4000D3A8`) deliberately skipped `+0x014` and `+0x064`, both registers retain their **hardware reset unity default `0x01000100`** in idle USB-PTP mode, while all other 21 readable registers default to `0`.

---

## 4. Bitfield Packing & Complete Register Map (`0xF013_0000..0xF013_00BC`)

### 4.1 `0x30`-Byte Descriptor Mapping (`0x402E7850` Bank 0 & `0x402E7DD4` Bank 1)

| Bank 0 Reg (`0x402E7850`) | Bank 1 Reg (`0x402E7DD4`) | MMIO Bitfield | Descriptor Word & Bits (Bank 0 / Bank 1) | Boot (`0x4000D3A8`) | Live PTP |
|---|---|---|---|---|---|
| `+0x000` | `+0x050` | `[7:0]` | `cfg[2][31:24]` / `cfg[7][31:24]` | `0` | `0` |
| `+0x000` | `+0x050` | `[12:8]` | `cfg[4][15:11]` / `cfg[9][21:17]` | `0` | `0` |
| `+0x004` | `+0x054` | `[11:0]` | `cfg[0][31:20]` / `cfg[5][31:20]` | `0` | `0` |
| `+0x004` | `+0x054` | `[27:16]` | `cfg[1][31:20]` / `cfg[6][31:20]` | `0` | `0` |
| `+0x008` | `+0x058` | `[16:0]` | `cfg[3][16:0]` / `cfg[9][16:0]` | `0` / *(skip)* | `0` |
| `+0x00C` | `+0x05C` | `[10:0]` | `cfg[2][23:13]` / `cfg[7][23:13]` | *(skip)* | `0` |
| `+0x00C` | `+0x05C` | `[26:16]` | `cfg[4][10:0]` / `cfg[8][23:13]` | *(skip)* | `0` |
| **`+0x014`** | **`+0x064`** | **`[12:0]`** | `cfg[2][12:0]` / `cfg[7][12:0]` | *(skip)* | **`0x0100`** (`0x01000100`) |
| **`+0x014`** | **`+0x064`** | **`[28:16]`** | `cfg[3][29:17]` / `cfg[8][12:0]` | *(skip)* | **`0x0100`** (`0x01000100`) |
| `+0x018..+0x03C` | `+0x068..+0x094` | `w` | *(boot-cleared only; not in HAL)* | `0` | Tier A skipped |
| `+0x044` | — | `[17:16]` | `cfg[3][31:30]` (Bank 0 only) | *(skip)* | `0` |
| `+0x048` | `+0x09C` *(shared)* | `[19:0]` | `cfg[0][19:0]` / `cfg[5][19:0]` | *(skip)* | `0` |
| `+0x04C` | `+0x0A0` *(shared)* | `[19:0]` | `cfg[1][19:0]` / `cfg[6][19:0]` | *(skip)* | `0` |

### 4.2 Shared Tail Control & Flags (`+0x098..+0x0BC`)

| Offset | Address | DB Name | Access | MMIO Bitfields | Descriptor Mapping (`cfg[8..11]`) | Boot (`0x4000D3A8`) | Live PTP |
|---|---|---|---|---|---|---|---|
| `+0x098` | `0xF013_0098` | `ISP13_R098_RW` | `rw` | `[7:0]` | `cfg[8][31:24]` (shared by Bank 0 & 1) | *(skip)* | `0` |
| `+0x09C` | `0xF013_009C` | `ISP13_R09C_RW` | `rw` | `[19:0]` | `cfg[5][19:0]` (Bank 1 `0x402E7DD4`) | *(skip)* | `0` |
| `+0x0A0` | `0xF013_00A0` | `ISP13_R0A0_RW` | `rw` | `[19:0]` | `cfg[6][19:0]` (Bank 1 `0x402E7DD4`) | *(skip)* | `0` |
| `+0x0A4` | `0xF013_00A4` | `ISP13_R0A4_RW` | `rw` | `[0]` | `cfg[11][17]` (shared) | *(skip)* | `0` |
| `+0x0A8` | `0xF013_00A8` | `ISP13_R0A8_RW` | `rw` | `[0]` | `cfg[11][18]` (shared) | *(skip)* | `0` |
| `+0x0AC` | `0xF013_00AC` | `ISP13_R0AC_RW` | `rw` | `[0], [4], [8]` | `cfg[11][19], [20], [21]` (3 nibble flags) | *(skip)* | `0` |
| `+0x0B0` | `0xF013_00B0` | `ISP13_R0B0_RW` | `rw` | `[0], [4], [8], [12]` | `cfg[11][22..25]` (4 nibble flags) | *(skip)* | `0` |
| `+0x0B4` | `0xF013_00B4` | `ISP13_R0B4_RW` | `rw` | `[16:0]` | `cfg[10][16:0]` (shared) | `0` | `0` |
| `+0x0B8` | `0xF013_00B8` | `ISP13_R0B8_RW` | `rw` | `[16:0]` | `cfg[11][16:0]` (shared) | `0` | `0` |
| `+0x0BC` | `0xF013_00BC` | `ISP13_R0BC_RW` | `rw` | `[0]` | `cfg[11][26]` (shared enable/trigger) | `0` | `0` |

---

## 5. Epoch B Probing Guidance
- Peek span `0xF013_0000..0xF013_00BC` (`48` words, `1` chunk) + `--boundary` `+0x0C0..+0x1BC`.
- Verify whether `live_view` or `still_capture_develop` changes `+0x014`/`+0x064` from `0x01000100` or activates `+0x000..+0x0BC` (which would indicate `ISP_13` is wired into another pipeline engine or ROM routine even without direct `0x402E7850`/`0x402E7DD4` callers in Section 1).

---

## 6. Live Silicon Verification (Epoch D)
Empirically verified via save/write/readback/restore under `BRIDGE_CMD_ACCEL_BENCH` (`sub_op = 6` and `sub_op = 7`) in `docs/epoch_d_isp_fuzz_report.md` (`0` crashes, `100%` clean restore):
- **Confirmed exact RW bitmasks**:
  - `+0x000` / `+0x050`: `0x00001FFF` (13-bit RW)
  - `+0x004` / `+0x054`: `0x0FFF0FFF` (dual 12-bit RW)
  - `+0x008`: `0x0001FFFF` (17-bit RW, matching `cfg[3][16:0]`)
  - `+0x00C` / `+0x05C`: `0x07FF07FF` (dual 11-bit RW)
  - **`+0x014` / `+0x064`**: **`0x1FFF1FFF`** (twin 13-bit fields around live default `0x01000100`)
  - `+0x018`: `0xFFFFFFFF` (32-bit RW scratch/table word)
  - `+0x044`: `0x00030000` (2-bit `[17:16]` RW, matching `cfg[3][31:30]`)
  - `+0x098`: `0x000000FF` (8-bit RW, matching `cfg[8][31:24]`)
