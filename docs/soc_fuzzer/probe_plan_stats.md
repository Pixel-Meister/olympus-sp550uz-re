# Probe-plan statistics

Tier A (stock reads it, safe block): **325**  
Tier B (write-only in stock; reads give no info): **889**  
Denied (side-effect / actuator / flash / live link): **179**

| block | base | periph | known regs | extent (bytes) | unreferenced word slots in extent | denied |
|---|---|---|---|---|---|---|
| NAND_DMA | 0xc0000000 | NAND_DMA | 4 | 0x13 | 0 | yes |
| SYS_CLK | 0xf0000000 | SYS_CLK | 17 | 0x44 | 0 |  |
| PERI_01_02 | 0xf0010000 | PERI_01_02 | 4 | 0x10 | 0 |  |
| PERI_01_02 | 0xf0020000 | PERI_01_02 | 5 | 0x14 | 0 |  |
| MEM_FILL | 0xf0030000 | MEM_FILL | 20 | 0x84 | 13 |  |
| INTC | 0xf0040000 | INTC | 22 | 0xbc | 25 | yes |
| GPIO_PINMUX | 0xf0080000 | GPIO_PINMUX | 24 | 0x124 | 49 |  |
| TIMER_CH | 0xf0084000 | TIMER_CH | 9 | 0x84 | 24 | yes |
| GPIO_PINMUX | 0xf0088000 | GPIO_PINMUX | 1 | 0x48 | 17 |  |
| TG_PWM | 0xf0088000 | TG_PWM | 19 | 0xac | 24 | yes |
| EXT_IRQ | 0xf0089000 | EXT_IRQ | 9 | 0x84 | 24 | yes |
| TIMER_8A | 0xf008a000 | TIMER_8A | 2 | 0x8 | 0 | yes |
| SIO_SUBCPU | 0xf008c000 | SIO_SUBCPU | 4 | 0x10 | 0 | yes |
| SPI_CTRL | 0xf008d000 | SPI_CTRL | 14 | 0x128 | 60 | yes |
| PWM_DRV | 0xf0090000 | PWM_DRV | 6 | 0x88 | 28 | yes |
| ENC_CNT | 0xf0092000 | ENC_CNT | 5 | 0x14 | 0 | yes |
| CARD_HOST | 0xf00a0000 | CARD_HOST | 3 | 0xc | 0 | yes |
| CARD_HOST | 0xf00a1000 | CARD_HOST | 4 | 0x10 | 0 | yes |
| CARD_HOST | 0xf00a2000 | CARD_HOST | 4 | 0x10 | 0 | yes |
| CARD_HOST | 0xf00a3000 | CARD_HOST | 2 | 0x8 | 0 | yes |
| CARD_HOST | 0xf00a8000 | CARD_HOST | 4 | 0x10 | 0 | yes |
| USB_BUS | 0xf00b0000 | USB_BUS | 6 | 0x28 | 4 | yes |
| USB_BUS | 0xf00b2000 | USB_BUS | 2 | 0x10 | 2 | yes |
| GP_DMA | 0xf00b8000 | GP_DMA | 15 | 0x44 | 2 | yes |
| DMA_ISP_10 | 0xf0100000 | DMA_ISP_10 | 69 | 0x560 | 275 |  |
| ISP_11 | 0xf0110000 | ISP_11 | 648 | 0xe10 | 252 |  |
| ISP_12 | 0xf0120000 | ISP_12 | 39 | 0x100 | 25 |  |
| ISP_13 | 0xf0130000 | ISP_13 | 45 | 0xc0 | 3 |  |
| ISP_15 | 0xf0150000 | ISP_15 | 43 | 0xcc | 8 |  |
| ISP_17 | 0xf0170000 | ISP_17 | 18 | 0x48 | 0 |  |
| DISP_18 | 0xf0180000 | DISP_18 | 48 | 0xe4 | 9 |  |
| ISP_19 | 0xf0190000 | ISP_19 | 103 | 0x1f4 | 22 |  |
| AUDIO_1A | 0xf01a0000 | AUDIO_1A | 40 | 0xa4 | 1 |  |
| MEDIA_1B | 0xf01b0000 | MEDIA_1B | 21 | 0xb4 | 24 |  |
| ISP_1C | 0xf01c0000 | ISP_1C | 68 | 0x700 | 380 |  |
| PERI_1F | 0xf01f0000 | PERI_1F | 1 | 0xc | 2 |  |
| CTRL_F4 | 0xf4000000 | CTRL_F4 | 12 | 0x44 | 5 | yes |
| SENSOR_F5 | 0xf5000000 | SENSOR_F5 | 8 | 0x90 | 28 | yes |
| USB_DEV | 0xf7000000 | USB_DEV | 25 | 0x14c | 58 | yes |