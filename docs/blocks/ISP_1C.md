# `ISP_1C` (`0xF01C_0000..0xF01C_06FC`) — Auxiliary ISP / Unreferenced Engine Specification

Target: Olympus SP-550UZ `v1.104` (Zoran COACH-8P / Sanyo EV1MSS11 / TruePic III, ARM946E-S)  
Sources: `firmware.db` (`fwtool.py inspect 0x4000E244`, `0x4000E2E0`, `0x40009C2C`), `docs/soc_fuzzer/live_sweep_report.md`, `SOC Fuzzer out/sweep_results.jsonl`

---

## 1. Overview & Live Baseline
- **Base Address**: `0xF01C_0000` (inside `mmio_f0` `0xF000_0000..0xF01F_FFFF`; peekable over `firmware_sdram` bridge `0xF010_0000..=0xF01F_FFFF`).
- **DB Footprint**: **74 registers** (`0xF01C_0000..0xF01C_06FC`: 68 static write-only registers + 6 live Tier U registers), **2 accessor functions** (`0x4000E244`, `0x4000E2E0`), **0 runtime accessors** in Section 1.
- **Stock USB-PTP Live Readback (`docs/live_sweep_report.md`, 2026-12-05)**:
  - **Tier A (`0 / 0`)**: All 68 static registers have `r=0, w=1` (write-only), so Tier A skipped them.
  - **Tier U (`6 / 396` non-zero)** across `0xF01C_0028..0xF01C_073C`:
    - `0xF01C_06D4` (`+0x6D4`): `0x00001FFF`
    - `0xF01C_06D8` (`+0x6D8`): `0x00000FFF`
    - `0xF01C_06DC` (`+0x6DC`): `0x00000FAD`
    - `0xF01C_06E0` (`+0x6E0`): `0x00000FFF`
    - `0xF01C_06E4` (`+0x6E4`): `0x00000080`
    - `0xF01C_06E8` (`+0x6E8`): `0x00000002`
    - All 390 remaining Tier U slots (`+0x028..+0x5FC`, `+0x6A8`, `+0x6D0`, `+0x700..+0x73C`) read `0x00000000`.
- **Clean-Room Cross-Reference Note**: `olympus-sp550uz-re_rust_firmware/crates/coach-pac/src/registers.rs:79,1363` carries a legacy label `JPEG_SCALER_BASE = 0xF01C_0000`. Stock Section 1 disassembly proves that `0xF01C_0000` is **not** the JPEG codec or display scaler (the real JPEG codec is `MEDIA_1B` `0xF01B` + `CTRL_F4` `0xF400`, and the real hardware scaler is `ISP_11` `+0x400..+0x42C`); `ISP_1C` is initialized once at cold boot and never touched again by Section 1 code.

---

## 2. Accessor Functions (`2` Total)

| Function | DB Name | Size | Callers | Target Registers & Operations |
|---|---|---:|---|---|
| `0x4000E244` | `system_mmio_isp_1c_4000e244` | 156 B | `soc_init_peripherals` (`0x40009CD4`) | Writes `0x00000000` to **12** lower-bank write-only registers: `+0x000..+0x024` (10 consecutive words), `+0x1B4`, `+0x1CC`. |
| `0x4000E2E0` | `isp1c_init_regs` | 684 B | `soc_init_peripherals` (`0x40009CDC`) | Writes `0x00000000` to **56** upper-bank write-only registers across `+0x600..+0x6FC`, deliberately skipping `+0x6A8` and `+0x6D0..+0x6E8`. |

Both functions are invoked sequentially at the tail of `soc_init_peripherals` (`0x40009C2C`), immediately after `media1b_init_regs` (`0x4000E160`) and before `sensor_f5_init_regs` (`0x4000E598`).

---

## 3. Explanation of the 6 Live Tier U Registers (`0xF01C_06D4..0x6E8`)

Disassembly of `isp1c_init_regs` (`0x4000E2E0..0x4000E588`) shows a contiguous zeroing sweep over the `+0x600..+0x6FC` sub-bank with two deliberate gaps:
1. `+0x600..+0x6A4` (`42` consecutive writes at `0x4000E2EC..0x4000E4D8`).
2. *(Gap of 1 word at `+0x6A8`, which reads `0x00000000` live.)*
3. `+0x6AC..+0x6CC` (`9` consecutive writes at `0x4000E4E4..0x4000E544`).
4. **7-word gap at `+0x6D0..+0x6E8`** between `str r1, [0xf01c06cc]` (`0x4000E544`) and `str r1, [0xf01c06ec]` (`0x4000E550`):
   - `+0x6D0`: `0x00000000` live
   - `+0x6D4`: **`0x00001FFF`** (`13`-bit all-ones mask / threshold)
   - `+0x6D8`: **`0x00000FFF`** (`12`-bit all-ones mask / saturation ceiling)
   - `+0x6DC`: **`0x00000FAD`** (`4013`, `12`-bit threshold/limit)
   - `+0x6E0`: **`0x00000FFF`** (`12`-bit all-ones mask / saturation ceiling)
   - `+0x6E4`: **`0x00000080`** (`128`, midpoint / unity scale)
   - `+0x6E8`: **`0x00000002`** (`2`, mode/status flag)
5. `+0x6EC..+0x6FC` (`5` consecutive writes at `0x4000E550..0x4000E580`).

Because `isp1c_init_regs` explicitly jumps over `+0x6D0..+0x6E8` while zeroing all 51 words immediately below (`+0x600..+0x6CC`) and all 5 words immediately above (`+0x6EC..+0x6FC`), **`0xF01C_06D4..0x6E8` are hardware-defaulted / read-only limit, calibration, or status registers** inside the `+0x600..+0x6FC` register window. Their bit-widths (`0x1FFF` = 13-bit, `0x0FFF` = 12-bit, `0x0080` = 8-bit midpoint) match typical ISP 12-bit/13-bit clamp/gain/threshold hardware reset defaults.

---

## 4. Register Map (`0xF01C_0000..0xF01C_06FC`)

| Offset | Address Range | Count | DB Names | Access | Boot Init | Live PTP | Notes |
|---|---|---:|---|---|---|---|---|
| `+0x000..+0x024` | `0xF01C_0000..0x0024` | 10 | `ISP1C_R000_WO..R024_WO` | `w` | `0` (`0x4000E244`) | Tier A skipped | Lower control/config bank |
| `+0x028..+0x1B0` | `0xF01C_0028..0x01B0` | 99 | *(unreferenced)* | — | — | `0x00000000` | Unimplemented / reserved gap |
| `+0x1B4` | `0xF01C_01B4` | 1 | `ISP1C_R1B4_WO` | `w` | `0` (`0x4000E244`) | Tier A skipped | Lower control/trigger slot |
| `+0x1B8..+0x1C8` | `0xF01C_01B8..0x01C8` | 5 | *(unreferenced)* | — | — | `0x00000000` | Unimplemented / reserved gap |
| `+0x1CC` | `0xF01C_01CC` | 1 | `ISP1C_R1CC_WO` | `w` | `0` (`0x4000E244`) | Tier A skipped | Lower control/trigger slot |
| `+0x1D0..+0x5FC` | `0xF01C_01D0..0x05FC` | 268 | *(unreferenced)* | — | — | `0x00000000` | Unimplemented / reserved gap |
| `+0x600..+0x6A4` | `0xF01C_0600..0x06A4` | 42 | `ISP1C_R600_WO..R6A4_WO` | `w` | `0` (`0x4000E2E0`) | Tier A skipped | Upper sub-bank segment 1 |
| `+0x6A8` | `0xF01C_06A8` | 1 | *(unreferenced)* | — | — | `0x00000000` | Skipped by `0x4000E2E0` |
| `+0x6AC..+0x6CC` | `0xF01C_06AC..0x06CC` | 9 | `ISP1C_R6AC_WO..R6CC_WO` | `w` | `0` (`0x4000E2E0`) | Tier A skipped | Upper sub-bank segment 2 |
| `+0x6D0` | `0xF01C_06D0` | 1 | *(unreferenced)* | — | — | `0x00000000` | First slot of `+0x6D0..+0x6E8` gap |
| `+0x6D4` | `0xF01C_06D4` | 1 | `ISP1C_R6D4_LIVE` | `r` | *(skipped)* | `0x00001FFF` | Tier U: 13-bit max / threshold default |
| `+0x6D8` | `0xF01C_06D8` | 1 | `ISP1C_R6D8_LIVE` | `r` | *(skipped)* | `0x00000FFF` | Tier U: 12-bit max / clamp default |
| `+0x6DC` | `0xF01C_06DC` | 1 | `ISP1C_R6DC_LIVE` | `r` | *(skipped)* | `0x00000FAD` | Tier U: 12-bit default (`4013`) |
| `+0x6E0` | `0xF01C_06E0` | 1 | `ISP1C_R6E0_LIVE` | `r` | *(skipped)* | `0x00000FFF` | Tier U: 12-bit max / clamp default |
| `+0x6E4` | `0xF01C_06E4` | 1 | `ISP1C_R6E4_LIVE` | `r` | *(skipped)* | `0x00000080` | Tier U: `128` midpoint / unity gain |
| `+0x6E8` | `0xF01C_06E8` | 1 | `ISP1C_R6E8_LIVE` | `r` | *(skipped)* | `0x00000002` | Tier U: mode/status flag (`2`) |
| `+0x6EC..+0x6FC` | `0xF01C_06EC..0x06FC` | 5 | `ISP1C_R6EC_WO..R6FC_WO` | `w` | `0` (`0x4000E2E0`) | Tier A skipped | Upper sub-bank segment 3 |
| `+0x700..+0x73C` | `0xF01C_0700..0x073C` | 16 | *(unreferenced)* | — | — | `0x00000000` | Boundary slack (`+0x40`) all zero |

---

## 5. Epoch B Probing Guidance
- Peek span `0xF01C_0000..0xF01C_06FC` (`448` words, `2` chunks) + `--boundary` `+0x700..+0x7FC`.
- Compare `live_view` and `still_capture_develop` against `idle_usb_ptp` to test whether any hardware imaging mode mutates `+0x6D4..+0x6E8` or activates any readable slots in `+0x000..+0x6FC`.

---

## 6. Live Silicon Verification (Epoch D)
Empirically verified via save/write/readback/restore (`ACCEL_BENCH_MYSTERY_PROBE` + `ACCEL_BENCH_BITFIELD_FUZZ`, `0` crashes):
- **Lower & Upper Config Slots**:
  - `+0x000`: orig `0x000F0000`, **RW mask `0x0000FFFF`**, **`RAO/WI = 0x000F0000`**, `RAZ/WI = 0xFFF00000`.
  - `+0x600`: orig `0x00000000`, **RW mask `0x00000FFF`**, `RAZ/WI = 0xFFFFF000`.
- **Tier U Bank (`+0x6D4..+0x6E8`)**: All 6 registers returned **`RW = 0x00000000`** (`RAO/WI` = current readback: `0x1FFF, 0x0FFF, 0x047E, 0x0FFF, 0x0080, 0x0002`), proving `+0x6D4..+0x6E8` are **strictly read-only status/hardware-limit readbacks** (noting `+0x6DC` varies across states: `0x0FAD` USB-PTP idle vs `0x0399` Epoch B vs `0x047E` Epoch D standalone `PLAY`).
