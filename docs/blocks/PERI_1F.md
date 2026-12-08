# `PERI_1F` (`0xF01F_0008`) — SoC Hardware Strap / Revision Status Register Specification

Target: Olympus SP-550UZ `v1.104` (Zoran COACH-8P / Sanyo EV1MSS11 / TruePic III, ARM946E-S)  
Sources: `firmware.db` (`fwtool.py inspect 0x40006D4C`), `docs/soc_fuzzer/live_sweep_report.md`, `SOC Fuzzer out/sweep_results.jsonl`

---

## 1. Overview & Live Baseline
- **Base Address**: `0xF01F_0000` (`PERI_1F`, upper boundary of `mmio_f0` `0xF000_0000..0xF01F_FFFF`; peekable via `firmware_sdram` bridge).
- **DB Footprint**: **1 register** (`0xF01F_0008` `PERI1F_STATUS`, `[r, verified]`), **1 accessor function** (`0x40006D4C` `sys_read_peri_1f_status`).
- **Stock USB-PTP Live Readback (`docs/live_sweep_report.md` & `out/sweep_results.jsonl`, 2026-12-05)**:
  - **Tier A (`1 / 1` non-zero)**: `0xF01F_0008` = **`0x00A80009`** (`hi16 = 0x00A8 = 168`, `lo16 = 0x0009 = 9`).
  - **Tier U (`0 / 18` non-zero)**: `0xF01F_0000, 0x0004, 0x000C..0x0048` (`18` surrounding words in `0xF01F_0000..0x0048`) all read `0x00000000` live.

---

## 2. Disassembly & Caller Analysis (`0x40006D4C` `sys_read_peri_1f_status`)

```arm
40006d4c: push    {r8, sb}
40006d50: ldr     sb, [pc, #0xab4] ; =0xf01f0008 [MMIO]
40006d54: ldr     r0, [sb]         ; [0xf01f0008] [MMIO]
40006d58: pop     {r8, sb}
40006d5c: bx      lr
```

- **Bitmasking / Branching**: **None** inside `0x40006D4C` — `sys_read_peri_1f_status()` returns the raw, unmasked 32-bit value of `*0xF01F_0008` in `r0`.
- **Callers in Section 1 (`0x40000000..0x403F50A7`)**: **0 static callers**.
  - Exhaustive verification across `firmware.db` confirms zero `xrefs` targeting `0x40006D4C` (`bl`, `b`, `ldr_pc`, `ghidra`, `table_scan`), zero `table_entries`, zero `call_args`, zero `decomp_cache` references, and zero Thumb callers (`0` Thumb symbols/calls in Section 1).
  - `sys_read_peri_1f_status` sits in the Zoran COACH-8P low-level SoC HAL block (`0x40006070..0x40007FFF`, immediately between `tg_pwm_init_sync_timing` `0x40006CE8` and `ext_irq_configure_channel` `0x40006D60`), compiled into Section 1 as an unused SDK HAL getter.
- **Direct MMIO Accesses**: `0x40006D54` is the sole static reference to `0xF01F_0008` (and to the entire `0xF01F_0000..0x0048` page) in `firmware.db`.

---

## 3. Live Value Interpretation (`0x00A80009`)
- `0xF01F_0008` is the only non-zero word in the `0xF01F_0000..0x0048` window (`+0x000, +0x004, +0x00C..+0x048` are all `0`).
- The packed live value **`0x00A80009`** (`hi16 = 0x00A8`, `lo16 = 0x0009`) represents a read-only **hardware chip revision / package strap / boot-pin status** word (e.g. COACH-8P silicon ID `0x00A8` + board/boot strap `0x0009`).

---

## 4. Register Map (`0xF01F_0000..0xF01F_0048`)

| Offset | Address | DB Name | Access | Live PTP | Notes |
|---|---|---|---|---|---|
| `+0x000..+0x004` | `0xF01F_0000..0004` | *(unreferenced)* | — | `0x00000000` | Tier U confirmed zero |
| `+0x008` | `0xF01F_0008` | `PERI1F_STATUS` | `r` | `0x00A80009` | Read raw by `sys_read_peri_1f_status` (`0x40006D4C`); silicon/board strap status |
| `+0x00C..+0x048` | `0xF01F_000C..0048` | *(unreferenced)* | — | `0x00000000` | Tier U confirmed zero |

---

## 5. Epoch B Probing Guidance
- Peek span `0xF01F_0000..0xF01F_0008` (`3` words, `1` chunk) + `--boundary` `+0x00C..+0x108`.
- Confirm whether `0xF01F_0008` stays invariant at `0x00A80009` across all active states (`standalone_idle_display`, `live_view`, `still_capture_develop`, `media1b_movie_audio`) — proving static silicon/strap identity — or toggles any status bit when peripherals/clocks run.
