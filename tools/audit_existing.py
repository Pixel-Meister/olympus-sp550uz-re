#!/usr/bin/env python3
"""Static binary audit: cross-check db/symbols.jsonl and db/mmio_registers.jsonl against Section 1 binary.

Checks (ARM-mode word scan on sp550uz_v1.1_section1_code.bin, no external deps):
  A. Direct ARM B/BL and literal-pool edge scan (+ DB xref reconciliation when firmware.db exists)
  B. Targeted call-site reconciliation for 0x40002348, 0x400060EC, and 0x400061BC
  C. PC-relative MMIO literal bases and verification that 0xE0xxxxxx has 0 loads
  D. Function start alignment and ARM prologue statistics
"""
import collections
import hashlib
import json
import pathlib
import sqlite3
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
BIN = ROOT / "Resources/firmware/sp550uz_v1.1_section1_code.bin"
SYMS = ROOT / "db/symbols.jsonl"
MMIO = ROOT / "db/mmio_registers.jsonl"
DB = ROOT / "firmware.db"
BASE = 0x40000000


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main():
    if not BIN.exists():
        sys.exit(f"missing firmware binary: {BIN}")
    if not SYMS.exists():
        sys.exit(f"missing symbol dump: {SYMS}")

    data = BIN.read_bytes()
    words = struct.unpack("<%dI" % (len(data) // 4), data[: len(data) // 4 * 4])
    funcs = {
        s["addr"]: s
        for s in load_jsonl(SYMS)
        if s.get("kind") == "function"
    }

    bl_in = collections.defaultdict(list)
    b_in = collections.defaultdict(list)
    lit_in = collections.defaultdict(list)
    for i, w in enumerate(words):
        pc = BASE + i * 4
        top = (w >> 24) & 0xFF
        cond = w >> 28
        if cond != 0xF and top in (0xEA, 0xEB):
            off = w & 0xFFFFFF
            if off & 0x800000:
                off -= 1 << 24
            tgt = (pc + 8 + off * 4) & 0xFFFFFFFF
            if BASE <= tgt < BASE + len(data):
                (bl_in if top == 0xEB else b_in)[tgt].append(pc)
        v = w & ~1
        if BASE <= v < BASE + len(data) and (w & 3) in (0, 1):
            lit_in[v].append(pc)

    print(f"binary sha256={hashlib.sha256(data).hexdigest()} size={len(data):#x}")
    print(f"functions in db/symbols.jsonl: {len(funcs)}")

    # A. Direct B/BL scan summary (+ optional firmware.db cross-check)
    with_bl = sum(1 for a in funcs if bl_in.get(a))
    with_any_edge = sum(1 for a in funcs if bl_in.get(a) or b_in.get(a) or lit_in.get(a))
    print(f"A. direct ARM BL targets among functions={with_bl}; with BL/B/lit refs={with_any_edge}")
    if DB.exists():
        conn = sqlite3.connect(DB)
        db_call_counts = dict(
            conn.execute("SELECT dst, COUNT(*) FROM xrefs WHERE kind IN ('call','tailcall') GROUP BY dst").fetchall()
        )
        exact = sum(1 for a in funcs if db_call_counts.get(a, 0) == len(bl_in.get(a, [])))
        db_ge_scan = sum(1 for a in funcs if db_call_counts.get(a, 0) >= len(bl_in.get(a, [])))
        print(f"   firmware.db call-xref vs ARM BL scan: exact={exact}/{len(funcs)}, db>=arm_bl={db_ge_scan}/{len(funcs)}")
        conn.close()

    # B. Targeted reconciliation for IRQ API addresses
    for a in (0x40002348, 0x400060EC, 0x400061BC):
        f = funcs.get(a)
        name = f["name"] if f else "?"
        print(
            f"B. {a:#x} ({name}): scan_bl={len(bl_in.get(a, []))} "
            f"scan_b={len(b_in.get(a, []))} literal_refs={len(lit_in.get(a, []))}"
        )
        if bl_in.get(a):
            print("   BL sites sample:", [hex(x) for x in bl_in[a][:6]])

    # C. PC-relative MMIO literal bases
    lits = collections.Counter()
    for i, w in enumerate(words):
        if (w & 0x0F7F0000) == 0x051F0000 and (w >> 28) != 0xF:
            off = w & 0xFFF
            ea = BASE + i * 4 + 8 + (off if w & 0x00800000 else -off)
            j = (ea - BASE) // 4
            if 0 <= j < len(words):
                lits[words[j]] += 1
    reg = collections.Counter()
    for v, cnt in lits.items():
        if (v >> 24) in (0xE0, 0xE1, 0xF0, 0xF4, 0xF5, 0xF7, 0xC0, 0xC4, 0xC8, 0xD0):
            reg[v & 0xFFFF0000] += cnt
    print("C. pc-relative-loaded peripheral bases (top 16):")
    for k, cnt in reg.most_common(16):
        print(f"   {k:#010x} loads={cnt}")
    e0_loads = sum(cnt for v, cnt in lits.items() if 0xE0000000 <= v <= 0xE081FFFF)
    f004_loads = sum(cnt for v, cnt in lits.items() if (v & 0xFFFFF000) == 0xF0040000)
    print(f"   loaded literals in 0xE0000000..0xE081FFFF={e0_loads} | 0xF0040000 page={f004_loads}")

    mmio_e0 = 0
    if MMIO.exists():
        mmios = load_jsonl(MMIO)
        mmio_e0 = sum(1 for m in mmios if 0xE0000000 <= m["addr"] <= 0xE081FFFF)
        print(f"   db/mmio_registers.jsonl entries={len(mmios)}; legacy 0xE0000000..0xE081FFFF entries={mmio_e0}")

    # D. Function start alignment & prologue sanity
    bad_align = [hex(a) for a in funcs if a & 3]
    nonpush = 0
    for a in funcs:
        idx = (a - BASE) // 4
        if 0 <= idx < len(words):
            w = words[idx]
            if not ((w >> 16) == 0xE92D or w == 0xE1A0C00D or (w >> 16) == 0xE52D):
                nonpush += 1
    print(f"D. unaligned function starts={len(bad_align)} {bad_align[:5]}; non-prologue starts={nonpush}/{len(funcs)}")

    if e0_loads != 0 or mmio_e0 != 0:
        sys.exit(f"FAIL: unexpected 0xE0000000..0xE081FFFF MMIO evidence (e0_loads={e0_loads}, mmio_e0={mmio_e0})")
    print("PASS: static binary audit clean.")


if __name__ == "__main__":
    main()
