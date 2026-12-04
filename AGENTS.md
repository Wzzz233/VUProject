# AGENTS.md

This repository is **not a software application**. It is a hardware engineering workspace for a
mentor-supplied XCVU3P/XCVU065 accelerator card: vendor Vivado example projects, on-board
measurement records, and a versioned FMC NPO optical-loopback design dossier. "Build" means
Vivado batch synthesis/bitstream, and "test" means either a Python/Tcl assertion script or a
real board measurement.

Part: `xcvu065-ffvc1517-2-i` — **Virtex UltraScale, not UltraScale+**. Vivado 2026.1 (GOLD).

## Layout

| Path | Role | Editable? |
|---|---|---|
| `projects/` | 10 vendor/example Vivado projects, kept exactly as delivered | **No** — copy into `work/` to build |
| `work/` | Gitignored scratch: project copies, probes, generated IP. Exception: `work/npo_carrier/*.py` generator scripts are tracked | Yes |
| `docs/` | Source of truth: measured facts, versioned design docs, `board_monitor` reference design | Yes |
| `docs/FMC_NPO_Demo_v0.6/` | Structured design data (CSVs, BOM, power budget, source manifest, validation) | Mostly generated — see below |
| `output/pdf/` | The single shipped six-page design drawing | Generated |
| `outputs/` | Hand-assembled teacher-facing packages and zips (mirrors of `docs/`) | Yes, manually |
| `tmp/pdfs/` | Page PNG renders used for visual QA of the drawing | Generated |
| `archive/`, `logs/` | Gitignored | — |

`projects/` is reference material, not a working tree. Never edit vendor files in place; the
measured corrections recorded in `docs/板卡实测记录.md` exist precisely because some of those
XDC files are wrong for this board.

**Published scope (public repo `Wzzz233/VUProject`).** Only first-party sources are tracked:
`docs/board_monitor/` (reference design: RTL/XDC/Tcl/Python), `work/qsfp_100g_link/`,
`work/qsfp_i2c_diag_r2|r3|r4/`, `work/qsfp_i2c_probe|i2c_slow|wave/`, `work/sim_i2c/`, and
`work/npo_carrier/*.py`. Everything else under `docs/` (board manuals, vendor PDFs, design
dossiers) and `work/` (Vivado projects, generated IP, measurement dumps) is gitignored and
exists only on the owner's machine — a fresh clone has no `docs/FMC_NPO_*`. Vivado `prj/`
project directories are ignored too; rebuild them with the `build.tcl` in each design.

## Commands

Vivado is not on PATH; call the absolute path.

```bat
C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat -mode batch -source build.tcl -log build.log
```

`docs/board_monitor/` is the only self-contained buildable design (it deletes and regenerates
`docs/board_monitor/prj/`):

```bat
C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat -mode batch -source docs\board_monitor\build.tcl
C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat -mode batch -source docs\board_monitor\program.tcl ^
  -tclargs <absolute path to board_monitor.bit>
python docs\board_monitor\capture.py COM12
```

Bitstream lands in `docs/board_monitor/prj/mon.runs/impl_1/*.bit`. `program.tcl` needs a running
`hw_server` at `localhost:3121`.

There is **no test framework, CI, linter, or Makefile**. Verification is:
- assertions inside the Python packaging scripts (they fail loudly on inconsistent data),
- `work/npo_demo_v06/validate_cmac.tcl` / `work/npo_gearbox/*.tcl`, which create IP in a throwaway
  project and dump all `CONFIG.*` read-back values,
- real board measurements written into `docs/板卡实测记录.md`.

## Python / Node toolchain

Python 3.14 with PyMuPDF (`fitz`), `reportlab`, `requests`, `xlrd`, `olefile`, `pyserial`.
`openpyxl` is **not** installed. `work/npo_excel/build.mjs` depends on `@oai/artifact-tool`,
which only exists in the gitignored `work/npo_excel/node_modules` — not reproducible elsewhere.

Several scripts hardcode `E:/VUProject/...` absolute paths (all `work/*.tcl`,
`work/npo_demo_v06/probe_cmac.tcl`, `work/npo_demo_v06/validate_cmac.tcl`, `board_monitor`
program instructions). Moving or renaming the repo breaks them silently.

## Regeneration pipeline (order matters)

`work/npo_demo_v06/` and `work/npo_gearbox/` are the generators; the checked-in `docs/` data is
their output. Each script uses `Path(__file__).resolve().parents[2]` as root, so it can be run
from any cwd.

1. `work/npo_research/extract_sources.py` → `sources.json` + extracted vendor/PPT text.
2. `work/npo_gearbox/validate_clock.tcl` → `site_mapping.txt`, `validated_parameters*.txt`
   (`work/verify_pins.tcl`, `work/fmc_bank.tcl` dump package-pin bank/function).
3. `work/npo_gearbox/summarize_evidence.py` → `work/npo_gearbox/fmc_lane_resources.csv`
   (consumed by the design package).
4. `work/npo_demo_v06/export_pin_tables.py` → overwrites the two `CPX_*Socket针位_逻辑转录.csv`
   files. It asserts the table invariants (200 HS contacts, 72 GND, 64 HTX, 64 HRX, 40 LS
   contacts, per-rail pin counts, A1 = `E14/E15`/`A14/A15`); if a transcription changes, these
   asserts are the guard rail.
5. `work/npo_demo_v06/collect_public_sources.py` → downloads the 23 public PDFs and rewrites
   `public_sources/manifest.csv` with page counts and SHA-256. Network required.
6. `work/npo_demo_v06/build_design_package.py` → regenerates `output/pdf/*.pdf`, the
   `docs/FMC_NPO_Demo_v0.6/` CSVs/README/index, copies validation evidence, and **renders all six
   pages** to `tmp/pdfs/npo_demo_v06/page_*.png` (asserts exactly 6 pages). It raises on table
   overflow, so a text edit that grows a table fails the build instead of silently clipping.
7. `work/npo_demo_v06/package_review.py` → verifies every manifest SHA-256, re-checks CMAC
   read-back (`LANE1..4_GT_LOC = X0Y4..X0Y7`), and rebuilds
   `outputs/FMC_NPO_Demo_v0.6_设计资料包.zip`. This is the integrity gate: run it after touching
   any archived PDF or validation file.

### v0.7 chain (current entry point, no DSP on the board)

v0.7 replaces the on-board Dove100 with a retail 100G-DR1 QSFP28 module that does the
NRZ↔PAM4 gearbox in the optical domain. It reuses v0.6's CPX pin tables **byte for byte** and
does not touch the FMC path.

1. `work/npo_demo_v07/build_design_package.py` → six-page drawing, `docs/FMC_NPO_Demo_v0.7/`
   CSVs + JSON template, page PNGs in `tmp/pdfs/npo_demo_v07/`. Asserts the v0.6 pin tables
   still parse (`A14/A15 = HRX_A1`, `E14/E15 = HTX_A1`), refuses to render tables that overflow
   a page, and refuses to emit a PDF containing a glyph the font cannot draw (`\x00`/U+FFFD).
2. `work/npo_schematic_v07/build_schematic.py` → four-page A3 review schematic
   (`output/schematic/FMC_NPO_Demo_v0.7_原理图.pdf`), PNGs in `tmp/schematics/sch07_page_*.png`.
   It imports the drawing class from `work/npo_schematic/build_schematic.py` by path; changing
   that file's `Sch` API breaks v0.7.
3. `work/npo_demo_v07/package_review_v07.py` → integrity gate. It **cross-checks artefacts
   against each other**, not against literals: socket tables vs the A1 break-out CSV, budget CSVs
   vs recomputed formulas (`20log10(1.5) = 3.5218 dB`, `400/10^(3.2/20) = 276.73 mVppd`, window
   margins summing to 6.02 dB), hop limits vs the OE/DR1 windows, power rows vs their ownership split
   (51.18 W board-only, 56.47 W if shared), BOM vs the 8 A 4.2 V part, JSON default switches,
   the 16 open items in five grades, and both PDFs for missing glyphs and retracted phrasings.
   Only then it rebuilds `outputs/FMC_NPO_Demo_v0.7_设计资料包.zip` with the scripts, the
   `Sch` base class, the Vivado read-back and `monitor.xdc`, plus a SHA-256 manifest.
   Editing any of those CSVs by hand makes the gate fail; that is intentional.

After regenerating, inspect the PNGs — the drawing is the deliverable and is not otherwise
reviewable.

## Encoding gotchas

- `docs/**` Markdown/CSV is UTF-8; CSVs have a **BOM** (`encoding='utf-8-sig'`).
- Vendor RTL and one doc are **GBK, not UTF-8**: `projects/uart_loop/fpga_prj/fpga_prj.srcs/sources_1/new/*.v`,
  `projects/*/uisrc/**`, `docs/关于QSFP测试说明.txt`. The `view`/`grep` tools report these as
  invalid UTF-8 — read them with `python -c "open(p,encoding='gbk').read()"`. Writing UTF-8 into
  them corrupts them. (The `DDR4 XDC.txt` files are plain ASCII, fine either way.)
- On Windows, printing CJK from Python fails with `UnicodeEncodeError` unless you set
  `PYTHONIOENCODING=utf-8`.
- `~`/shell utilities `head`, `sed`, `wc`, `ls` are unavailable in this shell; use the file tools
  or Python.

## Domain conventions you must follow

**Never invent a value.** The dossier's whole value is that unknown parameters are explicitly
`null` and marked unresolved. `docs/FMC_NPO_Demo_v0.6/启动参数模板_禁止直接上电.json` ends with
`run_gate: "All required unknown fields must be closed; null must never be treated as zero delay
or arbitrary IO voltage."` Preserve that discipline: do not fill OE supply sequencing, I2C
voltage/address, DSP pinout, coupling, FEC, or CW input requirements from assumption.

**Status strings are load-bearing.** CSVs carry machine-readable caveats, e.g.
`PACKAGE_MAP_MATCHES_NOT_BOARD_SI_TESTED`, `LOGICAL_PIN_TRANSCRIPTION;MECHANICAL_VIEW_NOT_VERIFIED`,
`FMC_PACKAGE_MAP_VERIFIED;DSP_PIN_AND_COUPLING_TBD`, `NOT_PROVIDED_IN_AVAILABLE_OE_MANUAL`. Invented
or "cleaned up" status text destroys the audit trail; `package_review.py` and the exporters assert
on some of it.

**Doc versioning**: design docs live as `FMC_NPO_*_v0.N.md`, each with a matching
`*_审核意见.md` / `*_审计意见.md` review file. The v0.6 chain is entry point
(`docs/FMC_NPO_FPGA光回环Demo_v0.6.md`) plus focused "核查" documents for electrical, management
pinout, power consistency, optical budget, and ELSFP-boundary topics. Extend the chain; don't
rewrite history.

**Rate convention (2026-11-17 correction)**: "28G" from the supervisor means **28 Gb/s NRZ at the
FPGA**, not PAM4. VU065 GTY is NRZ-only. 1×28G→14 GBaud PAM4 and 2×28G→28 GBaud PAM4 are both
below the OE's 32 GBaud floor; only 4×28G→56 GBaud qualifies. Never describe 28G PAM4 as achieved.

**CMAC lane order is not DP order.** Read-back fixes GT sites X0Y4/X0Y5/X0Y6/X0Y7 for lanes 0–3,
which maps to FMC `DP0, DP3, DP1, DP2`. Any new connection table must follow the read-back, not a
naive lane-index assignment.

**Claims discipline**: IP generation, package-map matches, and vendor excerpts are never
"verified hardware". Deliberate phrasing in the docs distinguishes *generated*, *transcribed*,
*measured*, and *not closed*; match that tone.

## Measured board facts that contradict the vendor docs

Recorded in `docs/板卡实测记录.md`; violating them produces known failures.

- FPGA UART is **COM12** (FT4232H channel B), not the "lower-numbered" port (COM11 is dead).
- Valid UART constraints are `projects/uart_loop/fpga_prj/fpga_prj.srcs/constrs_1/new/uart_top.xdc`
  (TX D25, RX D26, clk J11/H11, `LVCMOS12`). `.../uisrc/04_pin/uart_top.xdc` is an old MiLianKe
  board file whose pins (C8/C9/J10/AH22) collide with DDR4 address lines — do not use it.
- H26 is a 100 MHz TCXO in bank 45 (1.2 V) → `LVCMOS12`. `Y20_TCXO100M_LED` and
  `SMA_test/key_test` say `LVCMOS18`; that is wrong for this board.
- Y8 (F10/E10) measures **0 Hz**. Y5 (AN9/AN10) is 100 MHz, and the IO table has p/n reversed:
  constrain `P=AN10`, `N=AN9`.
- QSFP A/B: with no module inserted, SDA/SCL idle low and an "ACK with all-zero data" is a false
  response. EEPROM reads are only meaningful with a module fitted, and `board_monitor` reads it
  once per configuration — reflash the bit after hot-plugging.
- QSFP A IBERT used `MGTREFCLK0_128`, but the fitted 156.25 MHz clock is on
  `MGTREFCLK1_128` (L33/L34); 125 MHz is not populated.
- Frequency measurement must count in the probed clock domain (`gray_counter.v`); sampling a
  100 MHz clock with a 100 MHz clock aliased to fake values in the first attempt.
- Don't build in OneDrive or CJK paths; use the `E:\VUProject\work` copy.

## Working with the RTL

`docs/board_monitor/` is a four-file Verilog-2001 design with no testbench: `board_monitor.v`
(top: reset/start pulse, gate, frame mux), `gray_counter.v`, `i2c_eeprom_reader.v`, `uart_tx.v`.
Its serial output is a **binary frame**, exactly 533 bytes:

```
A5 5A 4D 31 | u32 H26 | u32 Y8 | u32 Y5 | u8 BTN | u8 FLAGS | u8 IDLE | 256B A0h(A) | 256B A0h(B) | 5A A5
```

big-endian; `FLAGS` = bit0/2 present, bit1/3 NACK; `IDLE` captures pre-I2C SDA/SCL levels.
Frame layout is duplicated in `board_monitor.v`, `capture.py`, and both READMEs — change all of
them together. UART timing constants are fixed to a 100 MHz clock (`BAUD_DIV = 10416` for 9600
8N1 in `projects/uart_loop/.../uart_*_path.v`).

I2C is tri-state (`scl = scl_oe ? 1'b0 : 1'bz`) with internal `PULLTYPE PULLUP`; the four probes
are separate clock domains joined only by `set_clock_groups -asynchronous` in `monitor.xdc`.

## Style notes

- Prose, comments, and commit messages in this repo are Chinese; code and identifiers are English.
- RTL uses `_i`/`_o`/`_n` suffixes and `` `timescale 1ns / 1ps ``, matching the MiLianKe templates.
- Docs favor tables with an explicit "依据/状态" (basis/status) column over prose claims.
- Only commit source, docs, and scripts. `.gitignore` already excludes Vivado runs/caches, bit/dcp,
  logs, and the whole `work/`, `archive/`, `logs/` trees — do not weaken it to track build output.
