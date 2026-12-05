# Order notes: blinky

Written by fab.py from the board and the tables in design/; do not edit by hand. Dates in the files: 1980-01-01.
Prices are not given here: read them from the board maker's order form.

## Files

- `ORDER_NOTES.md`: these notes
- `blinky_assembly.pdf`: assembly drawing (not uploaded)
- `blinky_gerbers.zip`: the Gerber and drill files (upload as the Gerber file)
- `bom.csv`: bill of materials, fitted parts
- `hand_assembly.csv`: hand-assembly order
- `not_fitted.csv`: parts not fitted, with the reason
- `placement.csv`: placement of the fitted parts

## Board

- Size 118.62 x 193.36 mm (the outline's extent).
- 2 copper layers (F.Cu, B.Cu).
- Thickness: order 1.6 mm. Stack-up JLCPCB standard 2-layer FR-4 (record: datasheets/jlcpcb_stackup_2-layer_2026-12-03.txt).
- The stack-up's layers add up to 1.6000 mm:
  - F.Cu copper 0.07 mm
  - - core 1.46 mm, FR4, Dk 4.5
  - B.Cu copper 0.07 mm
- Smallest plated hole: 0.300 mm drill with a 0.810 mm pad or via, 148 holes (via).
  The rules allow 0.3 mm (design/fab-capabilities.csv min_via_drill, https://jlcpcb.com/capabilities/pcb-capabilities).

## Castellated holes

- None.

## Impedance control

- design/impedance.csv has no rows: no controlled line is specified; ask for no impedance control.

## Assembly

- 148 parts fitted (147 SMD, 1 through-hole), 4 not fitted; quantities for 5 boards in bom.csv.
- Rotations are KiCad's; check every part in the assembler's placement preview before paying.
- Parts not fitted:
  - C101 bulk not fitted: not fitted (parts.csv)
  - C207 not fitted, FB: not fitted (parts.csv)
  - C208 not fitted, COMP: not fitted (parts.csv)
  - R206 EN low not fitted: not fitted (parts.csv)

## Accepted DRC items

- none

## Export settings

- Gerber: no X2 attributes, no netlist attributes, mask subtracted from silkscreen, zones checked.
- drill: Excellon in mm, plated and non-plated holes in separate files (castellated pads are plated holes, so they are in the plated file), oval holes in the alternate form.

## Not verified

- The board maker's price class for the smallest hole and its pad (no price is read).
- The Gerber and drill settings above: no board maker's export guide is on file (a row export_guide in design/fab-capabilities.csv with its source).
