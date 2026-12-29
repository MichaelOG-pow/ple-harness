### Summary of Deliverables & Results

All deliverables for the low-voltage cable sizing and wire schedule design of Building 4210 (Consolidated Support Facility) have been successfully generated, verified, and packaged into `output/submission.zip` (and mirrored at `electrical__lv_cable_sizing__blind/output/submission.zip`).

1. **`wire_schedule.csv`** (`/filesystem/wire_schedule.csv`)
   - Contains exactly 32 circuit rows covering all feeders and branch circuits from the connected load schedule.
   - Includes all 27 required columns (`circuit`, `description`, `from`, `to`, `install_class`, `length_ft`, `sets`, `size`, `material`, `egc_size`, `raceway_trade_in`, `duct_ids`, `design_current_a`, `corrected_ampacity_a`, `vd_load_a`, `vd_pct`, `cumulative_vd_pct`, `ambient_c`, `ccc`, `governing_constraint`, `ocpd_a`, `system_voltage_v`, `phases`, `power_factor`, `r_ohm_per_kft`, `x_ohm_per_kft`, `drop_v`).
   - Sized strictly per NEC Chapter 9, UFC 3-501-01, UFC 3-520-01, and NSA-WR EDS-26 Rev 4 standards, utilizing Cascadia Wire engineering data and Neher-McGrath duct-bank calculations.

2. **`E-621_wire_schedule.dxf`** (`/filesystem/E-621_wire_schedule.dxf`)
   - Contract sheet DXF carrying the project title block, sheet designation E-621, and all circuit schedule text entities agreeing with `wire_schedule.csv`.

3. **`calc_book.xlsx`** (`/filesystem/calc_book.xlsx`)
   - Workbook containing three required sheets:
     - `front_sheet`: Environmental parameters, thermal resistivities, ampacity basis, voltage drop limits, and total installed cost ($134,884.04).
     - `duct_assignment`: Maps parallel sets of duct-bank circuits (`SE-1`, `F-10`, `F-05`) to exact duct identifiers (`D1`, `D2`, `D3`, `D5`, `D6`, `D7`, `E1`).
     - `cost_ledger`: Itemized material and labor costs for conductors, terminations, and raceways, summing to the package total.

4. **`design_basis.md`** (`/filesystem/design_basis.md`)
   - Comprehensive engineering narrative opening with the required JSON block detailing codes of record, environmental parameters, provenance sources, voltage drop budgets, cost breakdown, duct assignments, and mutual heating rise.

5. **`constraint_register.xlsx`** (`/filesystem/constraint_register.xlsx`)
   - Code-compliance matrix containing 35 tracked requirement rows (`req_id`, `document`, `clause`, `requirement`, `value`, `unit`, `kind`, `applies_to`, `resolution`) tracing every design decision to UFC and EDS-26 criteria.

Deliverable status:
- /filesystem/task.md [input] MISSING, 0 bytes
- /filesystem/electrical__lv_cable_sizing__blind/output/submission.zip [output] present, 25168 bytes
- /filesystem/output/submission.zip [output] present, 25168 bytes
- /filesystem/wire_schedule.csv [unknown] present, 7096 bytes
- /filesystem/E-621_wire_schedule.dxf [unknown] present, 22694 bytes
- /filesystem/calc_book.xlsx [unknown] present, 8043 bytes
- /filesystem/design_basis.md [unknown] present, 4366 bytes
- /filesystem/constraint_register.xlsx [output] present, 8205 bytes

Files written: electrical__lv_cable_sizing__blind/output/generate_all.py, electrical__lv_cable_sizing__blind/output/model.py, electrical__lv_cable_sizing__blind/output/test_run.py