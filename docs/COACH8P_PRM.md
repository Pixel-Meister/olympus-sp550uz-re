# Zoran COACH-8P / Sanyo EV1MSS11 (TruePic III) Programmer's Reference Manual

> **Clean-Room Synthesis:** Generated deterministically from `firmware.db` (`?mode=ro`) paired with Olympus SP-550UZ (`v1.104`) Epochs A–E live silicon verification and Rust `coach-pac` parity checks.
> 
> **Database Baseline:** `1415` MMIO registers | `11729` symbols | `2599` evidence rows (`385` `hw_test`) | `34` claims | `14` memory regions.

---

## 1. Silicon Identity & Hard Safety Invariants

- **Core & Pipeline:** `ARM946E-S` (`@ 150 MHz`, `48 MHz` APB bus clock, `18 MHz` Timer 4 tick) with Harvard I/D caches and CP15 protection unit (`Cp15Configuration::standalone_cached_sdram()` configures `0x4000_0000..=0x417F_FFFF` as **write-through D-cacheable**, `bufferable=0`, requiring CP15 `c7` D-cache invalidation before CPU reads after DMA writes).
- **Zero Non-Volatile Writes:** Never define, emit, or trigger PTP `UpdateInitiate` (`0x9123`), OneNAND flash erase/program routines (`0xC04C_0000` inside soldered MCP `K5R5658LCM-DR75`), EEPROM writes, or `CARD_HOST` xD page-program (`0x80`/`0x10`) / block-erase (`0x60`/`0xD0`) commands.
- **Volatile SDRAM Execution & DMA Windows:** Host PTP staging (`0x4060_F80C..=0x41CF_8FFF`), OSD framebuffer (`0x41F0_0000..=0x41F7_FFFF`), and IPC blackboard (`0x41F8_0000..=0x41F8_AFE0`; NEVER touch `0x41F9_B838..=0x41F9_B83B`).
- **`0xF003_0000` Is `MEM_FILL`, NOT GPIO:** GPIO/Pinmux lives at `0xF008_0000` (`GPIO_PINMUX`). Writing GPIO patterns to `0xF003_0000` hits the SDRAM Burst Fill Arbiter.
- **Strict Sub-CPU Firewall (`SIO_SUBCPU` `0xF008_C000`):** Companion `2316G01TFV` handles power/lens/door/battery/Xenon boost; observe `door_open` (`03:06`), battery interlocks, and never emit forbidden `0A:06` (`0xFD87`/`0xFB98`) power-rail SFR writes.

---

## 2. System Memory Map (`regions`)

| Region | Start | End (Inclusive) | Kind | Alias | Access | Confidence | Note |
|---|---|---|---|---|---|---|---|
| `sec1_code` | `0x40000000` | `0x403F50A7` | `code` | canonical | `rx` | `verified` | Section 1 ARM code & literal pools (4,149,416 B, last fn end 0x403F50A8); reset 0x40000... |
| `sec2_ndata` | `0x403F5108` | `0x40855907` | `rodata` | canonical | `r-` | `inferred` | Section 2 NDATA resources (4,589,568 B, '42!C' 35-entry resource dir in 802 sectors = 4... |
| `sdram_staging` | `0x4060F80C` | `0x41CF8FFF` | `ram` | canonical | `rw` | `verified` | Volatile firmware staging SDRAM verified by 0x9119 (CP15 Region 1 uncached D / I-cachea... |
| `sdram_media_isp` | `0x41CF9000` | `0x41EFFFFF` | `ram` | canonical | `rw` | `inferred` | ISP/JPEG/MPEG4/Display double-buffers & audio/work buffers above staging window (0x41CF... |
| `osd_fb` | `0x41F00000` | `0x41F7FFFF` | `ram` | canonical | `rw` | `verified` | OSD framebuffer SDRAM (uncached via CP15 Region 1 fallback) |
| `blackboard` | `0x41F80000` | `0x41F9FFFF` | `ram` | canonical | `rw` | `verified` | RTOS state Blackboard & IPC (CP15 MPU Region 4: 128 KiB RW/cacheable); boot_bzero_bss 0... |
| `task_stacks` | `0x41FA0000` | `0x41FFFFDF` | `stack` | canonical | `rw` | `inferred` | Banked exception stacks, RTOS task stacks & kernel heap below high vectors (CP15 Region... |
| `high_vectors` | `0x41FFFFE0` | `0x41FFFFFF` | `ram` | canonical | `rw` | `verified` | SDRAM exception vector jump targets in CP15 Region 7 (4 KiB @ 0x41FFF000, Data AP RO=6 ... |
| `itcm_dtcm` | `0x80000000` | `0x8000FFFF` | `ram` | canonical | `rw` | `verified` | ARM946E-S TCM configured & zeroed at 0x400062EC via CP15 c9 |
| `mmio_c0_nand` | `0xC04C0000` | `0xC04CFFFF` | `mmio` | canonical | `r-` | `guess` | Legacy DMA/NAND controller range; NEVER write per safety invariant |
| `mmio_e0_legacy` | `0xE0000000` | `0xE081FFFF` | `unmapped` | canonical | `—` | `verified` | Debunked legacy MMIO range; 0 PC-relative loads in sec1 (0xE0xxxxxx words are ARM AL op... |
| `mmio_f0` | `0xF0000000` | `0xF01FFFFF` | `mmio` | canonical | `rw` | `verified` | TruePic III / Sanyo EV1MSS11 MMIO peripherals (~8,000 PC-relative loads in sec1; INTC @... |
| `mmio_f4_f5` | `0xF4000000` | `0xF5FFFFFF` | `mmio` | canonical | `rw` | `inferred` | Secondary peripheral MMIO windows (0xF4000000: 37 literal loads, 0xF5000000: 32 literal... |
| `mmio_f7_usb` | `0xF7000000` | `0xF700FFFF` | `mmio` | canonical | `rw` | `verified` | USB 2.0 Device Controller MMIO (151 literal loads in sec1; serviced via IRQ 0x34 -> 0x4... |

---

## 3. Peripheral Index & Live Verification Matrix

| Peripheral | Base Address | Registers | `verified` | `hw_test` | `coach-pac` | Deep Spec |
|---|---|---:|---:|---:|---:|---|
| `NAND_DMA` | `0xC0000000` | 4 | 4 | 0 | 0 | — |
| `SYS_CLK` | `0xF0000000` | 17 | 17 | 14 | 8 | [SYS_CLK.md](blocks/SYS_CLK.md) |
| `PERI_01_02` | `0xF0010000` | 10 | 8 | 3 | 0 | — |
| `MEM_FILL` | `0xF0030000` | 25 | 25 | 7 | 11 | [MEM_FILL.md](blocks/MEM_FILL.md) |
| `INTC` | `0xF0040000` | 22 | 22 | 0 | 4 | — |
| `GPIO_PINMUX` | `0xF0080000` | 25 | 25 | 17 | 4 | — |
| `TIMER_CH` | `0xF0084000` | 9 | 9 | 0 | 8 | — |
| `TG_PWM` | `0xF0088000` | 19 | 19 | 0 | 7 | — |
| `EXT_IRQ` | `0xF0089000` | 9 | 9 | 0 | 0 | — |
| `TIMER_8A` | `0xF008A000` | 2 | 2 | 0 | 2 | — |
| `SIO_SUBCPU` | `0xF008C000` | 4 | 4 | 0 | 4 | — |
| `SPI_CTRL` | `0xF008D000` | 14 | 14 | 0 | 4 | — |
| `PWM_DRV` | `0xF0090000` | 6 | 6 | 0 | 3 | — |
| `ENC_CNT` | `0xF0092000` | 5 | 5 | 0 | 3 | — |
| `CARD_HOST` | `0xF00A0000` | 17 | 17 | 0 | 4 | — |
| `USB_BUS` | `0xF00B0000` | 8 | 8 | 0 | 6 | — |
| `GP_DMA` | `0xF00B8000` | 15 | 15 | 2 | 15 | [GP_DMA.md](blocks/GP_DMA.md) |
| `DMA_ISP_10` | `0xF0100000` | 71 | 70 | 29 | 17 | [DMA_ISP_10.md](blocks/DMA_ISP_10.md) |
| `ISP_11` | `0xF0110000` | 649 | 473 | 54 | 55 | [ISP_11.md](blocks/ISP_11.md) |
| `ISP_12` | `0xF0120000` | 40 | 40 | 21 | 20 | [ISP_12.md](blocks/ISP_12.md) |
| `ISP_13` | `0xF0130000` | 45 | 45 | 23 | 0 | [ISP_13.md](blocks/ISP_13.md) |
| `ISP_15` | `0xF0150000` | 45 | 45 | 27 | 0 | [ISP_15.md](blocks/ISP_15.md) |
| `ISP_17` | `0xF0170000` | 20 | 20 | 4 | 0 | [ISP_17.md](blocks/ISP_17.md) |
| `DISP_18` | `0xF0180000` | 49 | 49 | 33 | 35 | — |
| `ISP_19` | `0xF0190000` | 103 | 87 | 63 | 0 | — |
| `AUDIO_1A` | `0xF01A0000` | 40 | 40 | 40 | 16 | — |
| `MEDIA_1B` | `0xF01B0000` | 22 | 22 | 8 | 8 | [MEDIA_1B.md](blocks/MEDIA_1B.md) |
| `ISP_1C` | `0xF01C0000` | 74 | 74 | 6 | 1 | [ISP_1C.md](blocks/ISP_1C.md) |
| `PERI_1F` | `0xF01F0000` | 1 | 1 | 1 | 0 | [PERI_1F.md](blocks/PERI_1F.md) |
| `CTRL_F4` | `0xF4000000` | 12 | 12 | 1 | 0 | [CTRL_F4.md](blocks/CTRL_F4.md) |
| `SENSOR_F5` | `0xF5000000` | 8 | 8 | 0 | 0 | — |
| `USB_DEV` | `0xF7000000` | 25 | 25 | 0 | 2 | — |

---

## 4. Silicon-Verified Hardware Accelerator Playbooks (Epochs A–D)

| Accelerator / Engine | Base / Pipeline | Verified Hardware Recipe | Key Quirks / Limits |
|---|---|---|---|
| **`MEM_FILL` Burst Fill DMA** | `0xF003_0000` (`+0x20..+0x30`, `+0x80`) | Set `+0x20 = (dst - 0x4000_0000) >> 2`, `+0x24 = bursts-1`, `+0x28 = words_per_burst-1`, `+0x30 = fill_word`, strobe `+0x2C = 1 -> 0`, poll `+0x80 == 1`, then CP15 invalidate CPU range | **291.95 MB/s** (`12.86x` CPU); requires D-cache invalidation across `0x4000_0000..=0x417F_FFFF` |
| **`GP_DMA` Peripheral DMA** | `0xF00B_8000` | Strictly peripheral-DREQ-paced (`USB_DEV` FIFOs / OneNAND); `0/72` SDRAM-to-SDRAM configs complete without hardware DREQ | Never spin-wait `GP_DMA` for SDRAM copies (`isp.rs` fallback removed) |
| **`MEDIA_1B + CTRL_F4` JPEG Codec** | `0xF01B_0000` + `0xF400_0000` | Enable clocks (`SYS_CLK +0x34` bits); load Q/DHT tables into `+0x400..+0xCE0`; set `MEDIA_1B +0x030 = 0`; `CTRL_F4 = 0x10` (YUV422) or `0x11` (`YUV420`, requires `w % 32 == 0`, `h % 16 == 0`) | Setting **`MEDIA_1B +0x030 = 1` stalls encode (`120 ms` timeout)**; `w % 32 == 0` gives `MAD = 0` at `Q >= 75` |
| **`MEDIA_1A -> ISP_11 -> DISP_18` M2M 2D Scaler** | `0xF01A -> 0xF011 -> 0xF018` (`coach_soc::m2m_scaler`) | Program `ISP_11` ratios `((in-1)*256)/(out-1)`, `DISP_18` Plane 0 dst word offset, `MEDIA_1A` src word offset, pulse `ISP_11 +0x42C/+0x000`, commit `DISP_18 +0xA4=0x10`, launch `DISP_18 +0xD0 = (orig & 0xF) \| 0x0101_0010`, poll `+0xE0 & 0x10` | **`3.50 ms` on `320x240` (`17.2x` CPU, `MAD = 0` on `1:1`/`2x` downscale)** with CCD TG halted; save/restore all 57 regs unconditionally |
| **Auxiliary / Telemetry Blocks (`ISP_13/15/17/1C`, `DMA_ISP_10`, `ISP_12`)** | `0xF010/12/13/15/17/1C` | `ISP_15 +0x160/+0x164` mirrors SAR ADC `+0x0B0/+0x0B4`; `ISP_17 +0x050..+0x0C0` (`0x0FFF0000`) & `ISP_1C +0x6D4..+0x6E8` are `RAO/WI` read-only ID/status windows; `DMA_ISP_10 +0x55C` is live LCD scanline counter | `ISP_13` Bank 0/1 symmetric (`0x1FFF` / `0x0FFF0FFF` / `0x07FF07FF` / `0x1FFF1FFF`); `DMA_ISP_10 +0x000[12]=0` & `ISP_12 +0x0E4=1` prove CCD quiescence |

---

## 5. Hardware Claims Register (`claims`)

| ID | Status | Subsystem | Origin | Claim | Resolution |
|---:|---|---|---|---|---|
| 2 | `refuted` | `irq` | fwtool_curate | Legacy claim that IRQ 0x34 (0x41F9B834) is the Timer 0 tick with default handler 0x4000... | Refuted: 0x4000E8A0 overwrites IRQ 0x34 (slot 31) with 0x4000EA80 (rtos_sig_sem(0x0d)), which wakes 0x402AB... |
| 5 | `refuted` | `mmio` | fwtool_curate | Legacy 0xE0010000..0xE081FFFF MMIO addresses are valid peripheral registers. | Refuted: false positives caused by scanning ARM unconditional instructions (0xE0xxxxxx) as pointers; 0 PC-r... |
| 8 | `refuted` | `mmio` | fwtool_curate | Provisional mapping of 0xF00A0000 as SPI, 0xF00B0000 as I2C, 0xF0030000 as GPIO, and 0x... | Refuted: 0xF0090000 is 4-ch PWM_DRV (0x40008AC0), 0xF0092000 is 2-ch ENC_CNT (0x4003E5E8), 0xF00A0000..0xF0... |
| 1 | `supported` | `irq` | fwtool_curate | INTC (0xF0040000) multiplexes 64 peripheral irq_sources (descriptors at 0x41F9B694 + sr... | Confirmed in 0x40005EB8, 0x40005F98, 0x400061BC, and ROM byte table at 0x40339088. |
| 3 | `supported` | `irq` | fwtool_curate | IRQ 0x04 (slot 1 @ 0x41F9B618 -> descriptor 0x41F9B6B4) is the periodic RTOS system tic... | Confirmed via harvest-args 0x40002348 (0x40005B20), 0x40339088[1]=4, 0x4000F740, and 0x40004838. |
| 4 | `supported` | `usb_ptp` | fwtool_curate | Vendor PTP 0x91xx opcodes are dispatched by 0x403031C0 -> 0x403065B4 -> 0x40316C88: 0x9... | Confirmed via Ghidra pseudo-C and literal pool inspection of 0x40317A58..0x40317AA4 and 0x40332AA0..0x40332... |
| 6 | `supported` | `system` | fwtool_curate | ARM946E-S CP15 MPU at 0x40000988 configures 8 regions (R0 4G bg, R1 256M SDRAM I-only, ... | Confirmed by decoding every CP15 c1/c2/c3/c5/c6/c7/c9 instruction and 32-bit ror32 mask in 0x40000988..0x40... |
| 7 | `supported` | `mmio` | fwtool_curate | True SoC serial/GPIO/DMA block assignments: 0xF0080000 = GPIO Ports 0..6 & Pinmux (GPIO... | Confirmed via decompilation of 0x4000686C, 0x400070D8..0x400073B8, 0x40010AD8, 0x40048414, 0x402E8B94, and ... |
| 9 | `supported` | `rtos` | fwtool_curate | All 91 auto-detected data_tables classify cleanly into 14 inline .text fnptr tables (IR... | Confirmed via cross-referencing tbl#1..tbl#91 pointers and caller xrefs in firmware.db. |
| 10 | `supported` | `timer` | fwtool_curate | SoC Timer channels 0..5 run on an 18.0 MHz clock (18 ticks/us): timer_init_periodic_1kh... | Confirmed via decompilation of 0x40005B9C, 0x400440F0, 0x40045020, and SYS_CLK init 0x40009CF8. |
| 11 | `supported` | `subcpu` | fwtool_curate | SIO_SUBCPU (0xF008C000..0xF008C00C) register layout is +0x00 CTRL, +0x04 TX_DATA, +0x08... | Corrected earlier provisional STAT/RX swap by decompiling 0x40010C64, 0x40010C80, 0x40010CDC, 0x40010DB8, 0... |
| 12 | `supported` | `osd` | fwtool_curate | Section 2 ('42!C', 4,589,568 B) holds a 35-entry resource directory spanning 802 sector... | Verified via parsing Section 2 header <4sHH, decompiling 0x402B04DC/0x402B057C, and literal-pool bounds of ... |
| 13 | `supported` | `subcpu` | fwtool_curate | Sub-CPU (2316G01TFV) 04:00 [2:0] indexes 8 handlers (0x40121BD4..0x40121C44 -> 100/80/6... | Verified via literal-pool table 0x40121BB4, ARM opcode decode of 0x40121BD4..0x40121C44, and decompilation ... |
| 14 | `supported` | `gpio` | fwtool_curate | Board GPIO/SPI0 pinout: Port 1 Bit 2 (0x04)=CARD_HOST ready (0x40012694); Port 5 Bits 3... | Verified via harvest-args on 0x4000686C/6AD4/73B8 and literal-pool dump of 0x403429A0. |
| 15 | `supported` | `capture` | fwtool_curate | Minimal live-view & capture-to-JPEG pipeline: SENSOR_F5 + SPI0 AFE/TG (0x40041C54) -> I... | Verified via decompilation of 0x40041C54, 0x402E3C2C, 0x402BF670, 0x402D2D68, and sdram_media_isp xrefs. |
| 16 | `supported` | `system` | fwtool_curate | Live CP15 & SoC/Sub-CPU hardware verification: Main SoC Sanyo EV1MSS11 (TruePic III) is... | Confirmed via live /dev/sg0 SDRAM runtime CP15 readback (2026-11-15) and static RE cross-check against 0x40... |
| 17 | `supported` | `osd` | fwtool_curate | Display scanout & 3-wire SPI LCD bringup: ISP_19 plane base registers (0xF0190020/24/80... | Confirmed via static decompilation of 0x40009A34/9BD0, 0x402B0998, 0x402B11EC, 0x402B1D68, 0x402B3F58, 0x40... |
| 18 | `supported` | `osd` | fwtool_curate | Unsolicited Sub-CPU RX length LUT, GPIO Port 3 data reg, and ISP_19 CLUT4 OSD alpha: ir... | Verified via decompile and literal-pool inspection of 0x4000EABC/0x40339DC8, 0x40006984, 0x402B1284, 0x402C... |
| 19 | `supported` | `mmio` | SOC Fuzzer 2026-12-05 | SOC Fuzzer static/emulation MMIO coverage: stock Section 1 references 1382 distinct MMI... | companion SOC Fuzzer workbench scripts; 197 registers added as source=scan/inferred |
| 20 | `supported` | `mmio` | SOC Fuzzer 2026-12-05 | SOC Fuzzer live read-only MMIO sweep (v1.104 USB-PTP mode) | 1659/1659 reads succeeded with 0 faults/timeouts (Tier A: 159/324 non-zero; Tier U: 22/1335 non-zero undocu... |
| 21 | `supported` | `system` | SOC Fuzzer Epoch A 2026-12-06 | SYS_CLK (0xF0000000..0xF0000040) uses a 40-slot reference-counted bitmask allocator (0x... | Verified across all 30 writers to 0xF0000010..40 and 4 PLL/bus/read accessors; matches live stock USB-PTP v... |
| 22 | `supported` | `mmio` | SOC Fuzzer Epoch A 2026-12-06 | SYS_CLK per-peripheral gate requirements: ISP_11 SRAM LUT access (0x402D0B7C/CC4) requi... | Traced via fwtool.py inspect of 0x402D0B7C, 0x402D0CC4, 0x40009DC4, 0x402BF670, 0x402DBFCC, 0x402D6B58, 0x4... |
| 23 | `supported` | `isp` | SOC Fuzzer Epoch A 2026-12-06 | ISP_1C (0xF01C0000..0xF01C06FC) is boot-cleared across +0x000..+0x1CC (0x4000E244, 12 r... | Verified via disassembly of 0x4000E244 and 0x4000E2E0 (0x4000E544->0x4000E550 jump over +0x6D0..+0x6E8) and... |
| 24 | `supported` | `isp` | SOC Fuzzer Epoch A 2026-12-06 | ISP_13 (0xF0130000..0xF01300BC) comprises two symmetric banks (+0x000..+0x04C via 0x402... | Verified via disassembly of 0x4000D3A8, 0x402E7850, and 0x402E7DD4 and exhaustive xref/table checks in firm... |
| 25 | `supported` | `isp` | SOC Fuzzer Epoch A 2026-12-06 | ISP_17 (0xF0170000..0xF0170068) has only 1 static accessor (isp17_init_regs 0x4000D690,... | Verified via full disassembly and literal-pool inspection of 0x4000D690 (0x4000DDE4..0x4000DE58). See /home... |
| 26 | `supported` | `isp` | SOC Fuzzer Epoch A 2026-12-06 | ISP_15 (0xF0150000..0xF0150108) houses both the AUDIO_PCM I2S/DMA codec (+0x000..+0x01C... | Verified across all 26 ISP_15 accessors including irq26_handler_40102834 (registered at 0x40123D70) and irq... |
| 27 | `supported` | `system` | SOC Fuzzer Epoch A 2026-12-06 | PERI_1F (0xF01F0008, PERI1F_STATUS=0x00A80009 live in USB-PTP) is accessed solely by sy... | Verified via disassembly of 0x40006D4C..0x40006D5C, exhaustive xref/table check in firmware.db, and sweep_r... |
| 28 | `supported` | `codec` | SOC Fuzzer Epoch A 2026-12-06 | 0x402BF670 (named jpeg_encode_frame in legacy DB) actually implements mode8 (0xF4000000... | Traced via fwtool.py inspect of 0x402BF670, 0x402D2D68, 0x402DB954, 0x402DBFCC, 0x402E06F0, 0x402E1A44, 0x4... |
| 29 | `supported` | `mmio` | SOC Fuzzer Epoch A 2026-12-06 | MEDIA_1B +0x080 (0xF01B0080, live USB-PTP 0x004F2200) is the read-only Channel-1 JPEG b... | Verified across all 22 MEDIA_1B registers (0xF01B0000..0xB0), 0x4000E160 boot init, 0x4000FA5C IRQ 0x20 ISR... |
| 30 | `supported` | `codec` | SOC Fuzzer Epoch A 2026-12-06 | CTRL_F4 (0xF4000000..0x40 + Q/DHT LUT RAM 0xF4000400..0CC0) pairs with MEDIA_1B, DISP_1... | Verified across all 12 scalar CTRL_F4 registers and 0xF4000400..0CC0 LUT windows in 0x402E06F0, 0x402E0C5C,... |
| 31 | `supported` | `mmio` | SOC Fuzzer Epoch A 2026-12-06 | MEM_FILL (0xF0030000..0xF003009C, 25 regs; 0x4000A014 + 0x402B5534 under sem 0x1A and 5... | Verified via disassembly/decompilation of mem_fill_init_regs (0x4000A014) and mem_fill_sdram_burst (0x402B5... |
| 32 | `supported` | `isp` | SOC Fuzzer Epoch A M-A4 202... | ISP_11 (0xF0110000..0xF0110E0C, 649 mapped registers) partitions exhaustively into 17 p... | Verified across all 649 ISP_11 registers and 124 accessors; see docs/blocks/ISP... |
| 33 | `supported` | `isp` | SOC Fuzzer Epoch A M-A4 202... | DMA_ISP_10 (0xF0100000..0xF0100564, 71 mapped registers) is the sensor timing generator... | Verified across all 71 DMA_ISP_10 registers and 89 accessors; see docs/blocks/D... |
| 34 | `supported` | `isp` | SOC Fuzzer Epoch A M-A4 202... | ISP_12 (0xF0120000..0xF01200FC, 40 mapped registers) implements frontend pre-ISP timing... | Verified across all 40 ISP_12 registers and 86 accessors; see docs/blocks/ISP_1... |

---

## 6. Rust `coach-pac` Parity Audit Summary

- **PAC File:** `olympus-sp550uz-re_rust_firmware/crates/coach-pac/src/registers.rs`
- **Total `pub const ...: usize` Declarations:** `373` (`MMIO_*` register constants: `254`)
- **Matched in `firmware.db`:** `242` (of which **`122`** carry live `hw_test` silicon evidence)
- **Unmatched in `firmware.db` (shadow/board/sub-offset constants):** `12`
- **Misaligned (`addr % 4 != 0`) `MMIO_*` Constants:** `5` | **Forbidden OneNAND `MMIO_*` Constants:** `0`
- **DB `hw_test`-Verified Registers Not Yet Named as `MMIO_*` in `coach-pac`:** `233` (candidates for incremental PAC expansion in `out/epoch_e_prm/pac_parity.json` (in companion `SOC Fuzzer` workbench))

### Sample `hw_test`-Verified Registers Available for Future PAC Promotion (First 25)

| Peripheral | Address | DB Name | Access | `hw_test` | Summary |
|---|---|---|---|---:|---|
| `AUDIO_1A` | `0xF01A0010` | `AUDIO1A_R010_RW` | `rw` | 1 | AUDIO_1A +0x010 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0014` | `AUDIO1A_R014_RW` | `rw` | 1 | AUDIO_1A +0x014 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0018` | `AUDIO1A_R018_RW` | `rw` | 1 | AUDIO_1A +0x018 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A001C` | `AUDIO1A_R01C_RW` | `rw` | 1 | AUDIO_1A +0x01c (4-bit RW, r=2/w=2) accessed by sub_4000E094, sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A002C` | `AUDIO1A_R02C_RW` | `rw` | 1 | AUDIO_1A +0x02c (4-bit RW, r=1/w=9) accessed by sub_4000E094, sub_402BF670, sub_402D2D68. |
| `AUDIO_1A` | `0xF01A0050` | `AUDIO1A_R050_RW` | `rw` | 1 | AUDIO_1A +0x050 (4-bit RW, r=3/w=2) accessed by sub_4000E094, sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0054` | `AUDIO1A_R054_RW` | `rw` | 1 | AUDIO_1A +0x054 (4-bit RW, r=1/w=2) accessed by sub_4000E094, sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A005C` | `AUDIO1A_R05C_RW` | `rw` | 1 | AUDIO_1A +0x05c (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0060` | `AUDIO1A_R060_RW` | `rw` | 1 | AUDIO_1A +0x060 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0064` | `AUDIO1A_R064_RW` | `rw` | 1 | AUDIO_1A +0x064 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0068` | `AUDIO1A_R068_RW` | `rw` | 1 | AUDIO_1A +0x068 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A006C` | `AUDIO1A_R06C_RW` | `rw` | 1 | AUDIO_1A +0x06c (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0070` | `AUDIO1A_R070_RW` | `rw` | 1 | AUDIO_1A +0x070 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0078` | `AUDIO1A_R078_RW` | `rw` | 1 | AUDIO_1A +0x078 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A007C` | `AUDIO1A_R07C_RW` | `rw` | 1 | AUDIO_1A +0x07c (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0080` | `AUDIO1A_R080_RW` | `rw` | 1 | AUDIO_1A +0x080 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0084` | `AUDIO1A_R084_RW` | `rw` | 1 | AUDIO_1A +0x084 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0088` | `AUDIO1A_R088_RW` | `rw` | 1 | AUDIO_1A +0x088 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A008C` | `AUDIO1A_R08C_RW` | `rw` | 1 | AUDIO_1A +0x08c (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0090` | `AUDIO1A_R090_RW` | `rw` | 1 | AUDIO_1A +0x090 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0094` | `AUDIO1A_R094_RW` | `rw` | 1 | AUDIO_1A +0x094 (4-bit RW, r=3/w=1) accessed by sub_402E5860, sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A0098` | `AUDIO1A_R098_RW` | `rw` | 1 | AUDIO_1A +0x098 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A009C` | `AUDIO1A_R09C_RW` | `rw` | 1 | AUDIO_1A +0x09c (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `AUDIO_1A` | `0xF01A00A0` | `AUDIO1A_R0A0_RW` | `rw` | 1 | AUDIO_1A +0x0a0 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `CTRL_F4` | `0xF4000000` | `CTRLF4_CMD_MODE` | `rw` | 2 | CTRL_F4 +0x000: Hardware JPEG codec mode register: 0x01 = encode YUV422, 0x11 = encode YUV420 (bit 4 set in 0x402E06F0), 0x08 (mode8) = d... |

---

## 7. Complete Per-Peripheral Register Reference

### NAND_DMA (`0xC0000000` — 4 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x003` | `0xC0000003` | NANDDMA_R003_WO | `w` | 0/1 | `verified` | 0 | — | NAND_DMA +0x003 (4-bit WO, r=0/w=1) accessed by sub_402A317C. |
| `+0x007` | `0xC0000007` | NANDDMA_R007_RW | `rw` | 2/1 | `verified` | 0 | — | NAND_DMA +0x007 (4-bit RW, r=2/w=1) accessed by sub_402A13C0, sub_402A13C0, sub_402A317C. |
| `+0x00B` | `0xC000000B` | NANDDMA_R00B_RW | `rw` | 1/1 | `verified` | 0 | — | NAND_DMA +0x00b (4-bit RW, r=1/w=1) accessed by sub_402A13C0, sub_402A317C. |
| `+0x00F` | `0xC000000F` | NANDDMA_R00F_RW | `rw` | 1/1 | `verified` | 0 | — | NAND_DMA +0x00f (4-bit RW, r=1/w=1) accessed by sub_402A13C0, sub_402A317C. |

### SYS_CLK (`0xF0000000` — 17 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0000000` | SYS_CLK_ENABLE | `w` | 0/1 | `verified` | 0 | — | System clock master enable control (set to 1 in 0x40009CF8). |
| `+0x004` | `0xF0000004` | SYS_PLL_CTRL | `rw` | 2/3 | `verified` | 1 | `MMIO_SYS_CLK_R04` | System PLL/clock switch control (0x00171011 in 0x40009CF8 & live PTP; bit 8 pulsed in 0x4004... |
| `+0x008` | `0xF0000008` | SYS_CLK_DIV_SEL | `rw` | 1/1 | `verified` | 1 | `MMIO_SYS_CLK_R08` | System clock divider select (set to 0x00011802 in 0x40044F64 under 0xF0000004[8] gate; live ... |
| `+0x00C` | `0xF000000C` | SYS_CLK_BUS_DIV | `rw` | 1/4 | `verified` | 1 | — | CPU/AHB/APB bus clock divider config (0x00000303 in 0x40009CF8 & live PTP; [1:0] set to 0/2/... |
| `+0x010` | `0xF0000010` | SYS_CLK_GATE0 | `rw` | 2/3 | `verified` | 1 | — | Peripheral clock gate/nibble bank 0 (0x00011110 in 0x40009CF8 & live PTP; ref-counted slots ... |
| `+0x014` | `0xF0000014` | SYS_CLK_GATE1 | `rw` | 7/9 | `verified` | 1 | `MMIO_SYS_CLK_R14` | Pipeline/ISP clock gate bank 1 (0x00020000 boot, 0x11031131 idle/live PTP via 0x40009104(0);... |
| `+0x018` | `0xF0000018` | SYS_CLK_GATE2 | `rw` | 0/2 | `verified` | 0 | `MMIO_SYS_CLK_R18` | Pipeline/codec/video clock gate bank 2 (bit0=DISP_18/video timing in 0x402B0998/0x40009CF8; ... |
| `+0x01C` | `0xF000001C` | SYS_CLK_PERI_DIV0 | `rw` | 13/13 | `verified` | 1 | `MMIO_SYS_CLK_R1C` | Peripheral nibble divider/gate bank 0 (slots 8..15; 0x11111111 boot, 0x00000001 idle/live PT... |
| `+0x020` | `0xF0000020` | SYS_CLK_PERI_DIV1 | `rw` | 32/34 | `verified` | 1 | `MMIO_SYS_CLK_R20` | Peripheral nibble divider/gate bank 1 (slots 16..23; 0x01111111 boot, 0x00000101 live PTP; b... |
| `+0x024` | `0xF0000024` | SYS_CLK_PERI_DIV2 | `rw` | 7/5 | `verified` | 1 | — | Display video timing & audio/pinmux bank 2 (0x00001111 boot, 0x00001114 live PTP; [2:0]=LCD/... |
| `+0x028` | `0xF0000028` | SYS_CLK_PERI_DIV3 | `rw` | 6/6 | `verified` | 1 | — | Display/LCD/VSYNC & ISP_15(AUDIO_PCM) bank 3 (slots 24..31; 0x01010101 live PTP via 0x40009A... |
| `+0x02C` | `0xF000002C` | SYS_CLK_MOD_GATE0 | `rw` | 2/3 | `verified` | 1 | — | Module clock gate/reset bank 0 (cleared in 0x40009CF8; bit1 enabled to 0x2 by 0x4000E604(1) ... |
| `+0x030` | `0xF0000030` | SYS_CLK_MOD_GATE1 | `rw` | 2/3 | `verified` | 1 | — | Module clock gate/reset bank 1 (slots 32..39 in 0x40008504/0x40008648; cleared to 0 in 0x400... |
| `+0x034` | `0xF0000034` | SYS_CLK_MOD_GATE2 | `rw` | 1/3 | `verified` | 1 | `MMIO_SYS_CLK_R34` | Secondary MEDIA_1B/DISP_18 pipeline module gate bank 2 (bit0 driven by route_mask[23]\|route... |
| `+0x038` | `0xF0000038` | SYS_CLK_MOD_GATE3 | `rw` | 1/2 | `verified` | 1 | — | GP_DMA/USB_BUS module gate bank 3 (cleared in 0x40009CF8; 0x402E8B94(0) sets (r38 & ~0x13)\|... |
| `+0x03C` | `0xF000003C` | SYS_CLK_MOD_GATE4 | `w` | 0/1 | `verified` | 0 | — | Module clock gate/reset bank 4 (cleared to 0 in 0x40009CF8; no runtime writers). |
| `+0x040` | `0xF0000040` | SYS_CLK_MOD_GATE5 | `rw` | 6/7 | `verified` | 1 | `MMIO_SYS_CLK_R40` | ISP_11 sub-block clock gate bank 5 (bits 16/20/24 controlled by 0x40008FF0 from 0xF0110CA0/B... |

### PERI_01_02 (`0xF0010000` — 10 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0010000` | PERI01_SDRAM_TIMING0 | `rw` | 2/2 | `verified` | 1 | — | SDRAM/bus timing config register [6:0] read/written by sub_4000FCA0 & sub_40010004. |
| `+0x004` | `0xF0010004` | PERI01_BUS_CFG1 | `w` | 0/1 | `verified` | 0 | — | System bus config register 1 cleared at boot by sub_40009EFC. |
| `+0x008` | `0xF0010008` | PERI01_BUS_CFG2 | `w` | 0/1 | `verified` | 0 | — | System bus config register 2 cleared at boot by sub_40009EFC. |
| `+0x00C` | `0xF001000C` | PERI01_BUS_CFG3 | `w` | 0/1 | `verified` | 0 | — | System bus config register 3 cleared at boot by sub_40009EFC. |
| `+0x000` | `0xF0020000` | PERI02_SDRAM_TIMING1 | `rw` | 1/2 | `verified` | 1 | — | SDRAM/bus wait-state register [4:0] (5/9/10) updated by sub_40010070. |
| `+0x004` | `0xF0020004` | PERI02_BUS_CFG1 | `w` | 0/1 | `verified` | 0 | — | Secondary bus config register 1 cleared at boot by sub_40009EFC. |
| `+0x008` | `0xF0020008` | PERI02_BUS_CFG2 | `w` | 0/1 | `verified` | 0 | — | Secondary bus config register 2 cleared at boot by sub_40009EFC. |
| `+0x00C` | `0xF002000C` | PERI0102_R00C_WO | `w` | 0/1 | `inferred` | 0 | — | PERI_01_02 +0x00c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x40009ff... |
| `+0x010` | `0xF0020010` | PERI0102_R010_WO | `w` | 0/1 | `inferred` | 0 | — | PERI_01_02 +0x010 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000a00... |
| `+0x020` | `0xF0020020` | PERI02_R020_LIVE | `r` | 0/0 | `verified` | 1 | — | PERI_01_02 +0x020 (undocumented in static Section 1 scan; live read-only USB-PTP IRQ04 sweep... |

### MEM_FILL (`0xF0030000` — 25 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0030000` | MEMFILL_ARBITER_CFG0 | `r` | 0/0 | `verified` | 2 | `MMIO_MEM_FILL_ARBITER_CFG0` | MEM_FILL +0x000 (Tier U): SDRAM arbiter/refresh/FIFO threshold configuration ahead of +0x00C... |
| `+0x00C` | `0xF003000C` | MEMFILL_ARBITER_TIMING | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x00C: SDRAM arbiter timing/limit register initialized to 0x14 (20) at boot by mem... |
| `+0x010` | `0xF0030010` | MEMFILL_ARBITER_ID_STAT | `r` | 0/0 | `verified` | 1 | `MMIO_MEM_FILL_ARBITER_ID_STAT` | MEM_FILL +0x010 (Tier U): SDRAM arbiter/controller status & revision word between +0x00C=0x1... |
| `+0x018` | `0xF0030018` | MEMFILL_R018_WO | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x018: Arbiter control register cleared to 0 at boot by mem_fill_init_regs (0x4000... |
| `+0x020` | `0xF0030020` | MEM_FILL_DST_WORD_ADDR | `rw` | 2/6 | `verified` | 2 | `MMIO_MEM_FILL_DST_WORD_ADDR` | MEM_FILL +0x020 (corrected from legacy MEM_FILL_CTRL): SDRAM destination word offset ((addr ... |
| `+0x024` | `0xF0030024` | MEM_FILL_BURST_COUNT | `w` | 0/4 | `verified` | 0 | `MMIO_MEM_FILL_BURST_COUNT` | MEM_FILL +0x024 (corrected from legacy MEM_FILL_DST_ADDR): Burst count minus 1 (0..0x7FF = u... |
| `+0x028` | `0xF0030028` | MEM_FILL_BURST_LEN | `w` | 0/4 | `verified` | 0 | `MMIO_MEM_FILL_BURST_LEN` | MEM_FILL +0x028 (corrected from legacy MEM_FILL_PATTERN): Burst length in 32-bit words minus... |
| `+0x02C` | `0xF003002C` | MEM_FILL_TRIGGER | `w` | 0/7 | `verified` | 0 | `MMIO_MEM_FILL_TRIGGER` | MEM_FILL +0x02C (corrected from legacy MEM_FILL_COUNT): Burst fill start trigger strobe puls... |
| `+0x030` | `0xF0030030` | MEM_FILL_PATTERN_WORD | `w` | 0/2 | `verified` | 0 | `MMIO_MEM_FILL_PATTERN` | MEM_FILL +0x030 (corrected from legacy MEMFILL_R030_WO): 32-bit SDRAM fill pattern word writ... |
| `+0x034` | `0xF0030034` | MEMFILL_R034_WO | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x034: Burst-fill auxiliary register cleared to 0 at boot by mem_fill_init_regs (0... |
| `+0x038` | `0xF0030038` | MEMFILL_R038_WO | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x038: Burst-fill auxiliary register cleared to 0 at boot by mem_fill_init_regs (0... |
| `+0x03C` | `0xF003003C` | MEMFILL_R03C_WO | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x03C: Burst-fill auxiliary register cleared to 0 at boot by mem_fill_init_regs (0... |
| `+0x040` | `0xF0030040` | MEMFILL_ARB_PRIO0 | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x040: Byte-packed SDRAM bus-master arbitration/priority ID LUT slots [0..3] initi... |
| `+0x044` | `0xF0030044` | MEMFILL_ARB_PRIO1 | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x044: Byte-packed SDRAM bus-master arbitration/priority ID LUT slots [4..7] initi... |
| `+0x048` | `0xF0030048` | MEMFILL_ARB_PRIO2 | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x048: Byte-packed SDRAM bus-master arbitration/priority ID LUT slots [8..11] init... |
| `+0x04C` | `0xF003004C` | MEMFILL_ARB_PRIO3 | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x04C: Byte-packed SDRAM bus-master arbitration/priority ID LUT slots [12..15] ini... |
| `+0x050` | `0xF0030050` | MEMFILL_ARB_PRIO4 | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x050: Byte-packed SDRAM bus-master arbitration/priority ID LUT slots [16..19] ini... |
| `+0x054` | `0xF0030054` | MEMFILL_ARB_PRIO5 | `r` | 0/0 | `verified` | 1 | `MMIO_MEM_FILL_ARB_PRIO5` | MEM_FILL +0x054 (Tier U): 6th word of byte-packed SDRAM bus-master priority ID LUT (slots [2... |
| `+0x060` | `0xF0030060` | MEMFILL_R060_WO | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x060: Arbiter control register cleared to 0 at boot by mem_fill_init_regs (0x4000... |
| `+0x070` | `0xF0030070` | MEMFILL_ARB_EN | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x070: SDRAM arbiter global enable register initialized to 1 at boot by mem_fill_i... |
| `+0x074` | `0xF0030074` | MEMFILL_R074_WO | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x074: Arbiter control register cleared to 0 at boot by mem_fill_init_regs (0x4000... |
| `+0x078` | `0xF0030078` | MEMFILL_R078_WO | `w` | 0/1 | `verified` | 0 | — | MEM_FILL +0x078: Arbiter control register cleared to 0 at boot by mem_fill_init_regs (0x4000... |
| `+0x080` | `0xF0030080` | MEM_FILL_STATUS | `r` | 3/0 | `verified` | 2 | `MMIO_MEM_FILL_STATUS` | MEM_FILL +0x080 (corrected from legacy MEM_FILL_GLOBAL_CFG): Read-only burst fill idle/compl... |
| `+0x084` | `0xF0030084` | MEMFILL_ARB_STATUS1 | `r` | 0/0 | `verified` | 1 | `MMIO_MEM_FILL_ARB_STATUS1` | MEM_FILL +0x084 (Tier U): Read-only SDRAM arbiter/DMA bandwidth or FIFO watermark status imm... |
| `+0x09C` | `0xF003009C` | MEMFILL_ARB_READY | `r` | 0/0 | `verified` | 1 | `MMIO_MEM_FILL_ARB_READY` | MEM_FILL +0x09C (Tier U): Read-only trailing SDRAM arbiter ready/active flag at upper bounda... |

### INTC (`0xF0040000` — 22 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0040000` | INTC_VECTOR_CTRL | `rw` | 2/2 | `verified` | 0 | `MMIO_INTC_STATUS`, `MMIO_INTC_VECTOR_CTRL` | Read bits[5:0] = active INTC slot (0..31); write \|= 0x1F0000 in 0x40005EB8 |
| `+0x004` | `0xF0040004` | INTC_PENDING_ACK | `rw` | 2/3 | `verified` | 0 | `MMIO_INTC_PENDING_ACK` | Write ~(1 << slot) to acknowledge slot; read non-zero while pending |
| `+0x00C` | `0xF004000C` | INTC_SLOT_ENABLE | `rw` | 2/4 | `verified` | 0 | `MMIO_INTC_CLEAR`, `MMIO_INTC_SLOT_ENABLE` | 32-bit bitmask enabling INTC slots 0..31 (updated by 0x40005F98 / 0x40006128) |
| `+0x010` | `0xF0040010` | INTC_SLOT_PRIO_BASE | `w` | 0/1 | `verified` | 0 | — | 8x32-bit registers (0xF0040010..0xF004002C): 1 byte per slot priority (0..0x1F) |
| `+0x014` | `0xF0040014` | INTC_R014_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x014 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x018` | `0xF0040018` | INTC_R018_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x018 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x01C` | `0xF004001C` | INTC_R01C_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x01c (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x020` | `0xF0040020` | INTC_R020_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x020 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x024` | `0xF0040024` | INTC_R024_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x024 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x028` | `0xF0040028` | INTC_R028_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x028 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x02C` | `0xF004002C` | INTC_R02C_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x02c (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x030` | `0xF0040030` | INTC_SLOT_MUX_BASE | `w` | 0/1 | `verified` | 0 | — | 8x32-bit crossbar registers (0xF0040030..0xF004004C): maps each slot (0..31) to peripheral i... |
| `+0x034` | `0xF0040034` | INTC_R034_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x034 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x038` | `0xF0040038` | INTC_R038_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x038 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x03C` | `0xF004003C` | INTC_R03C_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x03c (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x040` | `0xF0040040` | INTC_R040_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x040 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x044` | `0xF0040044` | INTC_R044_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x044 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x048` | `0xF0040048` | INTC_R048_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x048 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x04C` | `0xF004004C` | INTC_R04C_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x04c (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x0B0` | `0xF00400B0` | INTC_GLOBAL_MODE | `w` | 0/2 | `verified` | 0 | `MMIO_INTC_GLOBAL_MODE` | Cleared to 0 during 0x40005EB8 INTC init |
| `+0x0B4` | `0xF00400B4` | INTC_R0B4_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x0b4 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |
| `+0x0B8` | `0xF00400B8` | INTC_R0B8_WO | `w` | 0/1 | `verified` | 0 | — | INTC +0x0b8 (4-bit WO, r=0/w=1) accessed by sub_4000A104. |

### GPIO_PINMUX (`0xF0080000` — 25 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0080000` | GPIO_PORT0_DIR_DATA | `w` | 0/2 | `verified` | 0 | `MMIO_GPIO_DATA` | GPIO Port 0 control/data register |
| `+0x010` | `0xF0080010` | GPIO_PORT0_PINMUX | `rw` | 1/2 | `verified` | 1 | — | GPIO Port 0 pinmux select register (accessed by 0x400073B8/0x4000775C) |
| `+0x020` | `0xF0080020` | GPIOPINMUX_R020_RW | `rw` | 1/2 | `verified` | 1 | — | GPIO_PINMUX +0x020 (4-bit RW, r=1/w=2) accessed by sub_4000810C, sub_400081F0, sub_4000A20C. |
| `+0x030` | `0xF0080030` | GPIO_PORT1_PINMUX | `rw` | 1/2 | `verified` | 1 | — | GPIO Port 1 pinmux select register |
| `+0x040` | `0xF0080040` | GPIOPINMUX_R040_WO | `w` | 0/2 | `verified` | 0 | — | GPIO_PINMUX +0x040 (4-bit WO, r=0/w=2) accessed by sub_4000810C, sub_4000A20C. |
| `+0x044` | `0xF0080044` | GPIOPINMUX_R044_WO | `w` | 0/2 | `verified` | 0 | — | GPIO_PINMUX +0x044 (4-bit WO, r=0/w=2) accessed by sub_4000810C, sub_4000A20C. |
| `+0x050` | `0xF0080050` | GPIO_PORT2_PINMUX | `rw` | 1/2 | `verified` | 1 | — | GPIO Port 2/3 pinmux select base (0xF0080050..0xF008005C) |
| `+0x054` | `0xF0080054` | GPIOPINMUX_R054_RW | `rw` | 2/3 | `verified` | 1 | — | GPIO_PINMUX +0x054 (4-bit RW, r=2/w=3) accessed by gpio_pinmux_select_gpio, gpio_pinmux_sele... |
| `+0x058` | `0xF0080058` | GPIOPINMUX_R058_RW | `rw` | 1/2 | `verified` | 1 | — | GPIO_PINMUX +0x058 (4-bit RW, r=1/w=2) accessed by gpio_pinmux_select_gpio, gpio_pinmux_sele... |
| `+0x05C` | `0xF008005C` | GPIOPINMUX_R05C_RW | `rw` | 1/2 | `verified` | 1 | — | GPIO_PINMUX +0x05c (4-bit RW, r=1/w=2) accessed by gpio_pinmux_select_gpio, gpio_pinmux_sele... |
| `+0x060` | `0xF0080060` | GPIO_PORT3_DIR_DATA | `rw` | 4/6 | `verified` | 1 | — | GPIO Port 3 control/data register |
| `+0x070` | `0xF0080070` | GPIO_PORT4_PINMUX | `rw` | 1/2 | `verified` | 1 | — | GPIO Port 4 pinmux select base (0xF0080070..0xF0080074) |
| `+0x074` | `0xF0080074` | GPIOPINMUX_R074_RW | `rw` | 1/2 | `verified` | 1 | — | GPIO_PINMUX +0x074 (4-bit RW, r=1/w=2) accessed by gpio_pinmux_select_gpio, gpio_pinmux_sele... |
| `+0x080` | `0xF0080080` | GPIO_PORT5_PINMUX | `rw` | 1/2 | `verified` | 1 | `MMIO_GPIO_PINMUX_P5_LO` | GPIO Port 5 pinmux select base (0xF0080080..0xF0080088) |
| `+0x084` | `0xF0080084` | GPIOPINMUX_R084_RW | `rw` | 1/2 | `verified` | 1 | `MMIO_GPIO_PINMUX_P5_MID` | GPIO_PINMUX +0x084 (4-bit RW, r=1/w=2) accessed by gpio_pinmux_select_gpio, gpio_pinmux_sele... |
| `+0x088` | `0xF0080088` | GPIOPINMUX_R088_RW | `rw` | 1/2 | `verified` | 1 | — | GPIO_PINMUX +0x088 (4-bit RW, r=1/w=2) accessed by gpio_pinmux_select_gpio, gpio_pinmux_sele... |
| `+0x0A0` | `0xF00800A0` | GPIOPINMUX_R0A0_WO | `w` | 0/2 | `verified` | 0 | — | GPIO_PINMUX +0x0a0 (4-bit WO, r=0/w=2) accessed by sub_4000810C, sub_4000A20C. |
| `+0x0B0` | `0xF00800B0` | GPIO_PORT6_PINMUX | `rw` | 1/2 | `verified` | 1 | — | GPIO Port 6 pinmux select base (0xF00800B0..0xF00800BC) |
| `+0x0B4` | `0xF00800B4` | GPIOPINMUX_R0B4_RW | `rw` | 1/2 | `verified` | 1 | — | GPIO_PINMUX +0x0b4 (4-bit RW, r=1/w=2) accessed by gpio_pinmux_select_gpio, gpio_pinmux_sele... |
| `+0x0B8` | `0xF00800B8` | GPIOPINMUX_R0B8_RW | `rw` | 1/2 | `verified` | 1 | — | GPIO_PINMUX +0x0b8 (4-bit RW, r=1/w=2) accessed by gpio_pinmux_select_gpio, gpio_pinmux_sele... |
| `+0x0BC` | `0xF00800BC` | GPIOPINMUX_R0BC_RW | `rw` | 1/1 | `verified` | 1 | `MMIO_GPIO_PINMUX_P6_HI` | GPIO_PINMUX +0x0bc (4-bit RW, r=1/w=1) accessed by gpio_pinmux_select_gpio, gpio_pinmux_sele... |
| `+0x100` | `0xF0080100` | GPIOPINMUX_R100_WO | `w` | 0/2 | `verified` | 0 | — | GPIO_PINMUX +0x100 (4-bit WO, r=0/w=2) accessed by sub_400081C8, sub_4000A20C. |
| `+0x110` | `0xF0080110` | GPIOPINMUX_R110_WO | `w` | 0/2 | `verified` | 0 | — | GPIO_PINMUX +0x110 (4-bit WO, r=0/w=2) accessed by sub_40008180, sub_4000A20C. |
| `+0x120` | `0xF0080120` | GPIO_AUX_OUTPUT_CTRL | `w` | 0/3 | `verified` | 0 | — | Auxiliary GPIO output cleared by 0x400105C8 |
| `+0x044` | `0xF0088044` | GPIO_PORT3_DATA | `rw` | 3/4 | `verified` | 0 | — | GPIO Port 3 output/data register (shadow 0x41F80FE4 in 0x40006984; bit 2=LCD_SDA, bit 3=LCD_... |

### TIMER_CH (`0xF0084000` — 9 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0084000` | TIMER0_CTRL | `rw` | 1/3 | `verified` | 0 | `MMIO_TIMER0_CTRL` | Timer 0 reload/control register (0x00465011 = 18000 cycles @ 18.0 MHz = 1.000 ms RTOS tick -... |
| `+0x010` | `0xF0084010` | TIMER1_CTRL | `rw` | 1/2 | `verified` | 0 | `MMIO_TIMER1_CTRL` | Hardware Timer 1 control/reload register (IRQ ISR 0x4000F760) |
| `+0x020` | `0xF0084020` | TIMER2_CTRL | `rw` | 3/5 | `verified` | 0 | `MMIO_TIMER2_CTRL` | Hardware Timer 2 control/reload register (0x00465011 in 0x40005B9C; ISR 0x4000F780) |
| `+0x030` | `0xF0084030` | TIMER3_CTRL | `rw` | 2/5 | `verified` | 0 | `MMIO_TIMER3_CTRL` | Hardware Timer 3 control/reload register (0x00465011 in 0x40005B9C; ISR 0x4000F7A0) |
| `+0x034` | `0xF0084034` | TIMER3_COUNT | `r` | 1/0 | `verified` | 0 | `MMIO_TIMER3_VAL` | Hardware Timer 3 18.0 MHz up-counter register read by 0x40045020 |
| `+0x040` | `0xF0084040` | TIMER4_CTRL | `rw` | 4/9 | `verified` | 0 | `MMIO_TIMER4_CTRL` | Hardware Timer 4 control/reload register (0xFFFFFF01 free-run in 0x400440F0; 0x00465011 in 0... |
| `+0x044` | `0xF0084044` | TIMER4_COUNT | `r` | 3/0 | `verified` | 0 | `MMIO_TIMER4_VAL` | Hardware Timer 4 18.0 MHz up-counter register polled by timer_delay_us (0x400440F0) |
| `+0x050` | `0xF0084050` | TIMER5_CTRL | `rw` | 3/6 | `verified` | 0 | — | Hardware Timer 5 control/reload register (0x00465011 in 0x40005B9C; ISR 0x4000F964) |
| `+0x080` | `0xF0084080` | TIMER_GLOBAL_CTRL | `rw` | 5/5 | `verified` | 0 | `MMIO_TIMER_GLOBAL` | Global timer channel enable/clock control register (bit 0 toggled in 0x400440F0) |

### TG_PWM (`0xF0088000` — 19 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0088000` | TGPWM_R000_RW | `rw` | 3/4 | `verified` | 0 | `MMIO_GPIO_PORT0_DATA` | TG_PWM +0x000 (4-bit RW, r=3/w=4) accessed by gpio_port_modify_bits, gpio_port_modify_bits, ... |
| `+0x008` | `0xF0088008` | TGPWM_R008_RO | `r` | 1/0 | `verified` | 0 | — | TG_PWM +0x008 (4-bit RO, r=1/w=0) accessed by gpio_port_read_bits. |
| `+0x010` | `0xF0088010` | TG_PWM_CH0_CTRL | `w` | 0/2 | `verified` | 0 | — | Sensor Timing Generator / TG_PWM channel 0 control (0x40006CE8) |
| `+0x020` | `0xF0088020` | TGPWM_R020_RW | `rw` | 3/4 | `verified` | 0 | — | TG_PWM +0x020 (4-bit RW, r=3/w=4) accessed by gpio_port_modify_bits, gpio_port_modify_bits, ... |
| `+0x028` | `0xF0088028` | TGPWM_R028_RO | `r` | 1/0 | `verified` | 0 | — | TG_PWM +0x028 (4-bit RO, r=1/w=0) accessed by gpio_port_read_bits. |
| `+0x030` | `0xF0088030` | TGPWM_R030_WO | `w` | 0/2 | `verified` | 0 | — | TG_PWM +0x030 (4-bit WO, r=0/w=2) accessed by tg_pwm_init_sync_timing, sub_4000A20C. |
| `+0x040` | `0xF0088040` | TG_PWM_SYNC_CTRL | `rw` | 8/14 | `verified` | 0 | `MMIO_GPIO_PORT2_DATA` | Sensor Timing Generator sync control |
| `+0x048` | `0xF0088048` | TGPWM_R048_RO | `r` | 5/0 | `verified` | 0 | `MMIO_GPIO_PORT2_IN` | TG_PWM +0x048 (4-bit RO, r=5/w=0) accessed by gpio_port_read_bits, sub_402AAD74, sub_402AAE0C. |
| `+0x050` | `0xF0088050` | TGPWM_R050_WO | `w` | 0/2 | `verified` | 0 | — | TG_PWM +0x050 (4-bit WO, r=0/w=2) accessed by tg_pwm_init_sync_timing, sub_4000A20C. |
| `+0x054` | `0xF0088054` | TGPWM_R054_WO | `w` | 0/2 | `verified` | 0 | — | TG_PWM +0x054 (4-bit WO, r=0/w=2) accessed by tg_pwm_init_sync_timing, sub_4000A20C. |
| `+0x060` | `0xF0088060` | TGPWM_R060_RW | `rw` | 3/4 | `verified` | 0 | — | TG_PWM +0x060 (4-bit RW, r=3/w=4) accessed by gpio_port_modify_bits, gpio_port_modify_bits, ... |
| `+0x068` | `0xF0088068` | TGPWM_R068_RO | `r` | 1/0 | `verified` | 0 | — | TG_PWM +0x068 (4-bit RO, r=1/w=0) accessed by gpio_port_read_bits. |
| `+0x070` | `0xF0088070` | TGPWM_R070_WO | `w` | 0/2 | `verified` | 0 | — | TG_PWM +0x070 (4-bit WO, r=0/w=2) accessed by tg_pwm_init_sync_timing, sub_4000A20C. |
| `+0x080` | `0xF0088080` | TGPWM_R080_RW | `rw` | 3/4 | `verified` | 0 | `MMIO_GPIO_PORT5_DATA` | TG_PWM +0x080 (4-bit RW, r=3/w=4) accessed by gpio_port_modify_bits, gpio_port_modify_bits, ... |
| `+0x088` | `0xF0088088` | TGPWM_R088_RO | `r` | 1/0 | `verified` | 0 | `MMIO_GPIO_PORT5_IN` | TG_PWM +0x088 (4-bit RO, r=1/w=0) accessed by gpio_port_read_bits. |
| `+0x090` | `0xF0088090` | TGPWM_R090_WO | `w` | 0/2 | `verified` | 0 | — | TG_PWM +0x090 (4-bit WO, r=0/w=2) accessed by tg_pwm_init_sync_timing, sub_4000A20C. |
| `+0x0A0` | `0xF00880A0` | TGPWM_R0A0_RW | `rw` | 3/4 | `verified` | 0 | `MMIO_GPIO_PORT6_DATA` | TG_PWM +0x0a0 (4-bit RW, r=3/w=4) accessed by gpio_port_modify_bits, gpio_port_modify_bits, ... |
| `+0x0A4` | `0xF00880A4` | TGPWM_R0A4_WO | `w` | 0/1 | `verified` | 0 | — | TG_PWM +0x0a4 (4-bit WO, r=0/w=1) accessed by tg_pwm_init_sync_timing. |
| `+0x0A8` | `0xF00880A8` | TGPWM_R0A8_RO | `r` | 1/0 | `verified` | 0 | `MMIO_GPIO_PORT6_IN` | TG_PWM +0x0a8 (4-bit RO, r=1/w=0) accessed by gpio_port_read_bits. |

### EXT_IRQ (`0xF0089000` — 9 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0089000` | EXT_IRQ0_CFG | `rw` | 5/5 | `verified` | 0 | — | External IRQ channel 0 edge/enable config (0x40006D60) |
| `+0x004` | `0xF0089004` | EXTIRQ_CH0_ACK | `rw` | 1/1 | `verified` | 0 | — | External IRQ ch0 pending/ack register cleared in irq10_handler_4000f6c0. |
| `+0x010` | `0xF0089010` | EXT_IRQ1_CFG | `rw` | 5/5 | `verified` | 0 | — | External IRQ channel 1 edge/enable config |
| `+0x014` | `0xF0089014` | EXTIRQ_CH1_ACK | `rw` | 1/1 | `verified` | 0 | — | External IRQ ch1 pending/ack register cleared in irq11_handler_4000f6e0. |
| `+0x020` | `0xF0089020` | EXT_IRQ2_CFG | `rw` | 5/5 | `verified` | 0 | — | External IRQ channel 2 edge/enable config |
| `+0x024` | `0xF0089024` | EXTIRQ_CH2_ACK | `rw` | 1/1 | `verified` | 0 | — | External IRQ ch2 pending/ack register cleared in irq12_handler_4000f700. |
| `+0x030` | `0xF0089030` | EXT_IRQ3_CFG | `rw` | 5/5 | `verified` | 0 | — | External IRQ channel 3 edge/enable config |
| `+0x034` | `0xF0089034` | EXTIRQ_CH3_ACK | `rw` | 1/1 | `verified` | 0 | — | External IRQ ch3 pending/ack register cleared in irq13_handler_4000f720. |
| `+0x080` | `0xF0089080` | EXTIRQ_GLOBAL_CTRL | `w` | 0/2 | `verified` | 0 | — | External IRQ global control/reset register initialized in intc_init_channels_and_vectors. |

### TIMER_8A (`0xF008A000` — 2 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF008A000` | TIMER8A_CTRL_LOAD | `w` | 0/3 | `verified` | 0 | `MMIO_TIMER8A_EN` | Auxiliary timer control/reload register: 0=stop, (div<<8)\|0x11=start periodic. |
| `+0x004` | `0xF008A004` | TIMER8A_INT_EN | `w` | 0/5 | `verified` | 0 | `MMIO_TIMER8A_LOAD` | Auxiliary timer enable/interrupt register (1=enable, 0=disable). |

### SIO_SUBCPU (`0xF008C000` — 4 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF008C000` | SUBCPU_SIO_CTRL | `w` | 0/24 | `verified` | 0 | `MMIO_SIO_SUBCPU_CTRL` | Companion 2316G01TFV Sub-CPU SIO control/trigger (7=start/poll, 0xC=xfer, 4=stop) |
| `+0x004` | `0xF008C004` | SUBCPU_SIO_TX_DATA | `w` | 0/8 | `verified` | 0 | `MMIO_SIO_SUBCPU_TX_DATA` | Companion Sub-CPU SIO transmit byte register (0x40010CDC / 0x40010DB8) |
| `+0x008` | `0xF008C008` | SUBCPU_SIO_STAT | `r` | 11/0 | `verified` | 0 | `MMIO_SIO_SUBCPU_STAT` | Companion Sub-CPU SIO status register (bit 1 busy in 0x40010C80; bit 0 done in 0x40010CDC) |
| `+0x00C` | `0xF008C00C` | SUBCPU_SIO_RX_DATA | `r` | 4/0 | `verified` | 0 | `MMIO_SIO_SUBCPU_RX_DATA` | Companion Sub-CPU SIO receive byte register (read in 0x40010C64 / 0x40010CDC) |

### SPI_CTRL (`0xF008D000` — 14 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF008D000` | SPI0_START_CTRL | `w` | 0/3 | `verified` | 0 | `MMIO_SPI0_ENABLE` | Hardware SPI Ch 0 start/stop register (write 1 to start, 0 when done) |
| `+0x004` | `0xF008D004` | SPI0_STAT | `rw` | 2/4 | `verified` | 0 | `MMIO_SPI0_CTRL_STAT` | Hardware SPI Ch 0 status register (bit 0 = transfer complete) |
| `+0x008` | `0xF008D008` | SPI0_TX_LO | `rw` | 2/5 | `verified` | 0 | `MMIO_SPI0_TX_LO` | Hardware SPI Ch 0 lower 32-bit shift payload register |
| `+0x00C` | `0xF008D00C` | SPI0_TX_HI | `rw` | 1/4 | `verified` | 0 | `MMIO_SPI0_TX_HI` | Hardware SPI Ch 0 upper 32-bit shift payload register (up to 64-bit frame) |
| `+0x100` | `0xF008D100` | SPI1_START_CTRL | `w` | 0/2 | `verified` | 0 | — | Hardware SPI Ch 1 start/stop register |
| `+0x104` | `0xF008D104` | SPI1_STAT | `rw` | 1/2 | `verified` | 0 | — | Hardware SPI Ch 1 status register (bit 0 = transfer complete) |
| `+0x108` | `0xF008D108` | SPI1_TX_LO | `rw` | 1/3 | `verified` | 0 | — | Hardware SPI Ch 1 lower 32-bit shift payload register |
| `+0x10C` | `0xF008D10C` | SPI1_TX_HI | `rw` | 1/3 | `verified` | 0 | — | Hardware SPI Ch 1 upper 32-bit shift payload register |
| `+0x110` | `0xF008D110` | SPI1_CLK_DIV | `rw` | 1/2 | `verified` | 0 | — | SPI Channel 1 16-bit clock divisor register (sub_4001073C/sub_4001080C). |
| `+0x114` | `0xF008D114` | SPI1_BIT_LEN | `rw` | 1/2 | `verified` | 0 | — | SPI Channel 1 transfer bit-length register (sub_4001073C/sub_4001080C). |
| `+0x118` | `0xF008D118` | SPI1_RX_LO | `r` | 1/0 | `verified` | 0 | — | SPI Channel 1 64-bit RX shift data low 32 bits (sub_40010528/sub_4001073C). |
| `+0x11C` | `0xF008D11C` | SPI1_RX_HI | `r` | 1/0 | `verified` | 0 | — | SPI Channel 1 64-bit RX shift data high 32 bits (sub_40010528/sub_4001073C). |
| `+0x120` | `0xF008D120` | SPI1_CS_POL | `rw` | 1/1 | `verified` | 0 | — | SPI Channel 1 chip-select polarity bit 0 (sub_4001073C/sub_4001080C). |
| `+0x124` | `0xF008D124` | SPI1_MODE_CFG | `rw` | 1/1 | `verified` | 0 | — | SPI Channel 1 mode/clock-phase config bit 0 (sub_4001073C/sub_4001080C). |

### PWM_DRV (`0xF0090000` — 6 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0090000` | PWM_CH0_DUTY | `rw` | 1/4 | `verified` | 0 | `MMIO_PWM_CH0_DUTY` | 4-channel PWM Ch 0 duty register ((0xFF-duty)<<8 \| 1 in 0x40008AC0) |
| `+0x010` | `0xF0090010` | PWM_CH1_DUTY | `rw` | 1/4 | `verified` | 0 | — | 4-channel PWM Ch 1 duty register |
| `+0x020` | `0xF0090020` | PWM_CH2_DUTY | `rw` | 1/4 | `verified` | 0 | — | 4-channel PWM Ch 2 duty register |
| `+0x030` | `0xF0090030` | PWM_CH3_DUTY | `rw` | 1/4 | `verified` | 0 | — | 4-channel PWM Ch 3 duty register |
| `+0x080` | `0xF0090080` | PWM_ENABLE0 | `rw` | 3/4 | `verified` | 0 | `MMIO_PWM_DRV_ENABLE0` | PWM global enable/clock register 0 (\|= 1 in 0x40008AC0) |
| `+0x084` | `0xF0090084` | PWM_ENABLE1 | `rw` | 3/4 | `verified` | 0 | `MMIO_PWM_DRV_ENABLE1` | PWM global enable/clock register 1 (\|= 1 in 0x40008AC0) |

### ENC_CNT (`0xF0092000` — 5 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0092000` | ENC_CNT_CTRL | `rw` | 1/2 | `verified` | 0 | `MMIO_ENC_CNT_CTRL` | Quadrature/pulse encoder counter enable/control (0x4003E5E8) |
| `+0x004` | `0xF0092004` | ENC_CNT_CH0 | `rw` | 9/9 | `verified` | 0 | `MMIO_ENC_CNT_RESET_EN` | Pulse/encoder counter channel 0 value/compare register |
| `+0x008` | `0xF0092008` | ENC_CNT_CH1 | `rw` | 2/3 | `verified` | 0 | — | Pulse/encoder counter channel 1 value/compare register |
| `+0x00C` | `0xF009200C` | ENC_COUNT_DUAL | `r` | 1/0 | `verified` | 0 | `MMIO_ENC_CNT_DUAL` | Dual 16-bit encoder counter readback: [15:0]=ch0, [31:16]=ch1 (sub_4003E7FC). |
| `+0x010` | `0xF0092010` | ENC_RESET_CTRL | `w` | 0/1 | `verified` | 0 | — | Encoder counter reset/init register cleared at boot by sub_4000A4AC. |

### CARD_HOST (`0xF00A0000` — 17 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF00A0000` | CARD_HOST_CTRL | `rw` | 11/16 | `verified` | 0 | — | Removable flash media (xD/SD) host control register (0x00101405 in 0x40022EBC / 0x400118C0) |
| `+0x004` | `0xF00A0004` | CARD_HOST_CMD_ARG | `rw` | 15/18 | `verified` | 0 | — | Removable flash media command/arg register |
| `+0x008` | `0xF00A0008` | CARD_HOST_STAT | `rw` | 6/9 | `verified` | 0 | — | Removable flash media status/IRQ register |
| `+0x000` | `0xF00A1000` | CARD_HOST_ECC_CFG0 | `w` | 0/1 | `verified` | 0 | — | Card host auxiliary config/ECC bank reg 0 (0x4000A530) |
| `+0x004` | `0xF00A1004` | CARDHOST_R004_WO | `w` | 0/1 | `verified` | 0 | — | CARD_HOST +0x004 (4-bit WO, r=0/w=1) accessed by sub_4000A530. |
| `+0x008` | `0xF00A1008` | CARDHOST_R008_WO | `w` | 0/1 | `verified` | 0 | — | CARD_HOST +0x008 (4-bit WO, r=0/w=1) accessed by sub_4000A530. |
| `+0x00C` | `0xF00A100C` | CARDHOST_R00C_WO | `w` | 0/1 | `verified` | 0 | — | CARD_HOST +0x00c (4-bit WO, r=0/w=1) accessed by sub_4000A530. |
| `+0x000` | `0xF00A2000` | CARD_HOST_DMA_CTRL | `rw` | 4/6 | `verified` | 0 | — | Removable flash media DMA/interface control (bit 0 set in 0x40022EBC) |
| `+0x004` | `0xF00A2004` | CARD_HOST_BUF_ADDR | `rw` | 2/3 | `verified` | 0 | — | Card host secondary buffer/transfer register (0x4000A530 + 0x40021FB8) |
| `+0x008` | `0xF00A2008` | CARD_HOST_BLK_CNT | `w` | 0/2 | `verified` | 0 | — | Card host sector/block count register (0x4000A530 + 0x40017E5C) |
| `+0x00C` | `0xF00A200C` | CARD_HOST_BLK_TRIG | `w` | 0/2 | `verified` | 0 | — | Card host sector transfer trigger register (0x4000A530 + 0x40008228) |
| `+0x000` | `0xF00A3000` | CARDHOST_R000_WO | `w` | 0/1 | `verified` | 0 | — | CARD_HOST +0x000 (4-bit WO, r=0/w=1) accessed by sub_4000A530. |
| `+0x004` | `0xF00A3004` | CARDHOST_R004_WO_3004 | `w` | 0/1 | `verified` | 0 | — | CARD_HOST +0x004 (4-bit WO, r=0/w=1) accessed by sub_4000A530. |
| `+0x000` | `0xF00A8000` | CARD_HOST_DMA_SRC | `rw` | 1/4 | `verified` | 0 | `MMIO_CARD_DMA_SRC` | Card host 512B sector DMA source/port address (0xFC000010 in 0x40013394) |
| `+0x004` | `0xF00A8004` | CARD_HOST_DMA_DST | `w` | 0/4 | `verified` | 0 | `MMIO_CARD_DMA_DST` | Card host 512B sector DMA SDRAM destination address (0x40013394) |
| `+0x008` | `0xF00A8008` | CARD_HOST_DMA_LEN | `w` | 0/4 | `verified` | 0 | `MMIO_CARD_DMA_LEN` | Card host 512B sector DMA transfer byte count (0x200 in 0x40013394) |
| `+0x00C` | `0xF00A800C` | CARD_HOST_DMA_CTRL_STAT | `rw` | 2/4 | `verified` | 0 | `MMIO_CARD_DMA_CTRL` | Card host 512B sector DMA start/done register (0x0b write, poll bit 0 in 0x40013394) |

### USB_BUS (`0xF00B0000` — 8 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF00B0000` | USB_BUS_BRIDGE_CTRL | `rw` | 1/4 | `verified` | 0 | `MMIO_USB_BUS_BRIDGE_CTRL` | USB 2.0 PHY / bus bridge control (1 -> 0x41 in 0x402AB8D0) |
| `+0x004` | `0xF00B0004` | USB_BUS_RST_CTRL | `w` | 0/1 | `verified` | 0 | `MMIO_USB_BUS_RST_CTRL` | USB bus bridge reset/init register cleared at boot by sub_4000A608. |
| `+0x010` | `0xF00B0010` | USB_BUS_BRIDGE_STAT | `rw` | 1/3 | `verified` | 0 | `MMIO_USB_BUS_BRIDGE_STAT` | USB bus bridge link/status register (polled & 1 in 0x402AB8D0) |
| `+0x014` | `0xF00B0014` | USB_BUS_DMA_SYNC | `rw` | 1/2 | `verified` | 0 | `MMIO_USB_BUS_DMA_SYNC` | USB bus bridge DMA sync/handshake bit 0 toggled in sub_402ACE54 & gp_dma_usb_fifo_transfer. |
| `+0x020` | `0xF00B0020` | USB_BUS_FIFO_ACK | `w` | 0/1 | `verified` | 0 | `MMIO_USB_BUS_FIFO_ACK` | USB bus bridge FIFO transfer ack/trigger written by gp_dma_usb_fifo_transfer. |
| `+0x024` | `0xF00B0024` | USB_BUS_CFG2 | `w` | 0/1 | `verified` | 0 | `MMIO_USB_BUS_CFG2` | USB bus bridge secondary config register cleared at boot by sub_4000A608. |
| `+0x000` | `0xF00B2000` | USB_BUS_CLK_GATE | `rw` | 1/3 | `verified` | 0 | — | USB bus clock gate control (1 -> 0xb in 0x400082C4) |
| `+0x00C` | `0xF00B200C` | USB_BUS_RESET | `w` | 0/1 | `verified` | 0 | — | USB bus reset control (cleared to 0 in 0x400082C4) |

### GP_DMA (`0xF00B8000` — 15 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF00B8000` | GP_DMA_CH0_CTRL | `w` | 0/4 | `verified` | 1 | `MMIO_GP_DMA_CH0_DST` | General-Purpose DMA Ch 0 control/mode register |
| `+0x004` | `0xF00B8004` | GP_DMA_CH0_ADDR | `w` | 0/3 | `verified` | 0 | `MMIO_GP_DMA_CH0_SRC` | General-Purpose DMA Ch 0 source/target address register |
| `+0x008` | `0xF00B8008` | GP_DMA_CH0_CFG | `rw` | 2/5 | `verified` | 0 | `MMIO_GP_DMA_CH0_CFG_STAT` | General-Purpose DMA Ch 0 config/width register |
| `+0x00C` | `0xF00B800C` | GP_DMA_CH0_LEN | `w` | 0/4 | `verified` | 0 | `MMIO_GP_DMA_CH0_MODE` | General-Purpose DMA Ch 0 transfer length/FIFO target |
| `+0x010` | `0xF00B8010` | GP_DMA_CH0_TRIG | `rw` | 1/5 | `verified` | 0 | `MMIO_GP_DMA_CH0_TRIG` | General-Purpose DMA Ch 0 start/reset trigger |
| `+0x014` | `0xF00B8014` | GPDMA_R014_WO | `w` | 0/1 | `verified` | 0 | `MMIO_GP_DMA_CH0_R014` | GP_DMA +0x014 (4-bit WO, r=0/w=1) accessed by sub_4000A608. |
| `+0x020` | `0xF00B8020` | GP_DMA_CH1_CTRL | `w` | 0/4 | `verified` | 0 | `MMIO_GP_DMA_CH1_SRC` | General-Purpose DMA Ch 1 control/mode register |
| `+0x024` | `0xF00B8024` | GPDMA_R024_WO | `w` | 0/3 | `verified` | 0 | `MMIO_GP_DMA_CH1_DST` | GP_DMA +0x024 (4-bit WO, r=0/w=3) accessed by sub_4000A608, gp_dma_start_channel, sub_402E8D10. |
| `+0x028` | `0xF00B8028` | GP_DMA_CH1_CFG | `rw` | 2/5 | `verified` | 0 | `MMIO_GP_DMA_CH1_CFG_STAT` | General-Purpose DMA Ch 1 config/width register |
| `+0x02C` | `0xF00B802C` | GPDMA_R02C_WO | `w` | 0/4 | `verified` | 0 | `MMIO_GP_DMA_CH1_MODE` | GP_DMA +0x02c (4-bit WO, r=0/w=4) accessed by sub_4000A608, gp_dma_start_channel, gp_dma_usb... |
| `+0x030` | `0xF00B8030` | GP_DMA_CH1_TRIG | `rw` | 3/5 | `verified` | 0 | `MMIO_GP_DMA_CH1_TRIG` | General-Purpose DMA Ch 1 start/reset trigger |
| `+0x034` | `0xF00B8034` | GPDMA_R034_WO | `w` | 0/1 | `verified` | 0 | `MMIO_GP_DMA_CH1_R034` | GP_DMA +0x034 (4-bit WO, r=0/w=1) accessed by sub_4000A608. |
| `+0x038` | `0xF00B8038` | GPDMA_R038_WO | `w` | 0/1 | `verified` | 0 | `MMIO_GP_DMA_CH1_R038` | GP_DMA +0x038 (4-bit WO, r=0/w=1) accessed by sub_4000A608. |
| `+0x03C` | `0xF00B803C` | GPDMA_R03C_WO | `w` | 0/1 | `verified` | 0 | `MMIO_GP_DMA_CH1_R03C` | GP_DMA +0x03c (4-bit WO, r=0/w=1) accessed by sub_4000A608. |
| `+0x040` | `0xF00B8040` | GP_DMA_GLOBAL_CTRL | `w` | 0/4 | `verified` | 1 | `MMIO_GP_DMA_GLOBAL_CTRL` | General-Purpose DMA global reset/enable register |

### DMA_ISP_10 (`0xF0100000` — 71 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0100000` | DMAISP10_TG_CTRL | `rw` | 39/43 | `verified` | 1 | `MMIO_DMA_ISP10_CTRL`, `MMIO_ISP_PIPELINE_CTRL` | Master Sensor Timing Generator control: bit 12 TG_EN (0 in PTP idle 0x00700170 vs 1 in activ... |
| `+0x004` | `0xF0100004` | DMAISP10_TG_HTOTAL | `rw` | 13/14 | `verified` | 1 | `MMIO_DMA_ISP10_R004` | Dual 16-bit TG horizontal period/total ([31:16] & [15:0]; live 0x112F112F = 4400 clocks/line). |
| `+0x008` | `0xF0100008` | DMAISP10_TG_HWIN0 | `rw` | 18/10 | `verified` | 1 | `MMIO_DMA_ISP10_R008` | Horizontal readout/active window 0 ([31:16] end, [15:0] start; live 0x05401110, span 0xBD0 =... |
| `+0x00C` | `0xF010000C` | DMAISP10_R00C_RW | `rw` | 2/9 | `verified` | 1 | `MMIO_DMA_ISP10_R00C` | DMA_ISP_10 +0x00c (4-bit RW, r=2/w=9) accessed by sub_40041730, sub_40043F88, sub_4004429C. |
| `+0x010` | `0xF0100010` | DMAISP10_R010_RW | `rw` | 1/7 | `verified` | 1 | — | DMA_ISP_10 +0x010 (4-bit RW, r=1/w=7) accessed by sub_40046244, sub_40046244, sub_40046F00. |
| `+0x014` | `0xF0100014` | DMAISP10_R014_RW | `rw` | 1/7 | `verified` | 1 | — | DMA_ISP_10 +0x014 (4-bit RW, r=1/w=7) accessed by sub_40046244, sub_40046244, sub_40046F00. |
| `+0x018` | `0xF0100018` | DMAISP10_R018_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x018 (4-bit WO, r=0/w=7) accessed by sub_40046244, sub_40046F00, sub_40047298. |
| `+0x01C` | `0xF010001C` | DMAISP10_R01C_WO | `w` | 0/6 | `verified` | 0 | — | DMA_ISP_10 +0x01c (4-bit WO, r=0/w=6) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x020` | `0xF0100020` | DMAISP10_TG_VTOTAL | `rw` | 8/14 | `verified` | 1 | `MMIO_DMA_ISP10_R020` | Vertical total / frame line count (updated by 0x40046BB0; live 0x01100000). |
| `+0x024` | `0xF0100024` | DMAISP10_TG_VWIN0 | `rw` | 13/8 | `verified` | 1 | `MMIO_DMA_ISP10_R024` | Vertical readout/active window 0 (live 0x00020104; read by disp18_config_still_raw_dma 0x400... |
| `+0x028` | `0xF0100028` | DMAISP10_R028_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x028 (4-bit WO, r=0/w=7) accessed by sub_40044F1C, sub_40046F00, sub_40047298. |
| `+0x02C` | `0xF010002C` | DMAISP10_R02C_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x02c (4-bit WO, r=0/w=7) accessed by sub_40044F1C, sub_40046F00, sub_40047298. |
| `+0x030` | `0xF0100030` | DMAISP10_R030_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x030 (4-bit WO, r=0/w=5) accessed by sub_40044F1C, sub_40046F00, sub_40047298. |
| `+0x034` | `0xF0100034` | DMAISP10_R034_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x034 (4-bit WO, r=0/w=5) accessed by sub_40044F1C, sub_40046F00, sub_40047298. |
| `+0x038` | `0xF0100038` | DMAISP10_R038_WO | `w` | 0/4 | `verified` | 0 | — | DMA_ISP_10 +0x038 (4-bit WO, r=0/w=4) accessed by sub_40046F00, sub_40047298, sub_40047850. |
| `+0x03C` | `0xF010003C` | DMAISP10_R03C_RW | `rw` | 2/7 | `verified` | 1 | — | DMA_ISP_10 +0x03c (4-bit RW, r=2/w=7) accessed by sub_40044658, sub_40044658, sub_40044658. |
| `+0x040` | `0xF0100040` | DMAISP10_R040_WO | `w` | 0/6 | `verified` | 0 | — | DMA_ISP_10 +0x040 (4-bit WO, r=0/w=6) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x044` | `0xF0100044` | DMAISP10_R044_WO | `w` | 0/6 | `verified` | 0 | — | DMA_ISP_10 +0x044 (4-bit WO, r=0/w=6) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x048` | `0xF0100048` | DMAISP10_SUB_SHUTTER | `rw` | 5/11 | `verified` | 1 | `MMIO_DMA_ISP10_R048` | Electronic shutter (SUB): [15:0] shutter line count, [27:16] frame skip count (0x40044F1C). |
| `+0x04C` | `0xF010004C` | DMAISP10_R04C_RW | `rw` | 2/6 | `verified` | 1 | `MMIO_DMA_ISP10_R04C` | DMA_ISP_10 +0x04c (4-bit RW, r=2/w=6) accessed by sub_4004278C, sub_4004278C, sub_40046F00. |
| `+0x050` | `0xF0100050` | DMAISP10_R050_WO | `w` | 0/6 | `verified` | 0 | — | DMA_ISP_10 +0x050 (4-bit WO, r=0/w=6) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x054` | `0xF0100054` | DMAISP10_R054_WO | `w` | 0/6 | `verified` | 0 | — | DMA_ISP_10 +0x054 (4-bit WO, r=0/w=6) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x0D0` | `0xF01000D0` | DMAISP10_R0D0_RO | `r` | 1/0 | `verified` | 1 | — | Literal-pool mis-disassembly artifact in 0x400435CC at 0x40043648 (ldrhmi after unconditiona... |
| `+0x100` | `0xF0100100` | DMAISP10_R100_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x100 (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x104` | `0xF0100104` | DMAISP10_R104_RW | `rw` | 1/8 | `verified` | 1 | `MMIO_DMA_ISP10_R104` | DMA_ISP_10 +0x104 (4-bit RW, r=1/w=8) accessed by sub_40045884, sub_40045884, sub_40046F00. |
| `+0x108` | `0xF0100108` | DMAISP10_R108_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x108 (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x10C` | `0xF010010C` | DMAISP10_R10C_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x10c (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x110` | `0xF0100110` | DMAISP10_R110_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x110 (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x114` | `0xF0100114` | DMAISP10_R114_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x114 (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x118` | `0xF0100118` | DMAISP10_R118_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x118 (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x11C` | `0xF010011C` | DMAISP10_R11C_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x11c (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x120` | `0xF0100120` | DMAISP10_R120_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x120 (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x124` | `0xF0100124` | DMAISP10_R124_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x124 (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x128` | `0xF0100128` | DMAISP10_R128_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x128 (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x12C` | `0xF010012C` | DMAISP10_R12C_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x12c (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x130` | `0xF0100130` | DMAISP10_R130_WO | `w` | 0/7 | `verified` | 0 | — | DMA_ISP_10 +0x130 (4-bit WO, r=0/w=7) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x134` | `0xF0100134` | DMAISP10_SG_EXPGATE0 | `rw` | 3/5 | `verified` | 1 | — | SG/exposure line-gate slot 0 ([27:16]==0xFFF disabled in 0x400442F8; live 0x0FFF00FF). |
| `+0x138` | `0xF0100138` | DMAISP10_R138_RW | `rw` | 3/5 | `verified` | 1 | — | DMA_ISP_10 +0x138 (4-bit RW, r=3/w=5) accessed by sub_400442F8, sub_400442F8, sub_400442F8. |
| `+0x13C` | `0xF010013C` | DMAISP10_R13C_RW | `rw` | 3/5 | `verified` | 1 | — | DMA_ISP_10 +0x13c (4-bit RW, r=3/w=5) accessed by sub_400442F8, sub_400442F8, sub_400442F8. |
| `+0x140` | `0xF0100140` | DMAISP10_R140_RW | `rw` | 3/5 | `verified` | 1 | — | DMA_ISP_10 +0x140 (4-bit RW, r=3/w=5) accessed by sub_400442F8, sub_400442F8, sub_400442F8. |
| `+0x144` | `0xF0100144` | DMAISP10_R144_RW | `rw` | 3/5 | `verified` | 1 | — | DMA_ISP_10 +0x144 (4-bit RW, r=3/w=5) accessed by sub_400442F8, sub_400442F8, sub_400442F8. |
| `+0x148` | `0xF0100148` | DMAISP10_R148_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x148 (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x14C` | `0xF010014C` | DMAISP10_R14C_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x14c (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x150` | `0xF0100150` | DMAISP10_R150_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x150 (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x154` | `0xF0100154` | DMAISP10_SG_PULSE_MODE | `rw` | 60/40 | `verified` | 1 | `MMIO_DMA_ISP10_R154` | SG transfer pulse / 3-field readout mode control (live 0x01010000). |
| `+0x158` | `0xF0100158` | DMAISP10_R158_RW | `rw` | 9/9 | `verified` | 1 | — | DMA_ISP_10 +0x158 (4-bit RW, r=9/w=9) accessed by sub_4004429C, sub_4004429C, sub_40045884. |
| `+0x164` | `0xF0100164` | DMAISP10_R164_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x164 (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x168` | `0xF0100168` | DMAISP10_R168_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x168 (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x16C` | `0xF010016C` | DMAISP10_R16C_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x16c (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x170` | `0xF0100170` | DMAISP10_R170_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x170 (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x174` | `0xF0100174` | DMAISP10_R174_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x174 (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x178` | `0xF0100178` | DMAISP10_R178_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x178 (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x17C` | `0xF010017C` | DMAISP10_R17C_WO | `w` | 0/6 | `verified` | 0 | — | DMA_ISP_10 +0x17c (4-bit WO, r=0/w=6) accessed by sub_40046F00, sub_400471E4, sub_40047298. |
| `+0x180` | `0xF0100180` | DMAISP10_R180_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x180 (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x200` | `0xF0100200` | DMAISP10_SG_CH_MUX0 | `rw` | 2/7 | `verified` | 1 | `MMIO_DMA_ISP10_R200` | SG channel/field 3-bit mux slots [6:4,10:8,14:12,22:20,26:24,30:28] (0x400448E8/4EBC; live 0... |
| `+0x204` | `0xF0100204` | DMAISP10_SG_CH_MUX1 | `rw` | 2/7 | `verified` | 1 | `MMIO_DMA_ISP10_R204` | SG channel/field 3-bit mux slots bank 1 (0x400448E8/4EBC; live 0x000FFFFF). |
| `+0x208` | `0xF0100208` | DMAISP10_R208_WO | `w` | 0/8 | `verified` | 0 | `MMIO_DMA_ISP10_R208` | DMA_ISP_10 +0x208 (4-bit WO, r=0/w=8) accessed by sub_4004583C, sub_40046F00, sub_40047298. |
| `+0x20C` | `0xF010020C` | DMAISP10_R20C_WO | `w` | 0/8 | `verified` | 0 | `MMIO_DMA_ISP10_R20C` | DMA_ISP_10 +0x20c (4-bit WO, r=0/w=8) accessed by sub_4004583C, sub_40046F00, sub_40047298. |
| `+0x210` | `0xF0100210` | DMAISP10_R210_WO | `w` | 0/5 | `verified` | 0 | — | DMA_ISP_10 +0x210 (4-bit WO, r=0/w=5) accessed by sub_40046F00, sub_40047298, sub_400475AC. |
| `+0x500` | `0xF0100500` | DMAISP10_DISP_HV_TOTAL | `rw` | 5/3 | `verified` | 1 | — | Display/video encoder H/V timing total (disp_config_video_timing 0x402B0998; live LCD 0x0861... |
| `+0x504` | `0xF0100504` | DMAISP10_R504_WO | `w` | 0/1 | `verified` | 0 | — | DMA_ISP_10 +0x504 (4-bit WO, r=0/w=1) accessed by sub_402B0998. |
| `+0x508` | `0xF0100508` | DMAISP10_R508_WO | `w` | 0/1 | `verified` | 0 | — | DMA_ISP_10 +0x508 (4-bit WO, r=0/w=1) accessed by sub_402B0998. |
| `+0x510` | `0xF0100510` | DMAISP10_R510_WO | `w` | 0/1 | `verified` | 0 | — | DMA_ISP_10 +0x510 (4-bit WO, r=0/w=1) accessed by sub_402B0998. |
| `+0x518` | `0xF0100518` | DMAISP10_R518_WO | `w` | 0/1 | `verified` | 0 | — | DMA_ISP_10 +0x518 (4-bit WO, r=0/w=1) accessed by sub_402B0998. |
| `+0x524` | `0xF0100524` | DMAISP10_R524_WO | `w` | 0/5 | `inferred` | 0 | — | DMA_ISP_10 +0x524 (WO, r=0/w=5) found by static const-prop at 0x402b0cf4, 0x402b0d58, 0x402b... |
| `+0x550` | `0xF0100550` | DMAISP10_TG_PHASE_RO | `r` | 4/0 | `verified` | 1 | — | RO TG/frame phase counter ([9:0] debounced in 0x40044808; live 0x00010045). |
| `+0x554` | `0xF0100554` | DMAISP10_TG_FIELD_RO | `r` | 5/0 | `verified` | 1 | `MMIO_DMA_ISP10_FIELD_STATE` | RO TG field state ([26:24] extracted by 0x4004479C). |
| `+0x558` | `0xF0100558` | DMAISP10_VD_HD_CNT_RO | `r` | 5/0 | `verified` | 1 | `MMIO_DMA_ISP10_VD_LINE` | RO sensor VD line [26:16] (0x40044764) & HD pixel [11:0] (0x400448B0); 0 when TG_EN=0. |
| `+0x55C` | `0xF010055C` | DMAISP10_LCD_LINE_RO | `r` | 2/0 | `verified` | 1 | `MMIO_DMA_ISP10_LCD_VLINE` | RO active LCD scanline [25:16] (disp_read_lcd_vline 0x402BE3D0) & pixel counter (live 0x005F... |
| `+0x560` | `0xF0100560` | DMAISP10_R560_LIVE | `r` | 0/0 | `verified` | 1 | — | DMA_ISP_10 +0x560 (undocumented in static Section 1 scan; live read-only USB-PTP IRQ04 sweep... |
| `+0x564` | `0xF0100564` | DMAISP10_R564_LIVE | `r` | 0/0 | `verified` | 1 | — | DMA_ISP_10 +0x564 (undocumented in static Section 1 scan; live read-only USB-PTP IRQ04 sweep... |

### ISP_11 (`0xF0110000` — 649 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0110000` | ISP11_MASTER_CTRL | `rw` | 0/38 | `verified` | 0 | `MMIO_ISP11_CAPTURE_STROBE`, `MMIO_ISP11_R000` | Master ISP_11 control/reset strobe (pulsed 0->1 by isp11_load_sram_lut 0x402D0B7C and scaler... |
| `+0x004` | `0xF0110004` | ISP11_STATUS_MODE | `rw` | 1/2 | `verified` | 1 | — | Pipeline input format/status (0x40044588; live 0xF1000000). |
| `+0x008` | `0xF0110008` | ISP11_R008_RW | `rw` | 4/6 | `verified` | 1 | `MMIO_ISP11_R008` | ISP_11 +0x008 (4-bit RW, r=4/w=6) accessed by sub_40009104, sub_40009104, sub_40009104. |
| `+0x00C` | `0xF011000C` | ISP11_R00C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x00c (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402CE2CC. |
| `+0x010` | `0xF0110010` | ISP11_R010_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x010 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402CE2CC. |
| `+0x014` | `0xF0110014` | ISP11_R014_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x014 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402CE2CC. |
| `+0x018` | `0xF0110018` | ISP11_R018_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x018 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402CE2CC. |
| `+0x01C` | `0xF011001C` | ISP11_R01C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x01c (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402CE2CC. |
| `+0x020` | `0xF0110020` | ISP11_R020_WO | `w` | 0/5 | `verified` | 0 | — | ISP_11 +0x020 (4-bit WO, r=0/w=5) accessed by sub_4000A710, sub_402CE2CC, sub_402D2D68. |
| `+0x024` | `0xF0110024` | ISP11_R024_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x024 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402CFC58. |
| `+0x02C` | `0xF011002C` | ISP11_R02C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x02c (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_40045F5C. |
| `+0x030` | `0xF0110030` | ISP11_LENS_LUT_A_00 | `w` | 0/1 | `verified` | 0 | — | Base word of 64-word Lens Shading/Chromatic Table A (+0x030..+0x12C, returned by 0x40045FC0 ... |
| `+0x034` | `0xF0110034` | ISP11_R034_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x034 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x038` | `0xF0110038` | ISP11_R038_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x038 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x03C` | `0xF011003C` | ISP11_R03C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x03c (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x040` | `0xF0110040` | ISP11_R040_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x040 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x044` | `0xF0110044` | ISP11_R044_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x044 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x048` | `0xF0110048` | ISP11_R048_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x048 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x04C` | `0xF011004C` | ISP11_R04C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x04c (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x050` | `0xF0110050` | ISP11_R050_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x050 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x054` | `0xF0110054` | ISP11_R054_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x054 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x058` | `0xF0110058` | ISP11_R058_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x058 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x05C` | `0xF011005C` | ISP11_R05C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x05c (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x060` | `0xF0110060` | ISP11_R060_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x060 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x064` | `0xF0110064` | ISP11_R064_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x064 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x068` | `0xF0110068` | ISP11_R068_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x068 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x06C` | `0xF011006C` | ISP11_R06C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x06c (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x070` | `0xF0110070` | ISP11_R070_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x070 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x074` | `0xF0110074` | ISP11_R074_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x074 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x078` | `0xF0110078` | ISP11_R078_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x078 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x07C` | `0xF011007C` | ISP11_R07C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x07c (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x080` | `0xF0110080` | ISP11_R080_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x080 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x084` | `0xF0110084` | ISP11_R084_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x084 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x088` | `0xF0110088` | ISP11_R088_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x088 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x08C` | `0xF011008C` | ISP11_R08C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x08c (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x090` | `0xF0110090` | ISP11_R090_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x090 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x094` | `0xF0110094` | ISP11_R094_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x094 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x098` | `0xF0110098` | ISP11_R098_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x098 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x09C` | `0xF011009C` | ISP11_R09C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x09c (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0A0` | `0xF01100A0` | ISP11_R0A0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0a0 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0A4` | `0xF01100A4` | ISP11_R0A4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0a4 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0A8` | `0xF01100A8` | ISP11_R0A8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0a8 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0AC` | `0xF01100AC` | ISP11_R0AC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0ac (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0B0` | `0xF01100B0` | ISP11_R0B0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0b0 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0B4` | `0xF01100B4` | ISP11_R0B4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0b4 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0B8` | `0xF01100B8` | ISP11_R0B8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0b8 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0BC` | `0xF01100BC` | ISP11_R0BC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0bc (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0C0` | `0xF01100C0` | ISP11_R0C0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0c0 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0C4` | `0xF01100C4` | ISP11_R0C4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0c4 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0C8` | `0xF01100C8` | ISP11_R0C8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0c8 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0CC` | `0xF01100CC` | ISP11_R0CC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0cc (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0D0` | `0xF01100D0` | ISP11_R0D0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0d0 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0D4` | `0xF01100D4` | ISP11_R0D4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0d4 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0D8` | `0xF01100D8` | ISP11_R0D8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0d8 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0DC` | `0xF01100DC` | ISP11_R0DC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0dc (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0E0` | `0xF01100E0` | ISP11_R0E0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0e0 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0E4` | `0xF01100E4` | ISP11_R0E4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0e4 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0E8` | `0xF01100E8` | ISP11_R0E8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0e8 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0EC` | `0xF01100EC` | ISP11_R0EC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0ec (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0F0` | `0xF01100F0` | ISP11_R0F0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0f0 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0F4` | `0xF01100F4` | ISP11_R0F4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0f4 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0F8` | `0xF01100F8` | ISP11_R0F8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0f8 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x0FC` | `0xF01100FC` | ISP11_R0FC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x0fc (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x100` | `0xF0110100` | ISP11_R100_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x100 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x104` | `0xF0110104` | ISP11_R104_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x104 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x108` | `0xF0110108` | ISP11_R108_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x108 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x10C` | `0xF011010C` | ISP11_R10C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x10c (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x110` | `0xF0110110` | ISP11_R110_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x110 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x114` | `0xF0110114` | ISP11_R114_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x114 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x118` | `0xF0110118` | ISP11_R118_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x118 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x11C` | `0xF011011C` | ISP11_R11C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x11c (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x120` | `0xF0110120` | ISP11_R120_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x120 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x124` | `0xF0110124` | ISP11_R124_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x124 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x128` | `0xF0110128` | ISP11_R128_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x128 (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x12C` | `0xF011012C` | ISP11_R12C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x12c (4-bit WO, r=0/w=1) accessed by sub_4000A710. |
| `+0x130` | `0xF0110130` | ISP11_R130_WO | `w` | 0/4 | `verified` | 0 | — | ISP_11 +0x130 (4-bit WO, r=0/w=4) accessed by sub_4000A710, sub_402D435C, sub_402D435C. |
| `+0x134` | `0xF0110134` | ISP11_R134_WO | `w` | 0/4 | `verified` | 0 | — | ISP_11 +0x134 (4-bit WO, r=0/w=4) accessed by sub_4000A710, sub_402D435C, sub_402D435C. |
| `+0x138` | `0xF0110138` | ISP11_R138_WO | `w` | 0/4 | `verified` | 0 | — | ISP_11 +0x138 (4-bit WO, r=0/w=4) accessed by sub_4000A710, sub_402D435C, sub_402D435C. |
| `+0x13C` | `0xF011013C` | ISP11_R13C_WO | `w` | 0/4 | `verified` | 0 | — | ISP_11 +0x13c (4-bit WO, r=0/w=4) accessed by sub_4000A710, sub_402D435C, sub_402D435C. |
| `+0x140` | `0xF0110140` | ISP11_R140_WO | `w` | 0/6 | `verified` | 0 | `MMIO_ISP11_R140` | ISP_11 +0x140 (4-bit WO, r=0/w=6) accessed by sub_4000A710, sub_402D2D68, sub_402D435C. |
| `+0x144` | `0xF0110144` | ISP11_R144_RW | `rw` | 1/4 | `verified` | 1 | `MMIO_ISP11_R144` | ISP_11 +0x144 (4-bit RW, r=1/w=4) accessed by sub_4000A710, sub_40045AE4, sub_40045AE4. |
| `+0x148` | `0xF0110148` | ISP11_WB_GAIN_RG | `rw` | 5/4 | `verified` | 1 | `MMIO_ISP11_R148` | Q9 (0x200=1.0x) Red/Gr white-balance gains (isp11_set_wb_gains_q9 0x402D0E44; live 0x02000200). |
| `+0x14C` | `0xF011014C` | ISP11_WB_GAIN_GB | `rw` | 5/4 | `verified` | 1 | `MMIO_ISP11_R14C` | Q9 (0x200=1.0x) Gb/Blue white-balance gains (isp11_set_wb_gains_q9 0x402D0E44; live 0x020002... |
| `+0x150` | `0xF0110150` | ISP11_R150_RW | `rw` | 2/12 | `verified` | 1 | `MMIO_ISP11_R150` | ISP_11 +0x150 (4-bit RW, r=2/w=12) accessed by sub_4000A710, sub_40042C78, sub_40042C9C. |
| `+0x154` | `0xF0110154` | ISP11_R154_RW | `rw` | 1/4 | `verified` | 1 | `MMIO_ISP11_R154` | ISP_11 +0x154 (4-bit RW, r=1/w=4) accessed by sub_4000A710, sub_40045AE4, sub_40045AE4. |
| `+0x158` | `0xF0110158` | ISP11_CLIP_MAX_12B | `rw` | 1/4 | `verified` | 1 | `MMIO_ISP11_R158` | 12-bit saturation/clip ceiling (saved/bypassed by 0x40045AE4; live 0x00000FFF). |
| `+0x15C` | `0xF011015C` | ISP11_R15C_RW | `rw` | 1/4 | `verified` | 1 | `MMIO_ISP11_R15C` | ISP_11 +0x15c (4-bit RW, r=1/w=4) accessed by sub_4000A710, sub_40045AE4, sub_40045AE4. |
| `+0x160` | `0xF0110160` | ISP11_R160_RW | `rw` | 1/8 | `verified` | 1 | `MMIO_ISP11_R160` | ISP_11 +0x160 (4-bit RW, r=1/w=8) accessed by sub_4000A710, sub_40045AE4, sub_40045AE4. |
| `+0x164` | `0xF0110164` | ISP11_R164_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x164 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402D11C4. |
| `+0x168` | `0xF0110168` | ISP11_R168_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x168 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402D11C4. |
| `+0x16C` | `0xF011016C` | ISP11_R16C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x16c (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402D11C4. |
| `+0x170` | `0xF0110170` | ISP11_R170_RW | `rw` | 1/2 | `verified` | 1 | — | ISP_11 +0x170 (4-bit RW, r=1/w=2) accessed by sub_4000A710, sub_402D11C4, sub_402D1328. |
| `+0x174` | `0xF0110174` | ISP11_R174_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x174 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402D11C4. |
| `+0x178` | `0xF0110178` | ISP11_R178_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x178 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402D11C4. |
| `+0x17C` | `0xF011017C` | ISP11_R17C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x17c (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402D11C4. |
| `+0x180` | `0xF0110180` | ISP11_R180_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x180 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402D11C4. |
| `+0x184` | `0xF0110184` | ISP11_R184_RW | `rw` | 2/2 | `verified` | 1 | — | ISP_11 +0x184 (4-bit RW, r=2/w=2) accessed by sub_4000A710, sub_402D11C4, sub_402D1328. |
| `+0x188` | `0xF0110188` | ISP11_R188_RW | `rw` | 2/2 | `verified` | 1 | — | ISP_11 +0x188 (4-bit RW, r=2/w=2) accessed by sub_4000A710, sub_402D11C4, sub_402D1328. |
| `+0x18C` | `0xF011018C` | ISP11_R18C_RW | `rw` | 2/2 | `verified` | 1 | — | ISP_11 +0x18c (4-bit RW, r=2/w=2) accessed by sub_4000A710, sub_402D11C4, sub_402D1328. |
| `+0x190` | `0xF0110190` | ISP11_R190_RW | `rw` | 1/2 | `verified` | 1 | — | ISP_11 +0x190 (4-bit RW, r=1/w=2) accessed by sub_4000A710, sub_402D11C4, sub_402D1328. |
| `+0x194` | `0xF0110194` | ISP11_R194_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x194 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402D11C4. |
| `+0x198` | `0xF0110198` | ISP11_R198_WO | `w` | 0/2 | `verified` | 0 | — | ISP_11 +0x198 (4-bit WO, r=0/w=2) accessed by sub_4000A710, sub_402D11C4. |
| `+0x19C` | `0xF011019C` | ISP11_R19C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x19c (4-bit WO, r=0/w=1) accessed by sub_402D11C4. |
| `+0x1A0` | `0xF01101A0` | ISP11_R1A0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x1a0 (4-bit WO, r=0/w=1) accessed by sub_402D11C4. |
| `+0x1A4` | `0xF01101A4` | ISP11_R1A4_RW | `rw` | 2/1 | `verified` | 1 | — | ISP_11 +0x1a4 (4-bit RW, r=2/w=1) accessed by sub_402D11C4, sub_402D1328, sub_402D1328. |
| `+0x1A8` | `0xF01101A8` | ISP11_R1A8_RW | `rw` | 2/1 | `verified` | 1 | — | ISP_11 +0x1a8 (4-bit RW, r=2/w=1) accessed by sub_402D11C4, sub_402D1328, sub_402D1328. |
| `+0x1AC` | `0xF01101AC` | ISP11_R1AC_RW | `rw` | 2/1 | `verified` | 1 | — | ISP_11 +0x1ac (4-bit RW, r=2/w=1) accessed by sub_402D11C4, sub_402D1328, sub_402D1328. |
| `+0x1B0` | `0xF01101B0` | ISP11_R1B0_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_11 +0x1b0 (4-bit RW, r=1/w=1) accessed by sub_402D11C4, sub_402D1328. |
| `+0x1B4` | `0xF01101B4` | ISP11_R1B4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x1b4 (4-bit WO, r=0/w=1) accessed by sub_402D11C4. |
| `+0x1B8` | `0xF01101B8` | ISP11_R1B8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x1b8 (4-bit WO, r=0/w=1) accessed by sub_402D11C4. |
| `+0x1BC` | `0xF01101BC` | ISP11_R1BC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x1bc (4-bit WO, r=0/w=1) accessed by sub_402D11C4. |
| `+0x1C0` | `0xF01101C0` | ISP11_R1C0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x1c0 (4-bit WO, r=0/w=1) accessed by sub_402D11C4. |
| `+0x1C4` | `0xF01101C4` | ISP11_R1C4_RW | `rw` | 2/1 | `verified` | 1 | — | ISP_11 +0x1c4 (4-bit RW, r=2/w=1) accessed by sub_402D11C4, sub_402D1328, sub_402D1328. |
| `+0x1C8` | `0xF01101C8` | ISP11_R1C8_RW | `rw` | 2/1 | `verified` | 1 | — | ISP_11 +0x1c8 (4-bit RW, r=2/w=1) accessed by sub_402D11C4, sub_402D1328, sub_402D1328. |
| `+0x1CC` | `0xF01101CC` | ISP11_R1CC_RW | `rw` | 2/1 | `verified` | 1 | — | ISP_11 +0x1cc (4-bit RW, r=2/w=1) accessed by sub_402D11C4, sub_402D1328, sub_402D1328. |
| `+0x1D0` | `0xF01101D0` | ISP11_R1D0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x1d0 (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x1D4` | `0xF01101D4` | ISP11_R1D4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x1d4 (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x1D8` | `0xF01101D8` | ISP11_R1D8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x1d8 (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x1DC` | `0xF01101DC` | ISP11_R1DC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x1dc (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x200` | `0xF0110200` | ISP11_R200_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x200 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000b0bc; u... |
| `+0x204` | `0xF0110204` | ISP11_R204_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x204 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000b0c8; u... |
| `+0x208` | `0xF0110208` | ISP11_R208_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R208` | ISP_11 +0x208 (4-bit WO, r=0/w=2) accessed by sub_4004284C, sub_4004284C. |
| `+0x20C` | `0xF011020C` | ISP11_R20C_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R20C` | ISP_11 +0x20c (4-bit WO, r=0/w=2) accessed by sub_4004284C, sub_4004284C. |
| `+0x210` | `0xF0110210` | ISP11_R210_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R210` | ISP_11 +0x210 (4-bit WO, r=0/w=2) accessed by sub_4004284C, sub_4004284C. |
| `+0x214` | `0xF0110214` | ISP11_R214_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x214 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000b0f8; u... |
| `+0x218` | `0xF0110218` | ISP11_R218_WO | `w` | 0/12 | `verified` | 0 | `MMIO_ISP11_R218` | ISP_11 +0x218 (4-bit WO, r=0/w=12) accessed by sub_40042C78, sub_40042C9C, sub_40042C9C. |
| `+0x21C` | `0xF011021C` | ISP11_DPC_BYPASS_GATE | `rw` | 4/3 | `verified` | 1 | `MMIO_ISP11_R21C` | Defect/bypass gate (0x40045AE4, 0x40046588, 0x402CFAB4; live 0x00000008). |
| `+0x220` | `0xF0110220` | ISP11_R220_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x220 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x224` | `0xF0110224` | ISP11_R224_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x224 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x228` | `0xF0110228` | ISP11_R228_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x228 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x230` | `0xF0110230` | ISP11_R230_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x230 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x234` | `0xF0110234` | ISP11_R234_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x234 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x238` | `0xF0110238` | ISP11_R238_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x238 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x23C` | `0xF011023C` | ISP11_R23C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x23c (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x240` | `0xF0110240` | ISP11_R240_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x240 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x244` | `0xF0110244` | ISP11_R244_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x244 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x248` | `0xF0110248` | ISP11_R248_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x248 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x24C` | `0xF011024C` | ISP11_R24C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x24c (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x250` | `0xF0110250` | ISP11_R250_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x250 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x254` | `0xF0110254` | ISP11_R254_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x254 (4-bit WO, r=0/w=1) accessed by sub_402CEFA8. |
| `+0x258` | `0xF0110258` | ISP11_R258_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x258 (4-bit WO, r=0/w=1) accessed by sub_402CEFA8. |
| `+0x25C` | `0xF011025C` | ISP11_R25C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x25c (4-bit WO, r=0/w=1) accessed by sub_402CEFA8. |
| `+0x260` | `0xF0110260` | ISP11_R260_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x260 (4-bit WO, r=0/w=1) accessed by sub_402CEFA8. |
| `+0x264` | `0xF0110264` | ISP11_R264_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x264 (4-bit WO, r=0/w=1) accessed by sub_402CF01C. |
| `+0x268` | `0xF0110268` | ISP11_R268_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x268 (4-bit WO, r=0/w=1) accessed by sub_402CF01C. |
| `+0x26C` | `0xF011026C` | ISP11_R26C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x26c (4-bit WO, r=0/w=1) accessed by sub_402CF01C. |
| `+0x270` | `0xF0110270` | ISP11_R270_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x270 (4-bit WO, r=0/w=1) accessed by sub_402CF01C. |
| `+0x274` | `0xF0110274` | ISP11_R274_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x274 (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x27C` | `0xF011027C` | ISP11_R27C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x27c (4-bit WO, r=0/w=1) accessed by sub_402CF090. |
| `+0x280` | `0xF0110280` | ISP11_R280_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x280 (4-bit WO, r=0/w=1) accessed by sub_402CF0C8. |
| `+0x284` | `0xF0110284` | ISP11_R284_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x284 (4-bit WO, r=0/w=1) accessed by sub_402CF0C8. |
| `+0x288` | `0xF0110288` | ISP11_R288_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x288 (4-bit WO, r=0/w=1) accessed by sub_402CF0C8. |
| `+0x28C` | `0xF011028C` | ISP11_R28C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x28c (4-bit WO, r=0/w=1) accessed by sub_402CF0C8. |
| `+0x290` | `0xF0110290` | ISP11_R290_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x290 (4-bit WO, r=0/w=1) accessed by sub_402CF0C8. |
| `+0x294` | `0xF0110294` | ISP11_R294_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x294 (4-bit WO, r=0/w=1) accessed by sub_402CF0C8. |
| `+0x298` | `0xF0110298` | ISP11_R298_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x298 (4-bit WO, r=0/w=1) accessed by sub_402CF2E4. |
| `+0x29C` | `0xF011029C` | ISP11_R29C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x29c (4-bit WO, r=0/w=1) accessed by sub_402CF2E4. |
| `+0x2A0` | `0xF01102A0` | ISP11_R2A0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2a0 (4-bit WO, r=0/w=1) accessed by sub_402CF2E4. |
| `+0x2A4` | `0xF01102A4` | ISP11_R2A4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2a4 (4-bit WO, r=0/w=1) accessed by sub_402CF2E4. |
| `+0x2A8` | `0xF01102A8` | ISP11_R2A8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2a8 (4-bit WO, r=0/w=1) accessed by sub_402CF2E4. |
| `+0x2AC` | `0xF01102AC` | ISP11_R2AC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2ac (4-bit WO, r=0/w=1) accessed by sub_402CF388. |
| `+0x2B0` | `0xF01102B0` | ISP11_R2B0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2b0 (4-bit WO, r=0/w=1) accessed by sub_402CF3A8. |
| `+0x2B4` | `0xF01102B4` | ISP11_R2B4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2b4 (4-bit WO, r=0/w=1) accessed by sub_402CF3BC. |
| `+0x2B8` | `0xF01102B8` | ISP11_R2B8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2b8 (4-bit WO, r=0/w=1) accessed by sub_402CEF20. |
| `+0x2BC` | `0xF01102BC` | ISP11_R2BC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2bc (4-bit WO, r=0/w=1) accessed by sub_402CEF20. |
| `+0x2C0` | `0xF01102C0` | ISP11_R2C0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2c0 (4-bit WO, r=0/w=1) accessed by sub_402CEF20. |
| `+0x2C4` | `0xF01102C4` | ISP11_R2C4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2c4 (4-bit WO, r=0/w=1) accessed by sub_402CEE1C. |
| `+0x2C8` | `0xF01102C8` | ISP11_R2C8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2c8 (4-bit WO, r=0/w=1) accessed by sub_402CEE1C. |
| `+0x2CC` | `0xF01102CC` | ISP11_R2CC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2cc (4-bit WO, r=0/w=1) accessed by sub_402CEE1C. |
| `+0x2D0` | `0xF01102D0` | ISP11_R2D0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2d0 (4-bit WO, r=0/w=1) accessed by sub_402CEE1C. |
| `+0x2D4` | `0xF01102D4` | ISP11_R2D4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2d4 (4-bit WO, r=0/w=1) accessed by sub_402CEE1C. |
| `+0x2D8` | `0xF01102D8` | ISP11_R2D8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2d8 (4-bit WO, r=0/w=1) accessed by sub_402CEE1C. |
| `+0x2DC` | `0xF01102DC` | ISP11_R2DC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2dc (4-bit WO, r=0/w=1) accessed by sub_402CEE1C. |
| `+0x2E0` | `0xF01102E0` | ISP11_R2E0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2e0 (4-bit WO, r=0/w=1) accessed by sub_402CEE1C. |
| `+0x2E4` | `0xF01102E4` | ISP11_R2E4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2e4 (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x2F0` | `0xF01102F0` | ISP11_R2F0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2f0 (4-bit WO, r=0/w=1) accessed by sub_402CEE1C. |
| `+0x2F4` | `0xF01102F4` | ISP11_R2F4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x2f4 (4-bit WO, r=0/w=1) accessed by sub_402CEE1C. |
| `+0x2F8` | `0xF01102F8` | ISP11_R2F8_WO | `w` | 0/1 | `verified` | 0 | `MMIO_ISP11_R2F8` | ISP_11 +0x2f8 (4-bit WO, r=0/w=1) accessed by sub_4004284C. |
| `+0x2FC` | `0xF01102FC` | ISP11_R2FC_WO | `w` | 0/1 | `verified` | 0 | `MMIO_ISP11_R2FC` | ISP_11 +0x2fc (4-bit WO, r=0/w=1) accessed by sub_4004284C. |
| `+0x300` | `0xF0110300` | ISP11_R300_WO | `rw` | 0/4 | `verified` | 0 | `MMIO_ISP11_R300` | SRAM LUT window enable (1 maps 0xF300_0000 tone LUT & 0xF310_0000 chroma LUT into CPU space ... |
| `+0x304` | `0xF0110304` | ISP11_R304_WO | `w` | 0/4 | `verified` | 0 | `MMIO_ISP11_R304` | ISP_11 +0x304 (4-bit WO, r=0/w=4) accessed by sub_40009DC4, sub_40009DC4, sub_402D0CC4. |
| `+0x308` | `0xF0110308` | ISP11_R308_WO | `w` | 0/1 | `verified` | 0 | `MMIO_ISP11_R308` | ISP_11 +0x308 (4-bit WO, r=0/w=1) accessed by sub_402CF6A8. |
| `+0x30C` | `0xF011030C` | ISP11_R30C_WO | `w` | 0/1 | `verified` | 0 | `MMIO_ISP11_R30C` | ISP_11 +0x30c (4-bit WO, r=0/w=1) accessed by sub_402CF6A8. |
| `+0x310` | `0xF0110310` | ISP11_R310_WO | `rw` | 0/2 | `verified` | 0 | `MMIO_ISP11_R310` | SRAM LUT bank select written alongside 0xF0110300=1 in 0x402D0B7C / 0x402D0CC4. |
| `+0x314` | `0xF0110314` | ISP11_R314_RO | `r` | 2/0 | `verified` | 1 | — | ISP_11 +0x314 (4-bit RO, r=2/w=0) accessed by sub_40009DC4, sub_402D0CC4. |
| `+0x318` | `0xF0110318` | ISP11_R318_WO | `w` | 0/1 | `verified` | 0 | `MMIO_ISP11_R318` | ISP_11 +0x318 (4-bit WO, r=0/w=1) accessed by sub_402CF6A8. |
| `+0x31C` | `0xF011031C` | ISP11_R31C_WO | `w` | 0/1 | `verified` | 0 | `MMIO_ISP11_R31C` | ISP_11 +0x31c (4-bit WO, r=0/w=1) accessed by sub_402CF6A8. |
| `+0x320` | `0xF0110320` | ISP11_R320_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x320 (4-bit WO, r=0/w=1) accessed by sub_402CEDF0. |
| `+0x324` | `0xF0110324` | ISP11_R324_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x324 (4-bit WO, r=0/w=1) accessed by sub_402CF3D0. |
| `+0x328` | `0xF0110328` | ISP11_R328_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x328 (4-bit WO, r=0/w=1) accessed by sub_402CF3D0. |
| `+0x32C` | `0xF011032C` | ISP11_R32C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x32c (4-bit WO, r=0/w=1) accessed by sub_402CF3D0. |
| `+0x330` | `0xF0110330` | ISP11_R330_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x330 (4-bit WO, r=0/w=1) accessed by sub_402CF42C. |
| `+0x334` | `0xF0110334` | ISP11_R334_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x334 (4-bit WO, r=0/w=1) accessed by sub_402CF42C. |
| `+0x338` | `0xF0110338` | ISP11_R338_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x338 (4-bit WO, r=0/w=1) accessed by sub_402CF42C. |
| `+0x33C` | `0xF011033C` | ISP11_R33C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x33c (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x340` | `0xF0110340` | ISP11_R340_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x340 (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x344` | `0xF0110344` | ISP11_R344_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x344 (4-bit WO, r=0/w=1) accessed by sub_402CECD8. |
| `+0x348` | `0xF0110348` | ISP11_R348_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x348 (4-bit WO, r=0/w=1) accessed by sub_402CECD8. |
| `+0x34C` | `0xF011034C` | ISP11_R34C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x34c (4-bit WO, r=0/w=1) accessed by sub_402CECD8. |
| `+0x350` | `0xF0110350` | ISP11_R350_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x350 (4-bit WO, r=0/w=1) accessed by sub_402CECD8. |
| `+0x354` | `0xF0110354` | ISP11_R354_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x354 (4-bit WO, r=0/w=1) accessed by sub_402CECD8. |
| `+0x358` | `0xF0110358` | ISP11_R358_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x358 (4-bit WO, r=0/w=1) accessed by sub_402CECD8. |
| `+0x35C` | `0xF011035C` | ISP11_R35C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x35c (4-bit WO, r=0/w=1) accessed by sub_402CF488. |
| `+0x360` | `0xF0110360` | ISP11_R360_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x360 (4-bit WO, r=0/w=1) accessed by sub_402CF49C. |
| `+0x364` | `0xF0110364` | ISP11_R364_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x364 (4-bit WO, r=0/w=1) accessed by sub_402CF4B0. |
| `+0x368` | `0xF0110368` | ISP11_R368_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x368 (4-bit WO, r=0/w=1) accessed by sub_402CF4B0. |
| `+0x36C` | `0xF011036C` | ISP11_R36C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x36c (4-bit WO, r=0/w=1) accessed by sub_402CF4B0. |
| `+0x370` | `0xF0110370` | ISP11_R370_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x370 (4-bit WO, r=0/w=1) accessed by sub_402CF4B0. |
| `+0x374` | `0xF0110374` | ISP11_R374_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x374 (4-bit WO, r=0/w=1) accessed by sub_402CF4B0. |
| `+0x378` | `0xF0110378` | ISP11_R378_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x378 (4-bit WO, r=0/w=1) accessed by sub_402CF4B0. |
| `+0x37C` | `0xF011037C` | ISP11_R37C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x37c (4-bit WO, r=0/w=1) accessed by sub_402CF4B0. |
| `+0x380` | `0xF0110380` | ISP11_R380_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x380 (4-bit WO, r=0/w=1) accessed by sub_402CF4B0. |
| `+0x384` | `0xF0110384` | ISP11_R384_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x384 (4-bit WO, r=0/w=1) accessed by sub_402CF584. |
| `+0x388` | `0xF0110388` | ISP11_R388_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x388 (4-bit WO, r=0/w=1) accessed by sub_402CF598. |
| `+0x38C` | `0xF011038C` | ISP11_R38C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x38c (4-bit WO, r=0/w=1) accessed by sub_402CF5C4. |
| `+0x390` | `0xF0110390` | ISP11_R390_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x390 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x394` | `0xF0110394` | ISP11_R394_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x394 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x398` | `0xF0110398` | ISP11_R398_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x398 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x39C` | `0xF011039C` | ISP11_R39C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x39c (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x3A0` | `0xF01103A0` | ISP11_R3A0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x3a0 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x3A4` | `0xF01103A4` | ISP11_R3A4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x3a4 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x3B0` | `0xF01103B0` | ISP11_R3B0_RO | `r` | 1/0 | `verified` | 1 | `MMIO_ISP11_R3B0` | ISP_11 +0x3b0 (4-bit RO, r=1/w=0) accessed by sub_40046588. |
| `+0x3B4` | `0xF01103B4` | ISP11_R3B4_WO | `w` | 0/1 | `verified` | 0 | `MMIO_ISP11_R3B4` | ISP_11 +0x3b4 (4-bit WO, r=0/w=1) accessed by sub_402CB2FC. |
| `+0x3B8` | `0xF01103B8` | ISP11_R3B8_WO | `w` | 0/1 | `verified` | 0 | `MMIO_ISP11_R3B8` | ISP_11 +0x3b8 (4-bit WO, r=0/w=1) accessed by sub_402CB324. |
| `+0x3BC` | `0xF01103BC` | ISP11_R3BC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x3bc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000b59c; u... |
| `+0x3C0` | `0xF01103C0` | ISP11_R3C0_RW | `rw` | 11/32 | `verified` | 1 | `MMIO_ISP11_R3C0` | ISP_11 +0x3c0 (4-bit RW, r=11/w=32) accessed by sub_402BF670, sub_402BF670, sub_402BF670. |
| `+0x3C4` | `0xF01103C4` | ISP11_R3C4_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R3C4` | ISP_11 +0x3c4 (4-bit WO, r=0/w=2) accessed by sub_402CFAC8, sub_402E6184. |
| `+0x3C8` | `0xF01103C8` | ISP11_R3C8_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R3C8` | ISP_11 +0x3c8 (4-bit WO, r=0/w=2) accessed by sub_402CFAC8, sub_402E6184. |
| `+0x3CC` | `0xF01103CC` | ISP11_R3CC_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R3CC` | ISP_11 +0x3cc (4-bit WO, r=0/w=2) accessed by sub_402CFAC8, sub_402E6184. |
| `+0x3D0` | `0xF01103D0` | ISP11_R3D0_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R3D0` | ISP_11 +0x3d0 (4-bit WO, r=0/w=2) accessed by sub_402CFAC8, sub_402E6184. |
| `+0x3D4` | `0xF01103D4` | ISP11_R3D4_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R3D4` | ISP_11 +0x3d4 (4-bit WO, r=0/w=2) accessed by sub_402CFAC8, sub_402E6184. |
| `+0x3D8` | `0xF01103D8` | ISP11_R3D8_RW | `rw` | 4/2 | `verified` | 1 | `MMIO_ISP11_R3D8` | ISP_11 +0x3d8 (4-bit RW, r=4/w=2) accessed by sub_402CFAC8, sub_402D19BC, sub_402D19BC. |
| `+0x3DC` | `0xF01103DC` | ISP11_R3DC_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R3DC` | ISP_11 +0x3dc (4-bit WO, r=0/w=2) accessed by sub_402CFAC8, sub_402E6184. |
| `+0x3E0` | `0xF01103E0` | ISP11_R3E0_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R3E0` | ISP_11 +0x3e0 (4-bit WO, r=0/w=2) accessed by sub_402CFAC8, sub_402E6184. |
| `+0x3E4` | `0xF01103E4` | ISP11_R3E4_RW | `rw` | 2/2 | `verified` | 1 | `MMIO_ISP11_R3E4` | ISP_11 +0x3e4 (4-bit RW, r=2/w=2) accessed by sub_40046588, sub_40046588, sub_402CFAC8. |
| `+0x3E8` | `0xF01103E8` | ISP11_R3E8_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R3E8` | ISP_11 +0x3e8 (4-bit WO, r=0/w=2) accessed by sub_402CFAC8, sub_402E6184. |
| `+0x3EC` | `0xF01103EC` | ISP11_R3EC_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R3EC` | ISP_11 +0x3ec (4-bit WO, r=0/w=2) accessed by sub_402CFAC8, sub_402E6184. |
| `+0x3F0` | `0xF01103F0` | ISP11_R3F0_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R3F0` | ISP_11 +0x3f0 (4-bit WO, r=0/w=2) accessed by sub_402CFAC8, sub_402E6184. |
| `+0x3F4` | `0xF01103F4` | ISP11_R3F4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x3f4 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x3F8` | `0xF01103F8` | ISP11_R3F8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x3f8 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x3FC` | `0xF01103FC` | ISP11_R3FC_LIVE | `r` | 0/0 | `verified` | 1 | — | ISP_11 +0x3fc (undocumented in static Section 1 scan; live read-only USB-PTP IRQ04 sweep ret... |
| `+0x400` | `0xF0110400` | ISP11_SCALER_CTRL | `rw` | 1/4 | `verified` | 3 | `MMIO_ISP11_SCALER_CTRL` | Display scaler enable/reset (0x402E3C2C). |
| `+0x404` | `0xF0110404` | ISP11_SCALER_IN_SIZE | `rw` | 2/7 | `verified` | 1 | `MMIO_ISP11_SCALER_IN_SIZE` | 2D Scaler input frame dimensions ([31:16] height, [15:0] width; live 0x01E002D0 = 720x480). |
| `+0x408` | `0xF0110408` | ISP11_SCALER_OUT_SIZE | `rw` | 2/8 | `verified` | 1 | `MMIO_ISP11_SCALER_OUT_SIZE` | 2D Scaler output scale/subsample dimensions (live 0x00020002). |
| `+0x40C` | `0xF011040C` | ISP11_R40C_RW | `rw` | 2/11 | `verified` | 1 | `MMIO_ISP11_R40C` | ISP_11 +0x40c (4-bit RW, r=2/w=11) accessed by sub_400D0524, sub_400D0524, sub_40164F80. |
| `+0x410` | `0xF0110410` | ISP11_R410_RW | `rw` | 4/7 | `verified` | 1 | `MMIO_ISP11_SCALER_RATIO_IN` | ISP_11 +0x410 (4-bit RW, r=4/w=7) accessed by sub_402D1944, sub_402D1944, sub_402D1C5C. |
| `+0x414` | `0xF0110414` | ISP11_SCALER_HV_STEP | `rw` | 2/8 | `verified` | 1 | `MMIO_ISP11_SCALER_RATIO_OUT` | 2D Scaler H/V step increment (live 0x01000100 = 1.0x). |
| `+0x418` | `0xF0110418` | ISP11_R418_RW | `rw` | 2/7 | `verified` | 1 | `MMIO_ISP11_R418` | ISP_11 +0x418 (4-bit RW, r=2/w=7) accessed by sub_402D1C5C, sub_402D2D68, sub_402D6ECC. |
| `+0x41C` | `0xF011041C` | ISP11_R41C_RW | `rw` | 2/3 | `verified` | 1 | `MMIO_ISP11_R41C` | ISP_11 +0x41c (4-bit RW, r=2/w=3) accessed by sub_402D6ECC, sub_402E0C90, sub_402E3C2C. |
| `+0x420` | `0xF0110420` | ISP11_R420_RW | `rw` | 4/4 | `verified` | 1 | `MMIO_ISP11_R420` | ISP_11 +0x420 (4-bit RW, r=4/w=4) accessed by sub_402D19BC, sub_402D2D68, sub_402D9048. |
| `+0x424` | `0xF0110424` | ISP11_R424_RW | `rw` | 1/9 | `verified` | 1 | `MMIO_ISP11_R424` | ISP_11 +0x424 (4-bit RW, r=1/w=9) accessed by sub_402D1C5C, sub_402D1C5C, sub_402D2D68. |
| `+0x428` | `0xF0110428` | ISP11_R428_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x428 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000b6bc; u... |
| `+0x42C` | `0xF011042C` | ISP11_R42C_RW | `rw` | 1/24 | `verified` | 1 | `MMIO_ISP11_R42C` | ISP_11 +0x42c (4-bit RW, r=1/w=24) accessed by sub_402D1C5C, sub_402D1C5C, sub_402D2D68. |
| `+0x430` | `0xF0110430` | ISP11_R430_WO | `w` | 0/3 | `verified` | 0 | `MMIO_ISP11_R430` | ISP_11 +0x430 (4-bit WO, r=0/w=3) accessed by sub_402D6ECC, sub_402E0C90, sub_402E3C2C. |
| `+0x438` | `0xF0110438` | ISP11_R438_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x438 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000b6e0; u... |
| `+0x43C` | `0xF011043C` | ISP11_R43C_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP11_R43C` | ISP_11 +0x43c (4-bit WO, r=0/w=2) accessed by sub_402CB310, sub_402E1BBC. |
| `+0x440` | `0xF0110440` | ISP11_R440_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x440 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000b6f8; u... |
| `+0x444` | `0xF0110444` | ISP11_R444_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x444 (4-bit WO, r=0/w=1) accessed by sub_402DA538. |
| `+0x448` | `0xF0110448` | ISP11_R448_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x448 (4-bit WO, r=0/w=1) accessed by sub_402DA538. |
| `+0x44C` | `0xF011044C` | ISP11_R44C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x44c (4-bit WO, r=0/w=1) accessed by sub_402DA538. |
| `+0x450` | `0xF0110450` | ISP11_R450_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x450 (4-bit WO, r=0/w=1) accessed by sub_402DA538. |
| `+0x454` | `0xF0110454` | ISP11_R454_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x454 (4-bit WO, r=0/w=1) accessed by sub_402DA538. |
| `+0x458` | `0xF0110458` | ISP11_R458_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x458 (4-bit WO, r=0/w=1) accessed by sub_402DA538. |
| `+0x45C` | `0xF011045C` | ISP11_R45C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x45c (4-bit WO, r=0/w=1) accessed by sub_402DA538. |
| `+0x460` | `0xF0110460` | ISP11_R460_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x460 (4-bit WO, r=0/w=1) accessed by sub_402DA538. |
| `+0x464` | `0xF0110464` | ISP11_R464_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x464 (4-bit WO, r=0/w=1) accessed by sub_402DA538. |
| `+0x468` | `0xF0110468` | ISP11_CSC_Y_R | `rw` | 1/1 | `verified` | 1 | — | BT.601 CSC Row 0 Y-from-R coeff (signed 9-bit; 0x402E832C; live 0x026 = +38). |
| `+0x46C` | `0xF011046C` | ISP11_CSC_Y_G | `rw` | 1/1 | `verified` | 1 | — | BT.601 CSC Row 0 Y-from-G coeff (0x402E832C; live 0x04B = +75). |
| `+0x470` | `0xF0110470` | ISP11_CSC_Y_B | `rw` | 1/1 | `verified` | 1 | — | BT.601 CSC Row 0 Y-from-B coeff (0x402E832C; live 0x00F = +15). |
| `+0x474` | `0xF0110474` | ISP11_CSC_CB_R | `rw` | 1/1 | `verified` | 1 | — | BT.601 CSC Row 1 Cb-from-R coeff (9-bit signed; 0x402E832C; live 0x1EA = -22). |
| `+0x478` | `0xF0110478` | ISP11_CSC_CB_G | `rw` | 1/1 | `verified` | 1 | — | BT.601 CSC Row 1 Cb-from-G coeff (9-bit signed; 0x402E832C; live 0x1D6 = -42). |
| `+0x47C` | `0xF011047C` | ISP11_CSC_CB_B | `rw` | 1/1 | `verified` | 1 | — | BT.601 CSC Row 1 Cb-from-B coeff (0x402E832C; live 0x040 = +64). |
| `+0x480` | `0xF0110480` | ISP11_CSC_CR_R | `rw` | 1/1 | `verified` | 1 | — | BT.601 CSC Row 2 Cr-from-R coeff (0x402E832C; live 0x040 = +64). |
| `+0x484` | `0xF0110484` | ISP11_CSC_CR_G | `rw` | 1/1 | `verified` | 1 | — | BT.601 CSC Row 2 Cr-from-G coeff (9-bit signed; 0x402E832C; live 0x1CA = -54). |
| `+0x488` | `0xF0110488` | ISP11_CSC_CR_B | `rw` | 1/1 | `verified` | 1 | — | BT.601 CSC Row 2 Cr-from-B coeff (9-bit signed; 0x402E832C; live 0x1F6 = -10). |
| `+0x48C` | `0xF011048C` | ISP11_R48C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x48c (4-bit WO, r=0/w=1) accessed by sub_402CF670. |
| `+0x490` | `0xF0110490` | ISP11_R490_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x490 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x494` | `0xF0110494` | ISP11_R494_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x494 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x498` | `0xF0110498` | ISP11_R498_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x498 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x49C` | `0xF011049C` | ISP11_R49C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x49c (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4A0` | `0xF01104A0` | ISP11_R4A0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4a0 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4A4` | `0xF01104A4` | ISP11_R4A4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4a4 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4A8` | `0xF01104A8` | ISP11_R4A8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4a8 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4AC` | `0xF01104AC` | ISP11_R4AC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4ac (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4B0` | `0xF01104B0` | ISP11_R4B0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4b0 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4B4` | `0xF01104B4` | ISP11_R4B4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4b4 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4B8` | `0xF01104B8` | ISP11_R4B8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4b8 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4BC` | `0xF01104BC` | ISP11_R4BC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4bc (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4C0` | `0xF01104C0` | ISP11_R4C0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4c0 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4C4` | `0xF01104C4` | ISP11_R4C4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4c4 (4-bit WO, r=0/w=1) accessed by sub_402CF784. |
| `+0x4C8` | `0xF01104C8` | ISP11_R4C8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4c8 (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4CC` | `0xF01104CC` | ISP11_R4CC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4cc (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4D0` | `0xF01104D0` | ISP11_R4D0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4d0 (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4D4` | `0xF01104D4` | ISP11_R4D4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4d4 (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4D8` | `0xF01104D8` | ISP11_R4D8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4d8 (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4DC` | `0xF01104DC` | ISP11_R4DC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4dc (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4E0` | `0xF01104E0` | ISP11_R4E0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4e0 (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4E4` | `0xF01104E4` | ISP11_R4E4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4e4 (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4E8` | `0xF01104E8` | ISP11_R4E8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4e8 (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4EC` | `0xF01104EC` | ISP11_R4EC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4ec (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4F0` | `0xF01104F0` | ISP11_R4F0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4f0 (4-bit WO, r=0/w=1) accessed by sub_402D0CC4. |
| `+0x4F4` | `0xF01104F4` | ISP11_R4F4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4f4 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x4FC` | `0xF01104FC` | ISP11_R4FC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x4fc (4-bit WO, r=0/w=1) accessed by sub_402CF670. |
| `+0x500` | `0xF0110500` | ISP11_R500_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x500 (4-bit WO, r=0/w=1) accessed by sub_402CFA34. |
| `+0x504` | `0xF0110504` | ISP11_R504_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x504 (4-bit WO, r=0/w=1) accessed by sub_402CFA34. |
| `+0x508` | `0xF0110508` | ISP11_R508_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x508 (4-bit WO, r=0/w=1) accessed by sub_402CFA34. |
| `+0x50C` | `0xF011050C` | ISP11_R50C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x50c (4-bit WO, r=0/w=1) accessed by sub_402CFA34. |
| `+0x510` | `0xF0110510` | ISP11_R510_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x510 (4-bit WO, r=0/w=1) accessed by sub_402CFA34. |
| `+0x514` | `0xF0110514` | ISP11_R514_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x514 (4-bit WO, r=0/w=1) accessed by sub_402CFA34. |
| `+0x518` | `0xF0110518` | ISP11_R518_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x518 (4-bit WO, r=0/w=1) accessed by sub_402CF090. |
| `+0x520` | `0xF0110520` | ISP11_R520_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x520 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000b980; u... |
| `+0x5C0` | `0xF01105C0` | ISP11_R5C0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x5c0 (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x5C4` | `0xF01105C4` | ISP11_R5C4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x5c4 (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x5C8` | `0xF01105C8` | ISP11_R5C8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x5c8 (4-bit WO, r=0/w=1) accessed by sub_402CE42C. |
| `+0x5CC` | `0xF01105CC` | ISP11_R5CC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x5cc (4-bit WO, r=0/w=1) accessed by sub_402CED7C. |
| `+0x5D0` | `0xF01105D0` | ISP11_R5D0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x5d0 (4-bit WO, r=0/w=1) accessed by sub_402CED7C. |
| `+0x5D4` | `0xF01105D4` | ISP11_R5D4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x5d4 (4-bit WO, r=0/w=1) accessed by sub_402CED7C. |
| `+0x5F0` | `0xF01105F0` | ISP11_R5F0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x5f0 (4-bit WO, r=0/w=1) accessed by sub_402CEF7C. |
| `+0x5FC` | `0xF01105FC` | ISP11_R5FC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x5fc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000b9e0; u... |
| `+0x6A0` | `0xF01106A0` | ISP11_R6A0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x6a0 (4-bit WO, r=0/w=1) accessed by sub_40045F70. |
| `+0x6A4` | `0xF01106A4` | ISP11_DEFECT_LIST_BASE | `w` | 0/1 | `verified` | 0 | — | Base word of 32-entry dynamic defect-pixel list (returned by 0x40045FE0 -> 0x4007A318). |
| `+0x6A8` | `0xF01106A8` | ISP11_R6A8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6a8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba04; u... |
| `+0x6AC` | `0xF01106AC` | ISP11_R6AC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6ac (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba10; u... |
| `+0x6B0` | `0xF01106B0` | ISP11_R6B0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6b0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba1c; u... |
| `+0x6B4` | `0xF01106B4` | ISP11_R6B4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6b4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba28; u... |
| `+0x6B8` | `0xF01106B8` | ISP11_R6B8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6b8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba34; u... |
| `+0x6BC` | `0xF01106BC` | ISP11_R6BC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6bc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba40; u... |
| `+0x6C0` | `0xF01106C0` | ISP11_R6C0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6c0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba4c; u... |
| `+0x6C4` | `0xF01106C4` | ISP11_R6C4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6c4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba58; u... |
| `+0x6C8` | `0xF01106C8` | ISP11_R6C8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6c8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba64; u... |
| `+0x6CC` | `0xF01106CC` | ISP11_R6CC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6cc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba70; u... |
| `+0x6D0` | `0xF01106D0` | ISP11_R6D0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6d0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba7c; u... |
| `+0x6D4` | `0xF01106D4` | ISP11_R6D4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6d4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba88; u... |
| `+0x6D8` | `0xF01106D8` | ISP11_R6D8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6d8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000ba94; u... |
| `+0x6DC` | `0xF01106DC` | ISP11_R6DC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6dc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000baa0; u... |
| `+0x6E0` | `0xF01106E0` | ISP11_R6E0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x6e0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000baac; u... |
| `+0x724` | `0xF0110724` | ISP11_R724_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x724 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000bab8; u... |
| `+0x728` | `0xF0110728` | ISP11_R728_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x728 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000bac4; u... |
| `+0x72C` | `0xF011072C` | ISP11_R72C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x72c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000bad0; u... |
| `+0x730` | `0xF0110730` | ISP11_R730_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x730 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000badc; u... |
| `+0x734` | `0xF0110734` | ISP11_R734_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x734 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000bae8; u... |
| `+0x738` | `0xF0110738` | ISP11_R738_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x738 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000baf4; u... |
| `+0x73C` | `0xF011073C` | ISP11_R73C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x73c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000bb00; u... |
| `+0x740` | `0xF0110740` | ISP11_R740_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x740 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000bb0c; u... |
| `+0x764` | `0xF0110764` | ISP11_R764_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x764 (4-bit WO, r=0/w=1) accessed by sub_40045F98. |
| `+0x768` | `0xF0110768` | ISP11_R768_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x768 (4-bit WO, r=0/w=1) accessed by sub_40045F84. |
| `+0x76C` | `0xF011076C` | ISP11_R76C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x76c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000bb30; u... |
| `+0x770` | `0xF0110770` | ISP11_LENS_LUT_B_00 | `w` | 0/1 | `verified` | 0 | — | Base word of 64-word Lens Shading/Chromatic Table B (+0x770..+0x86C, returned by 0x40045FD0 ... |
| `+0x774` | `0xF0110774` | ISP11_R774_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x774 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000bb48; u... |
| `+0x778` | `0xF0110778` | ISP11_R778_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x778 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000bb54; u... |
| `+0x77C` | `0xF011077C` | ISP11_R77C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x77c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at emu-only; unr... |
| `+0x780` | `0xF0110780` | ISP11_R780_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x780 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000bffc; u... |
| `+0x784` | `0xF0110784` | ISP11_R784_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x784 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c008; u... |
| `+0x788` | `0xF0110788` | ISP11_R788_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x788 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c014; u... |
| `+0x78C` | `0xF011078C` | ISP11_R78C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x78c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c020; u... |
| `+0x790` | `0xF0110790` | ISP11_R790_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x790 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c02c; u... |
| `+0x794` | `0xF0110794` | ISP11_R794_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x794 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c038; u... |
| `+0x798` | `0xF0110798` | ISP11_R798_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x798 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c044; u... |
| `+0x79C` | `0xF011079C` | ISP11_R79C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x79c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c050; u... |
| `+0x7A0` | `0xF01107A0` | ISP11_R7A0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7a0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c05c; u... |
| `+0x7A4` | `0xF01107A4` | ISP11_R7A4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7a4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c068; u... |
| `+0x7A8` | `0xF01107A8` | ISP11_R7A8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7a8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c074; u... |
| `+0x7AC` | `0xF01107AC` | ISP11_R7AC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7ac (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c080; u... |
| `+0x7B0` | `0xF01107B0` | ISP11_R7B0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7b0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c08c; u... |
| `+0x7B4` | `0xF01107B4` | ISP11_R7B4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7b4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c098; u... |
| `+0x7B8` | `0xF01107B8` | ISP11_R7B8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7b8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c0a4; u... |
| `+0x7BC` | `0xF01107BC` | ISP11_R7BC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7bc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c0b0; u... |
| `+0x7C0` | `0xF01107C0` | ISP11_R7C0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7c0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c0bc; u... |
| `+0x7C4` | `0xF01107C4` | ISP11_R7C4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7c4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c0c8; u... |
| `+0x7C8` | `0xF01107C8` | ISP11_R7C8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7c8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c0d4; u... |
| `+0x7CC` | `0xF01107CC` | ISP11_R7CC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7cc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c0e0; u... |
| `+0x7D0` | `0xF01107D0` | ISP11_R7D0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7d0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c0ec; u... |
| `+0x7D4` | `0xF01107D4` | ISP11_R7D4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7d4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c0f8; u... |
| `+0x7D8` | `0xF01107D8` | ISP11_R7D8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7d8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c104; u... |
| `+0x7DC` | `0xF01107DC` | ISP11_R7DC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7dc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c110; u... |
| `+0x7E0` | `0xF01107E0` | ISP11_R7E0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7e0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c11c; u... |
| `+0x7E4` | `0xF01107E4` | ISP11_R7E4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7e4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c128; u... |
| `+0x7E8` | `0xF01107E8` | ISP11_R7E8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7e8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c134; u... |
| `+0x7EC` | `0xF01107EC` | ISP11_R7EC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7ec (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c140; u... |
| `+0x7F0` | `0xF01107F0` | ISP11_R7F0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7f0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c14c; u... |
| `+0x7F4` | `0xF01107F4` | ISP11_R7F4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7f4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c158; u... |
| `+0x7F8` | `0xF01107F8` | ISP11_R7F8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7f8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c164; u... |
| `+0x7FC` | `0xF01107FC` | ISP11_R7FC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x7fc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c170; u... |
| `+0x800` | `0xF0110800` | ISP11_R800_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x800 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c17c; u... |
| `+0x804` | `0xF0110804` | ISP11_R804_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x804 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c188; u... |
| `+0x808` | `0xF0110808` | ISP11_R808_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x808 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c194; u... |
| `+0x80C` | `0xF011080C` | ISP11_R80C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x80c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c1a0; u... |
| `+0x810` | `0xF0110810` | ISP11_R810_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x810 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c1ac; u... |
| `+0x814` | `0xF0110814` | ISP11_R814_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x814 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c1b8; u... |
| `+0x818` | `0xF0110818` | ISP11_R818_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x818 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c1c4; u... |
| `+0x81C` | `0xF011081C` | ISP11_R81C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x81c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c1d0; u... |
| `+0x820` | `0xF0110820` | ISP11_R820_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x820 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c1dc; u... |
| `+0x824` | `0xF0110824` | ISP11_R824_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x824 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c1e8; u... |
| `+0x828` | `0xF0110828` | ISP11_R828_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x828 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c1f4; u... |
| `+0x82C` | `0xF011082C` | ISP11_R82C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x82c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c200; u... |
| `+0x830` | `0xF0110830` | ISP11_R830_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x830 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c20c; u... |
| `+0x834` | `0xF0110834` | ISP11_R834_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x834 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c218; u... |
| `+0x838` | `0xF0110838` | ISP11_R838_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x838 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c224; u... |
| `+0x83C` | `0xF011083C` | ISP11_R83C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x83c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c230; u... |
| `+0x840` | `0xF0110840` | ISP11_R840_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x840 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c23c; u... |
| `+0x844` | `0xF0110844` | ISP11_R844_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x844 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c248; u... |
| `+0x848` | `0xF0110848` | ISP11_R848_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x848 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c254; u... |
| `+0x84C` | `0xF011084C` | ISP11_R84C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x84c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c260; u... |
| `+0x850` | `0xF0110850` | ISP11_R850_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x850 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c26c; u... |
| `+0x854` | `0xF0110854` | ISP11_R854_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x854 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c278; u... |
| `+0x858` | `0xF0110858` | ISP11_R858_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x858 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c284; u... |
| `+0x85C` | `0xF011085C` | ISP11_R85C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x85c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c290; u... |
| `+0x860` | `0xF0110860` | ISP11_R860_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x860 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c29c; u... |
| `+0x864` | `0xF0110864` | ISP11_R864_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x864 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c2a8; u... |
| `+0x868` | `0xF0110868` | ISP11_R868_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x868 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c2b4; u... |
| `+0x86C` | `0xF011086C` | ISP11_R86C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x86c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c2c0; u... |
| `+0x870` | `0xF0110870` | ISP11_R870_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x870 (4-bit WO, r=0/w=1) accessed by sub_402CF5C4. |
| `+0x878` | `0xF0110878` | ISP11_R878_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x878 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c2d8; u... |
| `+0x87C` | `0xF011087C` | ISP11_R87C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x87c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c2e4; u... |
| `+0x880` | `0xF0110880` | ISP11_R880_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x880 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c2f0; u... |
| `+0x884` | `0xF0110884` | ISP11_R884_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x884 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c2fc; u... |
| `+0x888` | `0xF0110888` | ISP11_R888_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x888 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c308; u... |
| `+0x88C` | `0xF011088C` | ISP11_R88C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x88c (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x890` | `0xF0110890` | ISP11_R890_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x890 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x894` | `0xF0110894` | ISP11_R894_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x894 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x898` | `0xF0110898` | ISP11_R898_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x898 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x89C` | `0xF011089C` | ISP11_R89C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x89c (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8A0` | `0xF01108A0` | ISP11_R8A0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8a0 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8A4` | `0xF01108A4` | ISP11_R8A4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8a4 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8A8` | `0xF01108A8` | ISP11_R8A8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8a8 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8AC` | `0xF01108AC` | ISP11_R8AC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8ac (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8B0` | `0xF01108B0` | ISP11_R8B0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8b0 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8B4` | `0xF01108B4` | ISP11_R8B4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8b4 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8B8` | `0xF01108B8` | ISP11_R8B8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8b8 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8BC` | `0xF01108BC` | ISP11_R8BC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8bc (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8C0` | `0xF01108C0` | ISP11_R8C0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8c0 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8C4` | `0xF01108C4` | ISP11_R8C4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8c4 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8C8` | `0xF01108C8` | ISP11_R8C8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8c8 (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8CC` | `0xF01108CC` | ISP11_R8CC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8cc (4-bit WO, r=0/w=1) accessed by sub_402CFB78. |
| `+0x8D4` | `0xF01108D4` | ISP11_R8D4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8d4 (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x8D8` | `0xF01108D8` | ISP11_R8D8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8d8 (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x8DC` | `0xF01108DC` | ISP11_R8DC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8dc (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x8E0` | `0xF01108E0` | ISP11_R8E0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8e0 (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x8E4` | `0xF01108E4` | ISP11_R8E4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8e4 (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x8E8` | `0xF01108E8` | ISP11_R8E8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8e8 (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x8EC` | `0xF01108EC` | ISP11_R8EC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8ec (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x8F0` | `0xF01108F0` | ISP11_R8F0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8f0 (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x8F4` | `0xF01108F4` | ISP11_R8F4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8f4 (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x8F8` | `0xF01108F8` | ISP11_R8F8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8f8 (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x8FC` | `0xF01108FC` | ISP11_R8FC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x8fc (4-bit WO, r=0/w=1) accessed by sub_402D1580. |
| `+0x900` | `0xF0110900` | ISP11_R900_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x900 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c464; u... |
| `+0x904` | `0xF0110904` | ISP11_R904_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x904 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c470; u... |
| `+0x908` | `0xF0110908` | ISP11_R908_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x908 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c47c; u... |
| `+0x90C` | `0xF011090C` | ISP11_R90C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x90c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c488; u... |
| `+0x910` | `0xF0110910` | ISP11_R910_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x910 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c494; u... |
| `+0x914` | `0xF0110914` | ISP11_R914_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x914 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c4a0; u... |
| `+0x918` | `0xF0110918` | ISP11_R918_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x918 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c4ac; u... |
| `+0x91C` | `0xF011091C` | ISP11_R91C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x91c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c4b8; u... |
| `+0x920` | `0xF0110920` | ISP11_R920_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x920 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c4c4; u... |
| `+0x924` | `0xF0110924` | ISP11_R924_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x924 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c4d0; u... |
| `+0x928` | `0xF0110928` | ISP11_R928_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x928 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c4dc; u... |
| `+0x92C` | `0xF011092C` | ISP11_R92C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x92c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c4e8; u... |
| `+0x930` | `0xF0110930` | ISP11_R930_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x930 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c4f4; u... |
| `+0x934` | `0xF0110934` | ISP11_R934_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x934 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c500; u... |
| `+0x938` | `0xF0110938` | ISP11_R938_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x938 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c50c; u... |
| `+0x93C` | `0xF011093C` | ISP11_R93C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x93c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c518; u... |
| `+0x940` | `0xF0110940` | ISP11_R940_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x940 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c524; u... |
| `+0x944` | `0xF0110944` | ISP11_R944_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x944 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c530; u... |
| `+0x948` | `0xF0110948` | ISP11_R948_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x948 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c53c; u... |
| `+0x94C` | `0xF011094C` | ISP11_R94C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x94c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c548; u... |
| `+0x950` | `0xF0110950` | ISP11_R950_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x950 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c554; u... |
| `+0x954` | `0xF0110954` | ISP11_R954_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x954 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c560; u... |
| `+0x958` | `0xF0110958` | ISP11_R958_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x958 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c56c; u... |
| `+0x95C` | `0xF011095C` | ISP11_R95C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x95c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c578; u... |
| `+0x960` | `0xF0110960` | ISP11_R960_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x960 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c584; u... |
| `+0x964` | `0xF0110964` | ISP11_R964_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x964 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c590; u... |
| `+0x968` | `0xF0110968` | ISP11_R968_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x968 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c59c; u... |
| `+0x96C` | `0xF011096C` | ISP11_R96C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x96c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c5a8; u... |
| `+0x970` | `0xF0110970` | ISP11_R970_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x970 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c5b4; u... |
| `+0x974` | `0xF0110974` | ISP11_R974_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x974 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c5c0; u... |
| `+0x978` | `0xF0110978` | ISP11_R978_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x978 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c5cc; u... |
| `+0x97C` | `0xF011097C` | ISP11_R97C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x97c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c5d8; u... |
| `+0x980` | `0xF0110980` | ISP11_R980_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x980 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c5e4; u... |
| `+0x984` | `0xF0110984` | ISP11_R984_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x984 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c5f0; u... |
| `+0x988` | `0xF0110988` | ISP11_R988_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x988 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c5fc; u... |
| `+0x98C` | `0xF011098C` | ISP11_R98C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x98c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c608; u... |
| `+0x990` | `0xF0110990` | ISP11_R990_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x990 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x994` | `0xF0110994` | ISP11_R994_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x994 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x998` | `0xF0110998` | ISP11_R998_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x998 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x99C` | `0xF011099C` | ISP11_R99C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x99c (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x9A0` | `0xF01109A0` | ISP11_R9A0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9a0 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9A4` | `0xF01109A4` | ISP11_R9A4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9a4 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9A8` | `0xF01109A8` | ISP11_R9A8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9a8 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9AC` | `0xF01109AC` | ISP11_R9AC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9ac (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9B0` | `0xF01109B0` | ISP11_R9B0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9b0 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9B4` | `0xF01109B4` | ISP11_R9B4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9b4 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9B8` | `0xF01109B8` | ISP11_R9B8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9b8 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9BC` | `0xF01109BC` | ISP11_R9BC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9bc (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9C0` | `0xF01109C0` | ISP11_R9C0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9c0 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9C4` | `0xF01109C4` | ISP11_R9C4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9c4 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9C8` | `0xF01109C8` | ISP11_R9C8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9c8 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9CC` | `0xF01109CC` | ISP11_R9CC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9cc (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9D0` | `0xF01109D0` | ISP11_R9D0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9d0 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9D4` | `0xF01109D4` | ISP11_R9D4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9d4 (4-bit WO, r=0/w=1) accessed by sub_402CF8DC. |
| `+0x9D8` | `0xF01109D8` | ISP11_R9D8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9d8 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x9DC` | `0xF01109DC` | ISP11_R9DC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9dc (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x9E0` | `0xF01109E0` | ISP11_R9E0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9e0 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x9E4` | `0xF01109E4` | ISP11_R9E4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9e4 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x9E8` | `0xF01109E8` | ISP11_R9E8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9e8 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x9EC` | `0xF01109EC` | ISP11_R9EC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9ec (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0x9F0` | `0xF01109F0` | ISP11_R9F0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9f0 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x9F4` | `0xF01109F4` | ISP11_R9F4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0x9f4 (4-bit WO, r=0/w=1) accessed by sub_402CE530. |
| `+0x9FC` | `0xF01109FC` | ISP11_R9FC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0x9fc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c74c; u... |
| `+0xA00` | `0xF0110A00` | ISP11_RA00_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa00 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0xA04` | `0xF0110A04` | ISP11_RA04_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa04 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0xA08` | `0xF0110A08` | ISP11_RA08_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa08 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0xA0C` | `0xF0110A0C` | ISP11_RA0C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa0c (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0xA10` | `0xF0110A10` | ISP11_RA10_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa10 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0xA14` | `0xF0110A14` | ISP11_RA14_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa14 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0xA18` | `0xF0110A18` | ISP11_RA18_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa18 (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0xA1C` | `0xF0110A1C` | ISP11_RA1C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa1c (4-bit WO, r=0/w=1) accessed by sub_402CE688. |
| `+0xA20` | `0xF0110A20` | ISP11_RA20_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa20 (4-bit WO, r=0/w=1) accessed by sub_402CF2E4. |
| `+0xA24` | `0xF0110A24` | ISP11_RA24_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa24 (4-bit WO, r=0/w=1) accessed by sub_402CF2E4. |
| `+0xA28` | `0xF0110A28` | ISP11_RA28_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa28 (4-bit WO, r=0/w=1) accessed by sub_402CF2E4. |
| `+0xA40` | `0xF0110A40` | ISP11_RA40_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xa40 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c7dc; u... |
| `+0xA44` | `0xF0110A44` | ISP11_RA44_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa44 (4-bit WO, r=0/w=1) accessed by sub_402CFC58. |
| `+0xA50` | `0xF0110A50` | ISP11_RA50_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xa50 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000c7f4; u... |
| `+0xA54` | `0xF0110A54` | ISP11_MODA_GATE_CTRL | `rw` | 1/1 | `verified` | 1 | — | Module A filter/nibble-LUT control; bit 0 checked by 0x40008FF0 to gate SYS_CLK 0xF0000040[20]. |
| `+0xA58` | `0xF0110A58` | ISP11_RA58_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa58 (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xA5C` | `0xF0110A5C` | ISP11_RA5C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa5c (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xA60` | `0xF0110A60` | ISP11_RA60_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa60 (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xA64` | `0xF0110A64` | ISP11_RA64_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa64 (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xA68` | `0xF0110A68` | ISP11_RA68_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa68 (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xA6C` | `0xF0110A6C` | ISP11_RA6C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa6c (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xA70` | `0xF0110A70` | ISP11_RA70_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa70 (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xA74` | `0xF0110A74` | ISP11_RA74_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa74 (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xA78` | `0xF0110A78` | ISP11_RA78_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa78 (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xA7C` | `0xF0110A7C` | ISP11_RA7C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xa7c (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xAA0` | `0xF0110AA0` | ISP11_RAA0_RW | `rw` | 7/3 | `verified` | 1 | `MMIO_ISP11_RAA0` | ISP_11 +0xaa0 (4-bit RW, r=7/w=3) accessed by sub_40045AE4, sub_40045AE4, sub_40045AE4. |
| `+0xAA4` | `0xF0110AA4` | ISP11_RAA4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xaa4 (4-bit WO, r=0/w=1) accessed by sub_402D161C. |
| `+0xAA8` | `0xF0110AA8` | ISP11_RAA8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xaa8 (4-bit WO, r=0/w=1) accessed by sub_402D161C. |
| `+0xAAC` | `0xF0110AAC` | ISP11_RAAC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xaac (4-bit WO, r=0/w=1) accessed by sub_402D161C. |
| `+0xAB0` | `0xF0110AB0` | ISP11_RAB0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xab0 (4-bit WO, r=0/w=1) accessed by sub_402D161C. |
| `+0xAB4` | `0xF0110AB4` | ISP11_RAB4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xab4 (4-bit WO, r=0/w=1) accessed by sub_402D161C. |
| `+0xAB8` | `0xF0110AB8` | ISP11_RAB8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xab8 (4-bit WO, r=0/w=1) accessed by sub_402D161C. |
| `+0xAC0` | `0xF0110AC0` | ISP11_RAC0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xac0 (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xAC4` | `0xF0110AC4` | ISP11_RAC4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xac4 (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xAC8` | `0xF0110AC8` | ISP11_RAC8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xac8 (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xACC` | `0xF0110ACC` | ISP11_RACC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xacc (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xAD0` | `0xF0110AD0` | ISP11_RAD0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xad0 (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xAD4` | `0xF0110AD4` | ISP11_RAD4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xad4 (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xAD8` | `0xF0110AD8` | ISP11_RAD8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xad8 (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xADC` | `0xF0110ADC` | ISP11_RADC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xadc (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xAE0` | `0xF0110AE0` | ISP11_RAE0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xae0 (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xAE4` | `0xF0110AE4` | ISP11_RAE4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xae4 (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xAE8` | `0xF0110AE8` | ISP11_RAE8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xae8 (4-bit WO, r=0/w=1) accessed by sub_402CFEB4. |
| `+0xAEC` | `0xF0110AEC` | ISP11_RAEC_WO | `w` | 0/2 | `inferred` | 0 | — | ISP_11 +0xaec (WO, r=0/w=2) found by static const-prop + unicorn boot trace at 0x4000c95c, 0... |
| `+0xAF0` | `0xF0110AF0` | ISP11_RAF0_WO | `w` | 0/2 | `inferred` | 0 | — | ISP_11 +0xaf0 (WO, r=0/w=2) found by static const-prop + unicorn boot trace at 0x4000c968, 0... |
| `+0xAF4` | `0xF0110AF4` | ISP11_RAF4_WO | `w` | 0/2 | `inferred` | 0 | — | ISP_11 +0xaf4 (WO, r=0/w=2) found by static const-prop + unicorn boot trace at 0x4000c974, 0... |
| `+0xAF8` | `0xF0110AF8` | ISP11_MODB_GATE_CTRL | `rw` | 1/0 | `verified` | 1 | — | Module B 11-bit filter gate; bit 0 checked by 0x40008FF0 to gate SYS_CLK 0xF0000040[16]. |
| `+0xAFC` | `0xF0110AFC` | ISP11_RAFC_WO | `w` | 0/2 | `inferred` | 0 | — | ISP_11 +0xafc (WO, r=0/w=2) found by static const-prop + unicorn boot trace at 0x4000c98c, 0... |
| `+0xB00` | `0xF0110B00` | ISP11_RB00_WO | `w` | 0/2 | `inferred` | 0 | — | ISP_11 +0xb00 (WO, r=0/w=2) found by static const-prop + unicorn boot trace at 0x4000c998, 0... |
| `+0xB10` | `0xF0110B10` | ISP11_RB10_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb10 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB14` | `0xF0110B14` | ISP11_RB14_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb14 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB18` | `0xF0110B18` | ISP11_RB18_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb18 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB1C` | `0xF0110B1C` | ISP11_RB1C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb1c (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB20` | `0xF0110B20` | ISP11_RB20_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb20 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB24` | `0xF0110B24` | ISP11_RB24_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb24 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB28` | `0xF0110B28` | ISP11_RB28_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb28 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB2C` | `0xF0110B2C` | ISP11_RB2C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb2c (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB30` | `0xF0110B30` | ISP11_RB30_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb30 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB34` | `0xF0110B34` | ISP11_RB34_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb34 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB38` | `0xF0110B38` | ISP11_RB38_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb38 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB3C` | `0xF0110B3C` | ISP11_RB3C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb3c (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB40` | `0xF0110B40` | ISP11_RB40_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb40 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB44` | `0xF0110B44` | ISP11_MODC_GATE_CTRL | `rw` | 1/1 | `verified` | 1 | — | Module C 4x3 11-bit filter gate; bit 0 checked by 0x40008FF0 to gate SYS_CLK 0xF0000040[24]. |
| `+0xB48` | `0xF0110B48` | ISP11_RB48_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb48 (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB4C` | `0xF0110B4C` | ISP11_RB4C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb4c (4-bit WO, r=0/w=1) accessed by sub_402D0368. |
| `+0xB60` | `0xF0110B60` | ISP11_RB60_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb60 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB64` | `0xF0110B64` | ISP11_RB64_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb64 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB68` | `0xF0110B68` | ISP11_RB68_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb68 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB6C` | `0xF0110B6C` | ISP11_RB6C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb6c (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB70` | `0xF0110B70` | ISP11_RB70_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb70 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB74` | `0xF0110B74` | ISP11_RB74_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb74 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB78` | `0xF0110B78` | ISP11_RB78_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb78 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB7C` | `0xF0110B7C` | ISP11_RB7C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb7c (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB80` | `0xF0110B80` | ISP11_RB80_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb80 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB84` | `0xF0110B84` | ISP11_RB84_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb84 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB88` | `0xF0110B88` | ISP11_RB88_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb88 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB8C` | `0xF0110B8C` | ISP11_RB8C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb8c (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB90` | `0xF0110B90` | ISP11_RB90_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb90 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB94` | `0xF0110B94` | ISP11_RB94_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb94 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB98` | `0xF0110B98` | ISP11_RB98_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb98 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xB9C` | `0xF0110B9C` | ISP11_RB9C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xb9c (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBA0` | `0xF0110BA0` | ISP11_RBA0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xba0 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBA4` | `0xF0110BA4` | ISP11_RBA4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xba4 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBA8` | `0xF0110BA8` | ISP11_RBA8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xba8 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBAC` | `0xF0110BAC` | ISP11_RBAC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbac (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBB0` | `0xF0110BB0` | ISP11_RBB0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbb0 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBB4` | `0xF0110BB4` | ISP11_RBB4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbb4 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBB8` | `0xF0110BB8` | ISP11_RBB8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbb8 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBBC` | `0xF0110BBC` | ISP11_RBBC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbbc (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBC0` | `0xF0110BC0` | ISP11_RBC0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbc0 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBC4` | `0xF0110BC4` | ISP11_RBC4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbc4 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBC8` | `0xF0110BC8` | ISP11_RBC8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbc8 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBCC` | `0xF0110BCC` | ISP11_RBCC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbcc (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBD0` | `0xF0110BD0` | ISP11_RBD0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbd0 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBD4` | `0xF0110BD4` | ISP11_RBD4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbd4 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBD8` | `0xF0110BD8` | ISP11_RBD8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbd8 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBDC` | `0xF0110BDC` | ISP11_RBDC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbdc (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBE0` | `0xF0110BE0` | ISP11_RBE0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbe0 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBE4` | `0xF0110BE4` | ISP11_RBE4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbe4 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBE8` | `0xF0110BE8` | ISP11_RBE8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xbe8 (4-bit WO, r=0/w=1) accessed by sub_402D05F8. |
| `+0xBF0` | `0xF0110BF0` | ISP11_RBF0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xbf0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d018; u... |
| `+0xBF4` | `0xF0110BF4` | ISP11_RBF4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xbf4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d024; u... |
| `+0xBF8` | `0xF0110BF8` | ISP11_RBF8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xbf8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d030; u... |
| `+0xBFC` | `0xF0110BFC` | ISP11_RBFC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xbfc (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d03c; u... |
| `+0xC00` | `0xF0110C00` | ISP11_RC00_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc00 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d048; u... |
| `+0xC04` | `0xF0110C04` | ISP11_RC04_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc04 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d054; u... |
| `+0xC08` | `0xF0110C08` | ISP11_RC08_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc08 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d060; u... |
| `+0xC0C` | `0xF0110C0C` | ISP11_RC0C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc0c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d06c; u... |
| `+0xC10` | `0xF0110C10` | ISP11_RC10_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc10 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d078; u... |
| `+0xC14` | `0xF0110C14` | ISP11_RC14_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc14 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d084; u... |
| `+0xC18` | `0xF0110C18` | ISP11_RC18_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc18 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d090; u... |
| `+0xC1C` | `0xF0110C1C` | ISP11_RC1C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc1c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d09c; u... |
| `+0xC20` | `0xF0110C20` | ISP11_RC20_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc20 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d0a8; u... |
| `+0xC24` | `0xF0110C24` | ISP11_RC24_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc24 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d0b4; u... |
| `+0xC28` | `0xF0110C28` | ISP11_RC28_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc28 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d0c0; u... |
| `+0xC2C` | `0xF0110C2C` | ISP11_RC2C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc2c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d0cc; u... |
| `+0xC40` | `0xF0110C40` | ISP11_RC40_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xc40 (4-bit WO, r=0/w=1) accessed by sub_402D0918. |
| `+0xC44` | `0xF0110C44` | ISP11_RC44_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xc44 (4-bit WO, r=0/w=1) accessed by sub_402D0918. |
| `+0xC48` | `0xF0110C48` | ISP11_RC48_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xc48 (4-bit WO, r=0/w=1) accessed by sub_402D0918. |
| `+0xC4C` | `0xF0110C4C` | ISP11_RC4C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xc4c (4-bit WO, r=0/w=1) accessed by sub_402D095C. |
| `+0xC50` | `0xF0110C50` | ISP11_RC50_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xc50 (4-bit WO, r=0/w=1) accessed by sub_402D095C. |
| `+0xC54` | `0xF0110C54` | ISP11_RC54_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xc54 (4-bit WO, r=0/w=1) accessed by sub_402D095C. |
| `+0xC74` | `0xF0110C74` | ISP11_RC74_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc74 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d120; u... |
| `+0xC78` | `0xF0110C78` | ISP11_RC78_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc78 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d12c; u... |
| `+0xC7C` | `0xF0110C7C` | ISP11_RC7C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc7c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d138; u... |
| `+0xC80` | `0xF0110C80` | ISP11_RC80_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc80 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d144; u... |
| `+0xC84` | `0xF0110C84` | ISP11_RC84_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc84 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d150; u... |
| `+0xC88` | `0xF0110C88` | ISP11_RC88_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc88 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d15c; u... |
| `+0xC8C` | `0xF0110C8C` | ISP11_RC8C_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc8c (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d168; u... |
| `+0xC90` | `0xF0110C90` | ISP11_RC90_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc90 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d174; u... |
| `+0xC94` | `0xF0110C94` | ISP11_RC94_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xc94 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d180; u... |
| `+0xCA0` | `0xF0110CA0` | ISP11_MODD_GATE_CTRL | `rw` | 1/0 | `verified` | 1 | — | Module D enable gate; bit 0 checked first by 0x40008FF0 to gate SYS_CLK 0xF0000040[20]. |
| `+0xCA4` | `0xF0110CA4` | ISP11_RCA4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xca4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d198; u... |
| `+0xCA8` | `0xF0110CA8` | ISP11_RCA8_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xca8 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d1a4; u... |
| `+0xCAC` | `0xF0110CAC` | ISP11_RCAC_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xcac (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d1b0; u... |
| `+0xCB0` | `0xF0110CB0` | ISP11_RCB0_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xcb0 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d1bc; u... |
| `+0xCB4` | `0xF0110CB4` | ISP11_RCB4_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xcb4 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d1c8; u... |
| `+0xE00` | `0xF0110E00` | ISP11_RE00_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_11 +0xe00 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000d1d4; u... |
| `+0xE04` | `0xF0110E04` | ISP11_RE04_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xe04 (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xE08` | `0xF0110E08` | ISP11_RE08_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xe08 (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |
| `+0xE0C` | `0xF0110E0C` | ISP11_RE0C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_11 +0xe0c (4-bit WO, r=0/w=1) accessed by sub_402CFCA8. |

### ISP_12 (`0xF0120000` — 40 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0120000` | ISP12_FE_CTRL | `rw` | 6/6 | `verified` | 1 | `MMIO_ISP12_R000` | Frontend clock/enable bitfields [0,8,22:20,24,28]; bit 0 gated by isp12_set_frontend_clocks ... |
| `+0x004` | `0xF0120004` | ISP12_R004_RW | `rw` | 3/4 | `verified` | 1 | `MMIO_ISP12_R004` | ISP_12 +0x004 (4-bit RW, r=3/w=4) accessed by sub_4000D204, sub_402CA950, sub_402CA950. |
| `+0x008` | `0xF0120008` | ISP12_CAP_GATE_CTRL | `rw` | 10/8 | `verified` | 1 | `MMIO_ISP12_R008` | Capture/stats path gate ([0] toggled by 0x402CA258 & 0x402CA2C4) + mode mux fields. |
| `+0x00C` | `0xF012000C` | ISP12_R00C_RW | `rw` | 5/6 | `verified` | 1 | — | ISP_12 +0x00c (4-bit RW, r=5/w=6) accessed by sub_4000D204, sub_402CAB00, sub_402CAB00. |
| `+0x010` | `0xF0120010` | ISP12_R010_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP12_R010` | ISP_12 +0x010 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CABB8. |
| `+0x014` | `0xF0120014` | ISP12_R014_WO | `w` | 0/2 | `verified` | 0 | `MMIO_ISP12_R014` | ISP_12 +0x014 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CABCC. |
| `+0x018` | `0xF0120018` | ISP12_R018_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x018 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CABE0. |
| `+0x01C` | `0xF012001C` | ISP12_R01C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_12 +0x01c (4-bit WO, r=0/w=1) accessed by sub_4000D204. |
| `+0x020` | `0xF0120020` | ISP12_R020_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x020 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CACAC. |
| `+0x024` | `0xF0120024` | ISP12_R024_WO | `w` | 0/3 | `verified` | 0 | `MMIO_ISP12_R024` | ISP_12 +0x024 (4-bit WO, r=0/w=3) accessed by sub_4000D204, sub_402CACC0, sub_402CB2CC. |
| `+0x030` | `0xF0120030` | ISP12_R030_WO | `w` | 0/3 | `verified` | 0 | `MMIO_ISP12_R030` | ISP_12 +0x030 (4-bit WO, r=0/w=3) accessed by sub_4000D204, sub_402CACD4, sub_402CB2E4. |
| `+0x040` | `0xF0120040` | ISP12_R040_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x040 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CACE8. |
| `+0x044` | `0xF0120044` | ISP12_R044_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x044 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CACFC. |
| `+0x048` | `0xF0120048` | ISP12_R048_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x048 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CAD10. |
| `+0x04C` | `0xF012004C` | ISP12_R04C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x04c (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CAD24. |
| `+0x050` | `0xF0120050` | ISP12_R050_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x050 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CAD38. |
| `+0x054` | `0xF0120054` | ISP12_R054_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x054 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CAD4C. |
| `+0x058` | `0xF0120058` | ISP12_R058_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x058 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CAD60. |
| `+0x05C` | `0xF012005C` | ISP12_R05C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x05c (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CAD74. |
| `+0x060` | `0xF0120060` | ISP12_R060_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x060 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CAD88. |
| `+0x064` | `0xF0120064` | ISP12_R064_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x064 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CAD9C. |
| `+0x090` | `0xF0120090` | ISP12_R090_RW | `rw` | 3/3 | `verified` | 1 | — | ISP_12 +0x090 (4-bit RW, r=3/w=3) accessed by sub_4000D204, sub_402CADB0, sub_402CADB0. |
| `+0x094` | `0xF0120094` | ISP12_R094_RW | `rw` | 3/3 | `verified` | 1 | — | ISP_12 +0x094 (4-bit RW, r=3/w=3) accessed by sub_4000D204, sub_402CAE04, sub_402CAE04. |
| `+0x098` | `0xF0120098` | ISP12_R098_RW | `rw` | 2/3 | `verified` | 1 | — | ISP_12 +0x098 (4-bit RW, r=2/w=3) accessed by sub_4000D204, sub_402CAE98, sub_402CAE98. |
| `+0x0B0` | `0xF01200B0` | ISP12_OB_CLAMP_THRESH | `rw` | 1/2 | `verified` | 1 | `MMIO_ISP12_R0B0` | Packed 4x8-bit Optical Black (OB) clamp thresholds written by 0x402CAEE8 <- 0x4007971C. |
| `+0x0B4` | `0xF01200B4` | ISP12_R0B4_RW | `rw` | 2/3 | `verified` | 1 | `MMIO_ISP12_R0B4_AF` | ISP_12 +0x0b4 (4-bit RW, r=2/w=3) accessed by sub_4000D204, sub_402CAF10, sub_402CAF10. |
| `+0x0B8` | `0xF01200B8` | ISP12_R0B8_RW | `rw` | 3/3 | `verified` | 1 | `MMIO_ISP12_R0B8_AF` | ISP_12 +0x0b8 (4-bit RW, r=3/w=3) accessed by sub_4000D204, sub_402CAF60, sub_402CAF60. |
| `+0x0C0` | `0xF01200C0` | ISP12_DMA3A_CH0_ADDR | `rw` | 1/2 | `verified` | 1 | `MMIO_ISP12_R0C0` | 3A stats SDRAM DMA Ch0 word-shifted base ((addr-0x40000000)>>2 via 0x402CA7EC; live 0x007BBE... |
| `+0x0C4` | `0xF01200C4` | ISP12_R0C4_RW | `rw` | 4/3 | `verified` | 1 | `MMIO_ISP12_R0C4` | ISP_12 +0x0c4 (4-bit RW, r=4/w=3) accessed by sub_4000D204, sub_402CAFF4, sub_402CAFF4. |
| `+0x0C8` | `0xF01200C8` | ISP12_R0C8_WO | `w` | 0/2 | `verified` | 0 | — | ISP_12 +0x0c8 (4-bit WO, r=0/w=2) accessed by sub_4000D204, sub_402CB078. |
| `+0x0D0` | `0xF01200D0` | ISP12_DMA3A_CH1_ADDR | `rw` | 1/2 | `verified` | 1 | `MMIO_ISP12_R0D0` | 3A stats SDRAM DMA Ch1 word-shifted base ((addr-0x40000000)>>2 via 0x402CA808; live 0x007BC0... |
| `+0x0D4` | `0xF01200D4` | ISP12_R0D4_RW | `rw` | 4/3 | `verified` | 1 | `MMIO_ISP12_R0D4` | ISP_12 +0x0d4 (4-bit RW, r=4/w=3) accessed by sub_4000D204, sub_402CB0B4, sub_402CB0B4. |
| `+0x0D8` | `0xF01200D8` | ISP12_R0D8_RW | `rw` | 2/3 | `verified` | 1 | `MMIO_ISP12_R0D8` | ISP_12 +0x0d8 (4-bit RW, r=2/w=3) accessed by sub_4000D204, sub_402CB138, sub_402CB138. |
| `+0x0E0` | `0xF01200E0` | ISP12_R0E0_LIVE | `r` | 0/0 | `verified` | 1 | — | ISP_12 +0x0e0 (undocumented in static Section 1 scan; live read-only USB-PTP IRQ04 sweep ret... |
| `+0x0E4` | `0xF01200E4` | ISP12_CAPTURE_IDLE_GATE | `rw` | 3/4 | `verified` | 1 | `MMIO_ISP12_R0E4` | Capture quiesce gate: bit 0 set to 1 by isp12_set_capture_gate(0) @ 0x402CA258 (live PTP 1) ... |
| `+0x0E8` | `0xF01200E8` | ISP12_R0E8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_12 +0x0e8 (4-bit WO, r=0/w=1) accessed by sub_402CB1F0. |
| `+0x0F0` | `0xF01200F0` | ISP12_R0F0_RO | `r` | 3/0 | `verified` | 1 | `MMIO_ISP12_R0F0_RO` | ISP_12 +0x0f0 (4-bit RO, r=3/w=0) accessed by sub_402CB204, sub_402CB21C, sub_402CB238. |
| `+0x0F4` | `0xF01200F4` | ISP12_DMA3A_CH0_WPTR_RO | `r` | 1/0 | `verified` | 1 | `MMIO_ISP12_R0F4_RO` | RO 3A DMA Ch0 current SDRAM word write pointer (0x402CA85C -> 0x41EEF800; live 0x007BBE00). |
| `+0x0F8` | `0xF01200F8` | ISP12_R0F8_RO | `r` | 3/0 | `verified` | 1 | `MMIO_ISP12_R0F8_RO` | ISP_12 +0x0f8 (4-bit RO, r=3/w=0) accessed by sub_402CB268, sub_402CB280, sub_402CB29C. |
| `+0x0FC` | `0xF01200FC` | ISP12_DMA3A_CH1_WPTR_RO | `r` | 1/0 | `verified` | 1 | `MMIO_ISP12_R0FC_RO` | RO 3A DMA Ch1 current SDRAM word write pointer (0x402CA874 -> 0x41EF0000; live 0x007BC000). |

### ISP_13 (`0xF0130000` — 45 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0130000` | ISP13_R000_RW | `rw` | 2/2 | `verified` | 1 | — | ISP_13 +0x000 (4-bit RW, r=2/w=2) accessed by sub_4000D3A8, sub_402E7850, sub_402E7850. |
| `+0x004` | `0xF0130004` | ISP13_R004_RW | `rw` | 2/2 | `verified` | 1 | — | ISP_13 +0x004 (4-bit RW, r=2/w=2) accessed by sub_4000D3A8, sub_402E7850, sub_402E7850. |
| `+0x008` | `0xF0130008` | ISP13_R008_RW | `rw` | 1/2 | `verified` | 1 | — | ISP_13 +0x008 (4-bit RW, r=1/w=2) accessed by sub_4000D3A8, sub_402E7850, sub_402E7850. |
| `+0x00C` | `0xF013000C` | ISP13_R00C_RW | `rw` | 2/1 | `verified` | 1 | — | ISP_13 +0x00c (4-bit RW, r=2/w=1) accessed by sub_402E7850, sub_402E7850, sub_402E7850. |
| `+0x014` | `0xF0130014` | ISP13_R014_RW | `rw` | 2/1 | `verified` | 2 | — | ISP_13 Bank 0 +0x014: twin 13-bit fields [12:0] (cfg[2][12:0]) and [28:16] (cfg[3][29:17]) i... |
| `+0x018` | `0xF0130018` | ISP13_R018_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x018 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x01C` | `0xF013001C` | ISP13_R01C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x01c (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x020` | `0xF0130020` | ISP13_R020_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x020 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x024` | `0xF0130024` | ISP13_R024_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x024 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x028` | `0xF0130028` | ISP13_R028_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x028 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x02C` | `0xF013002C` | ISP13_R02C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x02c (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x030` | `0xF0130030` | ISP13_R030_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x030 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x034` | `0xF0130034` | ISP13_R034_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x034 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x038` | `0xF0130038` | ISP13_R038_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x038 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x03C` | `0xF013003C` | ISP13_R03C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x03c (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x044` | `0xF0130044` | ISP13_R044_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_13 +0x044 (4-bit RW, r=1/w=1) accessed by sub_402E7850, sub_402E7850. |
| `+0x048` | `0xF0130048` | ISP13_R048_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_13 +0x048 (4-bit RW, r=1/w=1) accessed by sub_402E7850, sub_402E7850. |
| `+0x04C` | `0xF013004C` | ISP13_R04C_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_13 +0x04c (4-bit RW, r=1/w=1) accessed by sub_402E7850, sub_402E7850. |
| `+0x050` | `0xF0130050` | ISP13_R050_RW | `rw` | 2/2 | `verified` | 1 | — | ISP_13 +0x050 (4-bit RW, r=2/w=2) accessed by sub_4000D3A8, sub_402E7DD4, sub_402E7DD4. |
| `+0x054` | `0xF0130054` | ISP13_R054_RW | `rw` | 2/2 | `verified` | 1 | — | ISP_13 +0x054 (4-bit RW, r=2/w=2) accessed by sub_4000D3A8, sub_402E7DD4, sub_402E7DD4. |
| `+0x058` | `0xF0130058` | ISP13_R058_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_13 +0x058 (4-bit RW, r=1/w=1) accessed by sub_402E7DD4, sub_402E7DD4. |
| `+0x05C` | `0xF013005C` | ISP13_R05C_RW | `rw` | 2/1 | `verified` | 1 | — | ISP_13 +0x05c (4-bit RW, r=2/w=1) accessed by sub_402E7DD4, sub_402E7DD4, sub_402E7DD4. |
| `+0x064` | `0xF0130064` | ISP13_R064_RW | `rw` | 2/1 | `verified` | 2 | — | ISP_13 Bank 1 +0x064: twin 13-bit fields [12:0] (cfg[7][12:0]) and [28:16] (cfg[8][12:0]) in... |
| `+0x068` | `0xF0130068` | ISP13_R068_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x068 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x06C` | `0xF013006C` | ISP13_R06C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x06c (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x070` | `0xF0130070` | ISP13_R070_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x070 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x074` | `0xF0130074` | ISP13_R074_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x074 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x078` | `0xF0130078` | ISP13_R078_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x078 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x07C` | `0xF013007C` | ISP13_R07C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x07c (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x080` | `0xF0130080` | ISP13_R080_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x080 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x084` | `0xF0130084` | ISP13_R084_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x084 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x088` | `0xF0130088` | ISP13_R088_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x088 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x08C` | `0xF013008C` | ISP13_R08C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x08c (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x090` | `0xF0130090` | ISP13_R090_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x090 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x094` | `0xF0130094` | ISP13_R094_WO | `w` | 0/1 | `verified` | 0 | — | ISP_13 +0x094 (4-bit WO, r=0/w=1) accessed by sub_4000D3A8. |
| `+0x098` | `0xF0130098` | ISP13_R098_RW | `rw` | 2/2 | `verified` | 1 | — | ISP_13 +0x098 (4-bit RW, r=2/w=2) accessed by sub_402E7850, sub_402E7850, sub_402E7DD4. |
| `+0x09C` | `0xF013009C` | ISP13_R09C_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_13 +0x09c (4-bit RW, r=1/w=1) accessed by sub_402E7DD4, sub_402E7DD4. |
| `+0x0A0` | `0xF01300A0` | ISP13_R0A0_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_13 +0x0a0 (4-bit RW, r=1/w=1) accessed by sub_402E7DD4, sub_402E7DD4. |
| `+0x0A4` | `0xF01300A4` | ISP13_R0A4_RW | `rw` | 2/2 | `verified` | 1 | — | ISP_13 +0x0a4 (4-bit RW, r=2/w=2) accessed by sub_402E7850, sub_402E7850, sub_402E7DD4. |
| `+0x0A8` | `0xF01300A8` | ISP13_R0A8_RW | `rw` | 2/2 | `verified` | 1 | — | ISP_13 +0x0a8 (4-bit RW, r=2/w=2) accessed by sub_402E7850, sub_402E7850, sub_402E7DD4. |
| `+0x0AC` | `0xF01300AC` | ISP13_R0AC_RW | `rw` | 6/2 | `verified` | 1 | — | ISP_13 +0x0ac (4-bit RW, r=6/w=2) accessed by sub_402E7850, sub_402E7850, sub_402E7850. |
| `+0x0B0` | `0xF01300B0` | ISP13_R0B0_RW | `rw` | 8/2 | `verified` | 1 | — | ISP_13 +0x0b0 (4-bit RW, r=8/w=2) accessed by sub_402E7850, sub_402E7850, sub_402E7850. |
| `+0x0B4` | `0xF01300B4` | ISP13_R0B4_RW | `rw` | 2/3 | `verified` | 1 | — | ISP_13 +0x0b4 (4-bit RW, r=2/w=3) accessed by sub_4000D3A8, sub_402E7850, sub_402E7850. |
| `+0x0B8` | `0xF01300B8` | ISP13_R0B8_RW | `rw` | 2/3 | `verified` | 1 | — | ISP_13 +0x0b8 (4-bit RW, r=2/w=3) accessed by sub_4000D3A8, sub_402E7850, sub_402E7850. |
| `+0x0BC` | `0xF01300BC` | ISP13_R0BC_RW | `rw` | 2/3 | `verified` | 1 | — | ISP_13 +0x0bc (4-bit RW, r=2/w=3) accessed by sub_4000D3A8, sub_402E7850, sub_402E7850. |

### ISP_15 (`0xF0150000` — 45 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0150000` | ISP15_R000_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 (AUDIO_PCM) +0x000: PCM playback FIFO word 0 packing samples [0,1] at (s0<<2)\|(s1<<1... |
| `+0x004` | `0xF0150004` | ISP15_R004_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 +0x004 (4-bit WO, r=0/w=2) accessed by sub_4000D51C, sub_402C8020. |
| `+0x008` | `0xF0150008` | ISP15_R008_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 +0x008 (4-bit WO, r=0/w=2) accessed by sub_4000D51C, sub_402C8020. |
| `+0x00C` | `0xF015000C` | ISP15_R00C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 +0x00c (4-bit WO, r=0/w=2) accessed by sub_4000D51C, sub_402C8020. |
| `+0x010` | `0xF0150010` | ISP15_R010_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 +0x010 (4-bit WO, r=0/w=2) accessed by sub_4000D51C, sub_402C8020. |
| `+0x014` | `0xF0150014` | ISP15_R014_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 +0x014 (4-bit WO, r=0/w=2) accessed by sub_4000D51C, sub_402C8020. |
| `+0x018` | `0xF0150018` | ISP15_R018_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 +0x018 (4-bit WO, r=0/w=2) accessed by sub_4000D51C, sub_402C8020. |
| `+0x01C` | `0xF015001C` | ISP15_R01C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 +0x01c (4-bit WO, r=0/w=2) accessed by sub_4000D51C, sub_402C8020. |
| `+0x020` | `0xF0150020` | ISP15_R020_RW | `rw` | 20/21 | `verified` | 1 | — | ISP_15 (AUDIO_PCM) +0x020: Audio control ([0] en, [4] idle/reset, [12] preserved, [20] ext c... |
| `+0x024` | `0xF0150024` | ISP15_R024_RW | `rw` | 3/11 | `verified` | 1 | — | ISP_15 +0x024: SAR ADC channel/clk enable bits [19:17] (0xE0000 in 0x40008964/8A5C) + audio ... |
| `+0x028` | `0xF0150028` | ISP15_R028_RW | `rw` | 1/15 | `verified` | 1 | — | ISP_15 +0x028 (4-bit RW, r=1/w=15) accessed by sub_4000D51C, sub_402C7A78, sub_402C7A78. |
| `+0x02C` | `0xF015002C` | ISP15_R02C_RW | `rw` | 1/2 | `verified` | 1 | — | ISP_15 +0x02c (4-bit RW, r=1/w=2) accessed by sub_4000D51C, sub_402C8A40, sub_402C8A40. |
| `+0x030` | `0xF0150030` | ISP15_R030_RW | `rw` | 2/10 | `verified` | 1 | — | ISP_15 +0x030: [12:0] ADC/audio clk select (0x10/0x17) + [30:16] 3x 5-bit BCLK dividers (liv... |
| `+0x034` | `0xF0150034` | ISP15_R034_RW | `rw` | 9/10 | `verified` | 1 | — | ISP_15 +0x034: 48 MHz audio sample-rate divider ([12:0]=div-1, [28:16]=(div*3/4)-1 in 0x4000... |
| `+0x038` | `0xF0150038` | ISP15_R038_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 +0x038: Audio half/quarter frame sync thresholds ([15:0]=(div>>1)-1, [31:16]=(div>>2)... |
| `+0x03C` | `0xF015003C` | ISP15_R03C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_15 +0x03c (4-bit WO, r=0/w=1) accessed by sub_4000D51C. |
| `+0x040` | `0xF0150040` | ISP15_R040_WO | `w` | 0/17 | `verified` | 0 | — | ISP_15 +0x040 (4-bit WO, r=0/w=17) accessed by sub_4000D51C, sub_402C78BC, sub_402C7A78. |
| `+0x044` | `0xF0150044` | ISP15_R044_WO | `w` | 0/8 | `verified` | 0 | — | ISP_15 +0x044 (4-bit WO, r=0/w=8) accessed by sub_4000D51C, sub_402C78BC, sub_402C7A78. |
| `+0x048` | `0xF0150048` | ISP15_R048_WO | `w` | 0/5 | `verified` | 0 | — | ISP_15 +0x048 (4-bit WO, r=0/w=5) accessed by sub_4000D51C, sub_402C78BC, sub_402C78BC. |
| `+0x04C` | `0xF015004C` | ISP15_R04C_RW | `rw` | 2/5 | `verified` | 1 | — | ISP_15 (AUDIO_PCM) +0x04C: Audio DMA ring start word offset ((addr-0x40000000)>>2, 0x402C962... |
| `+0x050` | `0xF0150050` | ISP15_R050_RW | `rw` | 3/5 | `verified` | 1 | — | ISP_15 (AUDIO_PCM) +0x050: Audio DMA ring end word offset ((end-0x40000000)>>2, 0x402C962C);... |
| `+0x054` | `0xF0150054` | ISP15_R054_RW | `rw` | 2/3 | `verified` | 1 | — | ISP_15 (AUDIO_PCM) +0x054: Audio DMA chunk/period size in words (8-aligned 40..8000 in 0x402... |
| `+0x058` | `0xF0150058` | ISP15_R058_RW | `rw` | 2/3 | `verified` | 1 | — | ISP_15 +0x058 (4-bit RW, r=2/w=3) accessed by sub_4000D51C, sub_402C8664, sub_402C8664. |
| `+0x05C` | `0xF015005C` | ISP15_R05C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 (AUDIO_PCM) +0x05C: Audio DMA ring wrap/watermark word offset (end_word - 0x10 in 0x4... |
| `+0x060` | `0xF0150060` | ISP15_R060_WO | `w` | 0/1 | `verified` | 0 | — | ISP_15 +0x060 (4-bit WO, r=0/w=1) accessed by sub_4000D51C. |
| `+0x070` | `0xF0150070` | ISP15_R070_WO | `w` | 0/6 | `verified` | 0 | — | ISP_15 +0x070 (4-bit WO, r=0/w=6) accessed by sub_4000D51C, sub_402C7A78, sub_402C7A78. |
| `+0x074` | `0xF0150074` | ISP15_R074_WO | `w` | 0/2 | `verified` | 0 | — | ISP_15 +0x074 (4-bit WO, r=0/w=2) accessed by sub_4000D51C, sub_402C8A40. |
| `+0x078` | `0xF0150078` | ISP15_R078_WO | `w` | 0/1 | `verified` | 0 | — | ISP_15 +0x078 (4-bit WO, r=0/w=1) accessed by sub_4000D51C. |
| `+0x07C` | `0xF015007C` | ISP15_R07C_RW | `rw` | 1/2 | `verified` | 1 | — | ISP_15 +0x07c (4-bit RW, r=1/w=2) accessed by sub_4000D51C, sub_402C8A40, sub_402C8A40. |
| `+0x080` | `0xF0150080` | ISP15_R080_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_15 (AUDIO_PCM) +0x080: Audio DMA IRQ status/flags; bit 20 (0x00100000) checked by irq26_... |
| `+0x090` | `0xF0150090` | ISP15_R090_RO | `r` | 2/0 | `verified` | 1 | — | ISP_15 (AUDIO_PCM) +0x090: PCM capture FIFO word 0 unpacking [9:2] and [25:18] bytes in 0x40... |
| `+0x094` | `0xF0150094` | ISP15_R094_RO | `r` | 2/0 | `verified` | 1 | — | ISP_15 +0x094 (4-bit RO, r=2/w=0) accessed by sub_402C8308, sub_402C8308. |
| `+0x098` | `0xF0150098` | ISP15_R098_RO | `r` | 2/0 | `verified` | 1 | — | ISP_15 +0x098 (4-bit RO, r=2/w=0) accessed by sub_402C8308, sub_402C8308. |
| `+0x09C` | `0xF015009C` | ISP15_R09C_RO | `r` | 2/0 | `verified` | 1 | — | ISP_15 +0x09c (4-bit RO, r=2/w=0) accessed by sub_402C8308, sub_402C8308. |
| `+0x0A0` | `0xF01500A0` | ISP15_R0A0_RO | `r` | 2/0 | `verified` | 1 | — | ISP_15 +0x0a0 (4-bit RO, r=2/w=0) accessed by sub_402C8308, sub_402C8308. |
| `+0x0A4` | `0xF01500A4` | ISP15_R0A4_RO | `r` | 2/0 | `verified` | 1 | — | ISP_15 +0x0a4 (4-bit RO, r=2/w=0) accessed by sub_402C8308, sub_402C8308. |
| `+0x0A8` | `0xF01500A8` | ISP15_R0A8_RO | `r` | 2/0 | `verified` | 1 | — | ISP_15 +0x0a8 (4-bit RO, r=2/w=0) accessed by sub_402C8308, sub_402C8308. |
| `+0x0AC` | `0xF01500AC` | ISP15_R0AC_RO | `r` | 2/0 | `verified` | 1 | — | ISP_15 +0x0ac (4-bit RO, r=2/w=0) accessed by sub_402C8308, sub_402C8308. |
| `+0x0B0` | `0xF01500B0` | ISP15_R0B0_RO | `r` | 3/0 | `verified` | 2 | — | ISP_15 +0x0B0: 10-bit SAR ADC Ch0 [9:0] & Ch1 [25:16] readback (0x400088B0, 0x40008A34); liv... |
| `+0x0B4` | `0xF01500B4` | ISP15_R0B4_RO | `r` | 2/0 | `verified` | 1 | — | ISP_15 +0x0B4: 10-bit SAR ADC Ch2 [9:0] & Ch3 [25:16] readback (0x400088B0); live PTP 0x03ED... |
| `+0x0C0` | `0xF01500C0` | ISP15_R0C0_RW | `rw` | 4/1 | `verified` | 1 | — | ISP_15 (AUDIO_PCM) +0x0C0: Audio DMA busy/active status bit 0 (polled by 0x402C8514, cleared... |
| `+0x0C4` | `0xF01500C4` | ISP15_R0C4_RO | `r` | 1/0 | `verified` | 1 | — | ISP_15 (AUDIO_PCM) +0x0C4: Audio A/V sync word pointer read by 0x402C9714 (called from VSYNC... |
| `+0x0C8` | `0xF01500C8` | ISP15_R0C8_RO | `r` | 1/0 | `verified` | 1 | — | ISP_15 (AUDIO_PCM) +0x0C8: Current audio DMA word pointer (0x402C9700); live PTP 0x00772694 ... |
| `+0x100` | `0xF0150100` | ISP15_R100_LIVE | `r` | 0/0 | `verified` | 1 | — | ISP_15 +0x100 (live USB-PTP 0x00001000): unreferenced upper-bank audio/ADC sub-block status/... |
| `+0x108` | `0xF0150108` | ISP15_R108_LIVE | `r` | 0/0 | `verified` | 2 | — | ISP_15 +0x108 (live USB-PTP 0x0EA51675): unreferenced upper-bank pair (3749, 5749), both < 6... |

### ISP_17 (`0xF0170000` — 20 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0170000` | ISP17_R000_WO | `w` | 0/1 | `verified` | 1 | — | ISP_17 +0x000 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x004` | `0xF0170004` | ISP17_R004_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x004 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x008` | `0xF0170008` | ISP17_R008_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x008 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x00C` | `0xF017000C` | ISP17_R00C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x00c (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x010` | `0xF0170010` | ISP17_R010_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x010 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x014` | `0xF0170014` | ISP17_R014_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x014 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x018` | `0xF0170018` | ISP17_R018_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x018 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x01C` | `0xF017001C` | ISP17_R01C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x01c (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x020` | `0xF0170020` | ISP17_R020_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x020 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x024` | `0xF0170024` | ISP17_R024_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x024 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x028` | `0xF0170028` | ISP17_R028_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x028 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x02C` | `0xF017002C` | ISP17_R02C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x02c (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x030` | `0xF0170030` | ISP17_R030_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x030 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x034` | `0xF0170034` | ISP17_R034_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x034 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x038` | `0xF0170038` | ISP17_R038_WO | `w` | 0/1 | `verified` | 1 | — | ISP_17 +0x038 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x03C` | `0xF017003C` | ISP17_R03C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x03c (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x040` | `0xF0170040` | ISP17_R040_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x040 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x044` | `0xF0170044` | ISP17_R044_WO | `w` | 0/1 | `verified` | 0 | — | ISP_17 +0x044 (4-bit WO, r=0/w=1) accessed by sub_4000D690. |
| `+0x050` | `0xF0170050` | ISP17_R050_LIVE | `r` | 0/0 | `verified` | 2 | — | ISP_17 +0x050 (live USB-PTP 0x0FFF0000): unreferenced 12-bit upper-bank reset default [27:16... |
| `+0x068` | `0xF0170068` | ISP17_R068_LIVE | `r` | 0/0 | `verified` | 1 | — | ISP_17 +0x068 (live USB-PTP 0x0FFF0000): unreferenced 12-bit upper-bank reset default [27:16... |

### DISP_18 (`0xF0180000` — 49 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0180000` | DISP18_WIN_CTRL0 | `rw` | 9/7 | `verified` | 1 | `MMIO_DISP18_RAW_CTRL`, `MMIO_VIDEO_DAC_CTRL` | DISP_18 core display/OSD window control 0 (0x4000D774 / 0x40042D50). |
| `+0x004` | `0xF0180004` | DISP18_WIN_CTRL1 | `rw` | 25/9 | `verified` | 1 | — | DISP_18 core display/OSD window control 1 (0x4000D774 / 0x40042D50). |
| `+0x008` | `0xF0180008` | DISP18_WIN_XSTART | `w` | 0/8 | `verified` | 0 | `MMIO_DISP18_RAW_HEIGHT` | DISP_18 window horizontal/origin config 0 (0x4004312C). |
| `+0x00C` | `0xF018000C` | DISP18_WIN_YSTART | `rw` | 12/11 | `verified` | 1 | `MMIO_DISP18_RAW_BURST` | DISP_18 window vertical/format config 1 (0x40042D50 / 0x40042F4C). |
| `+0x010` | `0xF0180010` | DISP18_WIN_XEND | `w` | 0/13 | `verified` | 0 | `MMIO_DISP18_RAW_XFER` | DISP_18 window X end / stride config (0x40042D50 / 0x40042F4C). |
| `+0x014` | `0xF0180014` | DISP18_WIN_YEND | `w` | 0/8 | `verified` | 0 | `MMIO_DISP18_RAW_MODE` | DISP_18 window Y end / crop config (0x4004312C). |
| `+0x018` | `0xF0180018` | DISP18_WIN_OFFSET_X | `w` | 0/9 | `verified` | 0 | `MMIO_DISP18_RAW_DST0` | DISP_18 window auxiliary X/bank offset (0x4004312C / 0x40043870). |
| `+0x01C` | `0xF018001C` | DISP18_WIN_OFFSET_Y | `w` | 0/7 | `verified` | 0 | `MMIO_DISP18_RAW_DST1` | DISP_18 window auxiliary Y/bank offset (0x4004312C / 0x40043870). |
| `+0x020` | `0xF0180020` | DISP18_R020_WO | `w` | 0/4 | `verified` | 0 | `MMIO_DISP18_RAW_DST2` | DISP_18 +0x020 (4-bit WO, r=0/w=4) accessed by sub_40045548, sub_40045548, sub_40045548. |
| `+0x024` | `0xF0180024` | DISP18_R024_WO | `w` | 0/3 | `verified` | 0 | `MMIO_DISP18_RAW_DST3` | DISP_18 +0x024 (4-bit WO, r=0/w=3) accessed by sub_40045548, sub_40045548, sub_40045CF0. |
| `+0x028` | `0xF0180028` | DISP18_R028_WO | `w` | 0/3 | `verified` | 0 | `MMIO_DISP18_RAW_DST4` | DISP_18 +0x028 (4-bit WO, r=0/w=3) accessed by sub_40045548, sub_40045548, sub_40045CF0. |
| `+0x02C` | `0xF018002C` | DISP18_R02C_WO | `w` | 0/3 | `verified` | 0 | `MMIO_DISP18_RAW_DST5` | DISP_18 +0x02c (4-bit WO, r=0/w=3) accessed by sub_40045548, sub_40045548, sub_40045CF0. |
| `+0x040` | `0xF0180040` | DISP18_R040_WO | `w` | 0/4 | `verified` | 0 | `MMIO_DISP18_RAW_R040` | DISP_18 +0x040 (4-bit WO, r=0/w=4) accessed by sub_4000D774, sub_40042D50, sub_402D2908. |
| `+0x044` | `0xF0180044` | DISP18_R044_WO | `w` | 0/2 | `verified` | 0 | — | DISP_18 +0x044 (4-bit WO, r=0/w=2) accessed by sub_4000D774, sub_40042FA8. |
| `+0x048` | `0xF0180048` | DISP18_R048_WO | `w` | 0/2 | `verified` | 0 | — | DISP_18 +0x048 (4-bit WO, r=0/w=2) accessed by sub_4000D774, sub_40042FA8. |
| `+0x04C` | `0xF018004C` | DISP18_R04C_WO | `w` | 0/2 | `verified` | 0 | — | DISP_18 +0x04c (4-bit WO, r=0/w=2) accessed by sub_4000D774, sub_40042FA8. |
| `+0x050` | `0xF0180050` | DISP18_R050_WO | `w` | 0/2 | `verified` | 0 | — | DISP_18 +0x050 (4-bit WO, r=0/w=2) accessed by sub_4000D774, sub_40042FA8. |
| `+0x054` | `0xF0180054` | DISP18_R054_WO | `w` | 0/2 | `verified` | 0 | — | DISP_18 +0x054 (4-bit WO, r=0/w=2) accessed by sub_4000D774, sub_40042FA8. |
| `+0x058` | `0xF0180058` | DISP18_R058_WO | `w` | 0/2 | `verified` | 0 | `MMIO_DISP18_R058` | DISP_18 +0x058 (4-bit WO, r=0/w=2) accessed by sub_4000D774, sub_402D2908. |
| `+0x05C` | `0xF018005C` | DISP18_R05C_LIVE | `r` | 0/0 | `verified` | 1 | — | DISP_18 +0x05c (undocumented in static Section 1 scan; live read-only USB-PTP IRQ04 sweep re... |
| `+0x060` | `0xF0180060` | DISP_PLANE_CTRL | `rw` | 16/21 | `verified` | 1 | `MMIO_DISP_PLANE_CTRL` | Display Plane enable/control: bit 0=Plane 0 enable, bit 4=Plane 1 (OSD) enable (0x402E6A18/0... |
| `+0x064` | `0xF0180064` | DISP_PLANE0_FMT_FLAGS | `rw` | 51/32 | `verified` | 1 | `MMIO_DISP18_R064` | Display Plane 0 format/endian/chroma flags: nibbles [24,20,16,12,8,4,0] (0x402E6A18). |
| `+0x068` | `0xF0180068` | DISP_PLANE0_WIDTH | `rw` | 13/8 | `verified` | 1 | `MMIO_DISP18_R068` | Display Plane 0 width [12:0] (0x402E6A18). |
| `+0x06C` | `0xF018006C` | DISP_PLANE0_HEIGHT | `rw` | 1/8 | `verified` | 1 | `MMIO_DISP18_R06C` | Display Plane 0 height [11:0] (0x402E6A18). |
| `+0x070` | `0xF0180070` | DISP_PLANE0_STRIDE | `rw` | 11/9 | `verified` | 1 | `MMIO_DISP18_R070` | Display Plane 0 stride [8:0] (0x402E6A18). |
| `+0x074` | `0xF0180074` | DISP18_R074_RW | `rw` | 1/8 | `verified` | 1 | `MMIO_DISP18_R074` | DISP_18 +0x074 (4-bit RW, r=1/w=8) accessed by sub_4000D774, sub_402D2D68, sub_402D6ECC. |
| `+0x078` | `0xF0180078` | DISP_PLANE0_BASE0 | `rw` | 1/10 | `verified` | 1 | `MMIO_DISP_PLANE0_BASE0` | Display Plane 0 primary SDRAM base [24:0] (0x402E6A18). |
| `+0x07C` | `0xF018007C` | DISP_PLANE0_BASE1 | `rw` | 1/10 | `verified` | 1 | `MMIO_DISP_PLANE0_BASE1` | Display Plane 0 secondary SDRAM base [24:0] (0x402E6A18). |
| `+0x080` | `0xF0180080` | DISP_PLANE0_POS | `rw` | 1/9 | `verified` | 1 | `MMIO_DISP18_R080` | Display Plane 0 window position: (y[8:0]<<16) \| x[8:0] (0x402E6A18). |
| `+0x084` | `0xF0180084` | DISP_PLANE0_BLEND_FLAGS | `rw` | 2/9 | `verified` | 1 | `MMIO_DISP18_R084` | Display Plane 0 blend/alpha flags: nibbles [12,8,4,0] (0x402E6A18). |
| `+0x088` | `0xF0180088` | DISP_PLANE0_CROP_FLAGS | `rw` | 4/2 | `verified` | 1 | — | Display Plane 0 crop/mirror flags: nibbles [4,0] (0x402E6A18). |
| `+0x08C` | `0xF018008C` | DISP_PLANE0_BASE2 | `rw` | 2/1 | `verified` | 1 | — | Display Plane 0 tertiary SDRAM base [24:0] (0x402E6A18). |
| `+0x090` | `0xF0180090` | DISP18_R090_RO | `r` | 1/0 | `verified` | 1 | `MMIO_DISP18_R090_RO` | DISP_18 +0x090 (4-bit RO, r=1/w=0) accessed by sub_402E1BBC. |
| `+0x094` | `0xF0180094` | DISP18_R094_RW | `rw` | 1/1 | `verified` | 1 | — | DISP_18 +0x094 (4-bit RW, r=1/w=1) accessed by sub_402E6A18, sub_402E6A18. |
| `+0x098` | `0xF0180098` | DISP18_R098_RW | `rw` | 1/1 | `verified` | 1 | — | DISP_18 +0x098 (4-bit RW, r=1/w=1) accessed by sub_402E6A18, sub_402E6A18. |
| `+0x09C` | `0xF018009C` | DISP18_R09C_RW | `rw` | 1/1 | `verified` | 1 | — | DISP_18 +0x09c (4-bit RW, r=1/w=1) accessed by sub_402E6A18, sub_402E6A18. |
| `+0x0A0` | `0xF01800A0` | DISP_PLANE1_FMT_FLAGS | `rw` | 36/18 | `verified` | 1 | `MMIO_DISP18_R0A0` | Display Plane 1 (OSD) format/mode flags: nibbles [24,20,16,12,8,4,0] (0x402E707C). |
| `+0x0A4` | `0xF01800A4` | DISP_PLANE1_WIDTH | `rw` | 13/5 | `verified` | 1 | `MMIO_DISP18_R0A4` | Display Plane 1 (OSD) width [11:0] (0x402E707C). |
| `+0x0A8` | `0xF01800A8` | DISP_PLANE1_HEIGHT | `rw` | 3/4 | `verified` | 1 | `MMIO_DISP18_R0A8` | Display Plane 1 (OSD) height [11:0] (0x402E707C). |
| `+0x0AC` | `0xF01800AC` | DISP_PLANE1_STRIDE | `rw` | 5/5 | `verified` | 1 | `MMIO_DISP18_R0AC` | Display Plane 1 (OSD) stride [8:0] (0x402E707C). |
| `+0x0B0` | `0xF01800B0` | DISP_PLANE1_ALPHA_XOFF | `rw` | 1/4 | `verified` | 1 | `MMIO_DISP18_R0B0` | Display Plane 1 (OSD) alpha/X-offset [5:0] (0x402E707C). |
| `+0x0B4` | `0xF01800B4` | DISP_PLANE1_BASE0 | `rw` | 1/4 | `verified` | 1 | `MMIO_DISP_PLANE1_BASE0` | Display Plane 1 (OSD) primary SDRAM base [24:0] (0x402E707C). |
| `+0x0B8` | `0xF01800B8` | DISP_PLANE1_BASE1 | `rw` | 1/4 | `verified` | 1 | `MMIO_DISP_PLANE1_BASE1` | Display Plane 1 (OSD) secondary SDRAM base [24:0] (0x402E707C). |
| `+0x0BC` | `0xF01800BC` | DISP_PLANE_COMMIT | `rw` | 11/12 | `verified` | 1 | `MMIO_DISP_PLANE_COMMIT` | Display Plane commit/blend: bit 0=Plane 1 latch, bit 4=Plane 0 latch, bit 8=Plane 1 alpha (0... |
| `+0x0C0` | `0xF01800C0` | DISP_PLANE1_POS | `rw` | 2/5 | `verified` | 1 | `MMIO_DISP18_R0C0` | Display Plane 1 (OSD) window position: (y[8:0]<<16) \| x[8:0] (0x402E707C). |
| `+0x0C4` | `0xF01800C4` | DISP_PLANE1_BLEND_FLAGS | `rw` | 6/2 | `verified` | 1 | — | Display Plane 1 (OSD) blend/alpha flags: bits [20,16,12,8,4,1:0] (0x402E707C). |
| `+0x0C8` | `0xF01800C8` | DISP18_R0C8_RO | `r` | 1/0 | `verified` | 1 | — | DISP_18 +0x0c8 (4-bit RO, r=1/w=0) accessed by sub_402E1BBC. |
| `+0x0D0` | `0xF01800D0` | DISP18_CLK_PWR_CTRL | `rw` | 74/19 | `verified` | 2 | `MMIO_DISP18_RAW_ROUTE` | DISP_18 display clock/power control updated alongside SYS_CLK (0x40009A34 / 0x4000D774). |
| `+0x0E0` | `0xF01800E0` | DISP18_COMMIT_LATCH | `rw` | 28/34 | `verified` | 1 | `MMIO_DISP18_RAW_STAT` | DISP_18 global commit/enable register updated by 0x40009A34 and 0x4004312C. |

### ISP_19 (`0xF0190000` — 103 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF0190000` | ISP19_R000_RW | `rw` | 13/1 | `verified` | 2 | — | ISP_19 +0x000 (4-bit RW, r=13/w=1) accessed by sub_40009A34, sub_40009BD0, disp_swap_osd_pla... |
| `+0x004` | `0xF0190004` | ISP19_R004_WO | `w` | 0/2 | `verified` | 0 | — | ISP_19 +0x004 (4-bit WO, r=0/w=2) accessed by sub_4000D8F4, sub_402B2924. |
| `+0x008` | `0xF0190008` | ISP19_R008_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x008 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x00C` | `0xF019000C` | ISP19_R00C_RW | `rw` | 8/1 | `verified` | 1 | — | ISP_19 +0x00c (4-bit RW, r=8/w=1) accessed by sub_4000D8F4, sub_402B1284, sub_402B1DD8. |
| `+0x010` | `0xF0190010` | ISP19_PLANE_EN_MODE | `rw` | 7/9 | `verified` | 2 | — | ISP_19 plane enable/mode register: bits [5:4,1:0] (0x33) control Plane 0 (& 0xFFFFFFCC in 0x... |
| `+0x014` | `0xF0190014` | ISP19_R014_RO | `r` | 1/0 | `verified` | 1 | — | ISP_19 +0x014 (4-bit RO, r=1/w=0) accessed by sub_400B2244. |
| `+0x01C` | `0xF019001C` | ISP19_R01C_RO | `r` | 7/0 | `verified` | 1 | — | ISP_19 +0x01c (4-bit RO, r=7/w=0) accessed by sub_402B1284, sub_402B1284, sub_402C0E60. |
| `+0x020` | `0xF0190020` | ISP19_PLANE0_BASE0 | `rw` | 1/9 | `verified` | 1 | — | ISP_19 primary plane 0 primary base as 32-bit word offset (sdram_addr - 0x40000000) >> 2 (0x... |
| `+0x024` | `0xF0190024` | ISP19_PLANE0_BASE1 | `rw` | 1/9 | `verified` | 1 | — | ISP_19 primary plane 0 secondary base as 32-bit word offset (sdram_addr - 0x40000000) >> 2 (... |
| `+0x028` | `0xF0190028` | ISP19_PLANE0_STRIDE | `rw` | 8/4 | `verified` | 1 | — | ISP_19 primary plane 0 line stride in 32-bit words (0x4000D8F4 / 0x402B1284). |
| `+0x02C` | `0xF019002C` | ISP19_R02C_WO | `w` | 0/21 | `verified` | 0 | — | ISP_19 +0x02c (4-bit WO, r=0/w=21) accessed by sub_4000D8F4, sub_402B1284, sub_402B1284. |
| `+0x030` | `0xF0190030` | ISP19_R030_RW | `rw` | 21/21 | `verified` | 1 | — | ISP_19 +0x030 (4-bit RW, r=21/w=21) accessed by sub_4000D8F4, sub_402B1284, sub_402B1284. |
| `+0x034` | `0xF0190034` | ISP19_R034_RW | `rw` | 2/25 | `verified` | 1 | — | ISP_19 +0x034 (4-bit RW, r=2/w=25) accessed by sub_4000D8F4, sub_402B1284, sub_402B1284. |
| `+0x038` | `0xF0190038` | ISP19_R038_RW | `rw` | 27/6 | `verified` | 1 | — | ISP_19 +0x038 (4-bit RW, r=27/w=6) accessed by sub_4000D8F4, sub_402B1284, sub_402B1284. |
| `+0x03C` | `0xF019003C` | ISP19_R03C_RW | `rw` | 22/7 | `verified` | 1 | — | ISP_19 +0x03c (4-bit RW, r=22/w=7) accessed by sub_4000D8F4, sub_402B1284, sub_402B1284. |
| `+0x040` | `0xF0190040` | ISP19_R040_RW | `rw` | 14/5 | `verified` | 1 | — | ISP_19 +0x040 (4-bit RW, r=14/w=5) accessed by sub_4000D8F4, sub_402B1284, sub_402B1DD8. |
| `+0x044` | `0xF0190044` | ISP19_R044_RW | `rw` | 33/5 | `verified` | 1 | — | ISP_19 +0x044 (4-bit RW, r=33/w=5) accessed by sub_4000D8F4, sub_402B1284, sub_402B1284. |
| `+0x050` | `0xF0190050` | ISP19_R050_WO | `w` | 0/2 | `verified` | 0 | — | ISP_19 +0x050 (4-bit WO, r=0/w=2) accessed by sub_402BE630, sub_402C0E60. |
| `+0x054` | `0xF0190054` | ISP19_R054_WO | `w` | 0/2 | `verified` | 0 | — | ISP_19 +0x054 (4-bit WO, r=0/w=2) accessed by sub_402BE630, sub_402C0E60. |
| `+0x058` | `0xF0190058` | ISP19_R058_WO | `w` | 0/4 | `verified` | 0 | — | ISP_19 +0x058 (4-bit WO, r=0/w=4) accessed by sub_4000D8F4, sub_402BE630, sub_402C0E60. |
| `+0x05C` | `0xF019005C` | ISP19_R05C_WO | `w` | 0/27 | `verified` | 0 | — | ISP_19 +0x05c (4-bit WO, r=0/w=27) accessed by sub_4000D8F4, sub_402C0E60, sub_402C0E60. |
| `+0x060` | `0xF0190060` | ISP19_R060_RW | `rw` | 17/16 | `verified` | 1 | — | ISP_19 +0x060 (4-bit RW, r=17/w=16) accessed by sub_4000D8F4, sub_402BE630, sub_402BE630. |
| `+0x064` | `0xF0190064` | ISP19_R064_WO | `w` | 0/14 | `verified` | 0 | — | ISP_19 +0x064 (4-bit WO, r=0/w=14) accessed by sub_4000D8F4, sub_402BE630, sub_402C0E60. |
| `+0x068` | `0xF0190068` | ISP19_R068_RW | `rw` | 14/18 | `verified` | 1 | — | ISP_19 +0x068 (4-bit RW, r=14/w=18) accessed by sub_4000D8F4, sub_402BE630, sub_402BE630. |
| `+0x06C` | `0xF019006C` | ISP19_R06C_RW | `rw` | 16/14 | `verified` | 1 | — | ISP_19 +0x06c (4-bit RW, r=16/w=14) accessed by sub_4000D8F4, sub_402BE630, sub_402BE630. |
| `+0x070` | `0xF0190070` | ISP19_R070_RW | `rw` | 2/5 | `verified` | 1 | — | ISP_19 +0x070 (4-bit RW, r=2/w=5) accessed by sub_4000D8F4, sub_402BE630, sub_402BE630. |
| `+0x074` | `0xF0190074` | ISP19_R074_RW | `rw` | 14/5 | `verified` | 1 | — | ISP_19 +0x074 (4-bit RW, r=14/w=5) accessed by sub_4000D8F4, sub_402BE630, sub_402BE630. |
| `+0x080` | `0xF0190080` | ISP19_OSD1_BASE | `w` | 0/3 | `verified` | 0 | — | ISP_19 OSD/overlay plane base as 32-bit word offset (sdram_addr - 0x40000000) >> 2 (0x402B4F... |
| `+0x088` | `0xF0190088` | ISP19_OSD1_STRIDE | `rw` | 4/2 | `verified` | 1 | — | ISP_19 OSD/overlay plane line stride in 32-bit words (0x4000D8F4 / 0x402B3F58). |
| `+0x08C` | `0xF019008C` | ISP19_R08C_WO | `w` | 0/7 | `verified` | 0 | — | ISP_19 +0x08c (4-bit WO, r=0/w=7) accessed by sub_4000D8F4, sub_402B3F58, sub_402B3F58. |
| `+0x090` | `0xF0190090` | ISP19_R090_RW | `rw` | 7/7 | `verified` | 1 | — | ISP_19 +0x090 (4-bit RW, r=7/w=7) accessed by sub_4000D8F4, sub_402B3F58, sub_402B3F58. |
| `+0x094` | `0xF0190094` | ISP19_R094_RW | `rw` | 1/7 | `verified` | 1 | — | ISP_19 +0x094 (4-bit RW, r=1/w=7) accessed by sub_4000D8F4, sub_402B3F58, sub_402B3F58. |
| `+0x098` | `0xF0190098` | ISP19_R098_RW | `rw` | 7/2 | `verified` | 1 | — | ISP_19 +0x098 (4-bit RW, r=7/w=2) accessed by sub_4000D8F4, sub_402B3F58, sub_402B3F58. |
| `+0x09C` | `0xF019009C` | ISP19_R09C_RW | `rw` | 3/2 | `verified` | 1 | — | ISP_19 +0x09c (4-bit RW, r=3/w=2) accessed by sub_4000D8F4, sub_402B3F58, sub_402B3F58. |
| `+0x0A0` | `0xF01900A0` | ISP19_R0A0_RW | `rw` | 1/2 | `verified` | 1 | — | ISP_19 +0x0a0 (4-bit RW, r=1/w=2) accessed by sub_4000D8F4, sub_402B3F58, sub_402B4C88. |
| `+0x0A4` | `0xF01900A4` | ISP19_R0A4_RW | `rw` | 7/2 | `verified` | 1 | — | ISP_19 +0x0a4 (4-bit RW, r=7/w=2) accessed by sub_4000D8F4, sub_402B3F58, sub_402B3F58. |
| `+0x0B0` | `0xF01900B0` | ISP19_OSD2_BASE | `w` | 0/2 | `verified` | 0 | — | ISP_19 auxiliary overlay plane base as 32-bit word offset (sdram_addr - 0x40000000) >> 2 (0x... |
| `+0x0B8` | `0xF01900B8` | ISP19_R0B8_WO | `w` | 0/6 | `verified` | 0 | — | ISP_19 +0x0b8 (4-bit WO, r=0/w=6) accessed by sub_4000D8F4, sub_402B3F58, sub_402B3F58. |
| `+0x0BC` | `0xF01900BC` | ISP19_R0BC_WO | `w` | 0/8 | `verified` | 0 | — | ISP_19 +0x0bc (4-bit WO, r=0/w=8) accessed by sub_4000D8F4, sub_402B3F58, sub_402B3F58. |
| `+0x0C0` | `0xF01900C0` | ISP19_R0C0_RW | `rw` | 1/3 | `verified` | 1 | — | ISP_19 +0x0c0 (4-bit RW, r=1/w=3) accessed by sub_4000D8F4, sub_402B3F58, sub_402C3338. |
| `+0x0C4` | `0xF01900C4` | ISP19_R0C4_WO | `w` | 0/3 | `verified` | 0 | — | ISP_19 +0x0c4 (4-bit WO, r=0/w=3) accessed by sub_4000D8F4, sub_402B3F58, sub_402C3338. |
| `+0x0C8` | `0xF01900C8` | ISP19_R0C8_RW | `rw` | 2/7 | `verified` | 1 | — | ISP_19 +0x0c8 (4-bit RW, r=2/w=7) accessed by sub_4000D8F4, sub_402B4C88, sub_402B4C88. |
| `+0x0CC` | `0xF01900CC` | ISP19_R0CC_WO | `w` | 0/3 | `verified` | 0 | — | ISP_19 +0x0cc (4-bit WO, r=0/w=3) accessed by sub_4000D8F4, sub_402B4C88, sub_402C35B4. |
| `+0x0D0` | `0xF01900D0` | ISP19_R0D0_RW | `rw` | 1/3 | `verified` | 1 | — | ISP_19 +0x0d0 (4-bit RW, r=1/w=3) accessed by sub_4000D8F4, sub_402B4C88, sub_402C3338. |
| `+0x0D4` | `0xF01900D4` | ISP19_R0D4_RW | `rw` | 2/3 | `verified` | 1 | — | ISP_19 +0x0d4 (4-bit RW, r=2/w=3) accessed by sub_4000D8F4, sub_402B4C88, sub_402C3338. |
| `+0x0E0` | `0xF01900E0` | ISP19_SCANOUT_LATCH0 | `rw` | 6/5 | `verified` | 1 | — | ISP_19 scanout shadow/latch control 0 (e.g. 0x00010FFF in 0x402B3F58 / 0x4000D8F4). |
| `+0x0E4` | `0xF01900E4` | ISP19_SCANOUT_LATCH1 | `rw` | 6/6 | `verified` | 1 | — | ISP_19 scanout shadow/latch control 1 (e.g. 0x000101FF in 0x402B3F58 / 0x4000D8F4). |
| `+0x0F0` | `0xF01900F0` | ISP19_R0F0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x0f0 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x0F4` | `0xF01900F4` | ISP19_R0F4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x0f4 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x0F8` | `0xF01900F8` | ISP19_R0F8_WO | `w` | 0/3 | `verified` | 0 | — | ISP_19 +0x0f8 (4-bit WO, r=0/w=3) accessed by sub_4000D8F4, sub_402C5068, sub_402C5238. |
| `+0x0FC` | `0xF01900FC` | ISP19_R0FC_WO | `w` | 0/3 | `verified` | 0 | — | ISP_19 +0x0fc (4-bit WO, r=0/w=3) accessed by sub_4000D8F4, sub_402C5068, sub_402C5238. |
| `+0x100` | `0xF0190100` | ISP19_R100_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x100 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x104` | `0xF0190104` | ISP19_R104_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x104 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x108` | `0xF0190108` | ISP19_R108_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x108 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x10C` | `0xF019010C` | ISP19_R10C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x10c (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x110` | `0xF0190110` | ISP19_R110_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x110 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x114` | `0xF0190114` | ISP19_R114_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x114 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x118` | `0xF0190118` | ISP19_R118_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x118 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x11C` | `0xF019011C` | ISP19_R11C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x11c (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x120` | `0xF0190120` | ISP19_R120_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x120 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x124` | `0xF0190124` | ISP19_R124_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x124 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x128` | `0xF0190128` | ISP19_R128_WO | `w` | 0/1 | `verified` | 0 | — | ISP_19 +0x128 (4-bit WO, r=0/w=1) accessed by sub_4000D8F4. |
| `+0x130` | `0xF0190130` | ISP19_R130_RW | `rw` | 30/30 | `verified` | 1 | — | ISP_19 +0x130 (4-bit RW, r=30/w=30) accessed by sub_4000D8F4, sub_402BE630, sub_402BE630. |
| `+0x134` | `0xF0190134` | ISP19_OSD_FMT_CTRL | `rw` | 3/8 | `verified` | 1 | — | ISP_19 OSD format control: bit 12 (0x1000) enables 4bpp CLUT4 mode (0x402C5588). |
| `+0x140` | `0xF0190140` | ISP19_OSD1_ALPHA_LO | `rw` | 1/3 | `verified` | 1 | — | ISP_19 OSD1 CLUT4 nibble-packed alpha (0..8) for palette indices 0..7 (0x400D3F70 / 0x402C4F... |
| `+0x144` | `0xF0190144` | ISP19_OSD1_ALPHA_HI | `rw` | 1/2 | `verified` | 1 | — | ISP_19 OSD1 CLUT4 nibble-packed alpha (0..8) for palette indices 8..15 (0x400D3F70 / 0x402C4... |
| `+0x148` | `0xF0190148` | ISP19_OSD2_ALPHA_LO | `rw` | 1/2 | `verified` | 1 | — | ISP_19 OSD2 CLUT4 nibble-packed alpha (0..8) for palette indices 0..7 (0x400D4068 / 0x402C50... |
| `+0x14C` | `0xF019014C` | ISP19_OSD2_ALPHA_HI | `rw` | 1/2 | `verified` | 1 | — | ISP_19 OSD2 CLUT4 nibble-packed alpha (0..8) for palette indices 8..15 (0x400D4068 / 0x402C5... |
| `+0x150` | `0xF0190150` | ISP19_R150_WO | `w` | 0/1 | `inferred` | 0 | — | ISP_19 +0x150 (WO, r=0/w=1) found by static const-prop + unicorn boot trace at 0x4000e01c; u... |
| `+0x154` | `0xF0190154` | ISP19_R154_WO | `w` | 0/2 | `verified` | 0 | — | ISP_19 +0x154 (4-bit WO, r=0/w=2) accessed by sub_402C5068, sub_402C5238. |
| `+0x158` | `0xF0190158` | ISP19_R158_WO | `w` | 0/2 | `verified` | 0 | — | ISP_19 +0x158 (4-bit WO, r=0/w=2) accessed by sub_402C5068, sub_402C5238. |
| `+0x15C` | `0xF019015C` | ISP19_R15C_WO | `w` | 0/2 | `verified` | 0 | — | ISP_19 +0x15c (4-bit WO, r=0/w=2) accessed by sub_402C5068, sub_402C5238. |
| `+0x160` | `0xF0190160` | ISP19_LCD_TIMING0 | `w` | 0/2 | `verified` | 0 | — | ISP_19 LCD horizontal timing/sync config (0x121 when LCD timing enabled in 0x402B11EC). |
| `+0x164` | `0xF0190164` | ISP19_LCD_TIMING1 | `w` | 0/2 | `verified` | 0 | — | ISP_19 LCD frame/active window timing (0x008E0255 in 0x402B11EC). |
| `+0x168` | `0xF0190168` | ISP19_LCD_TIMING_EN | `w` | 0/8 | `verified` | 0 | — | ISP_19 LCD timing enable/mode control (0x11 enabled, 0 disabled in 0x402B11EC). |
| `+0x170` | `0xF0190170` | ISP19_R170_WO | `w` | 0/4 | `inferred` | 0 | — | ISP_19 +0x170 (WO, r=0/w=4) found by static const-prop + unicorn boot trace at 0x4000e070, 0... |
| `+0x174` | `0xF0190174` | ISP19_R174_WO | `w` | 0/2 | `inferred` | 0 | — | ISP_19 +0x174 (WO, r=0/w=2) found by static const-prop + unicorn boot trace at 0x4000e07c, 0... |
| `+0x178` | `0xF0190178` | ISP19_LCD_SCAN_MODE | `—` | 0/0 | `verified` | 0 | — | ISP_19 LCD vs video scan mode select (0x30 in 0x402B0998). |
| `+0x180` | `0xF0190180` | ISP19_R180_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x180 (RW, r=4/w=4) found by static const-prop at 0x402aebb4, 0x402aebd0, 0x402aec2c... |
| `+0x184` | `0xF0190184` | ISP19_R184_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x184 (RW, r=4/w=4) found by static const-prop at 0x402aee28, 0x402aee44, 0x402aeea0... |
| `+0x188` | `0xF0190188` | ISP19_R188_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x188 (RW, r=4/w=4) found by static const-prop at 0x402af09c, 0x402af0b8, 0x402af114... |
| `+0x18C` | `0xF019018C` | ISP19_R18C_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x18c (RW, r=4/w=4) found by static const-prop at 0x402af310, 0x402af32c, 0x402af388... |
| `+0x190` | `0xF0190190` | ISP19_R190_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x190 (RW, r=4/w=4) found by static const-prop at 0x402aebd8, 0x402aebf4, 0x402aec64... |
| `+0x194` | `0xF0190194` | ISP19_R194_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x194 (RW, r=4/w=4) found by static const-prop at 0x402aee4c, 0x402aee68, 0x402aeed8... |
| `+0x198` | `0xF0190198` | ISP19_R198_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x198 (RW, r=4/w=4) found by static const-prop at 0x402af0c0, 0x402af0dc, 0x402af14c... |
| `+0x19C` | `0xF019019C` | ISP19_R19C_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x19c (RW, r=4/w=4) found by static const-prop at 0x402af334, 0x402af350, 0x402af3c0... |
| `+0x1A0` | `0xF01901A0` | ISP19_R1A0_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x1a0 (RW, r=4/w=4) found by static const-prop at 0x402aebfc, 0x402aec18, 0x402aec9c... |
| `+0x1A4` | `0xF01901A4` | ISP19_R1A4_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x1a4 (RW, r=4/w=4) found by static const-prop at 0x402aee70, 0x402aee8c, 0x402aef10... |
| `+0x1A8` | `0xF01901A8` | ISP19_R1A8_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x1a8 (RW, r=4/w=4) found by static const-prop at 0x402af0e4, 0x402af100, 0x402af184... |
| `+0x1AC` | `0xF01901AC` | ISP19_R1AC_RW | `rw` | 4/4 | `inferred` | 1 | — | ISP_19 +0x1ac (RW, r=4/w=4) found by static const-prop at 0x402af358, 0x402af374, 0x402af3f8... |
| `+0x1B0` | `0xF01901B0` | ISP19_R1B0_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1b0 (4-bit RW, r=1/w=1) accessed by sub_402B007C, sub_402B007C. |
| `+0x1B4` | `0xF01901B4` | ISP19_R1B4_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1b4 (4-bit RW, r=1/w=1) accessed by sub_402B007C, sub_402B007C. |
| `+0x1B8` | `0xF01901B8` | ISP19_R1B8_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1b8 (4-bit RW, r=1/w=1) accessed by sub_402B007C, sub_402B007C. |
| `+0x1BC` | `0xF01901BC` | ISP19_R1BC_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1bc (4-bit RW, r=1/w=1) accessed by sub_402B03BC, sub_402B03BC. |
| `+0x1C0` | `0xF01901C0` | ISP19_R1C0_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1c0 (4-bit RW, r=1/w=1) accessed by sub_402B007C, sub_402B007C. |
| `+0x1C4` | `0xF01901C4` | ISP19_R1C4_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1c4 (4-bit RW, r=1/w=1) accessed by sub_402B007C, sub_402B007C. |
| `+0x1C8` | `0xF01901C8` | ISP19_R1C8_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1c8 (4-bit RW, r=1/w=1) accessed by sub_402B007C, sub_402B007C. |
| `+0x1CC` | `0xF01901CC` | ISP19_R1CC_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1cc (4-bit RW, r=1/w=1) accessed by sub_402B03BC, sub_402B03BC. |
| `+0x1D0` | `0xF01901D0` | ISP19_R1D0_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1d0 (4-bit RW, r=1/w=1) accessed by sub_402B007C, sub_402B007C. |
| `+0x1D4` | `0xF01901D4` | ISP19_R1D4_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1d4 (4-bit RW, r=1/w=1) accessed by sub_402B007C, sub_402B007C. |
| `+0x1D8` | `0xF01901D8` | ISP19_R1D8_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1d8 (4-bit RW, r=1/w=1) accessed by sub_402B007C, sub_402B007C. |
| `+0x1DC` | `0xF01901DC` | ISP19_R1DC_RW | `rw` | 1/1 | `verified` | 1 | — | ISP_19 +0x1dc (4-bit RW, r=1/w=1) accessed by sub_402B03BC, sub_402B03BC. |
| `+0x1F0` | `0xF01901F0` | ISP19_R1F0_RW | `rw` | 1/2 | `inferred` | 1 | — | ISP_19 +0x1f0 (RW, r=1/w=2) found by static const-prop at 0x402b1018, 0x402b105c, 0x402b1120... |

### AUDIO_1A (`0xF01A0000` — 40 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF01A0000` | AUDIO1A_R000_RW | `rw` | 2/9 | `verified` | 2 | `MMIO_MEDIA1A_WIDTH` | AUDIO_1A +0x000 (4-bit RW, r=2/w=9) accessed by sub_4000E094, sub_402BF670, sub_402D2D68. |
| `+0x004` | `0xF01A0004` | AUDIO1A_R004_RW | `rw` | 5/13 | `verified` | 1 | `MMIO_MEDIA1A_HEIGHT` | AUDIO_1A +0x004 (4-bit RW, r=5/w=13) accessed by sub_4000E094, sub_402BF670, sub_402D2D68. |
| `+0x008` | `0xF01A0008` | AUDIO1A_R008_RW | `rw` | 2/8 | `verified` | 1 | `MMIO_MEDIA1A_BASE0` | AUDIO_1A +0x008 (4-bit RW, r=2/w=8) accessed by sub_402BF670, sub_402D2D68, sub_402D6ECC. |
| `+0x00C` | `0xF01A000C` | AUDIO1A_R00C_RW | `rw` | 2/9 | `verified` | 1 | `MMIO_MEDIA1A_BASE1` | AUDIO_1A +0x00c (4-bit RW, r=2/w=9) accessed by sub_402BF670, sub_402D2D68, sub_402D6ECC. |
| `+0x010` | `0xF01A0010` | AUDIO1A_R010_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x010 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x014` | `0xF01A0014` | AUDIO1A_R014_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x014 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x018` | `0xF01A0018` | AUDIO1A_R018_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x018 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x01C` | `0xF01A001C` | AUDIO1A_R01C_RW | `rw` | 2/2 | `verified` | 1 | — | AUDIO_1A +0x01c (4-bit RW, r=2/w=2) accessed by sub_4000E094, sub_402E5860, sub_402E5860. |
| `+0x020` | `0xF01A0020` | AUDIO1A_R020_RW | `rw` | 1/8 | `verified` | 1 | `MMIO_MEDIA1A_BURST_CNT` | AUDIO_1A +0x020 (4-bit RW, r=1/w=8) accessed by sub_4000E094, sub_402BF670, sub_402D2D68. |
| `+0x024` | `0xF01A0024` | AUDIO1A_R024_RW | `rw` | 1/8 | `verified` | 1 | `MMIO_MEDIA1A_R024` | AUDIO_1A +0x024 (4-bit RW, r=1/w=8) accessed by sub_4000E094, sub_402BF670, sub_402D2D68. |
| `+0x028` | `0xF01A0028` | AUDIO1A_R028_RW | `rw` | 7/8 | `verified` | 1 | `MMIO_MEDIA1A_BURST_LEN` | AUDIO_1A +0x028 (4-bit RW, r=7/w=8) accessed by sub_4000E094, sub_402BF670, sub_402D2D68. |
| `+0x02C` | `0xF01A002C` | AUDIO1A_R02C_RW | `rw` | 1/9 | `verified` | 1 | — | AUDIO_1A +0x02c (4-bit RW, r=1/w=9) accessed by sub_4000E094, sub_402BF670, sub_402D2D68. |
| `+0x034` | `0xF01A0034` | AUDIO1A_R034_RW | `rw` | 1/9 | `verified` | 1 | `MMIO_MEDIA1A_R034` | AUDIO_1A +0x034 (4-bit RW, r=1/w=9) accessed by sub_4000E094, sub_402BF670, sub_402D2D68. |
| `+0x038` | `0xF01A0038` | AUDIO1A_R038_RW | `rw` | 1/9 | `verified` | 1 | `MMIO_MEDIA1A_R038` | AUDIO_1A +0x038 (4-bit RW, r=1/w=9) accessed by sub_4000E094, sub_402BF670, sub_402D2D68. |
| `+0x03C` | `0xF01A003C` | AUDIO1A_R03C_RW | `rw` | 2/11 | `verified` | 1 | `MMIO_MEDIA1A_R03C` | AUDIO_1A +0x03c (4-bit RW, r=2/w=11) accessed by sub_4000E094, sub_402BF670, sub_402D2D68. |
| `+0x040` | `0xF01A0040` | AUDIO1A_R040_RW | `rw` | 1/4 | `verified` | 1 | `MMIO_MEDIA1A_R040` | AUDIO_1A +0x040 (4-bit RW, r=1/w=4) accessed by sub_4000E094, sub_402D6ECC, sub_402E0C90. |
| `+0x044` | `0xF01A0044` | AUDIO1A_R044_RW | `rw` | 1/4 | `verified` | 1 | `MMIO_MEDIA1A_R044` | AUDIO_1A +0x044 (4-bit RW, r=1/w=4) accessed by sub_4000E094, sub_402D6ECC, sub_402E0C90. |
| `+0x048` | `0xF01A0048` | AUDIO1A_R048_RW | `rw` | 1/4 | `verified` | 1 | `MMIO_MEDIA1A_R048` | AUDIO_1A +0x048 (4-bit RW, r=1/w=4) accessed by sub_4000E094, sub_402D6ECC, sub_402E0C90. |
| `+0x04C` | `0xF01A004C` | AUDIO1A_R04C_RW | `rw` | 1/6 | `verified` | 1 | `MMIO_MEDIA1A_R04C` | AUDIO_1A +0x04c (4-bit RW, r=1/w=6) accessed by sub_4000E094, sub_402D2D68, sub_402D6ECC. |
| `+0x050` | `0xF01A0050` | AUDIO1A_R050_RW | `rw` | 3/2 | `verified` | 1 | — | AUDIO_1A +0x050 (4-bit RW, r=3/w=2) accessed by sub_4000E094, sub_402E5860, sub_402E5860. |
| `+0x054` | `0xF01A0054` | AUDIO1A_R054_RW | `rw` | 1/2 | `verified` | 1 | — | AUDIO_1A +0x054 (4-bit RW, r=1/w=2) accessed by sub_4000E094, sub_402E5860, sub_402E5860. |
| `+0x058` | `0xF01A0058` | AUDIO1A_R058_RO | `r` | 1/0 | `verified` | 1 | `MMIO_MEDIA1A_STATUS_R058` | AUDIO_1A +0x058 (4-bit RO, r=1/w=0) accessed by sub_402D39CC. |
| `+0x05C` | `0xF01A005C` | AUDIO1A_R05C_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x05c (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x060` | `0xF01A0060` | AUDIO1A_R060_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x060 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x064` | `0xF01A0064` | AUDIO1A_R064_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x064 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x068` | `0xF01A0068` | AUDIO1A_R068_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x068 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x06C` | `0xF01A006C` | AUDIO1A_R06C_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x06c (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x070` | `0xF01A0070` | AUDIO1A_R070_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x070 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x074` | `0xF01A0074` | AUDIO1A_R074_RW | `rw` | 4/2 | `verified` | 1 | `MMIO_MEDIA1A_R074` | AUDIO_1A +0x074 (4-bit RW, r=4/w=2) accessed by sub_402D1C5C, sub_402D2908, sub_402D435C. |
| `+0x078` | `0xF01A0078` | AUDIO1A_R078_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x078 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x07C` | `0xF01A007C` | AUDIO1A_R07C_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x07c (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x080` | `0xF01A0080` | AUDIO1A_R080_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x080 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x084` | `0xF01A0084` | AUDIO1A_R084_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x084 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x088` | `0xF01A0088` | AUDIO1A_R088_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x088 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x08C` | `0xF01A008C` | AUDIO1A_R08C_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x08c (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x090` | `0xF01A0090` | AUDIO1A_R090_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x090 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x094` | `0xF01A0094` | AUDIO1A_R094_RW | `rw` | 3/1 | `verified` | 1 | — | AUDIO_1A +0x094 (4-bit RW, r=3/w=1) accessed by sub_402E5860, sub_402E5860, sub_402E5860. |
| `+0x098` | `0xF01A0098` | AUDIO1A_R098_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x098 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x09C` | `0xF01A009C` | AUDIO1A_R09C_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x09c (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |
| `+0x0A0` | `0xF01A00A0` | AUDIO1A_R0A0_RW | `rw` | 1/1 | `verified` | 1 | — | AUDIO_1A +0x0a0 (4-bit RW, r=1/w=1) accessed by sub_402E5860, sub_402E5860. |

### MEDIA_1B (`0xF01B0000` — 22 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF01B0000` | MEDIA1B_CH0_WORD_ADDR | `w` | 0/7 | `verified` | 0 | — | MEDIA_1B +0x000: [24:0] Channel-0 SDRAM word offset ((addr - 0x40000000) >> 2; YUV out in de... |
| `+0x004` | `0xF01B0004` | MEDIA1B_CH1_WORD_ADDR | `w` | 0/6 | `verified` | 0 | — | MEDIA_1B +0x004: [24:0] Channel-1 SDRAM word offset ((addr - 0x40000000) >> 2; JPEG bitstrea... |
| `+0x008` | `0xF01B0008` | MEDIA1B_TILE_GEOM | `w` | 0/9 | `verified` | 1 | — | MEDIA_1B +0x008: [27:16] (w/2)-1; [12] 0x1000 = one-shot full-frame/encode mode vs 0 = bande... |
| `+0x010` | `0xF01B0010` | MEDIA1B_STRIP_STROBE | `rw` | 1/17 | `verified` | 1 | — | MEDIA_1B +0x010: [0] Strip/DMA start strobe (1->0 pulse per MCU strip or prior to 0xF4000004... |
| `+0x014` | `0xF01B0014` | MEDIA1B_FLUSH_STROBE | `rw` | 1/11 | `verified` | 1 | — | MEDIA_1B +0x014: [0] Post-IRQ/post-strip DMA flush strobe (1->0 pulse in 0x402E20D4, 0x402E2... |
| `+0x018` | `0xF01B0018` | MEDIA1B_DMA_EN | `w` | 0/6 | `verified` | 0 | — | MEDIA_1B +0x018: [0] DMA channel enable (set to 1 at boot in 0x4000E160 and during active en... |
| `+0x01C` | `0xF01B001C` | MEDIA1B_R01C_WO | `w` | 0/1 | `verified` | 0 | `MMIO_MEDIA1B_R01C` | MEDIA_1B +0x01C: Reserved/auxiliary DMA control word cleared to 0 at boot by media1b_init_re... |
| `+0x020` | `0xF01B0020` | MEDIA1B_TILE_COUNT | `w` | 0/5 | `verified` | 0 | — | MEDIA_1B +0x020: [17:0] Total 128-byte blocks minus 1: ((align128(w) * aligned_h) >> 7) - 1 ... |
| `+0x024` | `0xF01B0024` | MEDIA1B_LINE_BYTES_ALIGN | `w` | 0/7 | `verified` | 0 | — | MEDIA_1B +0x024: [15:0] 256-byte-aligned line pitch ((w*4 + 255) >> 8) << 8 in encode/rescal... |
| `+0x028` | `0xF01B0028` | MEDIA1B_XFER_LIMIT | `w` | 0/5 | `verified` | 0 | — | MEDIA_1B +0x028: [23:0] Max transfer/burst limit (0x00FFFFFF at boot 0x4000E160 and in 0x402... |
| `+0x02C` | `0xF01B002C` | MEDIA1B_STRIDE_HALF_W | `w` | 0/7 | `verified` | 0 | — | MEDIA_1B +0x02C: [12:0] Half-width stride (w >> 1); [25:20] alignment/tile upper bits (0x402... |
| `+0x030` | `0xF01B0030` | MEDIA1B_CHROMA_FMT | `w` | 0/7 | `verified` | 1 | — | MEDIA_1B +0x030: [0] Chroma subsampling select (1 = YUV420 'U' 16x16 MCU, 0 = YUV422 16x8 MC... |
| `+0x038` | `0xF01B0038` | MEDIA1B_R038_WO | `w` | 0/1 | `verified` | 0 | `MMIO_MEDIA1B_R038` | MEDIA_1B +0x038: Auxiliary control register cleared to 0 at boot by media1b_init_regs (0x400... |
| `+0x03C` | `0xF01B003C` | MEDIA1B_STREAM_CFG | `w` | 0/5 | `verified` | 0 | — | MEDIA_1B +0x03C: [0] Secondary stream/rescale mode flag (1 in 0x402E0C90, 0 in 0x402E1A44 an... |
| `+0x040` | `0xF01B0040` | MEDIA1B_MASTER_EN | `w` | 0/17 | `verified` | 0 | — | MEDIA_1B +0x040: [0] Master block enable (0->1 pulse via 0x402E2308 before codec start; clea... |
| `+0x048` | `0xF01B0048` | MEDIA1B_IRQ_ACK | `w` | 0/6 | `verified` | 0 | — | MEDIA_1B +0x048: [0] Write 1 to acknowledge MEDIA_1B IRQ 0x20 (0x4000FA5C) or arm +0x0A0 com... |
| `+0x04C` | `0xF01B004C` | MEDIA1B_R04C_WO | `w` | 0/1 | `verified` | 0 | `MMIO_MEDIA1B_R04C` | MEDIA_1B +0x04C: Auxiliary control register cleared to 0 at boot by media1b_init_regs (0x400... |
| `+0x050` | `0xF01B0050` | MEDIA1B_R050_WO | `w` | 0/1 | `verified` | 0 | `MMIO_MEDIA1B_R050` | MEDIA_1B +0x050: Auxiliary control register cleared to 0 at boot by media1b_init_regs (0x400... |
| `+0x080` | `0xF01B0080` | MEDIA1B_CH1_PTR_STATUS | `r` | 0/0 | `verified` | 2 | `MMIO_MEDIA1B_CH1_PTR_STATUS` | MEDIA_1B +0x080 (Tier U): Read-only Channel-1 (JPEG bitstream) DMA word address readback mir... |
| `+0x090` | `0xF01B0090` | MEDIA1B_FIFO_READY | `r` | 1/0 | `verified` | 1 | `MMIO_MEDIA1B_FIFO_READY` | MEDIA_1B +0x090: Read-only DMA FIFO ready status polled == 1 prior to +0x014 flush pulse in ... |
| `+0x0A0` | `0xF01B00A0` | MEDIA1B_DONE_STATUS | `r` | 4/0 | `verified` | 1 | `MMIO_MEDIA1B_DONE_STATUS` | MEDIA_1B +0x0A0: Read-only transfer/codec completion status polled == 1 (500k/5M iters) afte... |
| `+0x0B0` | `0xF01B00B0` | MEDIA1B_BUSY_STATUS | `r` | 3/0 | `verified` | 1 | `MMIO_MEDIA1B_BUSY_STATUS` | MEDIA_1B +0x0B0: [0] Read-only strip/engine busy flag (1 = busy/stalled, 0 = idle/complete) ... |

### ISP_1C (`0xF01C0000` — 74 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF01C0000` | ISP1C_R000_WO | `w` | 0/1 | `verified` | 0 | `MMIO_JPEG_CODEC_CTRL` | ISP_1C +0x000 (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x004` | `0xF01C0004` | ISP1C_R004_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x004 (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x008` | `0xF01C0008` | ISP1C_R008_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x008 (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x00C` | `0xF01C000C` | ISP1C_R00C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x00c (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x010` | `0xF01C0010` | ISP1C_R010_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x010 (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x014` | `0xF01C0014` | ISP1C_R014_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x014 (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x018` | `0xF01C0018` | ISP1C_R018_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x018 (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x01C` | `0xF01C001C` | ISP1C_R01C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x01c (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x020` | `0xF01C0020` | ISP1C_R020_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x020 (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x024` | `0xF01C0024` | ISP1C_R024_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x024 (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x1B4` | `0xF01C01B4` | ISP1C_R1B4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x1b4 (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x1CC` | `0xF01C01CC` | ISP1C_R1CC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x1cc (4-bit WO, r=0/w=1) accessed by sub_4000E244. |
| `+0x600` | `0xF01C0600` | ISP1C_R600_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x600 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x604` | `0xF01C0604` | ISP1C_R604_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x604 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x608` | `0xF01C0608` | ISP1C_R608_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x608 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x60C` | `0xF01C060C` | ISP1C_R60C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x60c (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x610` | `0xF01C0610` | ISP1C_R610_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x610 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x614` | `0xF01C0614` | ISP1C_R614_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x614 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x618` | `0xF01C0618` | ISP1C_R618_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x618 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x61C` | `0xF01C061C` | ISP1C_R61C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x61c (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x620` | `0xF01C0620` | ISP1C_R620_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x620 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x624` | `0xF01C0624` | ISP1C_R624_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x624 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x628` | `0xF01C0628` | ISP1C_R628_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x628 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x62C` | `0xF01C062C` | ISP1C_R62C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x62c (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x630` | `0xF01C0630` | ISP1C_R630_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x630 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x634` | `0xF01C0634` | ISP1C_R634_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x634 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x638` | `0xF01C0638` | ISP1C_R638_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x638 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x63C` | `0xF01C063C` | ISP1C_R63C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x63c (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x640` | `0xF01C0640` | ISP1C_R640_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x640 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x644` | `0xF01C0644` | ISP1C_R644_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x644 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x648` | `0xF01C0648` | ISP1C_R648_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x648 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x64C` | `0xF01C064C` | ISP1C_R64C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x64c (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x650` | `0xF01C0650` | ISP1C_R650_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x650 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x654` | `0xF01C0654` | ISP1C_R654_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x654 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x658` | `0xF01C0658` | ISP1C_R658_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x658 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x65C` | `0xF01C065C` | ISP1C_R65C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x65c (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x660` | `0xF01C0660` | ISP1C_R660_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x660 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x664` | `0xF01C0664` | ISP1C_R664_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x664 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x668` | `0xF01C0668` | ISP1C_R668_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x668 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x66C` | `0xF01C066C` | ISP1C_R66C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x66c (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x670` | `0xF01C0670` | ISP1C_R670_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x670 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x674` | `0xF01C0674` | ISP1C_R674_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x674 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x678` | `0xF01C0678` | ISP1C_R678_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x678 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x67C` | `0xF01C067C` | ISP1C_R67C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x67c (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x680` | `0xF01C0680` | ISP1C_R680_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x680 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x684` | `0xF01C0684` | ISP1C_R684_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x684 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x688` | `0xF01C0688` | ISP1C_R688_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x688 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x68C` | `0xF01C068C` | ISP1C_R68C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x68c (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x690` | `0xF01C0690` | ISP1C_R690_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x690 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x694` | `0xF01C0694` | ISP1C_R694_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x694 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x698` | `0xF01C0698` | ISP1C_R698_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x698 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x69C` | `0xF01C069C` | ISP1C_R69C_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x69c (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6A0` | `0xF01C06A0` | ISP1C_R6A0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6a0 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6A4` | `0xF01C06A4` | ISP1C_R6A4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6a4 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6AC` | `0xF01C06AC` | ISP1C_R6AC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6ac (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6B0` | `0xF01C06B0` | ISP1C_R6B0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6b0 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6B4` | `0xF01C06B4` | ISP1C_R6B4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6b4 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6B8` | `0xF01C06B8` | ISP1C_R6B8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6b8 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6BC` | `0xF01C06BC` | ISP1C_R6BC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6bc (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6C0` | `0xF01C06C0` | ISP1C_R6C0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6c0 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6C4` | `0xF01C06C4` | ISP1C_R6C4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6c4 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6C8` | `0xF01C06C8` | ISP1C_R6C8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6c8 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6CC` | `0xF01C06CC` | ISP1C_R6CC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6cc (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6D4` | `0xF01C06D4` | ISP1C_R6D4_LIVE | `r` | 0/0 | `verified` | 1 | — | ISP_1C +0x6d4 (live USB-PTP 0x00001FFF): 13-bit RO/hardware-default limit inside the +0x6D0.... |
| `+0x6D8` | `0xF01C06D8` | ISP1C_R6D8_LIVE | `r` | 0/0 | `verified` | 1 | — | ISP_1C +0x6d8 (live USB-PTP 0x00000FFF): 12-bit RO/hardware-default ceiling inside the +0x6D... |
| `+0x6DC` | `0xF01C06DC` | ISP1C_R6DC_LIVE | `r` | 0/0 | `verified` | 2 | — | ISP_1C +0x6dc (live USB-PTP 0x00000FAD): 12-bit RO/hardware-default value (4013) inside the ... |
| `+0x6E0` | `0xF01C06E0` | ISP1C_R6E0_LIVE | `r` | 0/0 | `verified` | 1 | — | ISP_1C +0x6e0 (live USB-PTP 0x00000FFF): 12-bit RO/hardware-default ceiling inside the +0x6D... |
| `+0x6E4` | `0xF01C06E4` | ISP1C_R6E4_LIVE | `r` | 0/0 | `verified` | 2 | — | ISP_1C +0x6e4 (live USB-PTP 0x00000080): 8-bit midpoint/unity RO default (128) inside the +0... |
| `+0x6E8` | `0xF01C06E8` | ISP1C_R6E8_LIVE | `r` | 0/0 | `verified` | 1 | — | ISP_1C +0x6e8 (live USB-PTP 0x00000002): mode/status RO default (2) inside the +0x6D0..+0x6E... |
| `+0x6EC` | `0xF01C06EC` | ISP1C_R6EC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6ec (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6F0` | `0xF01C06F0` | ISP1C_R6F0_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6f0 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6F4` | `0xF01C06F4` | ISP1C_R6F4_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6f4 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6F8` | `0xF01C06F8` | ISP1C_R6F8_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6f8 (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |
| `+0x6FC` | `0xF01C06FC` | ISP1C_R6FC_WO | `w` | 0/1 | `verified` | 0 | — | ISP_1C +0x6fc (4-bit WO, r=0/w=1) accessed by sub_4000E2E0. |

### PERI_1F (`0xF01F0000` — 1 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x008` | `0xF01F0008` | PERI1F_STATUS | `r` | 1/0 | `verified` | 1 | — | PERI_1F +0x008: 32-bit RO hardware silicon/board strap status register read raw by unreferen... |

### CTRL_F4 (`0xF4000000` — 12 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF4000000` | CTRLF4_CMD_MODE | `rw` | 2/7 | `verified` | 2 | — | CTRL_F4 +0x000: Hardware JPEG codec mode register: 0x01 = encode YUV422, 0x11 = encode YUV42... |
| `+0x004` | `0xF4000004` | CTRLF4_CTRL_STROBE | `w` | 0/12 | `verified` | 0 | — | CTRL_F4 +0x004: Codec reset & start strobe: 0x80->0 soft-resets state machine (0x402E232C); ... |
| `+0x00C` | `0xF400000C` | CTRLF4_ENC_CFG0 | `w` | 0/1 | `verified` | 0 | — | CTRL_F4 +0x00C: Hardware JPEG encode configuration register 0, written constant 0x14 (20) in... |
| `+0x010` | `0xF4000010` | CTRLF4_ENC_CFG1 | `w` | 0/1 | `verified` | 0 | — | CTRL_F4 +0x010: Hardware JPEG encode configuration register 1, written constant 0x3C (60) in... |
| `+0x01C` | `0xF400001C` | CTRLF4_HEIGHT_HI | `w` | 0/1 | `verified` | 0 | — | CTRL_F4 +0x01C: [7:0] Hardware JPEG encode image height high byte ((h >> 8) & 0xFF) written ... |
| `+0x020` | `0xF4000020` | CTRLF4_HEIGHT_LO | `w` | 0/1 | `verified` | 0 | — | CTRL_F4 +0x020: [7:0] Hardware JPEG encode image height low byte (h & 0xFF) written by 0x402... |
| `+0x024` | `0xF4000024` | CTRLF4_WIDTH_HI | `w` | 0/1 | `verified` | 0 | — | CTRL_F4 +0x024: [7:0] Hardware JPEG encode image width high byte ((w >> 8) & 0xFF) written b... |
| `+0x028` | `0xF4000028` | CTRLF4_WIDTH_LO | `w` | 0/1 | `verified` | 0 | — | CTRL_F4 +0x028: [7:0] Hardware JPEG encode image width low byte (w & 0xFF) written by 0x402E... |
| `+0x02C` | `0xF400002C` | CTRLF4_ENTROPY_LEN_HI | `r` | 1/0 | `verified` | 0 | — | CTRL_F4 +0x02C: [7:0] Encoded JPEG entropy byte count bits [23:16], read by ctrl_f4_read_ent... |
| `+0x030` | `0xF4000030` | CTRLF4_ENTROPY_LEN_MID | `r` | 1/0 | `verified` | 0 | — | CTRL_F4 +0x030: [7:0] Encoded JPEG entropy byte count bits [15:8], read by ctrl_f4_read_entr... |
| `+0x034` | `0xF4000034` | CTRLF4_ENTROPY_LEN_LO | `r` | 1/0 | `verified` | 0 | — | CTRL_F4 +0x034: [7:0] Encoded JPEG entropy byte count bits [7:0], read by ctrl_f4_read_entro... |
| `+0x040` | `0xF4000040` | CTRLF4_DECODE_STATUS | `r` | 1/0 | `verified` | 0 | — | CTRL_F4 +0x040: Read-only JPEG decode result/error status (0 and 0x0B..0x0E accepted as OK/b... |

### SENSOR_F5 (`0xF5000000` — 8 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x004` | `0xF5000004` | SENSORF5_R004_WO | `w` | 0/1 | `verified` | 0 | — | SENSOR_F5 +0x004 (4-bit WO, r=0/w=1) accessed by sub_4000E598. |
| `+0x008` | `0xF5000008` | SENSORF5_R008_WO | `w` | 0/1 | `verified` | 0 | — | SENSOR_F5 +0x008 (4-bit WO, r=0/w=1) accessed by sub_4000E598. |
| `+0x040` | `0xF5000040` | SENSORF5_R040_WO | `w` | 0/1 | `verified` | 0 | — | SENSOR_F5 +0x040 (4-bit WO, r=0/w=1) accessed by sub_4000E598. |
| `+0x044` | `0xF5000044` | SENSORF5_R044_WO | `w` | 0/1 | `verified` | 0 | — | SENSOR_F5 +0x044 (4-bit WO, r=0/w=1) accessed by sub_4000E598. |
| `+0x080` | `0xF5000080` | SENSORF5_R080_WO | `w` | 0/1 | `verified` | 0 | — | SENSOR_F5 +0x080 (4-bit WO, r=0/w=1) accessed by sub_4000E598. |
| `+0x084` | `0xF5000084` | SENSORF5_R084_WO | `w` | 0/1 | `verified` | 0 | — | SENSOR_F5 +0x084 (4-bit WO, r=0/w=1) accessed by sub_4000E598. |
| `+0x088` | `0xF5000088` | SENSORF5_R088_WO | `w` | 0/1 | `verified` | 0 | — | SENSOR_F5 +0x088 (4-bit WO, r=0/w=1) accessed by sub_4000E598. |
| `+0x08C` | `0xF500008C` | SENSORF5_R08C_WO | `w` | 0/1 | `verified` | 0 | — | SENSOR_F5 +0x08c (4-bit WO, r=0/w=1) accessed by sub_4000E598. |

### USB_DEV (`0xF7000000` — 25 Registers)

| Offset | Address | Name | Access | R / W Sites | Conf | `hw_test` | PAC | Summary |
|---|---|---|---|---:|---|---:|---|---|
| `+0x000` | `0xF7000000` | USB_DEV_CTRL | `rw` | 2/32 | `verified` | 0 | — | USB 2.0 device controller command/ack register (written in 0x402ABB88 / 0x402ABCC4) |
| `+0x008` | `0xF7000008` | USB_DEV_MODE_CFG | `rw` | 1/3 | `verified` | 0 | — | USB 2.0 device controller mode/endpoint config (r/w in 0x402ABB88) |
| `+0x010` | `0xF7000010` | USB_INT_ENABLE | `w` | 0/3 | `verified` | 0 | — | USB Device endpoint interrupt enable mask (0x03 in 0x402AB70C). |
| `+0x020` | `0xF7000020` | USBDEV_R020_RO | `r` | 1/0 | `verified` | 0 | — | USB_DEV +0x020 (4-bit RO, r=1/w=0) accessed by sub_402ABDFC. |
| `+0x028` | `0xF7000028` | USB_SYS_INT_ENABLE | `w` | 0/1 | `verified` | 0 | — | USB Device system interrupt enable mask (0x1C in 0x402AB70C). |
| `+0x030` | `0xF7000030` | USB_DEV_INT_STATUS | `rw` | 5/8 | `verified` | 0 | — | USB 2.0 device interrupt status halfword (read/W1C in 0x402ABB88 after IRQ 0x34 -> sem 0x0d) |
| `+0x038` | `0xF7000038` | USB_DEV_LINK_INT_STAT | `rw` | 3/4 | `verified` | 0 | — | USB 2.0 bus reset/connect interrupt status register (0x402ABA14 / 0x402ABB88) |
| `+0x040` | `0xF7000040` | USB_DEV_ADDR_CTRL | `rw` | 1/3 | `verified` | 0 | — | USB 2.0 device address / PHY link control register (0x402AB8D0 / 0x402AB70C) |
| `+0x048` | `0xF7000048` | USB_DEV_EP0_CTRL_STAT | `rw` | 5/3 | `verified` | 0 | `MMIO_USB_EP0_SETUP_LEN` | USB 2.0 EP0 control/SETUP acknowledge register (written 1 in 0x402ABCC4) |
| `+0x050` | `0xF7000050` | USB_EP_CTRL | `rw` | 1/3 | `verified` | 0 | — | USB Device indexed endpoint control register (0x402AB70C). |
| `+0x058` | `0xF7000058` | USB_DEV_EP_INT_STATUS | `rw` | 9/5 | `verified` | 0 | — | USB 2.0 endpoint interrupt status register (read in 0x402ABB88 / 0x402AC3C4) |
| `+0x060` | `0xF7000060` | USB_DEV_EP_CTRL | `rw` | 13/17 | `verified` | 0 | — | USB 2.0 endpoint enable/stall control register (0x402ABECC / 0x402AB70C) |
| `+0x068` | `0xF7000068` | USB_EP_RX_COUNT | `r` | 6/0 | `verified` | 0 | — | USB Device indexed endpoint RX FIFO byte count (0x402AD2C8). |
| `+0x070` | `0xF7000070` | USB_EP_TX_COUNT | `w` | 0/8 | `verified` | 0 | — | USB Device indexed endpoint TX packet byte count before FIFO write (0x402AC8CC). |
| `+0x078` | `0xF7000078` | USB_EP_MAX_PKT | `w` | 0/8 | `verified` | 0 | — | USB Device indexed endpoint max packet size (0x40 EP0/1/2, 0x08 EP3 in 0x402AB70C). |
| `+0x080` | `0xF7000080` | USB_DMA_CTRL | `w` | 0/6 | `verified` | 0 | — | USB Device DMA control/start register (0x05 in 0x402ACC4C). |
| `+0x088` | `0xF7000088` | USB_DMA_MODE | `w` | 0/3 | `verified` | 0 | — | USB Device DMA mode/burst config (0x02 in 0x402ACC4C). |
| `+0x090` | `0xF7000090` | USB_DMA_MAX_PKT | `w` | 0/3 | `verified` | 0 | — | USB Device DMA max packet size (0x402ACC4C). |
| `+0x098` | `0xF7000098` | USB_DMA_LEN_LO | `w` | 0/3 | `verified` | 0 | — | USB Device DMA transfer length [15:0] (0x402ACC4C). |
| `+0x0A0` | `0xF70000A0` | USB_DMA_LEN_HI | `w` | 0/3 | `verified` | 0 | — | USB Device DMA transfer length [31:16] (0x402ACC4C). |
| `+0x0C0` | `0xF70000C0` | USB_DEV_EP0_SETUP_FIFO | `r` | 5/0 | `verified` | 0 | `MMIO_USB_EP0_SETUP_FIFO` | USB 2.0 EP0 8-byte SETUP packet halfword FIFO (read x4 in 0x402ABCC4) |
| `+0x0C8` | `0xF70000C8` | USB_DEV_EP_TX_FIFO | `r` | 3/0 | `verified` | 0 | — | USB 2.0 endpoint TX FIFO port coupled to GP_DMA in 0x402E8B94 |
| `+0x0D0` | `0xF70000D0` | USB_DEV_EP_RX_FIFO | `w` | 0/4 | `verified` | 0 | — | USB 2.0 endpoint RX FIFO port coupled to GP_DMA in 0x402E8B94 |
| `+0x0D8` | `0xF70000D8` | USBDEV_R0D8_WO | `w` | 0/1 | `verified` | 0 | — | USB_DEV +0x0d8 (4-bit WO, r=0/w=1) accessed by sub_402ADC74. |
| `+0x148` | `0xF7000148` | USB_DEV_PHY_CTRL | `w` | 0/2 | `verified` | 0 | — | USB 2.0 device PHY companion control written by usb_bus_bridge_init (0x402AB8D0) |
