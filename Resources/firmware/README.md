# Firmware Binaries & Proprietary OEM Assets (Not Redistributed)

Proprietary Olympus / OM Digital Solutions firmware images and OEM user manuals are **not redistributed** in this repository (`Resources/firmware/*.BIN`, `*.bin`, `*.xml`, `*.html`, and `Resources/Manual/*.pdf` are excluded via `.gitignore`).

## Do You Need Raw Binaries?

- **For reading documentation, querying symbols/MMIO, or rebuilding `firmware.db`:** **No.** The curated reverse-engineering knowledge base in [`db/`](../../db) (`*.jsonl`) and all documentation under [`docs/`](../../docs) are self-contained. Rebuild the local SQLite database directly via:
  ```bash
  python3 tools/fwtool.py load
  python3 tools/fwtool.py check
  ```
- **For running raw binary static audits (`tools/audit_existing.py`) or a full Ghidra 12.2 rebuild (`tools/fwtool.py init`):** **Yes.** Place your own legally obtained Olympus SP-550UZ `v1.104` firmware files in this directory and verify their SHA-256 checksums against the pinned hashes below.

---

## Pinned `v1.104` SHA-256 Checksums

These hashes match [`db/binaries.jsonl`](../../db/binaries.jsonl):

| File | Size (Bytes) | Load Address | SHA-256 |
| :--- | ---: | :--- | :--- |
| `SAN_E_321_1100_0000_0000.BIN` | `8,739,184` | `—` | `716fb9cf1a59c6e9269f361e8a32fc7c063975b247132fbc2144ad452eb94f14` |
| `SAN_E_321_1100_unscrambled.bin` | `8,739,184` | `—` | `9ddf04e63a9efa869bdf55191f3f1f39310509a7ca7bc1e823be565938eb2723` |
| `sp550uz_v1.1_section1_code.bin` | `4,149,416` | `0x40000000` | `29f5a486a2aec0a9810db7ddde9952324d4b07803725b453cb390c49375f30a6` |
| `sp550uz_v1.1_section2_ndata.bin` | `4,589,568` | `0x403F5108` | `38e30f72a126dabac3866ebf7f08c0d5a128d997a167fdbdfa32d174f973f7c4` |

---

## Obtaining & Unpacking Your Own Firmware Copy

Camera owners can obtain the official `v1.104` firmware container (`SAN_E_321_1100_0000_0000.BIN`) through official channels:

1. **Official Updater / OM Digital Solutions Firmware Server:**
   - Install **OM Workspace** / **Olympus Digital Camera Updater** from the official OM Digital Solutions support site, **or**
   - Query the official OM Digital Solutions firmware server directly using the helper script in this repository:
     ```bash
     python3 Resources/scripts/oly_fw_server.py
     ```
2. **Unpack into Section 1 (ARM Code) and Section 2 (NDATA Resources):**
   ```bash
   python3 Resources/scripts/sp550uz_fw_unpack.py Resources/firmware/SAN_E_321_1100_0000_0000.BIN
   ```
3. **Verify SHA-256 Checksums:**
   ```bash
   sha256sum Resources/firmware/SAN_E_321_1100_0000_0000.BIN \
             Resources/firmware/SAN_E_321_1100_unscrambled.bin \
             Resources/firmware/sp550uz_v1.1_section1_code.bin \
             Resources/firmware/sp550uz_v1.1_section2_ndata.bin
   ```

## Instruction Manual

For the official `SP-550UZ Instruction Manual (EN)` PDF, download it directly from the official OM Digital Solutions / Olympus Support manual downloads portal.
