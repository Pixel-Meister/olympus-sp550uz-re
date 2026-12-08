# `ISP_17` (`0xF017_0000..0xF017_0068`) — Boot-Configured ISP Filter / Coefficient Bank Specification

Target: Olympus SP-550UZ `v1.104` (Zoran COACH-8P / Sanyo EV1MSS11 / TruePic III, ARM946E-S)  
Sources: `firmware.db` (`fwtool.py inspect 0x4000D690`), `docs/soc_fuzzer/live_sweep_report.md`, `SOC Fuzzer out/sweep_results.jsonl`

---

## 1. Overview & Live Baseline
- **Base Address**: `0xF017_0000` (inside `mmio_f0` `0xF000_0000..0xF01F_FFFF`; peekable via `firmware_sdram` bridge).
- **DB Footprint**: **20 registers** (`0xF017_0000..0xF017_0068`: 18 static write-only registers `+0x000..+0x044` + 2 live Tier U registers `+0x050`, `+0x068`), **1 accessor function** (`0x4000D690` `isp17_init_regs`).
- **Stock USB-PTP Live Readback (`docs/live_sweep_report.md`, 2026-12-05)**:
  - **Tier A (`0 / 0`)**: All 18 static registers have `r=0, w=1` (write-only), so Tier A skipped them.
  - **Tier U (`2 / 16` non-zero)** across `0xF017_0048..0xF017_0084` (`+0x048..+0x084`, `+0x40` slack beyond static end):
    - `0xF017_0050` (`+0x050`): **`0x0FFF0000`**
    - `0xF017_0068` (`+0x068`): **`0x0FFF0000`**
    - All 14 remaining Tier U slots (`+0x048, +0x04C, +0x054..+0x064, +0x06C..+0x084`) read `0x00000000`.

---

## 2. Accessor Function (`0x4000D690` `isp17_init_regs`, 228 B)

- **Caller**: `soc_init_peripherals` at `0x40009CAC` (immediately after `isp15_init_regs` `0x4000D51C` and before `disp18_init_regs` `0x4000D774`).
- **Code & Literal Pool Layout**:
  - Instructions span `0x4000D690..0x4000D770` (`36` ARM instructions = `18` sequential register writes using `mov` immediates or PC-relative literal loads from `0x4000DDE4..0x4000DE58`).
  - Every write is an explicit direct store to `0xF017_0000..0xF017_0044` (`+0x000..+0x044`) in `0x04`-byte increments; there are **no** loops, no base+index stride tables, and no accesses above `+0x044` anywhere in `0x4000D690` or anywhere else in Section 1.

### Exact Boot Constants (`0x4000D690`)
| Offset | Address | DB Name | Boot Constant (`0x4000D690`) | Literal Pool / Encoding | Live PTP |
|---|---|---|---|---|---|
| `+0x000` | `0xF017_0000` | `ISP17_R000_WO` | `0x00000001` | `mov r1, #1` (`0x4000D694`) | Tier A skipped |
| `+0x004` | `0xF017_0004` | `ISP17_R004_WO` | `0x0002A000` | `mov r1, #168, #22` (`0x4000D6A0`) | Tier A skipped |
| `+0x008` | `0xF017_0008` | `ISP17_R008_WO` | `0x0001B01D` | `0x4000DDEC` (`0x4000D6AC`) | Tier A skipped |
| `+0x00C` | `0xF017_000C` | `ISP17_R00C_WO` | `0x00000057` | `mov r1, #0x57` (`0x4000D6B8`) | Tier A skipped |
| `+0x010` | `0xF017_0010` | `ISP17_R010_WO` | `0x00051065` | `0x4000DDF8` (`0x4000D6C4`) | Tier A skipped |
| `+0x014` | `0xF017_0014` | `ISP17_R014_WO` | `0x000CC028` | `0x4000DE00` (`0x4000D6D0`) | Tier A skipped |
| `+0x018` | `0xF017_0018` | `ISP17_R018_WO` | `0x00000000` | `mov r1, #0` (`0x4000D6DC`) | Tier A skipped |
| `+0x01C` | `0xF017_001C` | `ISP17_R01C_WO` | `0x0319B66B` | `0x4000DE0C` (`0x4000D6E8`) | Tier A skipped |
| `+0x020` | `0xF017_0020` | `ISP17_R020_WO` | `0x000283FD` | `0x4000DE14` (`0x4000D6F4`) | Tier A skipped |
| `+0x024` | `0xF017_0024` | `ISP17_R024_WO` | `0x01B2801B` | `0x4000DE1C` (`0x4000D700`) | Tier A skipped |
| `+0x028` | `0xF017_0028` | `ISP17_R028_WO` | `0x0002815B` | `0x4000DE24` (`0x4000D70C`) | Tier A skipped |
| `+0x02C` | `0xF017_002C` | `ISP17_R02C_WO` | `0x0008E028` | `0x4000DE2C` (`0x4000D718`) | Tier A skipped |
| `+0x030` | `0xF017_0030` | `ISP17_R030_WO` | `0x0001B01B` | `0x4000DE34` (`0x4000D724`) | Tier A skipped |
| `+0x034` | `0xF017_0034` | `ISP17_R034_WO` | `0x28081147` | `0x4000DE3C` (`0x4000D730`) | Tier A skipped |
| `+0x038` | `0xF017_0038` | `ISP17_R038_WO` | `0x0003301B` | `0x4000DE44` (`0x4000D73C`) | Tier A skipped |
| `+0x03C` | `0xF017_003C` | `ISP17_R03C_WO` | `0x0019B666` | `0x4000DE4C` (`0x4000D748`) | Tier A skipped |
| `+0x040` | `0xF017_0040` | `ISP17_R040_WO` | `0x00000000` | `mov r1, #0` (`0x4000D754`) | Tier A skipped |
| `+0x044` | `0xF017_0044` | `ISP17_R044_WO` | `0x00000000` | `mov r1, #0` (`0x4000D760`) | Tier A skipped |

---

## 3. Explanation of Tier U Discoveries `0xF017_0050` & `0xF017_0068` (`0x0FFF0000`)

1. **Exact Layout & Stride**:
   - `isp17_init_regs` (`0x4000D690`) stops at `+0x044` (`0xF017_0044`).
   - Tier U probed 16 words from `+0x048` through `+0x084`.
   - Two registers separated by **`0x18` bytes (`6` words)** — **`+0x050`** and **`+0x068`** — returned identical **`0x0FFF0000`** values (`0x0FFF << 16`: 12-bit maximum `4095` in `[27:16]`, `0` in `[15:0]`).
2. **Interpretation**:
   - Because `0x4000D690` has no code, literal-pool entry, or indirect table targeting `+0x048..+0x084` (nor does any other function in Section 1), `+0x050` and `+0x068` were **never written by Section 1 firmware**.
   - Instead, `0x0FFF0000` is the **hardware power-on reset default** of two symmetric (`+0x18` channel-stride) 12-bit upper-limit/clip registers in an uninitialized upper channel/bank of `ISP_17` (`+0x048..+0x06C`), analogous to `ISP_13 +0x014/+0x064` retaining their hardware `0x01000100` reset defaults when skipped by `isp13_init_regs`.
   - Notice also that `+0x038 -> +0x050 -> +0x068` follows a constant **`+0x18`-byte stride**, reinforcing a multi-channel (`0x18`-byte per channel) hardware register bank layout where `isp17_init_regs` configures only the lower channels/global block (`+0x000..+0x044`).

---

## 4. Epoch B Probing Guidance
- Peek span `0xF017_0000..0xF017_0068` (`27` words, `1` chunk) + `--boundary` `+0x06C..+0x168`.
- Check whether `+0x000..+0x044` are genuinely write-only (`0`) or readable under `firmware_sdram`, and whether `+0x050`/`+0x068` (`0x0FFF0000`) change during `live_view` or `still_capture_develop`.

---

## 5. Live Silicon Verification (Epoch D)
Empirically verified via save/write/readback/restore (`ACCEL_BENCH_MYSTERY_PROBE` + `ACCEL_BENCH_BITFIELD_FUZZ`, `0` crashes):
- **Writable Init Bank (`+0x000..+0x038`)**:
  - `+0x000`: orig `0x00000001`, RW mask `0x00003111`, RAZ/WI `0xFFFFCEEE`.
  - `+0x004`: orig `0x0002A000`, RW mask `0x003FFFFF`, RAZ/WI `0xFFC00000`.
  - `+0x038`: orig `0x0003301B`, RW mask `0x0003333F`, RAZ/WI `0xFFFCCCC0`.
- **Upper `+0x18`-Stride Clip Slots (`+0x050`, `+0x068`, `+0x080`, `+0x098`, `+0x0C0`)**: All return **`RW = 0x00000000`** (`+0x050/+0x068/+0x0C0` = **`RAO/WI = 0x0FFF0000`**, `RAZ/WI = 0xF000FFFF`), proving these `0x0FFF0000` slots are **hardwired read-only status/limit defaults** rather than writable clip registers.
