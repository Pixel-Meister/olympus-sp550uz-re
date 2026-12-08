#!/usr/bin/env python3
"""fwtool - SQLite-backed RE workbench for the Olympus SP-550UZ (ARM946E-S, section-1 code @ 0x40000000).

Usage: fwtool.py <cmd> [args]
  init                         create firmware.db from schema.sql, pin binaries + regions
  import-legacy                load legacy auto functions (source=legacy, confidence=auto)
  import-ghidra <jsonl>        load funcs, CFG edges, xrefs, and decomp_cache from GhidraExportScript
  scan-xrefs                   independent B/BL/BLX + literal-pool pointer xref scan (Thumb bit masked)
  scan-mmio                    intra-procedural base-reg+offset MMIO/global access scan
  scan-tables [--min N]        fixed-stride function-pointer table scanner
  inspect <addr|name>          one-shot function dossier (disasm, callers/callees, lits, mmio, tables, pseudo-C)
  harvest-args <fn> [--max-back N]  harvest r0-r3 + [sp+imm] constants at every call site of <fn>
  annotate <addr|name> --name N [--subsystem S] [--sig C] [--summary T] [--conf C] [--evidence kind:ref:note]
  probe add|list|toml          read-only hardware probe queue (<=4096 B per request)
  export / load                deterministic JSONL dumps under db/ (Git) <-> firmware.db
  check                        invariants (verified needs evidence, naming, uniqueness, bounds)
All writes go through this CLI. No command ever writes to the camera.
"""
import argparse, bisect, collections, hashlib, json, re, sqlite3, struct, sys, time
from pathlib import Path

try:
    import capstone
except ImportError:
    capstone = None

ROOT = Path(__file__).resolve().parents[1]
RE = ROOT
DB = ROOT / "firmware.db"
DUMP = ROOT / "db"
SEC1 = ROOT / "Resources/firmware/sp550uz_v1.1_section1_code.bin"
SEC2 = ROOT / "Resources/firmware/sp550uz_v1.1_section2_ndata.bin"
LOAD = 0x40000000
NAME_RE = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)+$")
CONF = ["auto", "guess", "inferred", "verified"]


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


def blob():
    return SEC1.read_bytes()


def hx(v):
    return "0x%08x" % v if v is not None else "-"


def parse_addr(c, s):
    try:
        return int(s, 0) & ~1
    except ValueError:
        r = c.execute("SELECT addr FROM symbols WHERE name=?", (s,)).fetchone()
        if not r:
            sys.exit(f"unknown symbol/address: {s}")
        return r["addr"]


def canon(c, addr):
    """Map aliased (uncached) addresses to canonical; strip nothing else."""
    r = c.execute(
        "SELECT alias_delta FROM regions WHERE alias_of IS NOT NULL AND ? BETWEEN start AND end_",
        (addr,),
    ).fetchone()
    return addr - r["alias_delta"] if r else addr


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def ror32(v, r):
    return ((v >> r) | (v << (32 - r))) & 0xFFFFFFFF if r else (v & 0xFFFFFFFF)


def _cs_reg_map():
    if not capstone:
        return {}
    a = capstone.arm
    m = {getattr(a, f"ARM_REG_R{i}"): i for i in range(13)}
    m.update({
        a.ARM_REG_SB: 9, a.ARM_REG_SL: 10, a.ARM_REG_FP: 11, a.ARM_REG_IP: 12,
        a.ARM_REG_SP: 13, a.ARM_REG_LR: 14, a.ARM_REG_PC: 15,
    })
    return m


CS_REG = _cs_reg_map()


def _arm_step(ins, d, regs, sp_slots=None, reset_on_branch=False):
    """Track intra-procedural ARM register constants, rotated imms, [pc,#imm] pools, and [sp,#imm] slots.

    Returns an annotation tuple or None:
      ("lit", val) | ("mem", is_read, ea) | ("imm", rd, val)
    """
    if len(ins.bytes) != 4:
        return None
    w = struct.unpack_from("<I", ins.bytes, 0)[0]
    cond = w >> 28
    if cond == 0xF:
        return None
    m = ins.mnemonic
    ops = ins.operands

    # 1. PC-relative literal load: LDR rd, [pc, #+/-imm12]
    if (w & 0x0F7F0000) == 0x051F0000:
        rd = (w >> 12) & 0xF
        off = w & 0xFFF
        ea = ins.address + 8 + (off if (w & 0x00800000) else -off)
        j = ea - LOAD
        if cond == 0xE and 0 <= j + 4 <= len(d):
            v = struct.unpack_from("<I", d, j)[0]
            regs[rd] = v
            return ("lit", v)
        regs.pop(rd, None)
        return None

    # 2. Memory load/store with [base, #disp]
    if m.startswith(("ldr", "str")) and len(ops) > 1 and ops[1].type == capstone.arm.ARM_OP_MEM:
        mem = ops[1].mem
        bidx = CS_REG.get(mem.base)
        r0 = CS_REG.get(ops[0].reg) if ops[0].type == capstone.arm.ARM_OP_REG else None
        ev = None
        if mem.index == 0 and bidx is not None:
            is_sp_store = m in ("str", "strh", "strb") and sp_slots is not None and cond == 0xE and r0 is not None
            sv = regs.get(r0) if is_sp_store else None
            if isinstance(sv, int):
                if m == "strh":
                    sv &= 0xFFFF
                elif m == "strb":
                    sv &= 0xFF
            if bidx == 13 and is_sp_store:
                sp_slots[mem.disp] = sv
            bval = regs.get(bidx)
            if isinstance(bval, int):
                ea = (bval + mem.disp) & 0xFFFFFFFF
                ev = ("mem", m.startswith("ldr"), ea)
            elif isinstance(bval, tuple) and bval[0] == "SP" and is_sp_store:
                sp_slots[bval[1] + mem.disp] = sv
        if m.startswith("ldr") and r0 is not None:
            regs.pop(r0, None)
        if bidx is not None and ins.writeback:
            regs.pop(bidx, None)
        return ev

    # 3. Call / branch handling
    if m.startswith("bl"):
        for r in (0, 1, 2, 3, 12):
            regs.pop(r, None)
        return None
    if m.startswith(("b", "bx")) and not m.startswith("bic"):
        if reset_on_branch and cond == 0xE:
            regs.clear()
            if sp_slots is not None:
                sp_slots.clear()
        return None
    if ((w & 0x0E108000) == 0x08108000) and reset_on_branch and cond == 0xE:  # LDM/POP {..., pc}
        regs.clear()
        if sp_slots is not None:
            sp_slots.clear()
        return None

    # 4. ARM Data-Processing Immediate (supports rotated imm8,rot like mov r0,#0x40000; add r0,r0,#0xf0000000)
    if (w & 0x0E000000) == 0x02000000:
        op = (w >> 21) & 0xF
        if op in (8, 9, 10, 11):  # TST/TEQ/CMP/CMN or MSR imm: no GPR written
            return None
        rd = (w >> 12) & 0xF
        rn = (w >> 16) & 0xF
        imm32 = ror32(w & 0xFF, ((w >> 8) & 0xF) * 2)
        if cond != 0xE:
            regs.pop(rd, None)
            return None
        if op == 13:  # MOV
            regs[rd] = imm32
        elif op == 15:  # MVN
            regs[rd] = (~imm32) & 0xFFFFFFFF
        elif op == 4:  # ADD
            if rn == 13 and sp_slots is not None:
                if rd == 13:
                    moved = {k - imm32: v for k, v in sp_slots.items()}
                    sp_slots.clear()
                    sp_slots.update(moved)
                else:
                    regs[rd] = ("SP", imm32)
            elif isinstance(regs.get(rn), int):
                regs[rd] = (regs[rn] + imm32) & 0xFFFFFFFF
            elif isinstance(regs.get(rn), tuple) and regs[rn][0] == "SP":
                regs[rd] = ("SP", regs[rn][1] + imm32)
            else:
                regs.pop(rd, None)
        elif op == 2:  # SUB
            if rn == 13 and sp_slots is not None:
                if rd == 13:
                    moved = {k + imm32: v for k, v in sp_slots.items()}
                    sp_slots.clear()
                    sp_slots.update(moved)
                else:
                    regs[rd] = ("SP", -imm32)
            elif isinstance(regs.get(rn), int):
                regs[rd] = (regs[rn] - imm32) & 0xFFFFFFFF
            else:
                regs.pop(rd, None)
        elif op == 12:  # ORR
            if isinstance(regs.get(rn), int):
                regs[rd] = (regs[rn] | imm32) & 0xFFFFFFFF
            else:
                regs.pop(rd, None)
        elif op == 14:  # BIC
            if isinstance(regs.get(rn), int):
                regs[rd] = (regs[rn] & ~imm32) & 0xFFFFFFFF
            else:
                regs.pop(rd, None)
        else:
            regs.pop(rd, None)
        v = regs.get(rd)
        return ("imm", rd, v) if isinstance(v, int) else None

    # 5. Register MOV rd, rm (no shift)
    if (w & 0x0FEF0FF0) == 0x01A00000:
        rd = (w >> 12) & 0xF
        rm = w & 0xF
        if cond != 0xE:
            regs.pop(rd, None)
        elif rm == 13 and sp_slots is not None:
            regs[rd] = ("SP", 0)
        elif rm in regs:
            regs[rd] = regs[rm]
        else:
            regs.pop(rd, None)
        return None

    # 6. Any other instruction writing ops[0] invalidates that register
    if ops and ops[0].type == capstone.arm.ARM_OP_REG and not m.startswith(("cmp", "cmn", "tst", "teq", "str")):
        r0 = CS_REG.get(ops[0].reg)
        if r0 is not None:
            regs.pop(r0, None)
    return None


# ----------------------------------------------------------------------------- init / import
def cmd_init(a):
    if DB.exists():
        if not a.force:
            sys.exit(f"{DB} exists (use --force)")
        DB.unlink()
    c = db()
    c.executescript((RE / "schema.sql").read_text())
    for p in sorted((ROOT / "Resources/firmware").glob("*.[bB][iI][nN]")):
        d = p.read_bytes()
        load = LOAD if "section1" in p.name else (0x403F5108 if "section2" in p.name else 0)
        c.execute(
            "INSERT INTO binaries(name,sha256,size,load_addr,note) VALUES(?,?,?,?,?)",
            (p.name, hashlib.sha256(d).hexdigest(), len(d), load, "pinned by fwtool init"),
        )
    R = [
        ("sec1_code", 0x40000000, 0x403F50A7, "code", "rx", "verified",
         "Section 1 ARM code & literal pools (4,149,416 B, last fn end 0x403F50A8); reset 0x40000000, cold boot 0x40000800; CP15 MPU Region 2 (4 MiB @ 0x40000000, I/D-cacheable)"),
        ("sec2_ndata", 0x403F5108, 0x40855907, "rodata", "r-", "inferred",
         "Section 2 NDATA resources (4,589,568 B, '42!C' 35-entry resource dir in 802 sectors = 410,624 B); runtime OSD buffers reuse 0x40400800..0x40421800+ above staging floor"),
        ("sdram_staging", 0x4060F80C, 0x41CF8FFF, "ram", "rw", "verified",
         "Volatile firmware staging SDRAM verified by 0x9119 (CP15 Region 1 uncached D / I-cacheable fallback)"),
        ("sdram_media_isp", 0x41CF9000, 0x41EFFFFF, "ram", "rw", "inferred",
         "ISP/JPEG/MPEG4/Display double-buffers & audio/work buffers above staging window (0x41CF9800..0x41ED2D00; passive RE map only, outside 0x9119 host whitelist)"),
        ("osd_fb", 0x41F00000, 0x41F7FFFF, "ram", "rw", "verified",
         "OSD framebuffer SDRAM (uncached via CP15 Region 1 fallback)"),
        ("blackboard", 0x41F80000, 0x41F9FFFF, "ram", "rw", "verified",
         "RTOS state Blackboard & IPC (CP15 MPU Region 4: 128 KiB RW/cacheable); boot_bzero_bss 0x40005A88 clears 0x41F80000..0x41FA0434; IRQ tables 0x41F9B614/0x41F9B694; Sub-CPU pkt buf 0x41F81044"),
        ("task_stacks", 0x41FA0000, 0x41FFFFDF, "stack", "rw", "inferred",
         "Banked exception stacks, RTOS task stacks & kernel heap below high vectors (CP15 Regions 5 128 KiB + 6 256 KiB; .bss tail to 0x41FA0434)"),
        ("mmio_f0", 0xF0000000, 0xF01FFFFF, "mmio", "rw", "verified",
         "TruePic III / Sanyo EV1MSS11 MMIO peripherals (~8,000 PC-relative loads in sec1; INTC @ 0xF0040000, GPIO @ 0xF0080000, SPI @ 0xF008D000)"),
        ("mmio_c0_nand", 0xC04C0000, 0xC04CFFFF, "mmio", "r-", "guess",
         "Legacy DMA/NAND controller range; NEVER write per safety invariant"),
        ("mmio_e0_legacy", 0xE0000000, 0xE081FFFF, "unmapped", None, "verified",
         "Debunked legacy MMIO range; 0 PC-relative loads in sec1 (0xE0xxxxxx words are ARM AL opcodes)"),
        ("itcm_dtcm", 0x80000000, 0x8000FFFF, "ram", "rw", "verified",
         "ARM946E-S TCM configured & zeroed at 0x400062EC via CP15 c9"),
        ("high_vectors", 0x41FFFFE0, 0x41FFFFFF, "ram", "rw", "verified",
         "SDRAM exception vector jump targets in CP15 Region 7 (4 KiB @ 0x41FFF000, Data AP RO=6 locked/unlocked by 0x40000A78/0x40000A9C)"),
        ("mmio_f4_f5", 0xF4000000, 0xF5FFFFFF, "mmio", "rw", "inferred",
         "Secondary peripheral MMIO windows (0xF4000000: 37 literal loads, 0xF5000000: 32 literal loads)"),
        ("mmio_f7_usb", 0xF7000000, 0xF700FFFF, "mmio", "rw", "verified",
         "USB 2.0 Device Controller MMIO (151 literal loads in sec1; serviced via IRQ 0x34 -> 0x4000EA80 -> sem 0x0d -> 0x402ABB88)"),
    ]
    for n, s, e, k, acc, cf, note in R:
        c.execute(
            "INSERT INTO regions(name,start,end_,kind,access,confidence,note) VALUES(?,?,?,?,?,?,?)",
            (n, s, e, k, acc, cf, note),
        )
    ev_seed = [
        ("region:sec1_code", "hw_test", "sp550uz_v1.1_section1_code.bin + 0x40000988",
         "Section 1 loaded @ 0x40000000 (CP15 Region 2 4 MiB cacheable); 0x9119 writes to 0x4030374C/0x40332AA0 ignored"),
        ("region:sdram_staging", "hw_test", "0x9119 staging control test (HANDOFF.md sec 7)",
         "9,880 B runtime staged at 0x4060F80C; camera stays healthy under 0x9120 polling"),
        ("region:osd_fb", "hw_test", "HANDOFF.md sec 4 / probe2_osd",
         "OSD framebuffer SDRAM verified writable at 0x41F00000..0x41F7FFFF"),
        ("region:blackboard", "hw_test", "0x9120 serial 0x41F8AFD4 + mailbox 0x41F9A080 + 0x40000A10",
         "CP15 Region 4 128 KiB writable via 0x9119; IRQ tables at 0x41F9B614/0x41F9B694"),
        ("region:mmio_f0", "disasm", "tools/audit_existing.py + 0x4000671c..0x40006758",
         "~8k PC-relative loads of 0xF0xx0000 bases + mov/add 0xF0040000/0xF0040004 INTC accesses"),
        ("region:mmio_e0_legacy", "disasm", "tools/audit_existing.py",
         "0 PC-relative loads in 0xE0010000..0xE081FFFF; 0xE0xxxxxx words in binary are ARM AL instructions"),
        ("region:itcm_dtcm", "disasm", "0x400062EC",
         "CP15 c9 TCM setup and zero loop at 0x80000000"),
        ("region:high_vectors", "disasm", "0x40005EB8 + 0x40000A78 + 0x40000A9C",
         "CP15 Region 7 (0x41FFF000) unlocked/locked around installing trampolines at 0x41FFFFE4..0x41FFFFF8"),
        ("region:mmio_f7_usb", "disasm", "0x402ABB88 + 0x4000EA80",
         "151 literal loads in sec1; 0xF7000000/0xF7000030 USB interrupt status/ack serviced after sem 0x0d"),
    ]
    for subj, kind, ref, note in ev_seed:
        c.execute(
            "INSERT INTO evidence(subject,kind,ref,note,author,ts) VALUES(?,?,?,?,?,?)",
            (subj, kind, ref, note, "fwtool_init", now()),
        )
    c.execute("INSERT INTO meta VALUES('schema_version','1')")
    c.execute("INSERT INTO meta VALUES('cached_uncached_alias','UNKNOWN - see probe_queue')")
    c.commit()
    print(f"initialised {DB} with {len(R)} regions and {len(ev_seed)} baseline evidence rows")


def cmd_import_legacy(a):
    c = db()
    legacy_json = ROOT / "output/symbols.json"
    used = {r[0] for r in c.execute("SELECT name FROM symbols")}
    n = 0
    if legacy_json.exists():
        syms = json.loads(legacy_json.read_text())
        for s in syms:
            if s["type"] != "function":
                continue
            name = s["name"]
            if name in used:
                name = f"{name}_{s['address']:08x}"
            used.add(name)
            cur = c.execute(
                "INSERT OR IGNORE INTO symbols(addr,size,name,kind,mode,subsystem,source,confidence,updated) VALUES(?,?,?,?,?,?,?,?,?)",
                (s["address"], s.get("size"), name, "function", "ARM", (s.get("subsystem") or "General").lower(), "legacy", "auto", now()),
            )
            n += cur.rowcount
    else:
        sym_jsonl = DUMP / "symbols.jsonl"
        if not sym_jsonl.exists():
            sys.exit(f"missing {sym_jsonl}")
        for line in sym_jsonl.read_text().splitlines():
            if not line.strip():
                continue
            s = json.loads(line)
            if s.get("kind") != "function":
                continue
            name = s["name"]
            if name in used:
                name = f"{name}_{s['addr']:08x}"
            used.add(name)
            cur = c.execute(
                "INSERT OR IGNORE INTO symbols(addr,size,name,kind,mode,subsystem,source,confidence,updated) VALUES(?,?,?,?,?,?,?,?,?)",
                (s["addr"], s.get("size"), name, "function", s.get("mode") or "ARM", (s.get("subsystem") or "general").lower(), "legacy", "auto", now()),
            )
            n += cur.rowcount
    c.commit()
    print(f"imported {n} legacy functions")


def cmd_import_ghidra(a):
    c = db()
    p = Path(a.jsonl)
    if not p.exists():
        sys.exit(f"missing jsonl: {p}")
    used_names = {r[0] for r in c.execute("SELECT name FROM symbols")}
    existing_funcs = {r[0]: (r[1], r[2], r[3]) for r in c.execute("SELECT addr,size,source,mode FROM symbols WHERE kind='function'")}
    counts = collections.Counter()

    cfg_rows, xref_rows, decomp_rows = [], [], []
    with p.open() as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            t = r["type"]
            if t == "func":
                addr = canon(c, r["addr"] & ~1)
                mode = r.get("mode") or ("Thumb" if (r["addr"] & 1) else "ARM")
                sz = r.get("size")
                if addr in existing_funcs:
                    old_sz, _, old_mode = existing_funcs[addr]
                    if (old_sz is None or old_sz <= 4) and sz:
                        c.execute("UPDATE symbols SET size=? WHERE addr=? AND kind='function'", (sz, addr))
                    if mode == "Thumb" and old_mode != "Thumb":
                        c.execute("UPDATE symbols SET mode='Thumb' WHERE addr=? AND kind='function'", (addr,))
                else:
                    gname = r.get("name") or f"sub_{addr:08x}"
                    if gname.startswith("FUN_"):
                        gname = f"sub_{addr:08x}"
                    if gname in used_names:
                        gname = f"{gname}_{addr:08x}"
                    used_names.add(gname)
                    c.execute(
                        "INSERT OR IGNORE INTO symbols(addr,size,name,kind,mode,subsystem,source,confidence,updated) VALUES(?,?,?,?,?,?,?,?,?)",
                        (addr, sz, gname, "function", mode, "general", "ghidra", "auto", now()),
                    )
                    existing_funcs[addr] = (sz, "ghidra", mode)
                    counts["func_new"] += 1
                counts["func_total"] += 1
            elif t == "cfg":
                cfg_rows.append((canon(c, r["func"] & ~1), r["from"] & ~1, r["to"] & ~1, r.get("kind")))
            elif t == "xref":
                raw_dst = r["dst"]
                dst = canon(c, raw_dst & ~1)
                dst_mode = "Thumb" if (raw_dst & 1) or r.get("dst_mode") == "Thumb" else "ARM"
                sf = r.get("src_func")
                sf = canon(c, sf & ~1) if sf is not None else None
                xref_rows.append((r["src"] & ~1, dst, r["kind"], r.get("src_mode", "ARM"), dst_mode, sf, "ghidra", "auto"))
            elif t == "decomp":
                decomp_rows.append((canon(c, r["func"] & ~1), r["c"], "12.2", None))

    if cfg_rows:
        c.execute("DELETE FROM cfg_edges")
        c.executemany("INSERT OR IGNORE INTO cfg_edges(func,from_bb,to_bb,kind) VALUES(?,?,?,?)", cfg_rows)
        counts["cfg"] = len(cfg_rows)
    if xref_rows:
        c.execute("DELETE FROM xrefs WHERE method='ghidra'")
        c.executemany(
            "INSERT OR IGNORE INTO xrefs(src,dst,kind,src_mode,dst_mode,src_func,method,confidence) VALUES(?,?,?,?,?,?,?,?)",
            xref_rows,
        )
        counts["xref"] = len(xref_rows)
    if decomp_rows:
        c.executemany("INSERT OR REPLACE INTO decomp_cache(func,pseudo_c,ghidra_ver,db_rev) VALUES(?,?,?,?)", decomp_rows)
        counts["decomp"] = len(decomp_rows)
    c.commit()
    print("imported ghidra:", dict(counts))


# ----------------------------------------------------------------------------- scans
def funcs_sorted(c):
    rows = c.execute("SELECT addr FROM symbols WHERE kind='function' ORDER BY addr").fetchall()
    return [r[0] for r in rows]


def containing(fs, addr):
    i = bisect.bisect_right(fs, addr) - 1
    return fs[i] if i >= 0 else None


def cmd_scan_xrefs(a):
    c = db()
    d = blob()
    words = struct.unpack("<%dI" % (len(d) // 4), d[: len(d) // 4 * 4])
    fs = funcs_sorted(c)
    fset = set(fs)
    end = LOAD + len(d)
    rows = []
    for i, w in enumerate(words):
        pc = LOAD + i * 4
        cond, top = w >> 28, (w >> 24) & 0xFF
        lo = top & 0xF
        if cond == 0xF and top in (0xFA, 0xFB):
            off = w & 0xFFFFFF
            off -= (1 << 24) if off & 0x800000 else 0
            t = (pc + 8 + off * 4 + ((top & 1) << 1)) & 0xFFFFFFFF
            if (t & ~1) in fset:
                rows.append((pc, t & ~1, "call", "ARM", "Thumb", containing(fs, pc), "bl", "auto"))
        elif cond != 0xF and lo in (0xA, 0xB):
            off = w & 0xFFFFFF
            off -= (1 << 24) if off & 0x800000 else 0
            t = (pc + 8 + off * 4) & 0xFFFFFFFF
            if LOAD <= t < end and (cond == 0xE or t in fset):
                sf = containing(fs, pc)
                if lo == 0xB:
                    kind = "call"
                else:
                    kind = "tailcall" if (t in fset and sf is not None and containing(fs, t) != sf) else "branch"
                rows.append((pc, t, kind, "ARM", "ARM", sf, "bl" if lo == 0xB else "b", "auto"))
        elif (w & 0x0F7F0000) == 0x051F0000 and cond != 0xF:
            off = w & 0xFFF
            ea = pc + 8 + (off if w & 0x00800000 else -off)
            j = (ea - LOAD) // 4
            if 0 <= j < len(words):
                v = words[j]
                t = v & ~1
                if t in fset:
                    rows.append((pc, t, "literal", "ARM", "Thumb" if v & 1 else "ARM", containing(fs, pc), "ldr_pc", "auto"))
    c.execute("DELETE FROM xrefs WHERE method IN ('bl','b','ldr_pc')")
    c.executemany(
        "INSERT OR IGNORE INTO xrefs(src,dst,kind,src_mode,dst_mode,src_func,method,confidence) VALUES(?,?,?,?,?,?,?,?)",
        rows,
    )
    c.commit()
    k = collections.Counter(r[2] for r in rows)
    th = sum(1 for r in rows if r[4] == "Thumb")
    print(f"xrefs: {dict(k)}; Thumb-mode pointer targets (bit0 masked): {th}")


MMIO_HI_BYTES = (0xF0, 0xF4, 0xF5, 0xF7, 0xE0, 0xC0)
MMIO_PERIPHERALS = {
    0xF0000000: "SYS_CLK", 0xF0030000: "MEM_FILL", 0xF0040000: "INTC",
    0xF0080000: "GPIO_PINMUX", 0xF0084000: "TIMER_CH", 0xF0088000: "TG_PWM",
    0xF0089000: "EXT_IRQ", 0xF008A000: "TIMER_8A", 0xF008C000: "SIO_SUBCPU",
    0xF008D000: "SPI_CTRL", 0xF0090000: "PWM_DRV", 0xF0092000: "ENC_CNT",
    0xF00B0000: "USB_BUS", 0xF00B2000: "USB_BUS", 0xF00B8000: "GP_DMA",
    0xF0100000: "DMA_ISP_10", 0xF0110000: "ISP_11",
    0xF0120000: "ISP_12", 0xF0130000: "ISP_13", 0xF0150000: "ISP_15",
    0xF0170000: "ISP_17", 0xF0180000: "DISP_18", 0xF0190000: "ISP_19",
    0xF01A0000: "AUDIO_1A", 0xF01B0000: "MEDIA_1B", 0xF01C0000: "ISP_1C",
    0xF4000000: "CTRL_F4", 0xF5000000: "SENSOR_F5", 0xF7000000: "USB_DEV",
}
STR_RE = re.compile(rb"([\x09\x0a\x0d\x20-\x7e]{4,160})\x00")
OEM_IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+$")
ASSERT_FILE_RE = re.compile(r"[A-Za-z0-9_./\\-]{3,80}\.(?:c|cpp|h|s)$")


def _mmio_peripheral(ea):
    page = ea & ~0xFFF
    if page in MMIO_PERIPHERALS:
        return MMIO_PERIPHERALS[page]
    for lo, hi, label in (
        (0xF0080000, 0xF0083FFF, "GPIO_PINMUX"),
        (0xF0084000, 0xF0087FFF, "TIMER_CH"),
        (0xF0088000, 0xF0088FFF, "TG_PWM"),
        (0xF0089000, 0xF0089FFF, "EXT_IRQ"),
        (0xF008C000, 0xF008CFFF, "SIO_SUBCPU"),
        (0xF008D000, 0xF008DFFF, "SPI_CTRL"),
        (0xF0080000, 0xF008FFFF, "TIMER_PWM"),
        (0xF0090000, 0xF0091FFF, "PWM_DRV"),
        (0xF0092000, 0xF009FFFF, "ENC_CNT"),
        (0xF00A0000, 0xF00AFFFF, "CARD_HOST"),
        (0xF00B0000, 0xF00B7FFF, "USB_BUS"),
        (0xF00B8000, 0xF00BFFFF, "GP_DMA"),
        (0xC0000000, 0xC04CFFFF, "NAND_DMA"),
        (0xF0010000, 0xF002FFFF, "PERI_01_02"),
        (0xF01F0000, 0xF01FFFFF, "PERI_1F"),
    ):
        if lo <= ea <= hi:
            return label
    return f"MMIO_{page >> 16:04X}"


def cmd_scan_mmio(a):
    """Intra-procedural: track literal loads & rotated-imm arithmetic; record [base+#disp] in MMIO/Blackboard."""
    if not capstone:
        sys.exit("capstone required")
    c = db()
    d = blob()
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    md.detail = True
    fs = funcs_sorted(c)
    acc = collections.defaultdict(lambda: [0, 0, set()])  # addr -> reads, writes, funcs
    xref_rows = []
    for fi, f in enumerate(fs):
        end = fs[fi + 1] if fi + 1 < len(fs) else LOAD + len(d)
        end = min(end, f + 0x4000)
        regs = {}
        for ins in md.disasm(d[f - LOAD:end - LOAD], f):
            ev = _arm_step(ins, d, regs)
            if ev and ev[0] == "mem":
                _, is_read, ea = ev
                if (ea >> 24) in MMIO_HI_BYTES or 0x41F00000 <= ea < 0x42000000:
                    acc[ea][0 if is_read else 1] += 1
                    acc[ea][2].add(f)
                    xref_rows.append((ins.address, ea, "read" if is_read else "write", "ARM", None, f, "base_off", "auto"))
    c.execute("DELETE FROM xrefs WHERE method='base_off'")
    c.executemany(
        "INSERT OR REPLACE INTO xrefs(src,dst,kind,src_mode,dst_mode,src_func,method,confidence) VALUES(?,?,?,?,?,?,?,?)",
        xref_rows,
    )
    mm = 0
    for ea, (r, w, _) in acc.items():
        if (ea >> 24) in MMIO_HI_BYTES:
            base = ea & ~0xFFF
            acc_str = ("r" if r else "") + ("w" if w else "")
            periph = _mmio_peripheral(ea)
            c.execute(
                "INSERT INTO mmio_registers(addr,base,offset,peripheral,access_seen,read_sites,write_sites,source) VALUES(?,?,?,?,?,?,?,?) "
                "ON CONFLICT(addr) DO UPDATE SET read_sites=?,write_sites=?,access_seen=?,peripheral=CASE WHEN source='review' THEN peripheral ELSE ? END",
                (ea, base, ea - base, periph, acc_str, r, w, "auto", r, w, acc_str, periph),
            )
            mm += 1
    c.commit()
    print(f"mmio registers resolved: {mm}; base_off xrefs: {len(xref_rows)} (intra-procedural)")


def _classify_string(text):
    if ASSERT_FILE_RE.search(text):
        return "assert_file", text
    if OEM_IDENT_RE.match(text):
        return "oem_ident", None
    if any(tok in text for tok in ("ERR", "Error", "ERROR", "%d", "%s", "%x", "%0")):
        return "err_log", None
    if any(tok in text for tok in ("OLYMPUS", "SP550UZ", "SG155", "SANE", "Photo - JPEG")):
        return "ptp_id", None
    if any(tok in text for tok in ("FAT12", "FAT16", "DCIM", "FSB1.")):
        return "fs", None
    return "other", None


def cmd_scan_strings(a):
    """Extract ASCII strings in Section 1 and index LDR rd, [pc, #imm] string literal xrefs."""
    c = db()
    d = blob()
    fs = funcs_sorted(c)
    str_rows = []
    str_addrs = set()
    for m in STR_RE.finditer(d):
        text = m.group(1).decode("ascii")
        if sum(ch.isalnum() for ch in text) < 3:
            continue
        addr = LOAD + m.start()
        kind, fhint = _classify_string(text)
        str_rows.append((addr, text, "ascii", kind, fhint, None))
        str_addrs.add(addr)
    c.execute("DELETE FROM strings")
    c.executemany("INSERT INTO strings(addr,text,encoding,kind,file_hint,line_hint) VALUES(?,?,?,?,?,?)", str_rows)
    words = struct.unpack("<%dI" % (len(d) // 4), d[: len(d) // 4 * 4])
    xref_rows = []
    for i, w in enumerate(words):
        if (w & 0x0F7F0000) == 0x051F0000 and (w >> 28) != 0xF:
            pc = LOAD + i * 4
            off = w & 0xFFF
            ea = pc + 8 + (off if (w & 0x00800000) else -off)
            j = (ea - LOAD) // 4
            if 0 <= j < len(words) and words[j] in str_addrs:
                xref_rows.append((pc, words[j], "literal", "ARM", None, containing(fs, pc), "ldr_pc_str", "auto"))
    c.execute("DELETE FROM xrefs WHERE method='ldr_pc_str'")
    c.executemany(
        "INSERT OR IGNORE INTO xrefs(src,dst,kind,src_mode,dst_mode,src_func,method,confidence) VALUES(?,?,?,?,?,?,?,?)",
        xref_rows,
    )
    c.commit()
    counts = collections.Counter(r[3] for r in str_rows)
    print(f"strings indexed: {len(str_rows)} {dict(counts)}; ldr_pc_str xrefs: {len(xref_rows)}")


def cmd_scan_tables(a):
    c = db()
    d = blob()
    words = struct.unpack("<%dI" % (len(d) // 4), d[: len(d) // 4 * 4])
    fset = set(funcs_sorted(c))
    isfn = [((w & ~1) in fset and (w & 3) in (0, 1)) for w in words]
    found = []
    taken = set()
    for stride in range(1, 17):
        for i in range(len(words)):
            if not isfn[i] or i in taken:
                continue
            n, j = 0, i
            while j < len(words) and isfn[j]:
                n += 1
                j += stride
            if n >= a.min:
                if stride > 1 and all(isfn[i + k] for k in range(1, stride)):
                    continue
                pos = [i + k * stride for k in range(n)]
                if any(p in taken for p in pos):
                    continue
                taken.update(pos)
                found.append((i, stride, n))
    c.execute("DELETE FROM table_entries WHERE table_id IN (SELECT id FROM data_tables WHERE source='auto')")
    c.execute("DELETE FROM data_tables WHERE source='auto'")
    c.execute("DELETE FROM xrefs WHERE method='table_scan'")
    for i, stride, n in sorted(found):
        addr = LOAD + i * 4
        layout = json.dumps([{"off": 0, "type": "fnptr"}] + [{"off": 4 * k, "type": "u32"} for k in range(1, stride)])
        cur = c.execute(
            "INSERT INTO data_tables(addr,stride,count,kind,layout,source,confidence) VALUES(?,?,?,?,?,?,?)",
            (addr, stride * 4, n, "unknown", layout, "auto", "auto"),
        )
        tid = cur.lastrowid
        for k in range(n):
            w = words[i + k * stride]
            c.execute("INSERT INTO table_entries VALUES(?,?,?,?,?,?)", (tid, k, 0, w, w & ~1, "Thumb" if w & 1 else "ARM"))
            c.execute(
                "INSERT OR IGNORE INTO xrefs(src,dst,kind,src_mode,dst_mode,src_func,method) VALUES(?,?,?,?,?,?,?)",
                (addr + k * stride * 4, w & ~1, "ptr_table", None, "Thumb" if w & 1 else "ARM", None, "table_scan"),
            )
    c.commit()
    print(f"function-pointer tables (>= {a.min} entries): {len(found)}; top 10 by length:")
    for i, st, n in sorted(found, key=lambda x: -x[2])[:10]:
        print(f"  {hx(LOAD + i * 4)} stride={st * 4} count={n}")


# ----------------------------------------------------------------------------- inspect
def sym_name(c, addr):
    r = c.execute("SELECT name FROM symbols WHERE addr=? ORDER BY kind='function' DESC", (addr & ~1,)).fetchone()
    return r["name"] if r else None


def read_cstr(d, addr, maxlen=64):
    j = addr - LOAD
    if not (0 <= j < len(d)):
        return None
    s = d[j:j + maxlen].split(b"\0")[0]
    if len(s) >= 3 and all(32 <= x < 127 for x in s):
        return s.decode()
    return None


def cmd_inspect(a):
    c = db()
    d = blob()
    f = parse_addr(c, a.target)
    sym = c.execute("SELECT * FROM symbols WHERE addr=? AND kind='function'", (f,)).fetchone()
    fs = funcs_sorted(c)
    i = fs.index(f) if f in fs else None
    next_f = fs[i + 1] if i is not None and i + 1 < len(fs) else f + 0x100
    size = min(next_f - f, 0x800) if sym and (not sym["size"] or sym["size"] <= 4) else (sym["size"] if sym else 0x100)
    print(f"=== {hx(f)} {sym['name'] if sym else '?'}  [{sym['source'] if sym else '-'}/{sym['confidence'] if sym else '-'}] subsystem={sym['subsystem'] if sym else '-'} size={size}")
    if sym and (sym["signature"] or sym["summary"]):
        print(f"    sig: {sym['signature']}\n    sum: {sym['summary']}")
    for r in c.execute("SELECT kind,ref,note FROM evidence WHERE subject=?", (f"symbol:{f}",)):
        print(f"    evidence[{r['kind']}] {r['ref']}: {r['note']}")
    print("-- callers:")
    for r in c.execute(
        "SELECT x.src,x.kind,x.confidence,x.dst_mode,x.method,s.name,s.summary FROM xrefs x "
        "LEFT JOIN symbols s ON s.addr=x.src_func AND s.kind='function' WHERE x.dst=? ORDER BY x.src,x.kind",
        (f,),
    ):
        sm = f" — {r['summary']}" if r["summary"] else ""
        print(f"   {hx(r['src'])} {r['kind']:11} ({r['method']}) in {r['name']} [{r['confidence']}]" + (" (Thumb tgt)" if r["dst_mode"] == "Thumb" else "") + sm)
    print("-- callees:")
    for r in c.execute(
        "SELECT DISTINCT x.dst,x.kind,s.name,s.summary FROM xrefs x "
        "LEFT JOIN symbols s ON s.addr=x.dst AND s.kind='function' "
        "WHERE x.src_func=? AND x.kind IN ('call','tailcall') ORDER BY x.dst",
        (f,),
    ):
        sm = f" — {r['summary']}" if r["summary"] else ""
        print(f"   {hx(r['dst'])} {r['name'] or '?'} ({r['kind']}){sm}")
    print("-- referenced by tables:")
    for r in c.execute("SELECT t.addr,t.stride,e.idx FROM table_entries e JOIN data_tables t ON t.id=e.table_id WHERE e.target=?", (f,)):
        print(f"   table {hx(r['addr'])} stride={r['stride']} idx={r['idx']}")
    pc = c.execute("SELECT pseudo_c FROM decomp_cache WHERE func=?", (f,)).fetchone()
    if pc:
        print("-- pseudo-C (ghidra cache):\n" + pc[0].rstrip())
    if getattr(a, "brief", False) or not capstone:
        return
    print("-- disassembly (literals / calls / mmio resolved inline):")
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    md.detail = True
    regs = {}
    mm = []
    for ins in md.disasm(d[f - LOAD:f - LOAD + size], f):
        note = ""
        ev = _arm_step(ins, d, regs)
        if ev and ev[0] == "lit":
            v = ev[1]
            s = read_cstr(d, v)
            sn = sym_name(c, v)
            note = f"; ={hx(v)}" + (f" {sn}" if sn else "") + (f' "{s}"' if s else "") + (" [MMIO]" if (v >> 24) in MMIO_HI_BYTES else "")
        elif ev and ev[0] == "mem":
            _, is_read, ea = ev
            sn = sym_name(c, ea)
            note = f"; [{hx(ea)}]" + (f" {sn}" if sn else "") + (" [MMIO]" if (ea >> 24) in MMIO_HI_BYTES else "")
            mm.append((ins.address, "ldr" if is_read else "str", ea))
        elif ev and ev[0] == "imm":
            _, rd, val = ev
            if (val >> 24) in MMIO_HI_BYTES or 0x40000000 <= val < 0x42000000:
                note = f"; r{rd}={hx(val)}"
        elif ins.mnemonic.startswith("bl") and ins.operands and ins.operands[0].type == capstone.arm.ARM_OP_IMM:
            n = sym_name(c, ins.operands[0].imm)
            note = f"; -> {n}" if n else ""
        print(f"   {ins.address:08x}: {ins.mnemonic:7} {ins.op_str}" + (f" {note}" if note else ""))
    if mm:
        print("-- mmio/global accesses (base+off):", ", ".join(f"{k}@{hx(x)}->{hx(e)}" for x, k, e in mm[:25]))


# ----------------------------------------------------------------------------- harvest-args
def _classify_val(c, d, fset, v):
    if v is None:
        return "unknown", ""
    if (v & ~1) in fset:
        return "fnptr", sym_name(c, v) or ""
    s = read_cstr(d, v)
    if s:
        return "str", s
    return "const", ""


def _harvest_target(c, d, fset, fs, tgt, max_back=32, verbose=True):
    sites = [r["src"] for r in c.execute(
        "SELECT DISTINCT src FROM xrefs WHERE dst=? AND kind IN ('call','tailcall') ORDER BY src", (tgt,)
    )]
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    md.detail = True
    c.execute("DELETE FROM call_args WHERE target=?", (tgt,))
    if verbose:
        print(f"harvest {hx(tgt)} {sym_name(c, tgt)}: {len(sites)} call sites")
    for s in sites:
        fstart = containing(fs, s)
        lo = fstart if (fstart and s - fstart <= 0x1000) else max(fstart or LOAD, s - 4 * max_back)
        insns = list(md.disasm(d[lo - LOAD:s - LOAD], lo))
        regs, sp_slots = {}, {}
        for ins in insns:
            _arm_step(ins, d, regs, sp_slots=sp_slots, reset_on_branch=True)
        out = []
        for k in range(4):
            v = regs.get(k)
            if isinstance(v, tuple) and v[0] == "SP":
                base_off = v[1]
                parts = []
                for disp, sv in sorted(sp_slots.items()):
                    if disp < base_off:
                        continue
                    rel = disp - base_off
                    if isinstance(sv, int):
                        sk, sr = _classify_val(c, d, fset, sv)
                        c.execute("INSERT OR REPLACE INTO call_args VALUES(?,?,?,?,?,?)", (s, tgt, 100 + rel, sv, sk, sr))
                        parts.append(f"[+{rel:#x}]={hx(sv)}" + (f"({sr})" if sr else ""))
                res = ", ".join(parts)
                c.execute("INSERT OR REPLACE INTO call_args VALUES(?,?,?,?,?,?)", (s, tgt, k, None, "sp_struct", res))
                out.append(f"r{k}=sp({res})" if res else f"r{k}=sp")
            else:
                iv = v if isinstance(v, int) else None
                kind, res = _classify_val(c, d, fset, iv)
                c.execute("INSERT OR REPLACE INTO call_args VALUES(?,?,?,?,?,?)", (s, tgt, k, iv, kind, res))
                out.append(f"r{k}={hx(iv) if iv is not None else '?'}" + (f"({res})" if res else ""))
        if verbose:
            print(f"  {hx(s)}  " + "  ".join(out))
    return len(sites)


HARVEST_ALL_TARGETS = (
    0x4012E850, 0x4014A8D4, 0x400440F0,
    0x40002348, 0x40001148, 0x40001334, 0x40001410, 0x400016AC, 0x40001854,
    0x40001CC0, 0x40001D10, 0x40001E08, 0x4000209C, 0x400025FC, 0x40002700, 0x4000281C,
    0x40002888, 0x40002B44, 0x40002D7C, 0x40002E44, 0x4000449C, 0x400045A8, 0x400045B4,
    0x40004608, 0x400046C8, 0x400049FC,
)


def cmd_harvest(a):
    if not capstone:
        sys.exit("capstone required")
    c = db()
    d = blob()
    fs = funcs_sorted(c)
    fset = set(fs)
    if getattr(a, "all", False) or a.fn in (None, "all"):
        total = 0
        for tgt in HARVEST_ALL_TARGETS:
            if tgt in fset:
                n = _harvest_target(c, d, fset, fs, tgt, max_back=a.max_back, verbose=False)
                total += n
                sym = c.execute("SELECT name FROM symbols WHERE addr=? AND kind='function'", (tgt,)).fetchone()
                print(f"  harvested {hx(tgt)} ({sym['name'] if sym else '?'}): {n} call sites")
        print(f"total call sites harvested across {len(HARVEST_ALL_TARGETS)} targets: {total}")
    else:
        tgt = parse_addr(c, a.fn)
        _harvest_target(c, d, fset, fs, tgt, max_back=a.max_back, verbose=True)
    c.commit()


# ----------------------------------------------------------------------------- propagate / curate
def _to_snake_name(orig):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", orig)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", s)
    s = re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    s = re.sub(r"_+", "_", s)
    if not s or not s[0].isalpha():
        s = f"fn_{s}" if s else "fn_unnamed"
    if "_" not in s:
        s = f"oem_{s}"
    return s


def _subsystem_from_oem(snake):
    for pfx, sub in (
        ("aud_", "audio"), ("nand_", "onenand"), ("comm_dispctrl_", "osd"),
        ("init_font", "osd"), ("dsp_", "osd"), ("disp_", "osd"),
        ("api_get_exif_", "exif"), ("comm_make_exif", "exif"), ("set_exif", "exif"),
        ("comm_", "system"), ("sbm_", "system"),
        ("api_set_uimd_", "ui"), ("uimd_", "ui"), ("set_menu_", "ui"),
        ("menucls_", "ui"), ("demo_", "ui"),
        ("api_set_systbl_", "system"), ("api_get_systbl_", "system"),
        ("api_get_picstat_", "system"), ("api_get_pictbl_", "system"),
        ("api_get_is_", "system"), ("rec_", "capture"), ("shot_", "capture"), ("play_", "playback"),
    ):
        if snake.startswith(pfx):
            return sub
    return None


def _unique_name(used, base, addr):
    if base not in used or used[base] == addr:
        used[base] = addr
        return base
    cand = f"{base}_{addr:08x}"
    used[cand] = addr
    return cand


def cmd_propagate(a):
    """Deterministic bulk naming & subsystem classification from call_args, strings, ranges, MMIO, and tables."""
    c = db()
    d = blob()
    fs = funcs_sorted(c)
    fset = set(fs)
    for tgt in HARVEST_ALL_TARGETS:
        if tgt in fset:
            n = _harvest_target(c, d, fset, fs, tgt, max_back=40, verbose=False)
            print(f"harvested {hx(tgt)}: {n} call sites")

    used = {r["name"]: r["addr"] for r in c.execute("SELECT name, addr FROM symbols")}
    rev_addrs = {r["addr"] for r in c.execute("SELECT addr FROM symbols WHERE kind='function' AND source='review'")}

    # 1. OEM __FUNCTION__ names from 0x4012E850 callers
    oem_rows = c.execute(
        "SELECT x.src_func f, ca1.resolved s1, ca2.value ln "
        "FROM xrefs x "
        "LEFT JOIN call_args ca1 ON ca1.site=x.src AND ca1.target=0x4012E850 AND ca1.arg_idx=1 AND ca1.kind='str' "
        "LEFT JOIN call_args ca2 ON ca2.site=x.src AND ca2.target=0x4012E850 AND ca2.arg_idx=2 "
        "WHERE x.dst=0x4012E850 AND x.kind IN ('call','tailcall') AND x.src_func IS NOT NULL "
        "ORDER BY x.src"
    ).fetchall()
    oem_pick = {}
    for r in oem_rows:
        f = r["f"]
        if f in rev_addrs or f in oem_pick:
            continue
        if r["s1"] and OEM_IDENT_RE.match(r["s1"]):
            oem_pick[f] = (r["s1"], r["ln"])
    # Fallback to oem_ident literal loads in 0x40395000..0x403E7FFF for callers where r1 wasn't recovered
    # (including Ghidra-resolved indirect string xrefs & MixedCase __FUNCTION__ literals in sub_* functions)
    all_callers = {r["f"] for r in oem_rows}
    for f in sorted(all_callers - set(oem_pick) - rev_addrs):
        rows = c.execute(
            "SELECT st.text FROM xrefs x JOIN strings st ON st.addr=x.dst "
            "WHERE x.src_func=? AND x.method IN ('ldr_pc_str','ghidra') AND st.kind='oem_ident' "
            "AND st.addr BETWEEN 0x40395000 AND 0x403E7FFF ORDER BY x.src",
            (f,),
        ).fetchall()
        picked = next((r["text"] for r in rows if any(ch.islower() for ch in r["text"])), None)
        if not picked and rows:
            picked = rows[0]["text"]
        if picked:
            oem_pick[f] = (picked, None)
    for r in c.execute(
        "SELECT s.addr f, st.text FROM symbols s "
        "JOIN xrefs x ON x.src_func=s.addr AND x.method IN ('ldr_pc_str','ghidra') "
        "JOIN strings st ON st.addr=x.dst AND st.kind='oem_ident' "
        "WHERE s.kind='function' AND s.source!='review' AND s.name LIKE 'sub_%' "
        "AND st.addr BETWEEN 0x40395000 AND 0x403E7FFF ORDER BY s.addr, x.src"
    ):
        f, txt = r["f"], r["text"]
        if f in rev_addrs or f in oem_pick:
            continue
        if any(ch.islower() for ch in txt):
            oem_pick[f] = (txt, None)

    oem_cnt = 0
    for f, (orig, ln) in oem_pick.items():
        cur_row = c.execute("SELECT name, subsystem FROM symbols WHERE addr=? AND kind='function'", (f,)).fetchone()
        if not cur_row:
            continue
        snake = _to_snake_name(orig)
        name = _unique_name(used, snake, f)
        sub = _subsystem_from_oem(snake) or cur_row["subsystem"] or "general"
        line_note = f" (line {ln})" if isinstance(ln, int) and 0 < ln < 100000 else ""
        c.execute(
            "UPDATE symbols SET name=?, subsystem=?, summary=?, source='propagated', confidence='inferred', updated=? "
            "WHERE addr=? AND kind='function' AND source!='review'",
            (name, sub, f"OEM __FUNCTION__: {orig}{line_note}", now(), f),
        )
        oem_cnt += 1

    # 2. Propagate IRQ handler names from rtos_def_inh (0x40002348)
    irq_cnt = 0
    for r in c.execute(
        "SELECT ca0.site, ca0.value irq, ca_fn.value fn "
        "FROM call_args ca0 JOIN call_args ca_fn ON ca0.site=ca_fn.site AND ca0.target=ca_fn.target "
        "WHERE ca0.target=0x40002348 AND ca0.arg_idx=0 AND ca_fn.arg_idx=104 AND ca_fn.kind='fnptr' "
        "ORDER BY ca0.site"
    ):
        irq, fn, site = r["irq"], r["fn"], r["site"]
        if irq is None or fn in rev_addrs:
            continue
        row = c.execute("SELECT name, source FROM symbols WHERE addr=? AND kind='function'", (fn,)).fetchone()
        if row and row["source"] != "review" and row["name"].startswith("sub_"):
            name = _unique_name(used, f"irq{irq:02x}_handler_{fn:08x}", fn)
            c.execute(
                "UPDATE symbols SET name=?, subsystem='irq', summary=?, source='propagated', confidence='inferred', updated=? "
                "WHERE addr=? AND kind='function'",
                (name, f"IRQ 0x{irq:02x} handler registered via rtos_def_inh at {hx(site)}", now(), fn),
            )
            irq_cnt += 1

    # 3. Propagate RTOS task entry points from rtos_cre_tsk (0x40001148)
    tsk_cnt = 0
    for r in c.execute(
        "SELECT ca0.site, ca0.value tid, ca_fn.value fn, ca_pri.value pri, ca_stk.value stksz "
        "FROM call_args ca0 "
        "JOIN call_args ca_fn ON ca0.site=ca_fn.site AND ca0.target=ca_fn.target AND ca_fn.arg_idx=108 "
        "LEFT JOIN call_args ca_pri ON ca0.site=ca_pri.site AND ca0.target=ca_pri.target AND ca_pri.arg_idx=112 "
        "LEFT JOIN call_args ca_stk ON ca0.site=ca_stk.site AND ca0.target=ca_stk.target AND ca_stk.arg_idx=116 "
        "WHERE ca0.target=0x40001148 AND ca0.arg_idx=0 AND ca_fn.kind='fnptr' ORDER BY ca0.site"
    ):
        tid, fn, site = r["tid"], r["fn"], r["site"]
        if tid is None or fn in rev_addrs:
            continue
        row = c.execute("SELECT name, source FROM symbols WHERE addr=? AND kind='function'", (fn,)).fetchone()
        if row and row["source"] != "review" and row["name"].startswith("sub_"):
            name = _unique_name(used, f"rtos_task{tid:02d}_entry_{fn:08x}", fn)
            pri = r["pri"] if r["pri"] is not None else "?"
            stksz = f"{r['stksz']:#x}" if r["stksz"] is not None else "?"
            c.execute(
                "UPDATE symbols SET name=?, subsystem='rtos', summary=?, source='propagated', confidence='inferred', updated=? "
                "WHERE addr=? AND kind='function'",
                (name, f"RTOS Task {tid} entry (pri={pri}, stksz={stksz}) created at {hx(site)}", now(), fn),
            )
            tsk_cnt += 1

    # 4. String-based subsystem classification for remaining 'general' functions
    str_rules = (
        ("onenand", ("%[VN :ERR]%", "%[SM :ERR]%", "%[ONLD%", "%LOCKPCHD%")),
        ("fs", ("%FAT12%", "%FAT16%", "%FSB1.2.1%")),
        ("lens", ("%GYRO%", "%ZOOM POS%", "%AF POS%", "%FOCUS ADJUST%", "%PI LIMIT%", "%YO LIMIT%", "%GAIN FINETUNE%")),
        ("audio", ("%RIFF%", "%WAVE%")),
    )
    str_sub_cnt = 0
    for sub, pats in str_rules:
        cond = " OR ".join("st.text LIKE ?" for _ in pats)
        cur = c.execute(
            f"UPDATE symbols SET subsystem=? WHERE kind='function' AND subsystem='general' AND source!='review' "
            f"AND addr IN (SELECT DISTINCT x.src_func FROM xrefs x JOIN strings st ON st.addr=x.dst "
            f"WHERE x.method='ldr_pc_str' AND x.src_func IS NOT NULL AND ({cond}))",
            (sub, *pats),
        )
        str_sub_cnt += cur.rowcount

    # 5. Module address-range fallbacks
    range_rules = (
        (0x40000000, 0x400058FF, "rtos"),
        (0x40005900, 0x4000684F, "irq"),
        (0x40006850, 0x400081FF, "gpio"),
        (0x4000E800, 0x40010CFF, "irq"),
        (0x40013000, 0x40026FFF, "fs"),
        (0x40048000, 0x40059FFF, "onenand"),
        (0x4008E000, 0x40097FFF, "lens"),
        (0x402A3000, 0x402AA4FF, "libc"),
        (0x402AB000, 0x402AC6FF, "usb_ptp"),
        (0x402FD000, 0x40317FFF, "usb_ptp"),
        (0x40331A00, 0x40333FFF, "usb_ptp"),
    )
    rng_cnt = 0
    for lo, hi, sub in range_rules:
        cur = c.execute(
            "UPDATE symbols SET subsystem=? WHERE kind='function' AND subsystem='general' AND source!='review' AND addr BETWEEN ? AND ?",
            (sub, lo, hi),
        )
        rng_cnt += cur.rowcount

    # 6. MMIO-based fallback
    mmio_rules = (
        ("usb_ptp", 0xF7000000, 0xF700FFFF),
        ("usb_ptp", 0xF00B0000, 0xF00B7FFF),
        ("irq", 0xF0040000, 0xF004FFFF),
        ("gpio", 0xF0080000, 0xF0080FFF),
        ("subcpu", 0xF008C000, 0xF008CFFF),
        ("spi", 0xF008D000, 0xF008DFFF),
        ("timer", 0xF0084000, 0xF008BFFF),
        ("timer", 0xF0090000, 0xF009FFFF),
        ("fs", 0xF00A0000, 0xF00AFFFF),
        ("dma", 0xF00B8000, 0xF00BFFFF),
        ("osd", 0xF0030000, 0xF003FFFF),
        ("osd", 0xF0180000, 0xF018FFFF),
        ("audio", 0xF01A0000, 0xF01AFFFF),
        ("isp", 0xF5000000, 0xF5FFFFFF),
        ("isp", 0xF0110000, 0xF013FFFF),
    )
    mmio_sub_cnt = 0
    for sub, lo, hi in mmio_rules:
        cur = c.execute(
            "UPDATE symbols SET subsystem=? WHERE kind='function' AND subsystem='general' AND source!='review' "
            "AND addr IN (SELECT DISTINCT src_func FROM xrefs WHERE method='base_off' AND src_func IS NOT NULL AND dst BETWEEN ? AND ?)",
            (sub, lo, hi),
        )
        mmio_sub_cnt += cur.rowcount

    # 7. Classify data_tables (all entries)
    tbl_rows = c.execute("SELECT id, addr, stride, count, layout, source FROM data_tables ORDER BY id").fetchall()
    tbl_cnt = 0
    for tr in tbl_rows:
        if tr["source"] == "review":
            continue
        taddr, stride, cnt = tr["addr"], tr["stride"], tr["count"]
        ref_rows = c.execute(
            "SELECT DISTINCT x.src_func, s.name, s.subsystem FROM xrefs x "
            "LEFT JOIN symbols s ON s.addr=x.src_func AND s.kind='function' "
            "WHERE x.src_func IS NOT NULL AND x.dst BETWEEN ? AND ? ORDER BY x.src LIMIT 3",
            (taddr - 8, taddr + 16),
        ).fetchall()
        owners = [f"{r['name'] or hx(r['src_func'])}[{r['subsystem'] or '-'}]" for r in ref_rows]
        first_fn_row = c.execute(
            "SELECT te.value, s.name, s.subsystem FROM table_entries te "
            "LEFT JOIN symbols s ON s.addr=te.value AND s.kind='function' "
            "WHERE te.table_id=? AND te.idx=0 AND te.field_off=0",
            (tr["id"],),
        ).fetchone()
        first_desc = (first_fn_row["name"] or hx(first_fn_row["value"])) if first_fn_row else "?"
        first_sub = first_fn_row["subsystem"] if first_fn_row else None
        owner_note = f"refs={','.join(owners)}" if owners else f"target_sub={first_sub or 'general'}"
        if taddr < 0x40339000:
            if taddr == 0x40005E80:
                kind = "irq_vector_table"
                summ = f"Timer IRQ 0x04..0x09 handler array ({cnt}x{stride}B, first={first_desc}); {owner_note}"
            elif taddr == 0x4000F7E4:
                kind = "irq_vector_table"
                summ = f"Core peripheral ISR handler array ({cnt}x{stride}B, first={first_desc}); {owner_note}"
            elif taddr == 0x401247A8:
                kind = "rtos_callback_table"
                summ = f"uITRON cyclic timer callback array ({cnt}x{stride}B, first={first_desc}); {owner_note}"
            else:
                kind = "code_fnptr_table"
                summ = f"Inline .text fnptr dispatch array ({cnt}x{stride}B, first={first_desc}); {owner_note}"
        elif taddr == 0x403F4398:
            kind = "ptp_dispatch_table"
            summ = f"PTP/MTP opcode/property handler pairs ({cnt}x{stride}B, first={first_desc}); {owner_note}"
        elif stride == 8:
            kind = "dispatch_pair_table"
            summ = f".rodata (fnptr, id/flags) dispatch table ({cnt}x8B, first={first_desc}); {owner_note}"
        elif stride == 12:
            kind = "ui_action_table"
            summ = f".rodata (fnptr, u32, u32) UI/menu action table ({cnt}x12B, first={first_desc}); {owner_note}"
        else:
            kind = "ui_descriptor_table"
            summ = f".rodata {stride}B UI/mode descriptor struct table ({cnt} entries, first={first_desc}); {owner_note}"
        c.execute("UPDATE data_tables SET kind=?, summary=?, source='propagated', confidence='inferred' WHERE id=?", (kind, summ, tr["id"]))
        tbl_cnt += 1

    # 8. Table & iterative call-graph subsystem propagation for remaining 'general' functions
    c.execute(
        "UPDATE symbols SET subsystem='usb_ptp' WHERE kind='function' AND subsystem='general' AND source!='review' "
        "AND addr IN (SELECT DISTINCT te.value FROM table_entries te JOIN data_tables dt ON dt.id=te.table_id "
        "WHERE dt.kind='ptp_dispatch_table' AND te.value IS NOT NULL)"
    )
    c.execute(
        "UPDATE symbols SET subsystem='ui' WHERE kind='function' AND subsystem='general' AND source!='review' "
        "AND addr IN (SELECT DISTINCT te.value FROM table_entries te JOIN data_tables dt ON dt.id=te.table_id "
        "WHERE dt.kind IN ('ui_action_table','ui_descriptor_table','dispatch_pair_table') AND te.value IS NOT NULL)"
    )

    from collections import Counter
    sub_map = {r["addr"]: r["subsystem"] for r in c.execute("SELECT addr, subsystem FROM symbols WHERE kind='function'")}
    rev_set = {r["addr"] for r in c.execute("SELECT addr FROM symbols WHERE kind='function' AND source='review'")}
    edges = {}
    for s_fn, d_fn in c.execute("SELECT src_func, dst FROM xrefs WHERE kind IN ('call','tailcall') AND src_func IS NOT NULL"):
        if d_fn in sub_map and s_fn in sub_map and d_fn != s_fn:
            edges.setdefault(s_fn, []).append(d_fn)
            edges.setdefault(d_fn, []).append(s_fn)

    cg_cnt = 0
    for _ in range(4):
        updates = []
        for fn, cur_sub in sub_map.items():
            if cur_sub != "general" or fn in rev_set:
                continue
            nbrs = [sub_map[n] for n in edges.get(fn, ()) if sub_map.get(n, "general") != "general"]
            if nbrs:
                top_sub, _ = Counter(nbrs).most_common(1)[0]
                updates.append((top_sub, fn))
        if not updates:
            break
        for top_sub, fn in updates:
            sub_map[fn] = top_sub
            cg_cnt += 1
    for fn, sname in sub_map.items():
        if sname != "general" and fn not in rev_set:
            c.execute("UPDATE symbols SET subsystem=? WHERE addr=? AND kind='function' AND subsystem='general'", (sname, fn))

    # Nearest-neighbor module fallback for isolated functions still in 'general'
    sorted_known = sorted((a, s) for a, s in sub_map.items() if s != "general")
    if sorted_known:
        import bisect
        known_addrs = [a for a, _ in sorted_known]
        for fn, cur_sub in list(sub_map.items()):
            if cur_sub != "general" or fn in rev_set:
                continue
            idx = bisect.bisect_left(known_addrs, fn)
            best_sub = None
            best_dist = 0x4000
            for cand_i in (idx - 1, idx):
                if 0 <= cand_i < len(sorted_known):
                    d_fn = abs(sorted_known[cand_i][0] - fn)
                    if d_fn < best_dist:
                        best_dist = d_fn
                        best_sub = sorted_known[cand_i][1]
            if not best_sub:
                best_sub = "system" if fn < 0x40013000 else "app"
            sub_map[fn] = best_sub
            c.execute("UPDATE symbols SET subsystem=? WHERE addr=? AND kind='function'", (best_sub, fn))

    # 9. Promote & summarize all remaining legacy/auto functions
    callers_cnt = Counter(r[0] for r in c.execute("SELECT dst FROM xrefs WHERE kind IN ('call','tailcall')"))
    callees_cnt = Counter(r[0] for r in c.execute("SELECT src_func FROM xrefs WHERE kind IN ('call','tailcall') AND src_func IS NOT NULL"))
    mmio_periphs = {}
    for fn, p in c.execute(
        "SELECT DISTINCT x.src_func, m.peripheral FROM xrefs x JOIN mmio_registers m ON m.addr=x.dst "
        "WHERE x.method='base_off' AND x.src_func IS NOT NULL"
    ):
        mmio_periphs.setdefault(fn, []).append(p)
    str_fns = {}
    for fn, txt in c.execute(
        "SELECT x.src_func, st.text FROM xrefs x JOIN strings st ON st.addr=x.dst "
        "WHERE x.method IN ('ldr_pc_str','ghidra') AND x.src_func IS NOT NULL"
    ):
        if fn not in str_fns:
            str_fns[fn] = txt[:48]
    tbl_fns = {r[0] for r in c.execute("SELECT DISTINCT value FROM table_entries WHERE value IS NOT NULL")}

    rem_rows = c.execute(
        "SELECT addr, name, subsystem, summary FROM symbols WHERE kind='function' AND source='legacy' AND confidence='auto' ORDER BY addr"
    ).fetchall()
    rem_cnt = 0
    ts_now = now()
    for r in rem_rows:
        fn = r["addr"]
        cur_name = r["name"]
        sub = r["subsystem"] or "general"
        in_c = callers_cnt.get(fn, 0)
        out_c = callees_cnt.get(fn, 0)
        periphs = sorted(set(mmio_periphs.get(fn, ())))
        stxt = str_fns.get(fn)
        if not cur_name.startswith("sub_"):
            new_name = cur_name
        elif periphs:
            new_name = _unique_name(used, f"{sub}_mmio_{periphs[0].lower()}_{fn:08x}", fn)
        elif stxt:
            new_name = _unique_name(used, f"{sub}_str_{fn:08x}", fn)
        elif fn in tbl_fns:
            new_name = _unique_name(used, f"{sub}_tbl_{fn:08x}", fn)
        elif in_c >= 10:
            new_name = _unique_name(used, f"{sub}_util_{fn:08x}", fn)
        elif out_c == 0:
            new_name = _unique_name(used, f"{sub}_leaf_{fn:08x}", fn)
        else:
            new_name = _unique_name(used, f"{sub}_fn_{fn:08x}", fn)
        parts = [f"callers={in_c}, callees={out_c}"]
        if periphs:
            parts.append(f"mmio={','.join(periphs[:3])}")
        if stxt:
            parts.append(f'str="{stxt}"')
        if fn in tbl_fns:
            parts.append("in_table")
        summ = r["summary"] or f"Propagated {sub} function ({'; '.join(parts)})."
        c.execute(
            "UPDATE symbols SET name=?, summary=?, source='propagated', confidence='inferred', updated=? "
            "WHERE addr=? AND kind='function' AND source!='review'",
            (new_name, summ, ts_now, fn),
        )
        rem_cnt += 1

    c.commit()
    print(f"propagated: oem_names={oem_cnt}, irq_handlers={irq_cnt}, rtos_tasks={tsk_cnt}, "
          f"str_sub={str_sub_cnt}, range_sub={rng_cnt}, mmio_sub={mmio_sub_cnt}, tables={tbl_cnt}, "
          f"cg_sub={cg_cnt}, promoted={rem_cnt}")


from curated_seed import CURATED_CLAIMS, CURATED_FUNCS, CURATED_MMIO, CURATED_STRUCTS


def cmd_curate(a):
    """Apply curated architectural functions, MMIO registers, structs, claims, and evidence."""
    c = db()
    ts = now()
    c.execute("DELETE FROM evidence WHERE author='fwtool_curate'")
    for addr, sz, name, sub, sig, summary, conf, ev_kind, ev_ref, ev_note in CURATED_FUNCS:
        conflict = c.execute("SELECT addr FROM symbols WHERE name=? AND addr!=?", (name, addr)).fetchone()
        if conflict:
            c.execute("UPDATE symbols SET name=? WHERE addr=? AND name=?", (f"{name}_{conflict['addr']:08x}", conflict["addr"], name))
        row = c.execute("SELECT id FROM symbols WHERE addr=? AND kind='function'", (addr,)).fetchone()
        if row:
            c.execute(
                "UPDATE symbols SET name=?, subsystem=?, signature=?, summary=?, source='review', confidence=?, updated=? WHERE id=?",
                (name, sub, sig, summary, conf, ts, row["id"]),
            )
        else:
            c.execute(
                "INSERT INTO symbols(addr,size,name,kind,mode,subsystem,signature,summary,source,confidence,updated) "
                "VALUES(?,?,?,'function','ARM',?,?,?,'review',?,?)",
                (addr, sz, name, sub, sig, summary, conf, ts),
            )
        c.execute(
            "INSERT INTO evidence(subject,kind,ref,note,author,ts) VALUES(?,?,?,?,?,?)",
            (f"symbol:{addr}", ev_kind, ev_ref, ev_note, "fwtool_curate", ts),
        )

    for addr, periph, name, width, summary, ev_ref in CURATED_MMIO:
        base = addr & ~0xFFF
        c.execute(
            "INSERT INTO mmio_registers(addr,base,offset,peripheral,name,width,summary,source,confidence) VALUES(?,?,?,?,?,?,?,'review','verified') "
            "ON CONFLICT(addr) DO UPDATE SET peripheral=excluded.peripheral, name=excluded.name, width=excluded.width, "
            "summary=excluded.summary, source='review', confidence='verified'",
            (addr, base, addr - base, periph, name, width, summary),
        )
        c.execute(
            "INSERT INTO evidence(subject,kind,ref,note,author,ts) VALUES(?,?,?,?,?,?)",
            (f"mmio:{addr}", "disasm", ev_ref, summary, "fwtool_curate", ts),
        )

    for sname, ssize, ssum, fields in CURATED_STRUCTS:
        c.execute(
            "INSERT INTO structs(name,size,summary,confidence) VALUES(?,?,?,'verified') "
            "ON CONFLICT(name) DO UPDATE SET size=excluded.size, summary=excluded.summary, confidence='verified'",
            (sname, ssize, ssum),
        )
        sid = c.execute("SELECT id FROM structs WHERE name=?", (sname,)).fetchone()["id"]
        c.execute("DELETE FROM struct_fields WHERE struct_id=?", (sid,))
        for off, fname, ftype, fsum in fields:
            c.execute("INSERT INTO struct_fields(struct_id,off,name,type,summary) VALUES(?,?,?,?,?)", (sid, off, fname, ftype, fsum))

    c.execute("DELETE FROM claims WHERE origin LIKE 'fwtool_curate%'")
    for cid, text, sub, status, origin, res, ev_kind, ev_ref, ev_note in CURATED_CLAIMS:
        c.execute(
            "INSERT OR REPLACE INTO claims(id,text,subsystem,status,origin,resolution) VALUES(?,?,?,?,?,?)",
            (cid, text, sub, status, origin, res),
        )
        c.execute(
            "INSERT INTO evidence(subject,kind,ref,note,author,ts) VALUES(?,?,?,?,?,?)",
            (f"claim:{cid}", ev_kind, ev_ref, ev_note, "fwtool_curate", ts),
        )
    c.commit()
    print(f"curated: funcs={len(CURATED_FUNCS)}, mmio={len(CURATED_MMIO)}, structs={len(CURATED_STRUCTS)}, claims={len(CURATED_CLAIMS)}")


# ----------------------------------------------------------------------------- token-efficient queries
def cmd_summary(a):
    c = db()
    print("=== Firmware RE Summary ===")
    print("regions:", c.execute("SELECT COUNT(*) FROM regions").fetchone()[0],
          "symbols:", c.execute("SELECT COUNT(*) FROM symbols").fetchone()[0],
          "decomp_cache:", c.execute("SELECT COUNT(*) FROM decomp_cache").fetchone()[0],
          "xrefs:", c.execute("SELECT COUNT(*) FROM xrefs").fetchone()[0])
    print("-- functions by source/confidence:")
    for r in c.execute("SELECT source, confidence, COUNT(*) n FROM symbols WHERE kind='function' GROUP BY source, confidence ORDER BY n DESC"):
        print(f"   {r['source']}/{r['confidence']}: {r['n']}")
    print("-- functions by subsystem:")
    for r in c.execute("SELECT COALESCE(subsystem,'-') sub, COUNT(*) n FROM symbols WHERE kind='function' GROUP BY subsystem ORDER BY n DESC"):
        print(f"   {r['sub']:16} {r['n']}")
    print("-- strings by kind:")
    for r in c.execute("SELECT COALESCE(kind,'-') k, COUNT(*) n FROM strings GROUP BY kind ORDER BY n DESC"):
        print(f"   {r['k']:16} {r['n']}")
    print("-- mmio by peripheral:")
    for r in c.execute("SELECT COALESCE(peripheral,'-') p, COUNT(*) n, SUM(read_sites) rs, SUM(write_sites) ws FROM mmio_registers GROUP BY peripheral ORDER BY n DESC LIMIT 20"):
        print(f"   {r['p']:14} regs={r['n']:3} reads={r['rs'] or 0:4} writes={r['ws'] or 0:4}")
    print("-- tables:", c.execute("SELECT COUNT(*) FROM data_tables").fetchone()[0],
          "call_args targets:", c.execute("SELECT COUNT(DISTINCT target) FROM call_args").fetchone()[0],
          "structs:", c.execute("SELECT COUNT(*) FROM structs").fetchone()[0],
          "evidence:", c.execute("SELECT COUNT(*) FROM evidence").fetchone()[0])
    print("-- claims by status:")
    for r in c.execute("SELECT status, COUNT(*) n FROM claims GROUP BY status ORDER BY n DESC"):
        print(f"   {r['status']:12} {r['n']}")


def cmd_search(a):
    c = db()
    q = a.query
    pat = f"%{q}%"
    lim = a.limit
    print(f"=== Search: {q!r} (limit={lim}) ===")
    syms = c.execute(
        "SELECT addr, name, subsystem, confidence, summary FROM symbols "
        "WHERE name LIKE ? OR summary LIKE ? OR signature LIKE ? OR printf('0x%08x', addr) LIKE ? "
        "ORDER BY (source='review') DESC, (source='propagated') DESC, addr LIMIT ?",
        (pat, pat, pat, pat, lim),
    ).fetchall()
    print(f"-- symbols ({len(syms)}):")
    for r in syms:
        print(f"   {hx(r['addr'])} {r['name']} [{r['subsystem']}/{r['confidence']}]" + (f" — {r['summary']}" if r["summary"] else ""))
    strs = c.execute("SELECT addr, kind, text FROM strings WHERE text LIKE ? ORDER BY addr LIMIT ?", (pat, lim)).fetchall()
    print(f"-- strings ({len(strs)}):")
    for r in strs:
        print(f"   {hx(r['addr'])} [{r['kind']}] {r['text']!r}")
    mmios = c.execute(
        "SELECT addr, peripheral, name, access_seen, summary FROM mmio_registers "
        "WHERE peripheral LIKE ? OR name LIKE ? OR summary LIKE ? OR printf('0x%08x', addr) LIKE ? "
        "ORDER BY addr LIMIT ?",
        (pat, pat, pat, pat, lim),
    ).fetchall()
    print(f"-- mmio ({len(mmios)}):")
    for r in mmios:
        print(f"   {hx(r['addr'])} {r['peripheral']}:{r['name'] or '-'} [{r['access_seen'] or '-'}]" + (f" — {r['summary']}" if r["summary"] else ""))
    clms = c.execute("SELECT id, status, subsystem, text, resolution FROM claims WHERE text LIKE ? OR resolution LIKE ? ORDER BY id LIMIT ?", (pat, pat, lim)).fetchall()
    print(f"-- claims ({len(clms)}):")
    for r in clms:
        print(f"   #{r['id']} [{r['status']}/{r['subsystem']}] {r['text']}")
        if r["resolution"]:
            print(f"      -> {r['resolution']}")
    decs = c.execute(
        "SELECT d.func, s.name, s.summary, d.pseudo_c FROM decomp_cache d "
        "LEFT JOIN symbols s ON s.addr=d.func AND s.kind='function' "
        "WHERE d.pseudo_c LIKE ? ORDER BY (s.source='review') DESC, d.func LIMIT ?",
        (pat, lim),
    ).fetchall()
    print(f"-- decomp_cache ({len(decs)}):")
    ql = q.lower()
    for r in decs:
        hit = next((ln.strip() for ln in r["pseudo_c"].splitlines() if ql in ln.lower()), "")
        sm = f" ({r['summary']})" if r["summary"] else ""
        print(f"   {hx(r['func'])} {r['name'] or '?'}{sm}: {hit[:120]}")


def cmd_subsystem(a):
    c = db()
    if not a.name:
        print("=== Subsystems ===")
        for r in c.execute(
            "SELECT COALESCE(subsystem,'-') sub, COUNT(*) total, "
            "SUM(CASE WHEN source='review' THEN 1 ELSE 0 END) reviewed, "
            "SUM(CASE WHEN source='propagated' THEN 1 ELSE 0 END) propagated, "
            "SUM(CASE WHEN confidence='verified' THEN 1 ELSE 0 END) verified "
            "FROM symbols WHERE kind='function' GROUP BY subsystem ORDER BY total DESC"
        ):
            print(f"   {r['sub']:16} total={r['total']:5} reviewed={r['reviewed']:3} propagated={r['propagated']:4} verified={r['verified']:3}")
        return
    rows = c.execute(
        "SELECT addr, size, name, confidence, source, summary FROM symbols "
        "WHERE kind='function' AND subsystem=? "
        "ORDER BY (source='review') DESC, (source='propagated') DESC, addr LIMIT ?",
        (a.name, a.limit),
    ).fetchall()
    print(f"=== Subsystem {a.name} (showing up to {a.limit}: {len(rows)}) ===")
    for r in rows:
        print(f"   {hx(r['addr'])} sz={r['size'] or 0:4} [{r['source']}/{r['confidence']}] {r['name']}" + (f" — {r['summary']}" if r["summary"] else ""))


def cmd_mmio(a):
    c = db()
    if not a.target:
        print("=== MMIO Peripherals & Bases ===")
        for r in c.execute(
            "SELECT base, COALESCE(peripheral,'-') periph, COUNT(*) regs, SUM(read_sites) rs, SUM(write_sites) ws "
            "FROM mmio_registers GROUP BY base ORDER BY base"
        ):
            print(f"   {hx(r['base'])} {r['periph']:14} regs={r['regs']:3} reads={r['rs'] or 0:4} writes={r['ws'] or 0:4}")
        return
    try:
        v = int(a.target, 0)
        if v & 0xFFF:
            regs = c.execute("SELECT * FROM mmio_registers WHERE addr=? ORDER BY addr", (v,)).fetchall()
        else:
            regs = c.execute("SELECT * FROM mmio_registers WHERE base=? ORDER BY addr", (v,)).fetchall()
            if not regs:
                regs = c.execute("SELECT * FROM mmio_registers WHERE addr=? ORDER BY addr", (v,)).fetchall()
    except ValueError:
        pat = f"%{a.target}%"
        regs = c.execute("SELECT * FROM mmio_registers WHERE peripheral LIKE ? OR name LIKE ? ORDER BY addr", (pat, pat)).fetchall()
    print(f"=== MMIO ({len(regs)} registers) ===")
    for r in regs:
        print(f"   {hx(r['addr'])} {r['peripheral']}:{r['name'] or '-'} [{r['access_seen'] or '-'}] r={r['read_sites']} w={r['write_sites']}" + (f" — {r['summary']}" if r["summary"] else ""))
    if regs:
        addrs = [r["addr"] for r in regs]
        ph = ",".join("?" * len(addrs))
        accs = c.execute(
            f"SELECT x.dst, x.kind, x.src_func, s.name, s.summary, COUNT(*) cnt "
            f"FROM xrefs x LEFT JOIN symbols s ON s.addr=x.src_func AND s.kind='function' "
            f"WHERE x.kind IN ('read','write','literal') AND x.src_func IS NOT NULL AND x.dst IN ({ph}) GROUP BY x.dst, x.kind, x.src_func ORDER BY x.dst, cnt DESC LIMIT 60",
            addrs,
        ).fetchall()
        print(f"-- accessor functions ({len(accs)}):")
        for r in accs:
            sm = f" — {r['summary']}" if r["summary"] else ""
            print(f"   {hx(r['dst'])} {r['kind']:5} x{r['cnt']:2} in {hx(r['src_func'])} {r['name'] or '?'}{sm}")


# ----------------------------------------------------------------------------- annotate / probe
def cmd_annotate(a):
    c = db()
    addr = parse_addr(c, a.target)
    row = c.execute("SELECT * FROM symbols WHERE addr=? AND kind=?", (addr, a.kind)).fetchone()
    name = a.name or (row["name"] if row else f"sub_{addr:08X}")
    if a.name and not NAME_RE.match(a.name):
        sys.exit(f"name '{a.name}' violates convention subsystem_verb_object (snake_case, >=2 parts)")
    conf = a.conf or (row["confidence"] if row else "plausible")
    if conf == "verified" and not a.evidence and not c.execute("SELECT 1 FROM evidence WHERE subject=?", (f"symbol:{addr}",)).fetchone():
        sys.exit("verified requires --evidence kind:ref:note")
    for ev in a.evidence or []:
        k, ref, note = ev.split(":", 2)
        c.execute("INSERT INTO evidence(subject,kind,ref,note,author,ts) VALUES(?,?,?,?,?,?)", (f"symbol:{addr}", k, ref, note, a.author, now()))
    if row:
        c.execute(
            "UPDATE symbols SET name=?,subsystem=COALESCE(?,subsystem),signature=COALESCE(?,signature),summary=COALESCE(?,summary),"
            "confidence=?,source='review',updated=? WHERE id=?",
            (name, a.subsystem, a.sig, a.summary, conf, now(), row["id"]),
        )
    else:
        c.execute(
            "INSERT INTO symbols(addr,size,name,kind,mode,subsystem,signature,summary,source,confidence,updated) "
            "VALUES(?,0,?,?,'ARM',?,?,?,'review',?,?)",
            (addr, name, a.kind, a.subsystem or "general", a.sig, a.summary, conf, now()),
        )
    c.commit()
    print(f"annotated {hx(addr)} -> {name} [{conf}]")


def cmd_probe(a):
    c = db()
    if a.action == "add":
        if a.address is None or not a.reason:
            sys.exit("--address and --reason required")
        if not (0 < a.length <= 4096):
            sys.exit("length must be 1..4096")
        dup = c.execute("SELECT id FROM probe_queue WHERE address=? AND length=? AND status='pending'", (a.address, a.length)).fetchone()
        if dup:
            print(f"probe already pending: id={dup['id']}")
        else:
            cur = c.execute("INSERT INTO probe_queue(address,length,reason,blocks,created) VALUES(?,?,?,?,?)",
                            (a.address, a.length, a.reason, a.blocks, now()))
            c.commit()
            print(f"added probe id={cur.lastrowid} @ {hx(a.address)} len={a.length}")
    if a.action in ("add", "list", "toml"):
        rows = c.execute("SELECT * FROM probe_queue ORDER BY id").fetchall()
        if a.action == "list":
            for r in rows:
                print(r["id"], hx(r["address"]), r["length"], r["status"], r["reason"])
        out = ["# Generated by `fwtool probe`. READ-ONLY dump requests for the Rust SDRAM runtime.\n"]
        for r in rows:
            out.append(
                f'[[probe]]\nid = {r["id"]}\naddress = "0x{r["address"]:08X}"\nlength = {r["length"]}\n'
                f'status = "{r["status"]}"\nreason = {json.dumps(r["reason"])}\nblocks = {json.dumps(r["blocks"] or "")}\n'
            )
        (RE / "queries").mkdir(exist_ok=True)
        (RE / "queries/probe_queue.toml").write_text("\n".join(out))


# ----------------------------------------------------------------------------- export / load / check
AUTO_T = {
    "xrefs": "src,dst,kind", "cfg_edges": "func,from_bb,to_bb", "decomp_cache": "func",
    "strings": "addr", "call_args": "site,target,arg_idx", "table_entries": "table_id,idx,field_off",
}
CURATED_T = {
    "meta": "key", "binaries": "name", "regions": "name", "symbols": "addr,kind",
    "mmio_registers": "addr", "data_tables": "addr", "structs": "name",
    "struct_fields": "struct_id,off", "evidence": "id", "probe_queue": "id", "claims": "id",
}


def cmd_export(a):
    c = db()
    (DUMP / "auto").mkdir(parents=True, exist_ok=True)
    for sub, T in (("", CURATED_T), ("auto/", AUTO_T)):
        for t, key in T.items():
            rows = c.execute(f"SELECT * FROM {t} ORDER BY {key}").fetchall()
            with open(DUMP / f"{sub}{t}.jsonl", "w", newline="\n") as fh:
                for r in rows:
                    fh.write(json.dumps(dict(r), sort_keys=True, separators=(",", ":")) + "\n")
    print("exported to", DUMP)


def cmd_load(a):
    if DB.exists():
        sys.exit("firmware.db exists; remove it first")
    c = db()
    c.executescript((RE / "schema.sql").read_text())
    order = ["meta", "binaries", "regions", "structs", "struct_fields", "symbols", "mmio_registers", "data_tables", "evidence", "probe_queue", "claims"]
    for t in order + list(AUTO_T):
        p = DUMP / (("auto/" if t in AUTO_T else "") + t + ".jsonl")
        if not p.exists():
            continue
        for line in p.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            cols = ",".join(r)
            c.execute(f"INSERT INTO {t}({cols}) VALUES({','.join('?' * len(r))})", list(r.values()))
    c.commit()
    print("loaded")


def cmd_cp15(a):
    """Display decoded ARM946E-S CP15 MPU, cacheability, and TCM configuration."""
    c = db()
    print("=== ARM946E-S CP15 MPU & Cache Map (decoded from 0x40000988 / 0x400062EC) ===")
    regs = [
        (0, 0x0000003F, "0x00000000..0xFFFFFFFF (4 GiB)",   "RW", "RW", "off", "off", "off", "Background fallback (uncached I/O & peripherals)"),
        (1, 0x40000037, "0x40000000..0x4FFFFFFF (256 MiB)", "RW", "RW", "off", "on",  "off", "SDRAM window (D-cache off for DMA/staging, I-cache on)"),
        (2, 0x4000002B, "0x40000000..0x403FFFFF (4 MiB)",   "RW", "RW", "on",  "on",  "off", "Section 1 code & .rodata"),
        (3, 0x00000000, "(disabled)",                       "-",  "-",  "off", "off", "off", "Unused split region (when Section 1 != power of 2)"),
        (4, 0x41F80021, "0x41F80000..0x41F9FFFF (128 KiB)", "RW", "RW", "on",  "on",  "off", "Blackboard RTOS state, serial & INTC descriptor tables"),
        (5, 0x41FA0021, "0x41FA0000..0x41FBFFFF (128 KiB)", "RW", "RW", "on",  "on",  "off", "RTOS task stacks / system RAM"),
        (6, 0x41FC0023, "0x41FC0000..0x41FFFFFF (256 KiB)", "RW", "RW", "on",  "on",  "off", "RTOS heap / upper stacks"),
        (7, 0x41FFF017, "0x41FFF000..0x41FFFFFF (4 KiB)",   "RO", "RX", "on",  "on",  "off", "High exception vectors (0x41FFFFE0..0x41FFFFFF); RW in 0x40000A9C / RO in 0x40000A78"),
    ]
    print("  Reg  Raw         Range                            DAP  IAP  DC   IC   WB   Purpose")
    for idx, raw, rng, dap, iap, dc, ic, wb, note in regs:
        print(f"  R{idx}   {raw:#010x}  {rng:32} {dap:4} {iap:4} {dc:4} {ic:4} {wb:4} {note}")
    print("  Registers: DataAP(c5,c0,2)=0x63333333  InstAP(c5,c0,3)=0x33333333  DC(c2,c0,0)=0xFC  IC(c2,c0,1)=0xFE  WB(c3,c0,0)=0x00")
    print("  TCM (0x400062EC): DTCM/ITCM mapped at 0x80000000 via CP15 c9, zeroed at cold boot, enabled via CP15 c1 bit 16")
    print("-- CP15 / Cache / TCM Functions:")
    for r in c.execute(
        "SELECT addr, name, confidence, summary FROM symbols WHERE kind='function' "
        "AND (addr IN (0x40000844,0x40000878,0x400008B4,0x40000900,0x40000958,0x40000988,0x40000A78,0x40000A9C,"
        "0x400059B4,0x40005A04,0x40005A28,0x40005A50,0x400062EC,0x4000637C,0x400063E0)) ORDER BY addr"
    ):
        print(f"  {hx(r['addr'])} [{r['confidence']:8}] {r['name']:30} {r['summary'] or ''}")


def cmd_rtos(a):
    """Display uITRON 4.0 kernel IPC object graph recovered from call_args & symbols."""
    c = db()
    d = blob()
    def _u32_blob(ea):
        if LOAD <= ea <= LOAD + len(d) - 4:
            return struct.unpack_from("<I", d, ea - LOAD)[0]
        return None
    print("=== uITRON 4.0 RTOS IPC & Task Graph ===")
    print("-- Created Tasks (rtos_cre_tsk 0x40001148):")
    tasks = c.execute(
        "SELECT ca0.site, ca0.value tid, ca1.value pk, x.src_func, sc.name creator "
        "FROM call_args ca0 "
        "LEFT JOIN call_args ca1 ON ca1.site=ca0.site AND ca1.target=ca0.target AND ca1.arg_idx=1 "
        "LEFT JOIN xrefs x ON x.src=ca0.site AND x.dst=ca0.target "
        "LEFT JOIN symbols sc ON sc.addr=x.src_func AND sc.kind='function' "
        "WHERE ca0.target=0x40001148 AND ca0.arg_idx=0 ORDER BY ca0.value, ca0.site"
    ).fetchall()
    for r in tasks:
        fn_arg = c.execute("SELECT value FROM call_args WHERE site=? AND target=0x40001148 AND arg_idx=108", (r["site"],)).fetchone()
        pri_arg = c.execute("SELECT value FROM call_args WHERE site=? AND target=0x40001148 AND arg_idx=112", (r["site"],)).fetchone()
        stk_arg = c.execute("SELECT value FROM call_args WHERE site=? AND target=0x40001148 AND arg_idx=116", (r["site"],)).fetchone()
        fn = fn_arg["value"] if fn_arg else None
        pri = pri_arg["value"] if pri_arg else None
        stksz = stk_arg["value"] if stk_arg else None
        if fn is None and r["pk"]:
            fn = _u32_blob(r["pk"] + 8)
            pri = _u32_blob(r["pk"] + 12)
            if pri is not None:
                pri &= 0xFFFF
            stksz = _u32_blob(r["pk"] + 16)
        esym = c.execute("SELECT name FROM symbols WHERE addr=? AND kind='function'", (fn,)).fetchone() if fn else None
        stk_s = f"{stksz:#x}" if isinstance(stksz, int) else "?"
        print(f"  tsk={r['tid']!s:3} pri={pri!s:3} stk={stk_s:7} entry={hx(fn) if fn else '?':10} {esym['name'] if esym else '?':34} @ {hx(r['site'])} ({r['creator'] or '?'})")

    def _id_summary(label, cre_tgt, ops):
        cre_rows = c.execute(
            "SELECT DISTINCT value FROM call_args WHERE target=? AND arg_idx=0 AND value IS NOT NULL ORDER BY value",
            (cre_tgt,),
        ).fetchall()
        cre_ids = [r[0] for r in cre_rows]
        print(f"-- {label} (created IDs={len(cre_ids)}: {cre_ids}):")
        for op_name, op_tgt, idx in ops:
            rows = c.execute(
                "SELECT value id, COUNT(*) n FROM call_args WHERE target=? AND arg_idx=? AND value IS NOT NULL GROUP BY value ORDER BY n DESC LIMIT 12",
                (op_tgt, idx),
            ).fetchall()
            tot = c.execute("SELECT COUNT(*) FROM xrefs WHERE dst=? AND kind IN ('call','tailcall')", (op_tgt,)).fetchone()[0]
            top = ", ".join(f"{r['id']:#x}:{r['n']}" for r in rows)
            print(f"  {op_name:12} (xrefs={tot:3}): {top}")

    _id_summary("Event Flags", 0x400025FC, [("cre_flg", 0x400025FC, 0), ("set_flg", 0x40002700, 0), ("clr_flg", 0x4000281C, 0), ("wai_flg", 0x40002888, 1)])
    _id_summary("Mailboxes",   0x40002B44, [("cre_mbx", 0x40002B44, 0), ("snd_mbx", 0x40002D7C, 0), ("rcv_mbx", 0x40002E44, 0)])
    _id_summary("Semaphores",  0x4000449C, [("cre_sem", 0x4000449C, 0), ("wai_sem", 0x400045A8, 0), ("pol_sem", 0x400045B4, 0), ("sig_sem", 0x40004608, 0)])
    tim_calls = c.execute("SELECT COUNT(*) FROM xrefs WHERE dst=0x400049FC AND kind IN ('call','tailcall')").fetchone()[0]
    inh = c.execute("SELECT COUNT(DISTINCT value) FROM call_args WHERE target=0x40002348 AND arg_idx=0 AND value IS NOT NULL").fetchone()[0]
    inh_calls = c.execute("SELECT COUNT(*) FROM call_args WHERE target=0x40002348 AND arg_idx=0").fetchone()[0]
    print(f"-- System Clock (rtos_get_tim 0x400049FC): sites={tim_calls}")
    print(f"-- Interrupt Handlers (rtos_def_inh 0x40002348): sites={inh_calls}, distinct_irq_sources={inh}")


def cmd_tables(a):
    """Display recovered dispatch/descriptor data_tables with classification and owner summaries."""
    c = db()
    sql = "SELECT id, addr, stride, count, kind, layout, summary, confidence FROM data_tables"
    params = []
    if getattr(a, "kind", None):
        sql += " WHERE kind=?"
        params.append(a.kind)
    sql += " ORDER BY id LIMIT ?"
    params.append(a.limit)
    rows = c.execute(sql, params).fetchall()
    tot = c.execute("SELECT COUNT(*) FROM data_tables").fetchone()[0]
    print(f"=== Data Tables (showing {len(rows)}/{tot}) ===")
    for r in c.execute("SELECT kind, COUNT(*) n FROM data_tables GROUP BY kind ORDER BY n DESC"):
        print(f"  kind={r['kind']:22} {r['n']:3}")
    for r in rows:
        print(f"  tbl#{r['id']:2} {hx(r['addr'])} s={r['stride']:2} c={r['count']:3} [{r['kind']:20}] {r['summary'] or r['layout'] or ''}")


def cmd_clocks(a):
    """Display decoded SYS_CLK (0xF0000000) and 18.0 MHz / 1 kHz TIMER_CH (0xF0084000) configuration."""
    c = db()
    print("=== SYS_CLK (0xF0000000) & 18.0 MHz TIMER_CH (0xF0084000) Clock Tree ===")
    print("  Timer input clock : 18.0 MHz (18 = 0x12 ticks/us verified in timer_delay_us 0x400440F0; 1/18 divider in 0x40045020)")
    print("  RTOS periodic tick: 0x00465011 ((18000 << 8) | 0x11) -> 18,000 cycles @ 18.0 MHz = 1.000 ms (1 kHz) on Timer 0 -> IRQ 0x04")
    print("  Timer 4 delay cap : 0x00895440 (9,000,000 ticks = 500 ms max per reload iteration in 0x400440F0)")
    print("  SYS_CLK init vals : ctrl=1, clk0=0x00171011, clk_div=0x00000303, gate0=0x00011110, gate1=0x20000, gate2=1 (0x40009CF8)")
    print("-- Clock & Timer Driver Functions:")
    for r in c.execute(
        "SELECT addr, name, confidence, summary FROM symbols WHERE kind='function' "
        "AND addr IN (0x40005AF8,0x40005B9C,0x40009CF8,0x400440F0,0x40044F64,0x40045020,0x4000F740,0x40004838) ORDER BY addr"
    ):
        print(f"  {hx(r['addr'])} [{r['confidence']:8}] {r['name']:30} {r['summary'] or ''}")
    print("-- SYS_CLK & TIMER_CH MMIO Registers:")
    for r in c.execute(
        "SELECT addr, peripheral, name, read_sites, write_sites, summary FROM mmio_registers "
        "WHERE peripheral IN ('SYS_CLK','TIMER_CH') ORDER BY addr"
    ):
        print(f"  {hx(r['addr'])} {r['peripheral']:9} {r['name'] or '-':24} r={r['read_sites']:2} w={r['write_sites']:2} {r['summary'] or ''}")


def cmd_ndata(a):
    """Display Section 2 ('42!C') NDATA resource directory and SDRAM runtime display buffer overlap."""
    if not SEC2.exists():
        sys.exit(f"missing Section 2 NDATA image: {SEC2}")
    b = SEC2.read_bytes()
    magic, count_field, total_sectors = struct.unpack_from("<4sHH", b, 0)
    print(f"=== Section 2 NDATA Directory ({SEC2.name}) ===")
    print(f"  File size     : {len(b):,} B ({len(b):#x})")
    print(f"  Header        : magic={magic!r} count_field={count_field} total_sectors={total_sectors} ({total_sectors * 512:,} B)")
    entries = []
    for i in range(count_field):
        ln, sec = struct.unpack_from("<II", b, 8 + i * 8)
        if ln == 0 and sec == 0:
            continue
        entries.append((i, ln, sec))
    print(f"  Active entries: {len(entries)} non-zero resources (res[0..{len(entries) - 1}], sector 0..{total_sectors})")
    for i, ln, sec in entries:
        off = sec * 512
        end_sec = sec + (ln + 511) // 512
        print(f"  res[{i:2d}] len={ln:6d} ({ln:#07x}) sec={sec:3d}..{end_sec:<3d} file_off={off:#08x}")
    print("-- Section 1 Runtime SDRAM Display Buffers (>= 0x40400800):")
    print("  0x40400800 <-> 0x4040B800 (stride 0x0a8c x 16 B = 43,200 B) swapped by disp_swap_osd_plane0 (0x402B04DC)")
    print("  0x40416800 <-> 0x40421800 (stride 0x0a8c / 0x1518 / 0x1fa4 x 16 B) swapped by disp_swap_osd_plane1 (0x402B057C)")


def cmd_pinout(a):
    """Display verified GPIO_PINMUX, EXT_IRQ, and SPI0 board pinout & shadow table."""
    print("=== Board GPIO_PINMUX (0xF0080000), EXT_IRQ (0xF0089000) & SPI0 Pinout ===")
    pins = [
        ("Port 0, Bit 0 (0x01)",   "Out",  "OneNAND / Flash WP or power gate (0x4005B68C/AC)"),
        ("Port 1, Bit 2 (0x04)",   "In",   "CARD_HOST xD/SD card presence/ready (0x40012694/BC, 0x40022D54)"),
        ("Port 2, Bit 27 (0x08000000)", "Out", "LCD/Lens SPI0 CS or reset (0x4003FB18/30)"),
        ("Port 2, Bit 28 (0x10000000)", "Out", "LCD/Lens control strobe (0x4003F840)"),
        ("Port 3, Bits 2..4",      "Mux",  "3-wire bitbang SPI16 group 1 (gpio_pinmux_select_gpio 0x0302..0x0304 @ 0x40318124)"),
        ("Port 3, Bits 8..10",     "Mux",  "3-wire bitbang SPI16 group 0 (gpio_pinmux_select_gpio 0x0308..0x030A @ 0x40317BFC)"),
        ("Port 5, Bit 1 (0x02)",   "Out",  "Lens/LCD power/backlight control (0x400327B8/CC)"),
        ("Port 5, Bits 3..5",      "Mux",  "SPI0 Ch0 LCD/Lens bus (gpio_pinmux_select_gpio 0x0503..0x0505 @ 0x4003F544)"),
        ("Port 5, Bits 9..10",     "In",   "Board/Lens status sense (0x400327D4/EC)"),
        ("Port 6, Bits 27..29",    "Mux",  "SPI0 Ch0 AFE/TG bus (gpio_pinmux_select_gpio 0x061B..0x061D @ 0x40041850)"),
    ]
    for p, d, sig in pins:
        print(f"  {p:26} [{d:3}] {sig}")
    print("-- EXT_IRQ (0xF0089000): Ch0..3 acked at +0x04/+0x14/+0x24/+0x34 in irq10..13 (0x4000F6C0..0x4000F720); global ctrl +0x80")
    print("-- SPI0 LCD/Lens 18-word shadow table @ 0x41F81928 (defaults 0x403429A0, init 0x4003FA80):")
    print("   idx[15]=0xC000 (0x4003FB64/D4 mode/gain), idx[16]=0xD000 (0x4003FA50 en/rst), idx[17]=0xE000 (0x4003FC18 0x1B..0xFF)")


def cmd_capture(a):
    """Display minimal live-view & still-capture-to-JPEG pipeline + sdram_media_isp sub-buffers."""
    print("=== Minimal Live-View & Capture-to-JPEG Pipeline ===")
    print("  1. Sensor/AFE (SENSOR_F5 0xF5000000 + SPI0 AFE/TG): afe_tg_init_sequence (0x40041C54: regs 0x10, 0x28, 0x17, LUT 0x800..0x8CF, 0x40..0x53, 0x00..0x14);")
    print("     afe_set_gain (0x40041C10: reg 0x05); afe_tg_latch_strobe (0x40041C34: reg 0x14 0->1).")
    print("  2. ISP / 3A / Scaler (ISP_11..1C + DMA_ISP_10 0xF0100000):")
    print("     Boot init: isp11 (0x4000A710), isp12 (0x4000D204), isp13 (0x4000D3A8), isp15 (0x4000D51C), isp17 (0x4000D690), isp19 (0x4000D8F4), isp1c (0x4000E2E0).")
    print("     Display scaler: disp_set_scaler_cfg (0x402E3C2C -> 0xF0110400..0xF0110430); 3A stats: 0x402B3F58 / 0x402B2924 (ISP_19).")
    print("  3. JPEG Codec (MEDIA_1B 0xF01B0000 + CTRL_F4 0xF4000000):")
    print("     jpeg_encode_frame (0x402BF670) & jpeg_decode_frame (0x402D2D68): 16x16 MCU (YUV420 'U') / 16x8 (YUV422), max width 3280 (0xCD0).")
    print("  4. EXIF Assembly: API_GET_exif_* (0x4012FFB4..0x40130130).")
    print("  5. sdram_media_isp (0x41CF9000..0x41EFFFFF) Observed Sub-Allocations:")
    print("     0x41CF9800 (demo/sample picture), 0x41D1E000, 0x41DA0000 (font/OSD data, init_font_data), 0x41DFB000 (UI/ISP work buffer), 0x41ED2000..0x41ED2D00 (OneNAND/FS cache)")


def cmd_check(a):
    c = db()
    bad = 0

    def fail(msg):
        nonlocal bad
        bad += 1
        print("FAIL", msg)

    for t, col, pfx in (("symbols", "addr", "symbol"), ("mmio_registers", "addr", "mmio"), ("data_tables", "addr", "table")):
        for r in c.execute(f"SELECT {col} a FROM {t} WHERE confidence='verified'"):
            if not c.execute("SELECT 1 FROM evidence WHERE subject=?", (f"{pfx}:{r['a']}",)).fetchone():
                fail(f"{t} {hx(r['a'])} verified without evidence")
    for r in c.execute("SELECT name FROM regions WHERE confidence='verified'"):
        if not c.execute("SELECT 1 FROM evidence WHERE subject=?", (f"region:{r['name']}",)).fetchone():
            fail(f"region {r['name']} verified without evidence")
    for r in c.execute("SELECT addr,name FROM symbols WHERE source='review'"):
        if not NAME_RE.match(r["name"]):
            fail(f"reviewed name violates convention: {r['name']}")
    for r in c.execute("SELECT addr FROM symbols s WHERE kind='function' AND NOT EXISTS (SELECT 1 FROM regions g WHERE s.addr BETWEEN g.start AND g.end_)"):
        fail(f"symbol outside regions {hx(r['addr'])}")
    n = c.execute("SELECT COUNT(*) FROM symbols").fetchone()[0]
    print(f"checked {n} symbols; failures={bad}")
    sys.exit(1 if bad else 0)


def main():
    p = argparse.ArgumentParser(prog="fwtool")
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("init"); s.add_argument("--force", action="store_true"); s.set_defaults(f=cmd_init)
    sp.add_parser("import-legacy").set_defaults(f=cmd_import_legacy)
    s = sp.add_parser("import-ghidra"); s.add_argument("jsonl"); s.set_defaults(f=cmd_import_ghidra)
    sp.add_parser("scan-xrefs").set_defaults(f=cmd_scan_xrefs)
    sp.add_parser("scan-mmio").set_defaults(f=cmd_scan_mmio)
    s = sp.add_parser("scan-tables"); s.add_argument("--min", type=int, default=4); s.set_defaults(f=cmd_scan_tables)
    sp.add_parser("scan-strings").set_defaults(f=cmd_scan_strings)
    sp.add_parser("propagate").set_defaults(f=cmd_propagate)
    sp.add_parser("curate").set_defaults(f=cmd_curate)
    sp.add_parser("summary").set_defaults(f=cmd_summary)
    sp.add_parser("cp15").set_defaults(f=cmd_cp15)
    sp.add_parser("rtos").set_defaults(f=cmd_rtos)
    sp.add_parser("clocks").set_defaults(f=cmd_clocks)
    sp.add_parser("ndata").set_defaults(f=cmd_ndata)
    sp.add_parser("pinout").set_defaults(f=cmd_pinout)
    sp.add_parser("capture").set_defaults(f=cmd_capture)
    s = sp.add_parser("tables"); s.add_argument("--kind"); s.add_argument("--limit", type=int, default=100); s.set_defaults(f=cmd_tables)
    s = sp.add_parser("search"); s.add_argument("query"); s.add_argument("--limit", type=int, default=25); s.set_defaults(f=cmd_search)
    s = sp.add_parser("subsystem"); s.add_argument("name", nargs="?"); s.add_argument("--limit", type=int, default=60); s.set_defaults(f=cmd_subsystem)
    s = sp.add_parser("mmio"); s.add_argument("target", nargs="?"); s.set_defaults(f=cmd_mmio)
    s = sp.add_parser("inspect"); s.add_argument("target"); s.add_argument("--brief", action="store_true"); s.set_defaults(f=cmd_inspect)
    s = sp.add_parser("harvest-args"); s.add_argument("fn", nargs="?"); s.add_argument("--all", action="store_true"); s.add_argument("--max-back", type=int, default=32); s.set_defaults(f=cmd_harvest)
    s = sp.add_parser("annotate"); s.add_argument("target"); s.add_argument("--name"); s.add_argument("--subsystem"); s.add_argument("--sig")
    s.add_argument("--summary"); s.add_argument("--conf", choices=CONF); s.add_argument("--evidence", action="append"); s.add_argument("--kind", default="function")
    s.add_argument("--author", default="agent"); s.set_defaults(f=cmd_annotate)
    s = sp.add_parser("probe"); s.add_argument("action", choices=["add", "list", "toml"]); s.add_argument("--address", type=lambda x: int(x, 0))
    s.add_argument("--length", type=int, default=64); s.add_argument("--reason"); s.add_argument("--blocks"); s.set_defaults(f=cmd_probe)
    sp.add_parser("export").set_defaults(f=cmd_export)
    sp.add_parser("load").set_defaults(f=cmd_load)
    sp.add_parser("check").set_defaults(f=cmd_check)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
