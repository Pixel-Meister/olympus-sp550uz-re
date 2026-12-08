# AGENTS.md — Olympus SP-550UZ (`v1.104`) Firmware Reverse-Engineering Workbench

> **Mission**: Maintain a high-accuracy, token-efficient SQLite/JSONL knowledge base of the Olympus SP-550UZ (`Sanyo EV1MSS11 / TruePic III`, ARM946E-S) firmware to power clean-room firmware rewrites (such as the companion Rust workspace `olympus_rust_firmware`).

## 1. Token Hygiene & Safety Rules
1. **Never bulk-read `db/*.jsonl`, `tools/curated_mmio_extra.py`, `.cache/ghidra_export.jsonl`, or `Resources/firmware/*.bin` into LLM context.**
   Always query `firmware.db` through [`tools/fwtool.py`](tools/fwtool.py). If `firmware.db` is missing, rebuild it in seconds with `python3 tools/fwtool.py load`. For single-register updates, `grep` the `0xF0xxxxxx` address in `tools/curated_mmio_extra.py`, add an override in `tools/curated_seed.py`, or use `fwtool.py annotate`.
2. **Never hallucinate legacy `0xE0xxxxxx` MMIO addresses.**
   `0xE0000000..0xE081FFFF` is **refuted** (`0` PC-relative literal loads in Section 1; `0xE0xxxxxx` words are unconditional ARM instructions). Real SoC peripherals live at `0xF0xxxxxx`, `0xF4000000`, `0xF5000000`, `0xF7000000`, and `0xC0xxxxxx`.
3. **Never write to flash or actuate motors.** Any runtime probes added via `tools/fwtool.py probe add` must be strictly read-only (`<= 4096 B`), never targeting PTP `0x9123` (`0x40317214` / `0x40291694`) or `0xC04C0000` writes.
4. **Evidence required for verification:** Marking a symbol, MMIO register, table, or region `verified` requires an `evidence` row (`disasm`, `decompile`, `hw_test`, or `doc`) and `snake_case` naming (`subsystem_verb_object`). Run `python3 tools/fwtool.py export && python3 tools/fwtool.py check` before finishing edits.

## 2. Core `tools/fwtool.py` Query Commands
```bash
python3 tools/fwtool.py summary                     # Counts by source/confidence, subsystem, peripheral, claims
python3 tools/fwtool.py inspect <addr|name> --brief # Disasm/pseudo-C, signature, callers/callees, MMIO, claims
python3 tools/fwtool.py cp15                        # Decoded ARM946E-S CP15 MPU regions R0..R7, TCM & cache helpers
python3 tools/fwtool.py rtos                        # uITRON task roster, cre_flg/mbx/sem maps, sys clock & IRQ hooks
python3 tools/fwtool.py clocks                      # 18.0 MHz timer clock, 1 kHz RTOS tick, SYS_CLK & CARD/USB DMA notes
python3 tools/fwtool.py ndata                       # Section 2 ("42!C") 35-entry resource directory & OSD double-buffers
python3 tools/fwtool.py tables [--kind K] [--limit N] # Classified 91 dispatch/UI/fnptr/IRQ/PTP tables
python3 tools/fwtool.py mmio [base|addr|name]       # Peripheral register map & accessor functions
python3 tools/fwtool.py subsystem [name] --limit 60 # List subsystem functions (reviewed/propagated first)
python3 tools/fwtool.py search <query> --limit 25   # Search symbols, strings, MMIO, claims, pseudo-C
python3 tools/fwtool.py harvest-args <fn|--all>     # Recover r0-r3 & [sp+imm] args across all call sites
python3 tools/fwtool.py annotate <addr|name> --name <snake_case> --subsystem <sub> \
    --sig "<C sig>" --summary "<1-line>" --conf verified --evidence <kind:ref:note>
python3 tools/fwtool.py export && python3 tools/fwtool.py check
```

## 3. 1:1 Mapping to Rust Crates (`olympus_rust_firmware/crates/`)
| Rust Crate | Scope in Rewrite | Query in `olympus-sp550uz-re` |
| :--- | :--- | :--- |
| **`coach-pac`** | SoC MMIO register blocks, bitfields, memory domain bounds (`0xF0030000` `MEM_FILL`, `0xF0080000` `GPIO_PINMUX`, `0xF008C000` `SIO_SUBCPU`, `0xF008D000` `SPI_CTRL`, `0xF0090000` `PWM_DRV`, `0xF00A0000` `CARD_HOST`, `0xF00B0000` `USB_BUS`, `0xF00B8000` `GP_DMA`) | [`docs/COACH8P_PRM.md`](docs/COACH8P_PRM.md), [`docs/blocks/`](docs/blocks), and `python3 tools/fwtool.py mmio [base]` (`0xF0000000..0xF7000000`, `0xC0000000`; replace legacy `0xE0xxxxxx` constants) |
| **`coach-soc`** | ARM946E-S CP15/TCM (`0x80000000`), INTC crossbar (`0xF0040000`), Timers/TG (`0xF0084000..0xF008A000`, `18.0 MHz` / `1 kHz` tick), SPI (`0xF008D000`), GPIO (`0xF0080000`), GP DMA (`0xF00B8000`), ISP DMA (`0xF0100000`), M2M 2D Scaler (`MEDIA_1A -> ISP_11 -> DISP_18`) | [`docs/COACH8P_PRM.md`](docs/COACH8P_PRM.md), [`docs/blocks/`](docs/blocks), `cp15`, `clocks`, `mmio`, `subsystem irq\|system\|spi\|gpio\|dma` |
| **`sp550uz-bsp`** | Board ICs, OneNAND BML/STL, Sub-CPU (`0xF008C000` `SIO_SUBCPU`: `+0x08 STAT`, `+0x0C RX_DATA`), PWM/Encoders (`0xF0090000`/`0xF0092000`), Card Host (`0xF00A0000`/`0xF00A8000`), lens/LCD/OSD/PMIC/audio | [`docs/hardware/teardown.md`](docs/hardware/teardown.md) + `ndata`, `subsystem subcpu\|onenand\|lens\|osd\|power\|audio\|input`, and `tables` |
| **`camera-core`** | uITRON-compatible kernel tasks/IPC, USB/PTP (`0x91xx`), FS, capture, playback, EXIF, UI | `python3 tools/fwtool.py rtos`, `tables`, `subsystem rtos\|usb_ptp\|fs\|capture\|playback\|exif\|ui`, `structs.jsonl`, `data_tables.jsonl` |
| **`micro-probes`** | Volatile SDRAM probes/runtime (`0x4060F80C`, IRQ `0x04` timer tick vs live IRQ `0x34` USB) | [`FIRMWARE_QUERIES.md`](FIRMWARE_QUERIES.md), [`docs/soc_fuzzer/FINDINGS.md`](docs/soc_fuzzer/FINDINGS.md), `db/claims.jsonl`, `cp15`, `inspect intc_irq_entry` |
