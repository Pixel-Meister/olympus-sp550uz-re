# Olympus SP-550UZ Firmware Reverse Engineering Knowledge Base

Canonical SQLite (`firmware.db`) + deterministic JSONL (`db/`) reverse-engineering workbench and hardware reference for the **Olympus SP-550UZ (`v1.104`)** digital camera (`07b4:0109`), built to provide verified, token-efficient architecture lookups for clean-room open-source firmware development (such as the companion Rust firmware project `olympus_rust_firmware`).

> [!IMPORTANT]
> **No Proprietary OEM Files Redistributed:** Copyrighted Olympus firmware binaries (`Resources/firmware/*.BIN`, `*.bin`) and the OEM user manual (`Resources/Manual/*.pdf`) are excluded from git tracking. All knowledge-base queries (`tools/fwtool.py`) and documentation work standalone from `db/*.jsonl`; see [`Resources/firmware/README.md`](Resources/firmware/README.md) for pinned `v1.104` SHA-256 hashes and instructions to obtain/unpack your own copy legally.

---

## Hardware & Firmware Baseline

| Parameter | Verified Value |
| :--- | :--- |
| **Camera / USB ID** | Olympus SP-550UZ (`07b4:0109`), firmware `v1.104` (`SAN_E_321_1100_0000_0000.BIN`, build `v155-77`) |
| **Main SoC** | Sanyo EV1MSS11 / Olympus TruePic III (`Zoran COACH-8P`) — ARM946E-S @ `150 MHz` (`48 MHz` APB, `18 MHz` timer source; ARMv5TE, Little-Endian; CP15 ID `0x41059461`, CacheType `0x0F112112` = 8 KB I / 8 KB D) |
| **Memory Package** | Samsung K5R5658LCM-DR75 MCP (512Mb OneNAND Flash + 256Mb SDRAM @ `0x40000000..0x41FFFFFF`) |
| **RTOS** | Proprietary uITRON 4.0 kernel (`27` TCBs, `59` semaphores, `13` event flags, `7` mailboxes, `16` cyclic timers) |
| **Physical BOM** | Companion `NEC 78K0 (2316G01TFV)` sub-CPU, `KMC SSH 645AH` OIS MCU, `ROHM BD9739KN` PMIC, `BU2233GU` + `LV8086` drivers ([`docs/hardware/teardown.md`](docs/hardware/teardown.md)) |
| **Knowledge Base Scale** | `14` regions, `11,729` symbols (`554` `review/verified` functions), `1,415` MMIO registers (`1,220` verified), `12` structs, `91` tables, `34` claims (`31` supported, `3` refuted), `2,599` evidence rows (`385` live silicon `hw_test`) |

---

## Silicon Reference & Hardware Characterization (Epochs A–E)

Static analysis, Unicorn boot emulation, USB-PTP live sweeps (`1,659/1,659` reads), and live volatile-SDRAM accelerator characterization (Epochs A–E in the companion `SOC Fuzzer` workbench) produced a complete clean-room hardware reference:

- **[`docs/COACH8P_PRM.md`](docs/COACH8P_PRM.md)** — Clean-room **Zoran COACH-8P / Sanyo EV1MSS11 (TruePic III) Programmer's Reference Manual** (`1,415` MMIO registers, memory map, claims register, and verified accelerator recipes).
- **[`docs/blocks/`](docs/blocks)** — **13 deep per-block specifications**: [`SYS_CLK`](docs/blocks/SYS_CLK.md), [`MEM_FILL`](docs/blocks/MEM_FILL.md), [`GP_DMA`](docs/blocks/GP_DMA.md), [`PERI_1F`](docs/blocks/PERI_1F.md), [`MEDIA_1B`](docs/blocks/MEDIA_1B.md), [`CTRL_F4`](docs/blocks/CTRL_F4.md), [`DMA_ISP_10`](docs/blocks/DMA_ISP_10.md), [`ISP_11`](docs/blocks/ISP_11.md), [`ISP_12`](docs/blocks/ISP_12.md), [`ISP_13`](docs/blocks/ISP_13.md), [`ISP_15`](docs/blocks/ISP_15.md), [`ISP_17`](docs/blocks/ISP_17.md), [`ISP_1C`](docs/blocks/ISP_1C.md).
- **[`docs/soc_fuzzer/FINDINGS.md`](docs/soc_fuzzer/FINDINGS.md)** — Master findings & reproduction index across Baseline + Epochs A–E, linking to the live reports ([USB-PTP sweep](docs/soc_fuzzer/live_sweep_report.md), [Epoch B 5-state diffs](docs/soc_fuzzer/epoch_b_differential_report.md), [Epoch B temporal/boundary](docs/soc_fuzzer/epoch_b_temporal_boundary_report.md), [Epoch C accelerators](docs/soc_fuzzer/epoch_c_accelerator_report.md), [Epoch D M2M & fuzzing](docs/soc_fuzzer/epoch_d_isp_fuzz_report.md), [Epoch E HIL](docs/soc_fuzzer/epoch_e_hil_report.md)).
- **[`docs/hardware/mmio_discovery_2026-12-05.md`](docs/hardware/mmio_discovery_2026-12-05.md)** — Chronological summary of MMIO discovery and live verification merged into `firmware.db`.

### Key Silicon-Verified Accelerator & Coherency Findings

| Subsystem / Engine | Base / Pipeline | Verified Behaviour & Performance |
| :--- | :--- | :--- |
| **CP15 Write-Through D-Cache** | `0x4000_0000..=0x417F_FFFF` | Write-through D-cacheable (`bufferable = 0`). CPU must run CP15 `c7` D-cache invalidation after DMA writes before reading buffers. |
| **`MEM_FILL` Burst DMA** | `0xF003_0000` (`+0x20..+0x30`, `+0x80`) | **`291.95 MB/s`** (`12.86x` CPU burst fill), `7/7` sizes (`16 B..1 MiB`) verified with `0` mismatches. *(Note: `0xF003_0000` is `MEM_FILL`, **not** GPIO.)* |
| **`GP_DMA` Peripheral DMA** | `0xF00B_8000` | Strictly peripheral-DREQ-paced (`USB_DEV` FIFOs / OneNAND); `0/72` SDRAM-to-SDRAM combinations complete without DREQ. |
| **`MEDIA_1B + CTRL_F4` JPEG Codec** | `0xF01B_0000` + `0xF400_0000` | `11/11` YUV422 HW JPEG encode+decode (`Q=50..95`, `MAD = 0` for `w % 32 == 0` at `Q >= 75`). Setting `MEDIA_1B +0x030 = 1` stalls encode (`120 ms` timeout); `+0x030 = 0` completes both `YUV422` (`0x10`) and `YUV420` (`0x11`). |
| **`MEDIA_1A -> ISP_11 -> DISP_18` M2M 2D Scaler** | `0xF01A -> 0xF011 -> 0xF018` (`0x0101_0010`) | `320x240` in **`3.50 ms` (`17.2x` CPU, `MAD = 0`)** and `720x240 -> 320x240` in **`6.26 ms` (`10.92x` CPU, `MAD = 0`)** with CCD TG halted; RAW12 M2M also verified (`2/2`). |
| **Auxiliary & Telemetry Blocks** | `ISP_13/15/17/1C`, `DMA_ISP_10`, `ISP_12` | `ISP_15 +0x160/+0x164` mirrors SAR ADC `+0x0B0/+0x0B4` (`32/32`); `ISP_17 +0x050..+0x0C0` & `ISP_1C +0x6D4..+0x6E8` are `RAO/WI` read-only windows; `DMA_ISP_10 +0x55C` is live LCD scanline counter; `38/38` bounded register fuzz checks restored cleanly. |

---

## Verified Memory Map (`14` Regions in `db/regions.jsonl`)

| Region | Address Range | Kind | Access | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `sec1_code` | `0x40000000..0x403F50A7` | `code` | `rx`/`rw` | Section 1 ARM code, literal pools & BSS tail (`0x403E9A00..0x403F50A7`); CP15 MPU R2 (`4 MiB` `RW/RW`, D+I cached) |
| `sec2_ndata` | `0x403F5108..0x40855907` | `rodata` | `r-` | Section 2 NDATA resources (`4,589,568` B, `"42!C"` 35-entry directory across `802` sectors); overlapped above `0x4060F80C` during PTP staging |
| `sdram_staging` | `0x4060F80C..0x41CF8FFF` | `ram` | `rw` | Volatile PTP `0x9119` (`SendFirmwareChunk`) staging SDRAM; CP15 MPU R1 (`256 MiB`, D-cache off, I-cache on) |
| `sdram_media_isp` | `0x41CF9000..0x41EFFFFF` | `ram` | `rw` | Inferred ISP/JPEG/MPEG4/Display buffers (outside host write whitelist) |
| `osd_fb` | `0x41F00000..0x41F7FFFF` | `ram` | `rw` | OSD framebuffer SDRAM (D-cache off under R1) |
| `blackboard` | `0x41F80000..0x41F9FFFF` | `ram` | `rw` | RTOS state & IPC tables (`0x41F9B614` slot ptrs `32x4`, `0x41F9B694` source descs `64x8`, sem/flg/mbx tables); `boot_bzero_bss` (`0x40005A88`) clears `0x41F80000..0x41FA0434`; CP15 MPU R4 (`128 KiB` `RW/RW`, D+I cached) |
| `task_stacks` | `0x41FA0000..0x41FFFFDF` | `stack` | `rw` | Banked exception, RTOS task stacks & heap; CP15 MPU R5 (`0x41FA0000..0x41FBFFFF`) + R6 (`0x41FC0000..0x41FFFFFF`) |
| `high_vectors` | `0x41FFFFE0..0x41FFFFFF` | `ram` | `r-` | SDRAM exception vector targets written by `0x40005EB8` (`0x41FFFFF8 = 0x400066B0`); CP15 MPU R7 (`0x41FFF000..0x41FFFFFF` `RO/RX`, temp `RW` via `0x40000A9C`) |
| `itcm_dtcm` | `0x80000000..0x8000FFFF` | `ram` | `rw` | ARM946E-S TCM configured & zeroed at `0x400062EC` via CP15 `c9`, enabled via CP15 `c1` bit 16 |
| `mmio_c0_nand` | `0xC04C0000..0xC04CFFFF` | `mmio` | `r-` | DMA/NAND controller range (and `0xC0000000` `NAND_DMA`; never write per safety rules) |
| `mmio_e0_legacy` | `0xE0000000..0xE081FFFF` | `unmapped` | `-` | **Refuted legacy range (`Claim #5`)**: `0` PC-relative literal loads in Section 1 (`0xE0xxxxxx` words are ARM AL opcodes) |
| `mmio_f0` | `0xF0000000..0xF01FFFFF` | `mmio` | `rw` | Primary SoC MMIO peripherals (`MEM_FILL`, `INTC`, `GPIO_PINMUX`, `TIMER_CH`, `TG_PWM`, `EXT_IRQ`, `SIO_SUBCPU`, `SPI_CTRL`, `PWM_DRV`, `ENC_CNT`, `CARD_HOST`, `USB_BUS`, `GP_DMA`, `ISP`, `DISP`, `AUDIO`, `MEDIA`) |
| `mmio_f4_f5` | `0xF4000000..0xF5FFFFFF` | `mmio` | `rw` | Secondary codec/sensor MMIO (`CTRL_F4` @ `0xF4000000`, `SENSOR_F5` @ `0xF5000000`) |
| `mmio_f7_usb` | `0xF7000000..0xF700FFFF` | `mmio` | `rw` | USB 2.0 Device Controller MMIO (serviced via IRQ `0x34` -> `sem 0x0d` -> `0x402ABB88`) |

### Verified MMIO Peripheral Bases (`1,415` Registers / `1,220` Verified)

| Base | Peripheral | Registers | Spec / Notes |
| :--- | :--- | :---: | :--- |
| `0xC0000000` | `NAND_DMA` | 4 | NAND/DMA control (`0xC04C0000` block is write-forbidden) |
| `0xF0000000` | `SYS_CLK` | 17 | System clock / PLL control & ref-counted module gates ([`SYS_CLK.md`](docs/blocks/SYS_CLK.md)) |
| `0xF0010000`–`0xF0020000` | `PERI_01_02` | 10 | Low-offset peripheral control (`+0x20` Tier U live discovery) |
| `0xF0030000` | `MEM_FILL` | 25 | Memory / OSD SDRAM burst fill DMA arbiter (`291.95 MB/s`; **not** GPIO; [`MEM_FILL.md`](docs/blocks/MEM_FILL.md)) |
| `0xF0040000` | `INTC` | 22 | Interrupt controller: `0x00` vector ctrl, `0x04` pending ack, `0x0C` enable mask, `0x10..0x2C` prio, `0x30..0x4C` 32->64 mux |
| `0xF0080000` | `GPIO_PINMUX` | 25 | True GPIO & pinmux (`gpio_port_modify_bits`, `gpio_port_read_bits`, `gpio_pinmux_select_gpio`, `gpio_bitbang_spi16`) |
| `0xF0084000` | `TIMER_CH` | 9 | Hardware counter/timer channels (`18.0 MHz` source, `1 kHz` RTOS tick on Timer 0, `IRQ 0x04..0x09`) |
| `0xF0088000` | `TG_PWM` | 19 | Timing generator & sync pulse outputs (`tg_pwm_init_sync_timing`) |
| `0xF0089000` | `EXT_IRQ` | 9 | External GPIO/pin edge/level interrupt controller (`ext_irq_configure_channel`) |
| `0xF008A000` | `TIMER_8A` | 2 | Auxiliary timer block |
| `0xF008C000` | `SIO_SUBCPU` | 4 | Companion MCU (`2316G01TFV`) sync serial (`+0x00` CTRL, `+0x04` TX_DATA, `+0x08` STAT, `+0x0C` RX_DATA; `IRQ 0x00`, `Task 2`) |
| `0xF008D000` | `SPI_CTRL` | 14 | Hardware 1..64-bit SPI controller (Ch 0 `0xF008D000..0xD00C`, Ch 1 `0xF008D100..0xD124`: LCD/Lens/AFE/TG; `Claim #8`) |
| `0xF0090000` | `PWM_DRV` | 6 | 4-channel PWM controller (`+0x00/+0x10/+0x20/+0x30` ch0..3 duty, `+0x80/+0x84` global enable; `Claim #7`) |
| `0xF0092000` | `ENC_CNT` | 5 | 2-channel quadrature/pulse encoder counter (`enc_cnt_enable_channel`, IRQs `0x11..0x13`) |
| `0xF00A0000`–`0xF00A8000` | `CARD_HOST` | 17 | Removable xD/SD card host & DMA (`card_host_init_controller`, `0xFC000000` sector buffer; `Claim #7`) |
| `0xF00B0000`–`0xF00B2000` | `USB_BUS` | 8 | USB 2.0 PHY & system bus bridge (`usb_bus_bridge_init`, `usb_bus_set_clk_gate`; `Claim #7`) |
| `0xF00B8000` | `GP_DMA` | 15 | 2-channel peripheral-DREQ DMA (`USB_DEV` FIFOs / OneNAND; [`GP_DMA.md`](docs/blocks/GP_DMA.md)) |
| `0xF0100000` | `DMA_ISP_10` | 71 | Sensor timing generator & ISP DMA channels ([`DMA_ISP_10.md`](docs/blocks/DMA_ISP_10.md)) |
| `0xF0110000` | `ISP_11` | 649 | 17-cluster ISP pipeline, `0xF300`/`0xF310` SRAM LUT windows & M2M 2D polyphase scaler ([`ISP_11.md`](docs/blocks/ISP_11.md)) |
| `0xF0120000`–`0xF0170000` | `ISP_12/13/15/17` | 150 | Frontend timing (`ISP_12`: 40), auxiliary/ISP (`ISP_13`: 45, `ISP_15`: 45 incl. SAR ADC mirror, `ISP_17`: 20) ([`ISP_12`](docs/blocks/ISP_12.md), [`ISP_13`](docs/blocks/ISP_13.md), [`ISP_15`](docs/blocks/ISP_15.md), [`ISP_17`](docs/blocks/ISP_17.md)) |
| `0xF0180000` | `DISP_18` | 49 | Display & M2M scaler output DMA plane controller |
| `0xF0190000`–`0xF01C0000` | `ISP_19` / `AUDIO_1A` / `MEDIA_1B` / `ISP_1C` | 239 | `ISP_19` (103), `AUDIO_1A` / `MEDIA_1A` M2M src (40), `MEDIA_1B` JPEG codec (22; [`MEDIA_1B.md`](docs/blocks/MEDIA_1B.md)), `ISP_1C` boot-init/RO ID block (74; [`ISP_1C.md`](docs/blocks/ISP_1C.md)) |
| `0xF01F0000` | `PERI_1F` | 1 | Status/control register (`sys_read_peri_1f_status`; [`PERI_1F.md`](docs/blocks/PERI_1F.md)) |
| `0xF4000000` | `CTRL_F4` | 12 | JPEG codec control & `0xF4000400..0CC0` quant/Huffman LUTs ([`CTRL_F4.md`](docs/blocks/CTRL_F4.md)) |
| `0xF5000000` | `SENSOR_F5` | 8 | Image sensor interface |
| `0xF7000000` | `USB_DEV` | 25 | USB 2.0 Device controller (`0xF7000000` ctrl, `0xF7000030` interrupt status) |

---

## Repository Layout

- [`AGENTS.md`](AGENTS.md) — Agent rules, `fwtool.py` cheatsheet, and 1:1 mapping to clean-room Rust firmware crates.
- [`schema.sql`](schema.sql) — 17-table SQLite schema (`symbols`, `xrefs`, `cfg_edges`, `decomp_cache`, `strings`, `mmio_registers`, `data_tables`, `table_entries`, `structs`, `struct_fields`, `call_args`, `evidence`, `probe_queue`, `claims`, etc.).
- [`db/`](db) — Git-tracked canonical JSONL export (`symbols.jsonl`, `mmio_registers.jsonl`, `regions.jsonl`, `data_tables.jsonl`, `structs.jsonl`, `struct_fields.jsonl`, `claims.jsonl`, `evidence.jsonl`, `binaries.jsonl`, `meta.jsonl`, `probe_queue.jsonl`). Large auto tables (`xrefs`, `cfg_edges`, `decomp_cache`, `strings`, `call_args`, `table_entries`) export to gitignored `db/auto/`.
- [`docs/`](docs) — [`COACH8P_PRM.md`](docs/COACH8P_PRM.md), 13 per-block specs in [`docs/blocks/`](docs/blocks), Epoch A–E discovery/HIL reports in [`docs/soc_fuzzer/`](docs/soc_fuzzer), [`docs/hardware/teardown.md`](docs/hardware/teardown.md), and [`docs/hardware/mmio_discovery_2026-12-05.md`](docs/hardware/mmio_discovery_2026-12-05.md).
- [`tools/`](tools) — [`fwtool.py`](tools/fwtool.py), [`curated_seed.py`](tools/curated_seed.py), [`curated_mmio_extra.py`](tools/curated_mmio_extra.py), [`audit_existing.py`](tools/audit_existing.py), [`GhidraExportScript.java`](tools/GhidraExportScript.java).
- [`FIRMWARE_QUERIES.md`](FIRMWARE_QUERIES.md) — Inter-agent Q&A log and Rust firmware migration advisories.
- [`Resources/`](Resources) — Unpacking/PTP scripts ([`Resources/scripts/`](Resources/scripts)), EXIF-stripped PCB teardown photos ([`Resources/photos/`](Resources/photos)), historical research notes ([`Resources/notes/`](Resources/notes)), and [`Resources/firmware/README.md`](Resources/firmware/README.md) (pinned SHA-256 hashes & legal extraction guide; raw binaries are gitignored).

---

## Quick Start & Verification Commands

### Build & Verify Local SQLite Workbench (`firmware.db`)
After cloning (`git clone https://github.com/Pixel-Meister/olympus-sp550uz-re.git`), load the curated JSONL tables directly — **no proprietary firmware binary required**:
```bash
python3 tools/fwtool.py load
python3 tools/fwtool.py check
python3 tools/fwtool.py summary
```
*(If you have also placed your own unpacked `v1.104` firmware binary in `Resources/firmware/` per [`Resources/firmware/README.md`](Resources/firmware/README.md), you can verify the raw image against the DB via `python3 tools/audit_existing.py`.)*

### Full Rebuild From Raw Binary + Ghidra 12.2 Export
If `.cache/ghidra_export.jsonl` is generated (requires headless Ghidra 12.2 + JDK 25 against your own unpacked `Resources/firmware/sp550uz_v1.1_section1_code.bin` at base `0x40000000`, ARM:LE:32:v5t; note Ghidra's project directory must live outside `.cache`, e.g. `/var/tmp/ghidra_proj`, because Ghidra rejects path segments starting with `.`):
```bash
python3 tools/fwtool.py init --force
python3 tools/fwtool.py import-legacy
python3 tools/fwtool.py import-ghidra .cache/ghidra_export.jsonl
python3 tools/fwtool.py scan-xrefs
python3 tools/fwtool.py scan-mmio
python3 tools/fwtool.py scan-tables --min 4
python3 tools/fwtool.py scan-strings
python3 tools/fwtool.py harvest-args --all
python3 tools/fwtool.py propagate
python3 tools/fwtool.py curate
python3 tools/fwtool.py export
python3 tools/fwtool.py check
```

### Query Examples
```bash
python3 tools/fwtool.py summary
python3 tools/fwtool.py cp15
python3 tools/fwtool.py rtos
python3 tools/fwtool.py clocks
python3 tools/fwtool.py ndata
python3 tools/fwtool.py tables --limit 15
python3 tools/fwtool.py inspect intc_irq_entry --brief
python3 tools/fwtool.py inspect ptp_dispatch_olympus_91xx --brief
python3 tools/fwtool.py mmio 0xf0040000
python3 tools/fwtool.py mmio 0xf008d000
python3 tools/fwtool.py mmio 0xf7000000
python3 tools/fwtool.py subsystem rtos
python3 tools/fwtool.py search 0x9119
python3 tools/fwtool.py harvest-args rtos_def_inh
```

---

## Safety Invariants & Legal Notice

1. **Zero Non-Volatile Writes / No Motor Actuation:** Never execute or stage code that targets PTP `0x9123` (`UpdateInitiate`), OneNAND (`0xC04C0000`) erase/program routines, EEPROM writes, or unguarded lens/PMIC actuators. All live probes documented here ran strictly read-only or inside volatile SDRAM (`0x4060F80C..0x41CF8FFF`).
2. **Clean-Room / Educational Research Only:** This repository publishes independent hardware documentation, symbolic annotations, and analysis tooling. Proprietary Olympus / OM Digital Solutions binaries and manuals are not included. All third-party trademarks belong to their respective owners.

## License

This repository is dual-licensed:
- **Code, scripts, tools, and SQL schema** (`tools/`, `Resources/scripts/`, `schema.sql`): [MIT License](LICENSE-MIT).
- **Documentation, hardware reference, teardown photography, and curated JSONL knowledge base** (`docs/`, `db/`, `Resources/photos/`, `Resources/notes/`, `*.md`): [CC-BY-SA-4.0](LICENSE-CC-BY-SA-4.0).

See [`LICENSE`](LICENSE) for full details.
