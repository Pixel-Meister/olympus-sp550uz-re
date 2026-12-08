# Historical Research Notes (`Resources/notes/`)

This directory preserves early investigation logs and architectural notes from the initial firmware extraction and static analysis phase (`2026-10`).

- [`firmware_architecture_reference.md`](firmware_architecture_reference.md) — Early technical reference covering firmware scrambling, uITRON boot vectors, OSD dispatchers, and PTP-over-SCSI protocols *(see [`../../docs/COACH8P_PRM.md`](../../docs/COACH8P_PRM.md) for the canonical live-verified MMIO map)*.
- [`plain_language_firmware_guide.md`](plain_language_firmware_guide.md) — Accessible overview of the camera's hardware/software architecture.
- [`reverse_engineering_log.md`](reverse_engineering_log.md) — Initial investigation log covering `OWSetup` unpacking, `olysurf.bin` DES key-schedule analysis, and `fcache.do` firmware query reconstruction.

For the current canonical knowledge base and live silicon reference, start from [`../../README.md`](../../README.md) and [`../../docs/COACH8P_PRM.md`](../../docs/COACH8P_PRM.md).
