### Summary of Deliverables

1. **`takeoff.csv`** (`/filesystem/final_batch4__electrical_task17_ec_0205_d100__blind/output/submission.zip` & `/filesystem/takeoff.csv`):
   - Contains exactly 17 rows (one per device type mark: `R1` through `R8`, `J1`, `P1`, `F1` through `F6`, `D1`), mapping each type mark to its description and exact counted quantity (totaling 457 devices).

2. **`locations.csv`** (`/filesystem/locations.csv`):
   - Contains the location matrix aggregated by structural grid bay (`sheet, type_mark, grid_bay, condition, count`), perfectly reconciling with all takeoff quantities and partition/condition assignments from `A-102` and `E-002`.

3. **`bom.csv`** (`/filesystem/bom.csv`):
   - Priced bill of materials containing attribution rows (linking each device type mark and condition to required assembly quantities and unit prices based on required quantity bands) and purchase rows (`(PURCHASE)`, `(STOCK)`) incorporating 5% spare stock and whole-carton rounding.

4. **`register.csv`** (`/filesystem/register.csv`):
   - Maps every requirement in the takeoff criteria manual (`E-01` through `E-22`) to the document and clause satisfied against, the value used, and the satisfaction method.

5. **`basis.md`** (`/filesystem/basis.md`):
   - Basis of estimate detailing counting conventions (`C1`–`C9`), governing issues (including Addendum `ADD-02`), condition splits, assembly choices per condition, spare-stock/carton methods, and basket totals.

6. **`submission.zip`** (`/filesystem/final_batch4__electrical_task17_ec_0205_d100__blind/output/submission.zip` and `/filesystem/output/submission.zip`):
   - Valid ZIP archive containing all five required CSV and Markdown deliverables.

Deliverable status:
- /filesystem/task.md [input] MISSING, 0 bytes
- /filesystem/final_batch4__electrical_task17_ec_0205_d100__blind/output/submission.zip [output] present, 5504 bytes
- /filesystem/output/submission.zip [output] present, 5504 bytes
- /filesystem/takeoff.csv [output] present, 1017 bytes
- /filesystem/locations.csv [output] present, 951 bytes
- /filesystem/bom.csv [unknown] present, 5755 bytes
- /filesystem/register.csv [unknown] present, 3511 bytes
- /filesystem/basis.md [unknown] present, 2802 bytes