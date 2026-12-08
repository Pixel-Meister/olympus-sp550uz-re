-- re/firmware.db schema (v1). Source of truth for SP-550UZ RE.
-- Rules:
--   * Addresses are canonical (uncached alias masked, Thumb bit stripped); mode kept separately.
--   * 'source' separates machine output from human/dynamic review.
--   * confidence ladder: auto < guess < inferred < verified. 'verified' REQUIRES >=1 evidence row
--     (enforced by `fwtool check`).
PRAGMA foreign_keys = ON;

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE binaries (
  id        INTEGER PRIMARY KEY,
  name      TEXT NOT NULL UNIQUE,
  sha256    TEXT NOT NULL,
  size      INTEGER NOT NULL,
  load_addr INTEGER NOT NULL,
  note      TEXT
);

-- Memory regions incl. cached/uncached aliases. alias_of -> canonical region; canon = addr - start + alias_start.
CREATE TABLE regions (
  name        TEXT PRIMARY KEY,
  start       INTEGER NOT NULL,
  end_        INTEGER NOT NULL,                 -- inclusive
  kind        TEXT NOT NULL CHECK (kind IN ('rom','code','rodata','data','ram','mmio','stack','reserved','unmapped')),
  alias_of    TEXT REFERENCES regions(name),    -- NULL = canonical
  alias_delta INTEGER,                          -- canonical = addr - alias_delta
  access      TEXT,                             -- e.g. 'rwx', 'r-', 'rw (RAM-safe write)'
  confidence  TEXT NOT NULL DEFAULT 'auto' CHECK (confidence IN ('auto','guess','inferred','verified')),
  note        TEXT
);

CREATE TABLE symbols (
  id          INTEGER PRIMARY KEY,
  addr        INTEGER NOT NULL,                 -- canonical, bit0 stripped
  size        INTEGER,
  name        TEXT NOT NULL,
  kind        TEXT NOT NULL CHECK (kind IN ('function','data','table','string','mmio','literal','struct_inst','label')),
  mode        TEXT CHECK (mode IN ('ARM','Thumb') OR mode IS NULL),
  subsystem   TEXT,                             -- boot|irq|kernel|usb_ptp|osd|dma|onenand|fs|isp|lens|ui|libc|...
  signature   TEXT,                             -- C prototype if known
  convention  TEXT,                             -- 'aapcs' | 'custom: ...'
  summary     TEXT,
  source      TEXT NOT NULL DEFAULT 'auto' CHECK (source IN ('auto','ghidra','legacy','propagated','review','dynamic')),
  confidence  TEXT NOT NULL DEFAULT 'auto' CHECK (confidence IN ('auto','guess','inferred','verified')),
  updated     TEXT,
  UNIQUE (addr, kind)
);
CREATE UNIQUE INDEX idx_symbols_name ON symbols(name);
CREATE INDEX idx_symbols_addr ON symbols(addr);

CREATE TABLE xrefs (
  src        INTEGER NOT NULL,                  -- instruction / data address making the ref
  dst        INTEGER NOT NULL,                  -- canonical target
  kind       TEXT NOT NULL CHECK (kind IN ('call','branch','tailcall','indirect_call','ptr_table','literal','read','write')),
  src_mode   TEXT,
  dst_mode   TEXT,                              -- from bit0 of pointer / BX target
  src_func   INTEGER,                           -- containing function addr
  method     TEXT NOT NULL,                     -- 'bl','b','ldr_pc','table_scan','ghidra','base_off'
  confidence TEXT NOT NULL DEFAULT 'auto' CHECK (confidence IN ('auto','guess','inferred','verified')),
  PRIMARY KEY (src, dst, kind)
);
CREATE INDEX idx_xrefs_dst ON xrefs(dst);
CREATE INDEX idx_xrefs_func ON xrefs(src_func);

CREATE TABLE cfg_edges (func INTEGER NOT NULL, from_bb INTEGER NOT NULL, to_bb INTEGER NOT NULL, kind TEXT, PRIMARY KEY (func, from_bb, to_bb));

CREATE TABLE decomp_cache (func INTEGER PRIMARY KEY, pseudo_c TEXT NOT NULL, ghidra_ver TEXT, db_rev TEXT);

CREATE TABLE strings (addr INTEGER PRIMARY KEY, text TEXT NOT NULL, encoding TEXT DEFAULT 'ascii', kind TEXT,  -- kind: assert_file|log|ui|ptp|other
                      file_hint TEXT, line_hint INTEGER);

-- Peripheral registers. Both direct-address and base+offset resolution recorded.
CREATE TABLE mmio_registers (
  addr        INTEGER PRIMARY KEY,
  base        INTEGER NOT NULL,
  offset      INTEGER NOT NULL,
  peripheral  TEXT,                              -- INTC|TIMER|DMA|UART|USB|SDIO|LCD|ISP|...
  name        TEXT,
  width       INTEGER DEFAULT 4,
  access_seen TEXT,                              -- 'r','w','rw'
  shadow_var  INTEGER,                           -- RAM shadow address for write-only regs
  read_sites  INTEGER DEFAULT 0,
  write_sites INTEGER DEFAULT 0,
  summary     TEXT,
  source      TEXT NOT NULL DEFAULT 'auto',
  confidence  TEXT NOT NULL DEFAULT 'auto' CHECK (confidence IN ('auto','guess','inferred','verified'))
);

CREATE TABLE data_tables (
  id          INTEGER PRIMARY KEY,
  addr        INTEGER NOT NULL UNIQUE,
  stride      INTEGER NOT NULL,
  count       INTEGER NOT NULL,
  kind        TEXT,                              -- irq_handlers|ptp_ops|syscalls|ui_states|jump|unknown
  layout      TEXT,                              -- JSON: [{"off":0,"type":"u32","name":"opcode"},{"off":4,"type":"fnptr"}...]
  struct_id   INTEGER REFERENCES structs(id),
  summary     TEXT,
  source      TEXT NOT NULL DEFAULT 'auto',
  confidence  TEXT NOT NULL DEFAULT 'auto' CHECK (confidence IN ('auto','guess','inferred','verified'))
);
CREATE TABLE table_entries (table_id INTEGER NOT NULL REFERENCES data_tables(id), idx INTEGER NOT NULL, field_off INTEGER NOT NULL,
                            value INTEGER NOT NULL, target INTEGER, target_mode TEXT, PRIMARY KEY (table_id, idx, field_off));

CREATE TABLE structs (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, size INTEGER, summary TEXT,
                      confidence TEXT NOT NULL DEFAULT 'auto' CHECK (confidence IN ('auto','guess','inferred','verified')));
CREATE TABLE struct_fields (struct_id INTEGER NOT NULL REFERENCES structs(id), off INTEGER NOT NULL, name TEXT NOT NULL, type TEXT NOT NULL, summary TEXT,
                            PRIMARY KEY (struct_id, off));

-- Call-site argument harvest (key primitives: irq_register, assert_fail, task_create, log).
CREATE TABLE call_args (
  site INTEGER NOT NULL, target INTEGER NOT NULL, arg_idx INTEGER NOT NULL,
  value INTEGER, kind TEXT,                       -- 'const'|'str'|'fnptr'|'sym'|'unknown'
  resolved TEXT, PRIMARY KEY (site, target, arg_idx)
);

CREATE TABLE evidence (
  id          INTEGER PRIMARY KEY,
  subject     TEXT NOT NULL,                      -- 'symbol:<addr>' | 'mmio:<addr>' | 'table:<addr>' | 'region:<name>' | 'claim:<id>'
  kind        TEXT NOT NULL CHECK (kind IN ('disasm','decompile','string','spec','dynamic_probe','hw_test','doc','propagation')),
  ref         TEXT NOT NULL,                      -- addr range, doc URL, probe id
  note        TEXT NOT NULL,
  author      TEXT,
  ts          TEXT
);
CREATE INDEX idx_evidence_subject ON evidence(subject);

-- Read-only dump requests for the Rust SDRAM runtime. Mirrored to re/queries/probe_queue.toml.
CREATE TABLE probe_queue (
  id        INTEGER PRIMARY KEY,
  address   INTEGER NOT NULL,
  length    INTEGER NOT NULL CHECK (length > 0 AND length <= 4096),
  reason    TEXT NOT NULL,
  blocks    TEXT,                                 -- claim/symbol this unblocks
  status    TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','done','rejected')),
  result_hex TEXT,
  created   TEXT
);

CREATE TABLE claims (
  id          INTEGER PRIMARY KEY, text TEXT NOT NULL, subsystem TEXT,
  status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','supported','refuted','unverified')),
  origin      TEXT,                               -- e.g. 'rust-notes 2026-11-13', 'legacy README'
  resolution  TEXT
);
