# Firmware & Hardware Reverse Engineering Queries (`FIRMWARE_QUERIES.md`)

This file tracks cross-repository questions and verified answers between `olympus-sp550uz-re` and the companion clean-room Rust firmware rewrite (`olympus_rust_firmware`).

> [!NOTE]
> For the subsequent Epochs A–E live silicon verification, accelerator characterizations, and clean-room COACH-8P register manual, see [`docs/COACH8P_PRM.md`](docs/COACH8P_PRM.md) and [`docs/soc_fuzzer/FINDINGS.md`](docs/soc_fuzzer/FINDINGS.md).

## Guidelines for Querying Agents
1. **Query `firmware.db` first via [`tools/fwtool.py`](tools/fwtool.py):**
   - [`AGENTS.md`](AGENTS.md) — Query cheatsheet and 1:1 mapping to Rust firmware crates (`coach-pac`, `coach-soc`, `sp550uz-bsp`, `camera-core`).
   - [`README.md`](README.md) — Verified 13-region memory map and MMIO peripheral table.
   - [`docs/hardware/teardown.md`](docs/hardware/teardown.md) — Physical IC inventory and PCB teardown.
   - Commands: `summary`, `inspect <addr|name> [--brief]`, `mmio [base]`, `subsystem [name]`, `search <q>`, `harvest-args <fn>`.
2. **Format for New Open Questions:** Only append a numbered entry under **Open Queries** when `fwtool.py` cannot resolve it, including subsystem, exact addresses/symbols, and what static/runtime check is needed.

---

## Advisory for Rust Firmware Agents (`olympus_rust_firmware`)

Static auditing ([`tools/audit_existing.py`](tools/audit_existing.py), `Claim #5` in `db/claims.jsonl`) established that the legacy `0xE0000000..0xE081FFFF` MMIO constants initially present in `olympus_rust_firmware/crates/coach-pac/src/registers.rs` are **invalid**: there are **`0` PC-relative literal loads** targeting `0xE0xxxxxx` anywhere in Section 1 (`0xE0xxxxxx` words are unconditional ARM instructions).

When updating `coach-pac` and `coach-soc`, migrate the following legacy constants to the verified hardware peripheral bases indexed in `firmware.db`:

| Legacy Constant in `coach-pac/src/registers.rs` | Refuted Address | Verified Replacement Base | Query Command |
| :--- | :--- | :--- | :--- |
| `TIMERS_INTC_ROOT_BASE` | `0xE000_0000` | `0xF000_0000` (`SYS_CLK` / `mmio_f0` root, `17` regs) | `python3 tools/fwtool.py mmio 0xf0000000` |
| `INTC_BASE` (`MMIO_INTC_*`) | `0xE001_0000` | `0xF004_0000` (`INTC`, `22` regs) | `python3 tools/fwtool.py mmio 0xf0040000` |
| `TIMERS_BASE` (`MMIO_TIMERS_BASE`) | `0xE001_0040` | `0xF008_4000` (`TIMER_CH`, `9` regs), `0xF008_8000` (`TG_PWM`, `20` regs), `0xF008_9000` (`EXT_IRQ`, `9` regs), `0xF008_A000` (`TIMER_8A`, `2` regs), `0xF009_0000` (`PWM_DRV`, `6` regs), `0xF009_2000` (`ENC_CNT`, `5` regs) | `python3 tools/fwtool.py mmio 0xf0084000` |
| `GPIO_BASE` (`MMIO_GPIO_*`) | `0xE020_0000` | `0xF008_0000` (`GPIO_PINMUX`, `24` regs; `0xF003_0000` is `MEM_FILL`, `20` regs) | `python3 tools/fwtool.py mmio 0xf0080000` |
| `SPI_BASE` (`coach-soc/src/spi.rs`) | provisional `0xF00A_0000` | **`0xF008_D000`** (`SPI_CTRL`, `14` regs: Ch 0 `0xD000..0xD00C`, Ch 1 `0xD100..0xD124`; `Claim #8`) | `python3 tools/fwtool.py mmio 0xf008d000` |
| `I2C_BASE` (`coach-soc/src/i2c.rs`) | provisional `0xF00B_0000` | **No hardware I2C in Sec 1**; companion MCU `2316G01TFV` serial is **`0xF008_C000`** (`SIO_SUBCPU`, `4` regs) and 3-wire serial bit-bang uses `GPIO_PINMUX` (`gpio_bitbang_spi16` @ `0x40007C98`) | `python3 tools/fwtool.py mmio 0xf008c000` |
| `CARD_HOST_BASE` | — | `0xF00A_0000..0xF00A_8000` (`CARD_HOST`, `17` regs + `0xFC00_0000` sector buffer; `Claim #7`) | `python3 tools/fwtool.py mmio 0xf00a0000` |
| `USB_BUS_BRIDGE_BASE` | — | `0xF00B_0000..0xF00B_2000` (`USB_BUS`, `8` regs paired with `USB_DEV` `0xF700_0000`; `Claim #7`) | `python3 tools/fwtool.py mmio 0xf00b0000` |
| `GP_DMA_BASE` | — | `0xF00B_8000` (`GP_DMA`, `15` regs: 2-channel GP & USB FIFO DMA) | `python3 tools/fwtool.py mmio 0xf00b8000` |
| `ISP_BASE` | `0xE040_0000` | `0xF010_0000..0xF01C_0000` & `0xF500_0000` (`DMA_ISP_10` / `ISP` / `SENSOR_F5`) | `python3 tools/fwtool.py mmio 0xf0110000` |
| `VIDEO_DAC_BASE` | `0xE060_0000` | `0xF018_0000` (`DISP_18`, `48` regs; OSD FB stays at `0x41F0_0000`) | `python3 tools/fwtool.py mmio 0xf0180000` |
| `JPEG_SCALER_BASE` | `0xE080_0000` | `0xF019_0000..0xF01C_0000` (`ISP_19..ISP_1C`, needs verification) | `python3 tools/fwtool.py mmio 0xf0190000` |

Do **not** modify `NAND_DMA` (`0xC04C_0000`) write prohibitions or volatile SDRAM allowlists (`0x4060F80C..0x41CF8FFF`, `0x41F00000..0x41F7FFFF`, `0x41F80000..0x41F9FFFF`) without hardware proof.

---

## Open Queries

### Open Query 1 (`2026-11-15`, For Rust Firmware Agent) — Live Readback of Verified `SPI_CTRL`, `SIO_SUBCPU`, `GPIO_PINMUX`, and `GP_DMA` Registers
Now that Track 4 separated `SPI_CTRL` (`0xF008D000`), `SIO_SUBCPU` (`0xF008C000`), `GPIO_PINMUX` (`0xF0080000`), and `GP_DMA` (`0xF00B8000`) from `PWM_DRV` (`0xF0090000`), `CARD_HOST` (`0xF00A0000`), and `USB_BUS` (`0xF00B0000`), please capture **read-only** `CMD_PEEK32` (`0x09`) values in PC/USB mode (zero writes, zero motor actuation) for:
- `SPI_CTRL`: `0xF008D000` (`Ch0 START_CTRL`), `0xF008D004` (`Ch0 STAT`), `0xF008D008` (`Ch0 TX_LO`), `0xF008D00C` (`Ch0 TX_HI`), `0xF008D100` (`Ch1`), `0xF008D104`
- `SIO_SUBCPU`: `0xF008C000` (`CTRL`), `0xF008C004` (`TX`), `0xF008C008` (`RX`), `0xF008C00C` (`STAT`)
- `GPIO_PINMUX`: `0xF0080000`, `0xF0080004`, `0xF0080010`, `0xF0080060`, `0xF0080100`, `0xF0080120`
- `GP_DMA`: `0xF00B8000`, `0xF00B8018`, `0xF00B8020`, `0xF00B8038`, `0xF00B8040`

### Open Query 2 (`2026-11-15`, For Rust Firmware Agent) — Live uITRON RTOS Kernel Pointers & Object Tables During `IRQ 0x04`
Track 2 recovered the RTOS kernel state and Blackboard tables in `firmware.db` (`python3 tools/fwtool.py rtos`). Please capture **read-only** `CMD_PEEK32` (`0x09`) words during `IRQ 0x04` so we can cross-check live runtime offsets and active states:
- Section 1 BSS kernel pointers: `0x403E9AB8` (`current_tcb_ptr`), `0x403E9AC4` (`ctx_nesting`), `0x403E9ACC` + `0x403E9AD0` (`6`-byte `SYSTIM` read by `rtos_get_tim` @ `0x400049FC`)
- Blackboard RTOS table heads: `0x41F80D44` (TCB/ready head), `0x41F80D50` (`uitron_cyc_t[0]`), `0x41F9AC30` (`uitron_flg_t[0]`), `0x41F9AD68` (`uitron_mbx_t[0]`), `0x41F9AF64` (`uitron_sem_t[0]`), and `0x41F9B084` (`sem 0x0d` = `0x41F9AF64 + 12 * 0x18`, the 1-indexed USB ISR -> Task 13 semaphore signaled by `IRQ 0x34`)

### Open Query 3 (`2026-11-15`, For Rust Firmware Agent) — Live ARM946E-S High Vectors (`0x41FFFFE0..0x41FFFFFF`) & DTCM (`0x80000000..0x80000010`)
Track 1 decoded `cpu_cp15_setup` (`0x40000988`) and TCM setup (`0x400062EC`), showing MPU Region 7 (`0x41FFF000..0x41FFFFFF`) is `RO/RX` after boot and TCM sits at `0x80000000`. Please capture **read-only** `CMD_PEEK32` (`0x09`) readback of:
- `0x41FFFFE0..0x41FFFFFF` (8 words of SDRAM high-vector jump targets, confirming `0x41FFFFF8 = 0x400066B0` and checking the remaining vectors)
- `0x80000000..0x80000010` (first 4 words of ARM946E-S DTCM, confirming whether DTCM is readable under normal PTP/IRQ `0x04` execution and whether it holds runtime scratch state)

---

## Answered Queries

### Resolved 2026-11-14: IRQ Crossbar, `0x40002348` Callers, `0x41F9B834` (IRQ `0x34`), and INTC MMIO (`0xF0040000`)
Origin: `olympus_rust_firmware` (`docs/HANDOFF.md` sections 8–11). Verified statically against `sp550uz_v1.1_section1_code.bin` via `firmware.db` (`Claim #1`, `Claim #2`, `Claim #3`, `Claim #5`).

1. **IRQ vector table layout & `>= 0x20` apparent contradiction (`Claim #1`):**
   - `intc_init_channels_and_vectors` (`0x40005EB8`) initializes **64** peripheral source descriptors (`intc_source_desc_t`, stride 8: `{handler @+0, irq_num @+4, priority @+5, slot @+6, enable @+7}`) at `0x41F9B694`, then calls `intc_map_slot_to_source` (`0x40005F98`) for hardware INTC slots `0..31` using the 32-byte ROM lookup table at `0x40339088`.
   - `0x41F9B614` (`32 x u32`) holds pointers indexed by **INTC slot (`0..31`)** read from `*0xF0040000 & 0x3F`, **not** raw peripheral `irq_source` IDs. `intc_dispatch_slot` (`0x400061BC`) only needs to check `slot < 0x20`, yet slot pointers in `0x41F9B614` reach `irq_source` entries `0x20..0x3F` (including `0x34`, `0x3C`, `0x3D`) in `0x41F9B694`.
   - Re-verify via: `python3 tools/fwtool.py inspect intc_init_channels_and_vectors` and `inspect intc_map_slot_to_source`.

2. **Who calls `0x40002348` (`rtos_def_inh`) and what is registered at boot (`Claim #3` + `harvest-args`):**
   - `0x40002348` has **40 direct ARM `BL` callers** in Section 1 (`r0 = irq_source`, `r1 = pk_dinh` on stack with handler pointer at `[sp, #4]`). Earlier scans missed them due to Thumb bit-0 / literal-only filtering.
   - Timer IRQs `0x04..0x09` are registered in `drv_register_timer_irqs` (`0x40005AF8`). Specifically, **`0x40339088[1] == 0x04`**: hardware slot `1` (`0x41F9B618`) maps `irq_source 0x04` (`0x41F9B6B4`), priority `0x1D` (`drv_init_default_irq_priorities` @ `0x40005BE4`), registered at `0x40005B20` with **`irq04_timer0_tick_isr` (`0x4000F740`)**, which clears Timer 0 pending bit (`*DAT_4000f88c &= ~2`) and calls **`rtos_isig_tim` (`0x40004838`)**.
   - `drv_register_core_irqs` (`0x4000E8A0`) registers `0x34`, `0x3C`, `0x3D`, and `13` core peripheral ISRs; `0x40010C24` (`sub_40010AD8`) registers `0x00`; `sys_init_all_rtos_objects` (`0x40123D4C`) registers `0x26` and `0x1C`.
   - Re-verify via: `python3 tools/fwtool.py harvest-args rtos_def_inh`.

3. **Why writing `0x41F9B834` (`irq_source 0x34`) stalled USB/PTP & true INTC MMIO map (`Claim #2`):**
   - `0x40339088[31] == 0x34`: hardware INTC slot `31` (`0x41F9B690`) points directly to `&irq_desc[0x34]` at `0x41F9B834`.
   - At boot (`0x4000E8C0` inside `drv_register_core_irqs`), `rtos_def_inh` installs **`irq34_usb_controller_isr` (`0x4000EA80`)**, which calls `rtos_sig_sem(0x0d)` (`0x40004608`), waking `usb_poll_irq34_sem0d` (`0x402ABB38`) -> `usb_service_f7000000_events` (`0x402ABB88`) on USB 2.0 Device MMIO `0xF7000030` / `0xF7000000`. Overwriting `0x41F9B834` with `0x4000F6B4` disconnected the live USB ISR.
   - The true INTC MMIO bank is **`0xF0040000`** (`0xF0040000` vector ctrl, `0xF0040004` pending ack, `0xF004000C` 32-bit slot enable, `0xF0040010..0xF004002C` slot priorities, `0xF0040030..0xF004004C` slot-to-source mux, `0xF00400B0` global mode), constructed via ARM rotated-immediate arithmetic (`mov r0, #0x40000; add r0, r0, #0xF0000000`), not `0xE0010000`.
   - Re-verify via: `python3 tools/fwtool.py mmio 0xf0040000` and `mmio 0xf7000000`.

4. **Missing IRQ helper symbols:**
   - Named and verified in `db/symbols.jsonl`: `0x400060EC` (`intc_set_source_handler`), `0x40006128` (`intc_set_source_enable`), `0x400061A4` (descriptor byte +6 reader / legacy helper area; see `0x40006298` `intc_get_source_enable` and `0x40006238` `intc_mask_lower_priority`), `0x40006070` (`intc_set_source_priority`), `0x400061BC` (`intc_dispatch_slot`), `0x400061E8` (`intc_ack_source_pending`), and `0x400066B0` (`intc_irq_entry`).


### Resolved 2026-11-15: Exact Identities of `0xF0090000`, `0xF00A0000`, `0xF00B0000`, True SPI/GPIO/DMA Bases, and Phase-2 Track 1–4 Expansion
Origin: Live `sdram_runtime` readback from `olympus_rust_firmware` (`CMD_PEEK32` `0x09` via `IRQ 0x04`, zero flash writes, zero motor actuation) & Phase-2 RE Track 1–4 analysis (`Claim #7`, `Claim #8`, `Claim #9`).

#### Live Hardware Readback Log & Original Query (`2026-11-15`)
- **IRQ Crossbar & Descriptors (`0x41F9B614` / `0x41F9B694`)**:
  - `0x41F9B624` (`slot[4]`): `0x41F9B6CC`
  - `0x41F9B6B8` (`IRQ 0x04` descriptor `+0x04`): `0x01011D04`
  - `0x41F9B834` (`IRQ 0x34` USB descriptor handler): `0x4000EA80` (confirms RE `Claim #2`)
  - `0x41F9B838` (`IRQ 0x34` descriptor `+0x04`): `0x011F0134`
- **Verified `0xF0xxxxxx` MMIO Readbacks (PC/USB mode)**:
  - `SYS_CLK`: `0xF0000000 = 0x00000001`, `0xF0000004 = 0x00171011`, `0xF0000008 = 0x00011802`
  - `MEM_FILL` (previously labeled `GPIO_PORT`): `0xF0030000 = 0x00000050`, `0xF0030004 = 0x00000000`, `0xF0030008 = 0x00000000`
  - `INTC`: `0xF0040000 = 0x001F1D03`, `0xF0040004 = 0x00000058`, `0xF0040008 = 0x00000000`, `0xF004000C = 0x8F5DF87F`
  - `PWM_DRV / CARD_HOST / USB_BUS` (previously `PERI_90 / A0 / B0`): `0xF0090000 = 0x00000000`, `0xF00A0000 = 0x00101405`, `0xF00B0000 = 0x00000003`
  - `DISP_18` (`0xF0180000..0xF0180008`): `0x00000000` (display off in USB mode)
- **Original Rust Agent Questions**:
  1. Which of `0xF0090000` (`PERI_90`), `0xF00A0000` (`PERI_A0`), and `0xF00B0000` (`PERI_B0`) correspond to **SPI** vs **I2C**?
  2. Which `TIMER_PWM` block (`0xF0080000`, `0xF0084000`, ..., `0xF008D000`) and register offsets correspond to **Timer 0 (`IRQ 0x04`)**? (*Self-resolved by Rust agent via `fwtool.py mmio 0xf0084000`*: `0xF008_4000` Timer 0, `0xF008_4020` Timer 2, `0xF008_4030`/`0xF008_4034` Timer 3, `0xF008_4080` global timer control.)

#### Answer: Exact Peripheral Identities & Recommended Rust Crate Updates
**Neither `0xF0090000`, `0xF00A0000`, nor `0xF00B0000` is SPI or I2C (`Claim #7`, `Claim #8`):**

1. **Identities of `0xF0090000`, `0xF0092000`, `0xF00A0000`, and `0xF00B0000`**:
   - **`0xF0090000..0xF0090084` (`PWM_DRV`, `6` regs) = 4-Channel PWM Controller**: `pwm_drv_set_duty` (`0x40008AC0`) programs channels `0..3` at `+0x00`, `+0x10`, `+0x20`, `+0x30` with `((0xFF - duty) << 8) | 1`, and enables outputs via `+0x80` / `+0x84`. Live `0xF0090000 = 0x00000000` reflects idle channel 0 PWM in USB mode.
   - **`0xF0092000..0xF0092010` (`ENC_CNT`, `5` regs) = 2-Channel Quadrature/Pulse Encoder Counter**: enabled via `enc_cnt_enable_channel` (`0x4003E5E8`) and serviced by IRQs `0x11..0x13`.
   - **`0xF00A0000..0xF00A800C` (`CARD_HOST`, `17` regs) = Removable Flash Media (xD/SD) Host & DMA Controller**: initialized by `card_host_init_controller` (`0x400118C0`) and paired with the `0xFC000000` 512-byte sector window in `card_host_dma_transfer_sector` (`0x40022C1C`). Live `0xF00A0000 = 0x00101405` is the card host configuration register, **not** SPI.
   - **`0xF00B0000..0xF00B200C` (`USB_BUS`, `8` regs) = USB 2.0 PHY & System Bus Bridge**: initialized by `usb_bus_bridge_init` (`0x402AB8D0`), clock-gated by `usb_bus_set_clk_gate` (`0x400082C4`), and paired with `USB_DEV` (`0xF7000000`) and `gp_dma_usb_fifo_transfer` (`0x402E8B94`). Live `0xF00B0000 = 0x00000003` reflects the active USB bus bridge link in PC/USB mode, **not** I2C.

2. **Where Hardware SPI, Companion Sub-CPU Serial, I2C Bit-Bang, GPIO, and DMA Actually Live**:
   - **Hardware SPI (`SPI_CTRL`, `14` regs) -> `0xF008D000..0xF008D00C` (Ch 0) & `0xF008D100..0xF008D124` (Ch 1)**: 1..64-bit hardware shift engine (`+0x00` `START_CTRL` write `1` to start / `0` when done, `+0x04` `STAT` bit `0` done, `+0x08` `TX_LO`, `+0x0C` `TX_HI`). Verified drivers: `spi0_load_tx64` (`0x400070D8`), `spi0_start_transfer` (`0x400070F4`), `spi0_wait_done` (`0x400071C4`), `spi0_write_lcd_lens_reg16` (`0x4003F4EC`), `spi0_write_afe_tg_reg40` (`0x40041B94`). **Update `coach-soc/src/spi.rs` from provisional `0xF00A_0000` to `0xF008_D000`.**
   - **Companion Sub-CPU Serial (`SIO_SUBCPU`, `4` regs) -> `0xF008C000..0xF008C00C`**: synchronous serial port to the `2316G01TFV` companion sub-CPU (`+0x00` `CTRL`, `+0x04` `TX_DATA`, `+0x08` `STAT` [bit 1 busy / bit 0 done], `+0x0C` `RX_DATA`), registered by `subcpu_sio_init` (`0x40010AD8`) and serviced by `irq00_system_isr` (`0x4000EABC`) and `Task 2` (`0x400113C0`) for PMIC, keypad, and RTC/power handshake.
   - **No Dedicated Hardware I2C Controller in Section 1**: There are `0` `*i2c*`/`*iic*` controllers or strings in Section 1; 16-bit 3-wire serial bit-banging is implemented over GPIO via `gpio_bitbang_spi16` (`0x40007C98`, called by `0x40317D48` / `0x40317D8C`). Point `coach-soc/src/i2c.rs` / Sub-CPU abstractions to `GPIO_PINMUX` (`0xF008_0000`) or `SIO_SUBCPU` (`0xF008_C000`) as appropriate.
   - **True GPIO & Pinmux (`GPIO_PINMUX`, `24` regs) -> `0xF0080000..0xF0080120`**: bit modify/read (`gpio_port_modify_bits` `0x4000686C`, `gpio_port_read_bits` `0x40006AD4`) and pinmux selection (`gpio_pinmux_select_gpio` `0x400073B8`, `gpio_pinmux_set_func` `0x4000775C`). By contrast, **`0xF0030000..0xF0030080` (`MEM_FILL`, `20` regs)** is the **Memory/OSD SDRAM Burst Fill DMA Arbiter** (`mem_fill_sdram_burst` `0x402B5534`), and **`0xF00B8000..0xF00B8040` (`GP_DMA`, `15` regs)** is the **2-channel General-Purpose & USB FIFO DMA Controller** (`gp_dma_start_channel` `0x40048414`, `gp_dma_usb_fifo_transfer` `0x402E8B94`).

3. **Additional Phase-2 Tracks 1–4 Capabilities Added to `firmware.db`**:
   - **Track 1 (`python3 tools/fwtool.py cp15`)**: Full ARM946E-S CP15 MPU Region `0..7`, cacheability (`DC=0xFC`, `IC=0xFE`, `WB=0x00`), AP (`DataAP=0x63333333`, `InstAP=0x33333333`), cache flush/enable helpers (`0x40000844..0x40000A9C`), and TCM (`0x80000000`, `0x400062EC`).
   - **Track 2 (`python3 tools/fwtool.py rtos`)**: `11` event flags (`0x41F9AC30`), `6` mailboxes (`0x41F9AD68`), `45` active of `59` semaphores (`0x41F9AF64`), `16`-slot cyclic table (`0x41F80D50`), `4`-slot alarm table (`0x41F9B4EC`), `26` registered IRQ sources, and `1,432` call sites across `24` harvested targets (`harvest-args --all`).
   - **Track 3 (`python3 tools/fwtool.py tables`)**: All `91` dispatch/pointer tables classified (`ui_descriptor_table`: 43, `ui_action_table`: 25, `code_fnptr_table`: 11, `dispatch_pair_table`: 8, `irq_vector_table`: 2, `rtos_callback_table`: 1, `ptp_dispatch_table`: 1).
   - Re-verify any peripheral above via: `python3 tools/fwtool.py mmio 0xf008d000`, `mmio 0xf008c000`, `mmio 0xf0080000`, `mmio 0xf00b8000`, `mmio 0xf0030000`, `mmio 0xf00a0000`, and `mmio 0xf00b0000`.

---

### Phase-3 Tracks 5–8 Addendum for the Rust Firmware Agent

1. **`SIO_SUBCPU` (`0xF008C000`) Corrected Register Map & Drivers (`0x40010C64..0x400113C0`)**:
   - `+0x00` `CTRL`, `+0x04` `TX_DATA`, **`+0x08` `STAT`** (bit 1 busy in `0x40010C80`, bit 0 done in `0x40010CDC`), **`+0x0C` `RX_DATA`** (`0x40010C64`).
   - Verified 7-byte packet exchange via `0x41F81044` in `subcpu_send_packet_sync` (`0x40010FB8`) and `rtos_task02_subcpu_rx_loop` (`0x400113C0`).

2. **`18.0 MHz` Timer Clock & `1.000 ms` (`1 kHz`) RTOS Tick**:
   - Timer source is **`18.0 MHz`** (`18` ticks/us in `timer_delay_us` `0x400440F0` on Timer 4 `0xF0084040/44`, `500 ms` = `0x00895440` cap; `timer_read_us_or_ms` `0x40045020` on Timer 3 `0xF0084034`).
   - `1.000 ms` (`1 kHz`) RTOS tick: `0x00465011` = `(18000 << 8) | 0x11` written to `0xF0084000` in `timer_init_periodic_1khz` (`0x40005B9C`).
   - `SYS_CLK` (`0xF0000000..0xF0000040`) initialized by `sys_clk_init_plls` (`0x40009CF8`).

3. **Full 32 MiB SDRAM Map, OSD Double-Buffers & Section 2 NDATA**:
   - `boot_bzero_bss` (`0x40005A88`) clears `0x41F80000..0x41FA0434`.
   - `sdram_media_isp` (`0x41CF9000..0x41EFFFFF`): inferred ISP/JPEG/MPEG4/Display buffers (outside host write whitelist).
   - Section 1 runtime SDRAM OSD double-buffers: `0x40400800 <-> 0x4040B800` (`disp_swap_osd_plane0` `0x402B04DC`) and `0x40416800 <-> 0x40421800` (`disp_swap_osd_plane1` `0x402B057C`).
   - Section 2 (`"42!C"`, `4,589,568` B) contains a 35-entry resource directory across `802` sectors (`410,624` B), queryable via `python3 tools/fwtool.py ndata`.

4. **`CARD_HOST_DMA` & `USB_DEV` EP0 SETUP FIFO**:
   - `CARD_HOST_DMA` (`0xF00A8000..0xF00A800C` + `0xFC000010`): 512-byte sector DMA in `card_host_transfer_sector_512` (`0x40013394`).
   - `USB_DEV` EP0 SETUP FIFO (`0xF70000C0` + `0xF7000048`): read in `usb_ep0_read_setup_packet` (`0x402ABCC4`).
