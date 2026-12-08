# `GP_DMA` (`0xF00B_8000..0xF00B_8040`) — 2-Channel Peripheral-DREQ DMA Specification

## 1. Overview & Live Epoch C Proof
- **Base Address**: `0xF00B_8000` (inside `mmio_f0`; paired with `USB_BUS` `0xF00B_0000`, `USB_DEV` `0xF700_0000`, and `SYS_CLK_MOD_GATE3` `0xF000_0038`).
- **Stock ROM Accessors (`firmware.db`)**:
  - `0x4000A608` (`usb_bus_gpdma_reset_init`): Boot reset of `USB_BUS` (`0xF00B_0004/24`) and `GP_DMA` (`0xF00B_8000..0x40`).
  - `0x402E8B94` (`gp_dma_usb_fifo_transfer`): Binds Ch0 DST to `USB_DEV` EP2 TX FIFO (`0xF700_00D0`) and Ch1 SRC to EP1 RX FIFO (`0xF700_00C8`), sets `MMIO_USB_BUS_DMA_SYNC = 0x1D`, `MMIO_USB_BUS_FIFO_ACK = 1`, `SYS_CLK_MOD_GATE3 = 3`, and `GP_DMA_GLOBAL_CTRL = 5`.
  - `0x40048414` (`gp_dma_start_channel`): OneNAND (`0xC04C_0000`) <-> SDRAM DMA up to `0xFE00` B per chunk (`mode = 0x13`, `cfg_stat = (len << 16) | 0x0601`).
  - `0x402ACC4C` / `0x402ACE54` (`usb_dev_start_gpdma_bulk_burst` / `usb_dev_abort_gpdma_ep2`): High-speed USB EP2 bulk IN bursts (`<= 4096 B`) and clean abort/FIFO flush.
- **Live Standalone Peek (`0xF00B_8000..+0x40`, `run_epoch_c_bench.py`)**:
  - `+0x08 = 0x00000002` (`CH0_CFG_STAT` DONE), `+0x14 = 0x00000040`, `+0x28 = 0x00000002` (`CH1_CFG_STAT` DONE), `+0x34 = 0x00000400`, `+0x38 = 0x00000100`, `+0x40 = 0x00000000`.
- **Epoch C Empirical Matrix (`0 / 72` SDRAM-to-SDRAM Passed)**:
  - Testing all `72` combinations of `ch ∈ {0, 1}`, `global_ctrl ∈ {0..5}`, `mode ∈ {0x13, 0x10}`, and `cfg_flags ∈ {0x0600, 0x0400, 0x0000}` on `4096 B` SDRAM-to-SDRAM transfers (`0x40E0_0008 -> 0x40F0_0008`) timed out (`cfg_after = 0x10000xxx`, `matched_bytes = 0`, `guard_ok = True`), while CPU 8-word burst copy achieved `16.0–18.8 MB/s`.
  - **Architectural Conclusion**: `GP_DMA` is strictly **peripheral-DREQ-paced** (USB EP1/EP2 FIFOs & OneNAND controller); it does not service unpaced SDRAM-to-SDRAM memory copies. Constant SDRAM fills should use `MEM_FILL` (`0xF003_0000`, up to `291.9 MB/s`), and general SDRAM-to-SDRAM copies should use cache-coherent CPU 32-byte burst loops (`copy_sdram_gp_dma_or_cpu` updated to eliminate the 200k-spin timeout).

---

## 2. Register Map (`0xF00B_8000..0xF00B_8040`)

| Offset | Address | Name | Access | Role |
|---|---|---|---|---|
| `+0x00` | `0xF00B_8000` | `GP_DMA_CH0_DST` | `rw` | Ch0 destination address (e.g. `USB_DEV` EP2 TX FIFO `0xF700_00D0` or SDRAM) |
| `+0x04` | `0xF00B_8004` | `GP_DMA_CH0_SRC` | `rw` | Ch0 source SDRAM / peripheral address |
| `+0x08` | `0xF00B_8008` | `GP_DMA_CH0_CFG_STAT` | `rw` | `[31:16]` byte length (`<= 0xFE00`), `[15:2]` burst flags (`0x0600`), `[1]` DONE, `[0]` START |
| `+0x0C` | `0xF00B_800C` | `GP_DMA_CH0_MODE` | `rw` | `0x10` idle, `0x13` active burst |
| `+0x10` | `0xF00B_8010` | `GP_DMA_CH0_TRIG` | `rw` | `[0]` `1 -> 0` channel reset pulse |
| `+0x14` | `0xF00B_8014` | `GP_DMA_CH0_R014` | `rw` | Ch0 threshold/config (`0x40` observed live; `0` at boot init) |
| `+0x20` | `0xF00B_8020` | `GP_DMA_CH1_SRC` | `rw` | Ch1 source address (e.g. `USB_DEV` EP1 RX FIFO `0xF700_00C8`) |
| `+0x24` | `0xF00B_8024` | `GP_DMA_CH1_DST` | `rw` | Ch1 destination SDRAM address |
| `+0x28` | `0xF00B_8028` | `GP_DMA_CH1_CFG_STAT` | `rw` | `[31:16]` byte length, `[15:2]` burst flags, `[1]` DONE, `[0]` START |
| `+0x2C` | `0xF00B_802C` | `GP_DMA_CH1_MODE` | `rw` | `0x10` idle, `0x13` active burst |
| `+0x30` | `0xF00B_8030` | `GP_DMA_CH1_TRIG` | `rw` | `[0]` `1 -> 0` channel reset pulse |
| `+0x34..0x3C` | `0xF00B_8034..3C` | `GP_DMA_CH1_R034..3C` | `rw` | Ch1 thresholds/config (`+0x34=0x400`, `+0x38=0x100` observed live) |
| `+0x40` | `0xF00B_8040` | `GP_DMA_GLOBAL_CTRL` | `rw` | `0` = non-USB/OneNAND mode, `5` = USB FIFO DMA mode (`0x402E8B94`) |
