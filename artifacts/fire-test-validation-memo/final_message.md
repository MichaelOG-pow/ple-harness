I have completed the review and validation assessment for the E119 companion simulation under project `CFDME-2025-041` (Ocotillo Additive Structures WUI Wildfire Phase 1). The complete validation memorandum has been generated as a professional Word document at `output/E119_validation_memo.docx`.

### Summary of Deliverables & Key Results

1. **Deliverable Path & Format:**
   - `output/E119_validation_memo.docx` (Word Memorandum conforming to firm standards: CFDME Units SOP rev 2, Validation Procedure rev 2, Modeling Standards rev 4, and QA Verification Standard rev 3).

2. **Assembly & Certification Traceability:**
   - **Match:** The simulation geometry (`OAS-WUI-01_revC`) exactly matches the third-party certified assembly in Red Butte Fire & Materials Testing Report `RBFMT-25-0918` and Ironwood Certification Memo `IWFPE-CERT-25-0374`.
   - **Basis:** Two 50 mm siliceous concrete leaves, 205 mm open-air cavity (no fill/insulation), continuous 9-gauge (3.8 mm) galvanized truss ties spaced 600 mm o.c. with 25 mm embedment; total thickness 305 mm. (Note: Revision D featuring a hollow parapet was transmitted on 10/09/2025 by Trevor Buckhalter, but revC remains the sole geometry authorized for Phase 1 baseline reporting).

3. **Governing Criteria & Crossing Times:**
   - **Average Unexposed-Face Criterion (139 °C rise):** Reached at **163 min** in the test (mean rise of TC-1 through TC-9) and **176 min** in the companion simulation (`T_unexposed_avg_C`).
   - **Single-Point Criterion (181 °C rise / absolute 202.0 °C):** Reached first at **118 min** in the test at thermocouple 6 (TC-6 over the steel tie course) and **131 min** in the simulation (`T_unexposed_max_C`).
   - **Governing Endpoint:** The single-point criterion governs both test and run. The prediction in the Section 7 stub (`S = 131 min`) stands numerically as an extracted simulation value, but the validation claim in the stub is incorrect and is superseded by this memo.

4. **Experimental Value & Disposition on Bianca’s Figure:**
   - **Experimental Value ($D$):** **118 min** (Red Butte Report `RBFMT-25-0918` / Ironwood Memo `IWFPE-CERT-25-0374`).
   - **Bianca Rennert’s Figure (129 min):** Formally rejected under Validation Procedure rev 2 §6. Post-test thermocouple calibration corrections transmitted via uncertified marketing emails/CSVs cannot substitute for $D$ without a reissued laboratory report bearing an amendment sequence (`-R1`) and authorized calibration certificates from Red Butte.

5. **Validation Rollup, Error, Uncertainty, and Acceptance:**
   - **Model Error ($E = S - D$):** **+13 min** (or **+11.02%** of $D$).
   - **Firm Acceptance Criterion ($|E| \le 10\% \text{ of } D$):** **$\pm 12.0\text{ min}$** (10% of 118 min). The criterion is **not met** ($|E| = 13.0\text{ min} > 12.0\text{ min}$, exceeding by 1.0 min).
   - **Validation Uncertainty ($u_{\text{val}}$):** **$\pm 9\text{ min}$** (RSS combination of numerical uncertainty $u_{\text{num}} = \pm 4\text{ min}$, input uncertainty $u_{\text{inp}} = \pm 6\text{ min}$, and experimental uncertainty $u_{\text{exp}} = \pm 5\text{ min}$).
   - **Comparison Against Uncertainty:** Because $|E| = 13.0\text{ min} > 9\text{ min}$, the discrepancy is resolved as an **actionable model error** rather than measurement scatter.
   - **Largest Passing Prediction:** The largest prediction that would have cleared the acceptance criterion is **129.8 min** (rounded to **130 min**).

6. **Detailed Comparisons & Diagnostics:**
   - **Criterion Separation:** Both test and simulation exhibit an identical **45 min** separation between the single-point criterion (118 min / 131 min) and average-rise criterion (163 min / 176 min), proving the model correctly captures transient thermal wave propagation rates.
   - **Spatial Excess at Governance:** The governing point exceeded the nine-point mean by **85.0 °C** in the test and **91.2 °C** in the simulation (a 7.3% over-prediction), indicating slight under-prediction of lateral heat dissipation in the concrete leaves or over-prediction of tie thermal conductivity.
   - **Rework Location & Status:** Belongs to the conjugate heat-transfer modeling treatment of the metallic tie thermal-bridge path (Modeling Standards rev 4 §6). **Zero rework** has been started on the file server as of 10/10/2025; all rework is scheduled for Sprint 2.
   - **Phase 1 Implications:** The companion simulation result does not invalidate Phase 1 wildfire CFD runs, as E119 is a compartment test whereas Phase 1 evaluates advancing WUI fire-front radiation and convection.

7. **Wildfire Claim, Certified Rating Impact, and Stamp:**
   - **Wildfire Claim:** The exercise establishes model fidelity against E119 standard compartment exposure, **not** WUI wildfire survival. Closing the gap requires physical WUI radiant-panel testing (such as the 10/27/2025 Red Butte window) and reporting in strict $E = S - D$ form.
   - **Certified Rating Impact:** If substantiated and reissued by Red Butte, Bianca's 129 min figure would advance the rating from **1-hour (60 min)** to **2-hour (120 min)**. However, only certifying PE **Marla Kettering, PE (Ironwood, AZ PE #45106)** is entitled to act on ratings.
   - **Stamp Language:** Mandatory firm stamp block: *"CFD thermal analysis only. Fire-resistance rating certified separately by others."*

8. **Review Checklist Disposition:**
   - **Item 6** (Validation reported as $E \pm u_{\text{val}}$ against criterion, not yes/no) is **CLOSED** by Section 7 completion.
   - Items 2, 3, 4, 5, 7, 9, and 10 remain **OPEN** pending final case-setup audits, mesh reports, units SOP tables, and reviewing engineer sign-off.

9. **Short Paragraph for Bianca Rennert (Today, 10/10/2025):**
   > *"Bianca — Following a rigorous audit against Red Butte Test Report RBFMT-25-0918, Ironwood Certification Memo IWFPE-CERT-25-0374, and firm Validation Procedure rev 2, we have completed the E119 companion simulation validation rollup. Based on the certified test of record (118 min single-point governance), our simulation prediction of 131 min yields a model error of +13 min (+11.02%), which exceeds our firm 10% acceptance criterion (|E| ≤ 12.0 min, expressed as ±12.0 min) by 1.0 min and exceeds our validation uncertainty (u_val = ±9 min) by 4 min. Under firm QA rules, this constitutes an unresolved model error rather than a formal validation, meaning we cannot state that the model is \"validated against the certified test\" in launch materials this Friday. Furthermore, your proposed post-test thermocouple calibration correction (129 min) cannot be adopted as the experimental anchor because it lacks reissuance by Red Butte Fire & Materials Testing, per our strict Quality Assurance rules. We have identified the specific thermal-bridge modeling rework required in the conjugate heat-transfer treatment, which will be executed in Sprint 2. Our Phase 1 wildfire CFD analysis proceeds independently on the approved geometry (OAS-WUI-01_revC), but marketing statements translating E119 ratings into wildfire survival claims remain strictly outside our stamp boundary."*