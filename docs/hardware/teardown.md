# Olympus SP-550UZ Physical Hardware Teardown & Silicon Architecture

A comprehensive physical hardware teardown guide and silicon Bill of Materials (BOM) for the **Olympus SP-550UZ** bridge digital camera (`07b4:0109`), documenting board layout, component packages, silicon markings, Side A / Side B placements, and low-level firmware interconnects.

---

## 1. Executive Summary & Teardown Methodology

Physical disassembly and microscopic inspection of the Olympus SP-550UZ main printed circuit board (PCB `SG155-CP1` / `G6300AB`) was performed across 11 high-resolution macro photographs in `Resources/photos/` to correlate firmware static analysis discoveries with physical silicon.

The camera electronics are organized across two primary circuit boards connected via high-density flexible printed circuits (FPCs):
1. **Main Logic Board (`SG155-CP1`)**: Multi-layer high-density interconnect (HDI) PCB containing the central application processor, multi-chip memory package, sub-CPU system controller, power management IC, lens actuator and motor drivers, EVF controller, vertical CCD driver, analog video amplifier, dual-axis optical image stabilization (OIS) subsystem, and storage/communication interfaces.
2. **CCD Sensor & Optical Board**: Houses the 7.1-megapixel 1/2.5-inch interline-transfer CCD image sensor, analog front-end (AFE), and optoelectronic zoom/focus encoder sensors.

---

## 2. Silicon Bill of Materials (BOM)

Physical teardown and microscopic inspection verified 12 primary integrated circuits and discrete sensor assemblies governing the SP-550UZ hardware architecture:

| IC Role | Manufacturer & Part Number | Package & Pins | Board Side | Hardware Specifications & Firmware Interconnect |
|:---|:---|:---|:---|:---|
| **Main Processor / SoC** | **Sanyo EV1MSS11** (`EV1MSS11 N08U6C F0703`) | BGA (~280–320 balls) | **Side A** | **Olympus TruePic III / Zoran COACH-8P (Sanyo Coach platform)** (`SG155`, build `v155-77`). Integrates ARM946E-S 32-bit RISC core @ 150 MHz (48 MHz peripheral bus; live CP15 Main ID `0x41059461`, `CacheType 0x0F112112` = 8 KB I-Cache + 8 KB D-Cache, 4-way, 32 B line). Directly executes Section 1 ARM code loaded at `0x40000000`. Reset vector jumps to `0x40000800`. Integrates SoC MMIO peripheral blocks (`0xC0000000` and `0xF0000000`–`0xF700FFFF`). |
| **Flash & Memory (MCP)** | **Samsung K5R5658LCM-DR75** (`K5R5658LCM-DR75 AQK0281H`) | FBGA (~107–137 balls) | **Side A** (below SoC) | Multi-Chip Package combining **512Mb (64MB) OneNAND Flash** and **256Mb (32MB) Mobile SDRAM** (`0x40000000`–`0x41FFFFFF`). Code and resources load into SDRAM; OneNAND flash is managed via Samsung BML/STL translation layer (`0x40339f1e`–`0x4033b2d2`) through the hardware DMA/NAND controller (`0xC04C0000`). Stores firmware, user assets, and factory calibration data (`NANDDAT.BIN`). |
| **Sub-CPU / System Controller** | **NEC 78K0 (`2316G01TFV`)** (`2316G01TFV 2733-4107 01A BK01875 0643`) | **80-pin QFP** (20 pins/side) | **Side A** (center) | Dedicated **NEC 78K0** 8-bit companion microcontroller clocked by external 4.00 MHz ceramic resonator (`400.Y`). Governs low-level power sequencing, battery ADC voltage monitoring, mode dial and keypad matrix polling (posting `0xD0` key scan packets to `0x41F81044`), RTC clock synchronization, and lens motor coordination. Correlates with firmware string `"8BIT FIRMWARE VERSION"` at `0x40396a1c` and system blackboard at `0x41f80000`. *(Reclassified from legacy 8-pin EEPROM assumption; factory calibration resides in OneNAND `NANDDAT.BIN`).* |
| **Lens Actuator Driver** | **ROHM BU2233GU** (`BU2233GU 647 H40`) | **BGA / CSP** (VCSP85H2) | **Side A** (upper-left) | Dedicated high-precision lens actuator driver IC for autofocus voice-coil motor (VCM), aperture iris shutter actuator, and focus stepping motor group. Interfaced via the RTOS event loop (`0x4019e1e8`) through `RTOS_EvtB_Autofocus` (`0x4019e4c0`). |
| **Dual Motor Driver** | **Sanyo LV8086** (`LV8086 6UK0`) | **24-pin SSOP** (12 pins/side) | **Side A** (center-top) | Dedicated dual H-bridge stepper and DC motor driver. Drives the 18x optical zoom lens barrel traversal and focus gear train drive. Controlled via `RTOS_Evt2_LensMotor` (`0x4019e6b8`) and `RTOS_EvtB_Autofocus` (`0x4019e4c0`). |
| **EVF Micro-Display Controller** | **Kopin KCD-A210-BA** (`KCD-A210-BA EMF30003 0543`) | **QFN** (~36–40 pins) | **Side A** (center) | CyberDisplay EVF Controller: timing generator and column driver for 0.2-inch electronic viewfinder micro-display. Selected when video destination query `0x4012fef4` returns code `1` (built-in LCD is `0`, NTSC video out is `4`, PAL video out is `6`). |
| **Power Management (PMIC)** | **ROHM BD9739KN** (`BD9739KN (e) 701 H25`) | **64-pin QFP** (16 pins/side) | **Side A** (upper-right) | 7-channel switching regulator providing core digital VDD (1.2V), Mobile SDRAM IO (1.8V), 3.3V logic, CCD AFE rails, and motor drive power. Governs standby sleep state power reduction. Interfaced to firmware sleep inhibit query (`0x40150540`, `0x40184be0`, `0x40184e48`) and battery ADC monitoring (`0x41f8ddfc`). |
| **Vertical CCD Driver** | **Panasonic AN20112A** (`[M] 20112 704S7a`) | **32-pin QFP** (8 pins/side) | **Side B** (center-right) | Vertical CCD clock timing driver and high-voltage level-shifter. Translates TruePic III ISP Timing Generator pulses (`0xF0110000`–`0xF013FFFF` / `0xF5000000` ISP domains) into multi-phase vertical transfer clocks for the 7.1 MP CCD sensor. Correlates with CCD defect interpolation maps (`0x402b8000`). |
| **Composite Video Driver** | **Sanyo LA74308** (`74308 6LKB`) | **16-pin SSOP** (8 pins/side) | **Side B** (upper-right) | 75Ω composite analog video line driver amplifier and low-pass reconstruction filter conditioning CVBS video for TV output. Driven by display/video MMIO (`0xF0180000` `DISP_18`) when destination query `0x4012fef4` returns code `4` (NTSC) or `6` (PAL). |
| **Dual-Axis Gyro OIS Controller** | **KMC SSH 645AH** (`KMC SSH 645AH`) | **48-pin QFP** (12 pins/side) | **Side B** (center-right) | Dual-axis angular rate gyro signal processor and CCD-shift Optical Image Stabilization (OIS) servo coprocessor ("TEBURE MICON" / Camera Shake Microcontroller). Interfaced to dual orthogonal gyros, processing pitch and yaw angular rates for real-time sensor-shift voice coil actuation. |
| **Dual Orthogonal Rate Gyros** | Horizontal: `ECM D644` (Pitch)<br>Vertical: `ECM C649` (Yaw) | 2x Hermetic metal cans | **Side B** (adjacent to KMC SSH) | Dual piezoelectric rate gyroscopes sensing angular velocity along Pitch and Yaw axes. Firmware string correlations: `"TEBURE VERSION"` (`0x40396908`), `"BAD TEBURE MICON"` (`0x4039691c`), `"DEFAULT GYRO WAIT TIME:%d"` (`0x40358124`), `"DAC INIT VAL PI:%04d  YA:%04d"` (`0x4035813c`), `"GYRO OFFSET  PI:%04d  YA:%04d"` (`0x40358158`), `"VIBE DATA    PI:%04d  YA:%04d"` (`0x40358178`). |
| **Removable Storage Slot** | **Olympus / Toshiba** (`612319`) | Metal push-push cage | **Side B** (left edge) | xD-Picture Card Socket: removable storage interfaced directly to hardware NAND Flash & DMA controller (`0xC04C0000`). Supports firmware updates via `/FIRMWARE/FIRMWARE.BIN` (`0x402918d4`). |

### Additional Peripheral Interfaces & Clock References
- **USB 2.0 & Multi-IO Connector (Side B)**: Standard Mini-B 5-pin port (`07b4:0109`) and 12-pin Olympus Multi-IO AV jack combining composite video out, mono audio out, and remote release.
- **Reference Crystals / Resonators (Side A)**:
  - `48.000` MHz crystal: Master TruePic III PLL reference yielding 150 MHz CPU core clock and 48 MHz peripheral bus clock.
  - `400.Y` (4.00 MHz) ceramic resonator: Clock reference for 2316G01TFV 80-pin sub-CPU.
  - `20Y...` (20.00 MHz) SMD crystal: Motor and actuator clock synthesis.
  - `C8Z015` (32.768 kHz) SMD crystal: Real-Time Clock (RTC) oscillator with rechargeable backup coin cell.

---

## 3. PCB Layout Architecture

The main logic board (`SG155-CP1`) features dual-sided surface mount component placement:

```
                      SIDE A (Primary Processing & Actuator Side)
+-----------------------------------------------------------------------------------+
|   [FPC: Lens Actuator/AF]             [48.000 MHz]               [FPC: Top Dial]  |
|                                                                                   |
|   +-----------------------+                         +-------------------------+   |
|   |    ROHM BU2233GU      |                         |      ROHM BD9739KN      |   |
|   |   Lens Actuator CSP   |                         |      7-Channel PMIC     |   |
|   |         BGA           |                         |        64-pin QFP       |   |
|   +-----------------------+                         +-------------------------+   |
|                                                                                   |
|   +-----------------------+                         +-------------------------+   |
|   |    Sanyo EV1MSS11     |                         |       Sanyo LV8086      |   |
|   |      TruePic III      |                         |    Dual Motor Driver    |   |
|   |    ARM946E-S @ 150M   |                         |       24-pin SSOP       |   |
|   |         BGA           |                         +-------------------------+   |
|   +-----------------------+                         +-------------------------+   |
|                                                     |   Kopin KCD-A210-BA     |   |
|   +-----------------------+                         |    CyberDisplay EVF     |   |
|   | Samsung K5R5658LCM    |                         |           QFN           |   |
|   |   OneNAND + SDRAM     |                         +-------------------------+   |
|   |      MCP FBGA         |                                                       |
|   +-----------------------+                         +-------------------------+   |
|                                                     |       2316G01TFV        |   |
|   [RTC Battery]   [32.768 kHz]   [4.00 MHz Reson]   |   Sub-CPU Controller    |   |
|     Coin Cell       C8Z015            400.Y         |       80-pin QFP        |   |
|                                                     +-------------------------+   |
|   [FPC: CCD Sensor AFE]                                 [Battery Contacts]        |
+-----------------------------------------------------------------------------------+

                      SIDE B (Sensors, Video & Interface Side)
+-----------------------------------------------------------------------------------+
|   +-----------------------+                         [FPC: 2.5" Main LCD]          |
|   |    xD-Picture Card    |                                                       |
|   |      Socket Cage      |                         +-------------------------+   |
|   |        612319         |                         |      Sanyo LA74308      |   |
|   |       Push-Push       |                         |    Video Driver Amp     |   |
|   +-----------------------+                         |       16-pin SSOP       |   |
|                                                     +-------------------------+   |
|   [High-Voltage Strobe]                             +-------------------------+   |
|   [F5003 2.5A Inductor]                             |    Panasonic AN20112A   |   |
|                                                     |    V-CCD Timing Driver  |   |
|   +-----------------------+   +-----------------+   |        32-pin QFP       |   |
|   |     KMC SSH 645AH     |   | Rate Gyro Cans  |   +-------------------------+   |
|   |    Dual-Axis Gyro     |   | Horizontal:     |                                 |
|   |    OIS Controller     |   |  ECM D644 (PI)  |   +-------------------------+   |
|   |      48-pin QFP       |   | Vertical:       |   |    Olympus Multi-IO     |   |
|   +-----------------------+   |  ECM C649 (YA)  |   |     12-pin USB / AV     |   |
|                               +-----------------+   |        Connector        |   |
|   [USB Mini-B 5-pin Port]                           +-------------------------+   |
|                                                                                   |
|   [Ground Plane Shield]                             [FPC: Keypad / Nav Matrix]    |
+-----------------------------------------------------------------------------------+
```

### 3.1 Side A: Central Computing, Motion Drivers & Power Distribution
- **Sanyo EV1MSS11 BGA**: Central TruePic III application processor managing high-speed buses, ISP pipeline, and RTOS executive.
- **Samsung K5R5658LCM-DR75 MCP FBGA**: Located directly below the EV1MSS11 SoC to minimize trace lengths for the 32-bit SDRAM bus (`0x40000000`–`0x41FFFFFF`) and OneNAND flash controller interface (`0xC04C0000`).
- **2316G01TFV 80-pin QFP Sub-CPU**: Positioned in the center-right quadrant alongside its 4.00 MHz ceramic resonator (`400.Y`). Manages keypad matrix polling, mode dial positions, power rails, and RTOS blackboard state (`0x41f80000`).
- **ROHM BU2233GU BGA/CSP**: Dedicated lens actuator driver situated near the top-left lens FPC connector, driving autofocus voice-coil and iris mechanisms.
- **Sanyo LV8086 24-pin SSOP**: Dual H-bridge motor driver located above the sub-CPU, delivering high-current drive to the 18x zoom barrel traversal motor.
- **Kopin KCD-A210-BA QFN**: Viewfinder micro-display controller adjacent to the LV8086, converting digital video signals from the SoC for the 0.2" EVF.
- **ROHM BD9739KN 64-pin QFP**: 7-channel switching regulator adjacent to power inductors, converting 4x AA battery inputs into regulated core (1.2V), memory (1.8V), logic (3.3V), and motor rails.
- **Frequency References**: 48.000 MHz master PLL crystal, 4.00 MHz sub-CPU ceramic resonator, 20.00 MHz motor clock, and 32.768 kHz RTC crystal.

### 3.2 Side B: CCD Drive, Video Output, Optical Image Stabilization & Interfaces
- **KMC SSH 645AH 48-pin QFP & Dual Gyros**: Dedicated CCD-shift Optical Image Stabilization (OIS) subsystem ("TEBURE MICON"). Directly interfaces with horizontal `ECM D644` (Pitch axis) and vertical `ECM C649` (Yaw axis) hermetic gyro sensors to cancel camera shake.
- **Panasonic AN20112A 32-pin QFP**: Vertical CCD clock driver positioned adjacent to the 30-pin CCD sensor flex connector, level-shifting timing generator pulses (`0xF0110000`–`0xF013FFFF` / `0xF5000000` ISP domains) into multi-phase vertical transfer clocks.
- **Sanyo LA74308 16-pin SSOP**: Video line amplifier and low-pass filter buffering composite analog video signals from the display/video MMIO (`0xF0180000` `DISP_18`) to the 12-pin Multi-IO AV jack.
- **xD-Picture Card Socket (`612319`)**: Metal push-push card cage wired to the hardware NAND flash controller (`0xC04C0000`).
- **Interface Ports**: USB 2.0 Mini-B 5-pin port (`07b4:0109`) and 12-pin Olympus Multi-IO AV jack.

---

## 4. Hardware Interconnect & Bus Topology

```
+---------------------------------------------------------------------------------------------------+
|                                        Sanyo EV1MSS11 SoC                                         |
|                                   (Olympus TruePic III / SG155)                                   |
|                                                                                                   |
|   +-------------------------------------------------------------------------------------------+   |
|   |                          ARM946E-S CPU Core @ 150 MHz (ARMv5TEJ)                          |   |
|   |                               8 KB I-Cache  /  8 KB D-Cache                               |   |
|   +-------------------------------------------------------------------------------------------+   |
|                                                 |                                                 |
|   +--------------------+------------------------+------------------------+--------------------+   |
|   |                    |                        |                        |                    |   |
|   v                    v                        v                        v                    v   |
| [Memory Ctrl]   [NAND/DMA Ctrl]          [ISP Pipeline]            [Video DAC]          [UART/GPIO]   |
| (0xF0000000)     (0xC04C0000)             (0xF0110000)             (0xF0180000)        (0xF00B8000)  |
+---+--------------------+------------------------+------------------------+--------------------+---+
    |                    |                        |                        |                    |
    | 32-bit Bus         | DMA Bus                | Timing Generator       | CVBS Video Out     | Serial /
    v                    v                        v                        v                    | Blackboard
+----------------+  +---------------+       +------------------+     +------------------+       v
| Samsung MCP    |  | xD-Picture    |       | Panasonic        |     | Sanyo LA74308    | +---------------+
| K5R5658LCM     |  | Card Socket   |       | AN20112A         |     | Video Line Amp   | | 2316G01TFV    |
| (Side A)       |  | (Side B)      |       | V-CCD Driver     |     | (Side B)         | | Sub-CPU       |
+----------------+  +---------------+       | (Side B)         |     +------------------+ | 80-pin QFP    |
    |                    |                  +------------------+               |          | (Side A)      |
    +--------+           |                            |                        v          +---------------+
    |        |           v                            v               [12-pin Multi-IO           |
    v        v     [/FIRMWARE/             [7.1 MP CCD Sensor]           AV Connector]           v
[SDRAM]  [OneNAND]  FIRMWARE.BIN]                     |                                   [Power Seq,
 32 MB    Flash                                       v                                    Keypad Matrix,
    |     (512Mb)                              [ROHM BU2233GU]                             Dial Polling]
    |        |                                 [Lens Actuator]                                   |
    v        v                                 [Sanyo LV8086]                                    v
[Sec 1:  [NANDDAT.BIN:                         [18x Zoom Barrel]                          +---------------+
 0x4000]  Factory Cal,                                |                                   | KMC SSH 645AH |
[Sec 2:   Defect Maps,                                v                                   | TEBURE MICON  |
 0x403F]  Serial No.]                          [RTOS Events:                              | OIS Coproc    |
                                                0x02 & 0x0B]                              | (Side B)      |
                                                                                          +---------------+
                                                                                                 |
                                                                                          +------+------+
                                                                                          |             |
                                                                                          v             v
                                                                                     [ECM D644]    [ECM C649]
                                                                                     Pitch Gyro     Yaw Gyro
```

---

## 5. Firmware-to-Silicon Correlation

The physical components identified during the teardown directly correlate with key firmware mechanisms recovered during reverse engineering:

1. **OneNAND Factory Calibration Storage (`NANDDAT.BIN` in Samsung K5R5658LCM MCP)**:
   - Disproves the legacy assumption of an external 24C16 I2C EEPROM.
   - Firmware binary analysis of `sp550uz_v1.1_section1_code.bin` reveals ASCII strings:
     - `0x4039689c`: `"NANDDAT.BIN  V.XX"`
     - `0x403968c4`: `"NANDDATA VERSION"`
     - `0x40396940`: `"BAD NANDDATA\x00\x00\x00\x00NO NAND DATA"`
   - At `0x40151738`, instruction `ldr r1, [pc, #0xe48]` loads the calibration table validation routine.
   - Factory calibration parameters—including CCD defective pixel coordinate maps (`anji_hakuten_pos`, `meiji_kokuten_pos` mapped to `0x402b8000`), optical zoom center calibration, white balance reference matrices, and camera serial number (`000J99208881` queried by PTP opcode `0x1001`)—reside entirely within OneNAND flash managed by Samsung BML/STL routines (`0x40339f1e`).

2. **Dedicated Sub-CPU / System Controller (NEC 78K0 `2316G01TFV`)**:
   - The 80-pin QFP IC on Side A is an **NEC 78K0** 8-bit companion microcontroller clocked by external 4.00 MHz resonator `400.Y`.
   - Firmware string `"8BIT FIRMWARE VERSION"` at `0x40396a1c` correlates with this companion processor.
   - It manages power sequencing, battery ADC voltage thresholds, mode dial positions, keypad matrix scanning, and real-time clock synchronization, posting state updates to the TruePic III system blackboard (`0x41f80000`).

3. **Dual-Axis Gyro OIS Subsystem ("TEBURE MICON" / KMC SSH 645AH & Dual Rate Gyros)**:
   - Dedicated hardware image stabilization coprocessor on Side B paired with horizontal `ECM D644` (Pitch) and vertical `ECM C649` (Yaw) piezoelectric gyro sensors.
   - Correlates with explicit firmware strings and diagnostics:
     - `0x40396908`: `"TEBURE VERSION"` (camera shake microcontroller firmware version)
     - `0x4039691c`: `"BAD TEBURE MICON"` (handshake/initialization fault handler)
     - `0x40358124`: `"DEFAULT GYRO WAIT TIME:%d"`
     - `0x4035813c`: `"DAC INIT VAL PI:%04d  YA:%04d"`
     - `0x40358158`: `"GYRO OFFSET  PI:%04d  YA:%04d"`
     - `0x40358178`: `"VIBE DATA    PI:%04d  YA:%04d"`
     - `0x403581b0`: `"PI LIMIT ERR:%d"`, `"YO LIMIT ERR:%d"`
     - `0x403e8524`–`0x403e8598`: Real-time diagnostic registers (`GyroOfst:`, `ICVref`, `Vibe_p`, `Vibe_y`, `Gain_p`, `Gain_y`, `Rate_o`).

4. **Vertical CCD Driver (Panasonic AN20112A)**:
   - High-voltage level-shifter translating TruePic III ISP Timing Generator pulses (`0xF0110000`–`0xF013FFFF` / `0xF5000000` ISP domains) into multi-phase vertical transfer clocks for the 7.1 MP CCD sensor.
   - Interfaced with CCD defect map interpolation algorithms loaded at `0x402b8000`.

5. **Composite Analog Video Line Driver (Sanyo LA74308)**:
   - 75Ω line amplifier buffering display/video MMIO (`0xF0180000` `DISP_18`) composite output.
   - Correlates with destination query `0x4012fef4`: returns code `4` (NTSC composite) or `6` (PAL composite).
   - Interfaced to standby sleep lock `0x40184e48`: zeroes sleep timeout packet (`sp[6]=0`) to maintain continuous video output during television playback.

6. **Precision Actuator & Motor Drivers (ROHM BU2233GU & Sanyo LV8086)**:
   - Explains RTOS events `0x02` (`RTOS_Evt2_LensMotor` at `0x4019e6b8`) and `0x0B` (`RTOS_EvtB_Autofocus` at `0x4019e4c0`).
   - BU2233GU delivers micro-stepping and coil drive for high-speed autofocus and aperture adjustment.
   - LV8086 drives the dual H-bridge geared motor for 18x optical zoom barrel traversal.

7. **Electronic Viewfinder Controller (Kopin KCD-A210-BA)**:
   - Drives the 0.2-inch CyberDisplay EVF micro-display, activated when video destination query `0x4012fef4` returns code `1`.

8. **Standby Sleep Inhibit & Multi-Rail Power Management (ROHM BD9739KN)**:
   - Interfaced to sleep inhibit checks (`0x40150540`, `0x40184be0`) and battery ADC monitoring at `0x41f8ddfc`.

---

## 6. Document Metadata & Verification

- **Author**: Olympus Reverse Engineering Team
- **Validation**: Physically confirmed against SP-550UZ chassis and PCB hardware across 11 photos in `Resources/photos/`
- **Related Documents**:
  - Main Architecture Reference: [`firmware_architecture_reference.md`](../../Resources/notes/firmware_architecture_reference.md)
  - Verified Memory & MMIO Map: [`README.md`](../../README.md)
  - Agent Query Cheatsheet: [`AGENTS.md`](../../AGENTS.md)
