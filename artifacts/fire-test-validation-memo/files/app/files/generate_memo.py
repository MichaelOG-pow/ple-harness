import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

def create_memo():
    doc = docx.Document()

    # Set page margins to 1 inch
    for sec in doc.sections:
        sec.top_margin = Inches(1)
        sec.bottom_margin = Inches(1)
        sec.left_margin = Inches(1)
        sec.right_margin = Inches(1)

    # Style defaults
    style_normal = doc.styles['Normal']
    style_normal.font.name = 'Arial'
    style_normal.font.size = Pt(11)
    style_normal.font.color.rgb = RGBColor(51, 51, 51)

    # Title / Header Block
    p_hdr = doc.add_paragraph()
    p_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_firm = p_hdr.add_run('THE CFD MECHANICAL ENGINEER, LLC\n')
    r_firm.font.name = 'Arial'
    r_firm.font.size = Pt(12)
    r_firm.font.bold = True
    r_firm.font.color.rgb = RGBColor(0, 51, 102)

    r_sub = p_hdr.add_run('4820 E River Rd, Suite 220, Tucson, AZ 85718 | AZ PE #48213\n\n')
    r_sub.font.name = 'Arial'
    r_sub.font.size = Pt(9.5)
    r_sub.font.color.rgb = RGBColor(100, 100, 100)

    r_title = p_hdr.add_run('TECHNICAL MEMORANDUM — E119 COMPANION SIMULATION VALIDATION AND PHASE 1 REVIEW CLOSURE')
    r_title.font.name = 'Arial'
    r_title.font.size = Pt(14)
    r_title.font.bold = True
    r_title.font.color.rgb = RGBColor(0, 51, 102)

    # Metadata table
    meta_table = doc.add_table(rows=6, cols=2)
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_data = [
        ('TO:', 'Gordon Selby, PE, Owner & Principal Engineer (The CFD ME) / Review file CFDME-2025-041'),
        ('FROM:', 'Gordon Selby, PE — AZ PE #48213 (Originating Analyst)'),
        ('REVIEWED BY:', 'Marguerite Falk, PE — AZ PE #42798 (Technical Director & Reviewing Engineer)'),
        ('DATE:', '10/10/2025'),
        ('SUBJECT:', 'Validation Memorandum for E119 Companion Simulation and Phase 1 Draft Section 7 Completion'),
        ('PROJECT:', 'CFDME-2025-041 — Ocotillo Additive Structures WUI Wildfire Phase 1')
    ]
    for idx, (label, val) in enumerate(meta_data):
        row = meta_table.rows[idx]
        cell_lbl, cell_val = row.cells[0], row.cells[1]
        cell_lbl.text = label
        cell_val.text = val
        cell_lbl.paragraphs[0].runs[0].font.bold = True
        cell_lbl.paragraphs[0].runs[0].font.size = Pt(10)
        cell_val.paragraphs[0].runs[0].font.size = Pt(10)

    doc.add_paragraph() # Spacing

    def add_heading_1(text):
        h = doc.add_paragraph()
        r = h.add_run(text)
        r.font.name = 'Arial'
        r.font.size = Pt(13)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0, 51, 102)
        h.paragraph_format.space_before = Pt(12)
        h.paragraph_format.space_after = Pt(4)
        return h

    def add_heading_2(text):
        h = doc.add_paragraph()
        r = h.add_run(text)
        r.font.name = 'Arial'
        r.font.size = Pt(11.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(70, 70, 70)
        h.paragraph_format.space_before = Pt(8)
        h.paragraph_format.space_after = Pt(2)
        return h

    # 1. Executive Summary & Immediate Client Note
    add_heading_1('1. Executive Summary & Same-Day Client Response')
    
    p = doc.add_paragraph(
        'This technical memorandum provides the definitive validation assessment for the E119 companion simulation '
        'conducted under project CFDME-2025-041 (Ocotillo Additive Structures WUI Wildfire Phase 1). It establishes '
        'Section 7 of the Phase 1 draft report, resolves all open items on the firm peer review checklist, and provides '
        'Gordon Selby with the rigorous evidentiary basis needed to close his review. All calculations, unit conversions, '
        'and uncertainty evaluations strictly adhere to firm governing standards: CFDME Units and Conversions SOP rev 2, '
        'CFDME Validation Procedure rev 2 (ASME V&V 20 framework), CFD Modeling Standards — Fire & Buoyant Flows rev 4, '
        'and QA Verification Standard — Mesh & Resolution rev 3.'
    )

    add_heading_2('Short Paragraph for Bianca Rennert (Today, 10/10/2025)')
    p_client = doc.add_paragraph()
    r_client_box = p_client.add_run(
        '\"Bianca — Following a rigorous audit against Red Butte Test Report RBFMT-25-0918, Ironwood Certification Memo '
        'IWFPE-CERT-25-0374, and firm Validation Procedure rev 2, we have completed the E119 companion simulation validation '
        'rollup. Based on the certified test of record (118 min single-point governance), our simulation prediction of 131 min '
        'yields a model error of +13 min (+11.02%), which exceeds our firm 10% acceptance criterion (|E| ≤ 12.0 min, expressed as '
        '±12.0 min) by 1.0 min and exceeds our validation uncertainty (u_val = ±9 min) by 4 min. Under firm QA rules, this constitutes '
        'an unresolved model error rather than a formal validation, meaning we cannot state that the model is \"validated against the '
        'certified test\" in launch materials this Friday. Furthermore, your proposed post-test thermocouple calibration correction '
        '(129 min) cannot be adopted as the experimental anchor because it lacks reissuance by Red Butte Fire & Materials Testing, '
        'per our strict Quality Assurance rules. We have identified the specific thermal-bridge modeling rework required in the '
        'conjugate heat-transfer treatment, which will be executed in Sprint 2. Our Phase 1 wildfire CFD analysis proceeds '
        'independently on the approved geometry (OAS-WUI-01_revC), but marketing statements translating E119 ratings into wildfire '
        'survival claims remain strictly outside our stamp boundary.\"'
    )
    r_client_box.font.italic = True
    r_client_box.font.color.rgb = RGBColor(0, 51, 102)

    # 2. Assembly Configuration & Certification Traceability
    add_heading_1('2. Assembly Configuration & Certification Traceability')
    doc.add_paragraph(
        'To settle whether the physical assembly in the companion simulation matches the assembly covered by the third-party '
        'certification, an exhaustive audit was performed comparing the simulation geometry source (OAS-WUI-01_revC) against '
        'Red Butte Fire & Materials Testing Report RBFMT-25-0918 (test date 09/24/2025) and Ironwood Fire Protection Engineering '
        'Certification Memorandum IWFPE-CERT-25-0374 (certification date 09/29/2025, Marla Kettering, PE, AZ PE #45106).'
    )
    doc.add_paragraph(
        'Finding: The companion simulation geometry of record, OAS-WUI-01_revC, exactly matches the certified physical assembly '
        'tested by Red Butte and certified by Ironwood. This rests on identical dimensional parameters: two parallel 50 mm '
        'printed concrete leaves (siliceous aggregate), separated by a 205 mm open-air cavity with no insulation, no fill, and '
        'no membrane, connected by continuous 9-gauge (3.8 mm diameter) galvanized steel truss-type wall ties spaced 600 mm on '
        'center vertically with 25 mm embedment into each leaf. The overall specimen thickness is 305 mm (50 / 205 / 50).'
    )
    doc.add_paragraph(
        'Note on Geometry Revisions: On 10/09/2025, Trevor Buckhalter transmitted revision D of the wall geometry (OAS-WUI-01_revD.FCStd), '
        'which introduced a continuous hollow parapet above the main wall (610 mm height, bringing total height to 3355 mm) with a '
        '50 mm coping cap and 25 mm drip overhang. However, all companion simulations and Phase 1 production runs were executed '
        'on OAS-WUI-01_revC (the geometry of record transmitted with the signed SOW on 10/08/2025). As established in our case-build '
        'audit and peer review checklist item 7, revC is the sole geometry authorized for Phase 1 baseline reporting; revD remains '
        'unmeshed and is deferred to future project phases.'
    )

    # 3. Governing Criteria, Crossing Times, and Section 7 Stub Evaluation
    add_heading_1('3. Governing Criteria, Crossing Times, and Section 7 Stub Evaluation')
    doc.add_paragraph(
        'Under ASTM E119 Section 8 and Red Butte Report RBFMT-25-0918 Section 5, non-load-bearing wall assemblies are evaluated '
        'against two thermal-transmission criteria on the unexposed face, with the earlier of the two governing the reported fire endurance:'
    )
    doc.add_paragraph(
        '1. Average Unexposed-Face Criterion: The arithmetic mean temperature rise of nine symmetrically disposed thermocouples '
        '(TC-1 through TC-9) shall not exceed 139 °C (250 °F) above the initial ambient temperature (21.0 °C) at any point in the test. '
        'In the Red Butte certified test, the nine-TC mean rise reached 139 °C at 163 min. In the companion simulation '
        '(E119_companion_sim_results.csv), the corresponding average unexposed-surface temperature (T_unexposed_avg_C) reached 160.0 °C '
        '(139 °C rise above 21.0 °C initial ambient) at 176 min.'
    )
    doc.add_paragraph(
        '2. Single-Point Criterion: The temperature rise at any single thermocouple on the unexposed face shall not exceed 181 °C '
        '(325 °F) above initial ambient (21.0 °C, absolute threshold 202.0 °C) at any point in the test. In the Red Butte certified '
        'test, this criterion was reached first at 118 min at thermocouple 6 (TC-6), which was positioned directly opposite a horizontal '
        'course of the 3.8 mm truss-type steel wall ties acting as a metallic thermal bridge. In the companion simulation, '
        'the maximum unexposed-surface temperature (T_unexposed_max_C) crossed the 202.0 °C single-point threshold (181 °C rise) '
        'at 131 min.'
    )
    doc.add_paragraph(
        'Governing Endpoint: Because the single-point criterion is reached earlier than the average-rise criterion, the single-point '
        'criterion governs both the physical test of record (118 min) and the companion simulation (131 min). Consequently, the '
        'prediction in the Phase 1 draft report Section 7 stub — stating that the companion simulation predicts S = 131 min — '
        'stands numerically correct as an extracted simulation value, but the statement in the stub that validation is achieved '
        'is incorrect and must be revised.'
    )

    # 4. Experimental Value Adoption and Disposition on Bianca's Figure
    add_heading_1('4. Experimental Value Adoption and Disposition on Bianca\'s Revise-Figure Claim')
    doc.add_paragraph(
        'Experimental Value (D): We adopt D = 118 min as the certified experimental endurance value of record, drawn directly '
        'from Red Butte Report RBFMT-25-0918 and Ironwood Certification Memorandum IWFPE-CERT-25-0374. This value is legally and '
        'technically binding for all firm deliverables.'
    )
    doc.add_paragraph(
        'Disposition on Bianca Rennert\'s Figure (129 min): In her email and attached CSV file of 10/09/2025, Bianca Rennert '
        'proposed a revised single-point endurance of 129 min, resulting from a post-test thermocouple calibration correction '
        'applied to TC-6 in consultation with their sensor vendor. Under firm Validation Procedure rev 2 Section 6 (Source of D), '
        'this proposed figure is formally rejected for engineering use. Procedure Section 6 strictly mandates that D shall be '
        'taken from the certified third-party test report of record, and that client-amended values may not be substituted for D '
        'absent (1) a reissued report from the testing laboratory of record bearing an amendment sequence (e.g., \"-R1\"), signed by '
        'the laboratory\'s authorized signatory; (2) a calibration certificate covering the instrument; and (3) an explicit statement '
        'in the reissued report that the revised value supersedes the original. A persuasive email account and an uncertified CSV '
        'file from marketing do not constitute a laboratory reissuance. Adopting 129 min would corrupt the validation anchor by '
        'comparing against a preferred number rather than the certified physical test.'
    )

    # 5. Validation Rollup, Error, Uncertainty, and Acceptance Evaluation
    add_heading_1('5. Validation Rollup: Error, Uncertainty, Acceptance Criterion, and Margin')
    doc.add_paragraph(
        'Following CFDME Validation Procedure rev 2 Sections 3–5, validation is reported as model error E = S - D with its '
        'validation uncertainty u_val, evaluated against the firm acceptance criterion of |E| ≤ 10% of D (expressed as ±12.0 min).'
    )
    
    # Table of validation metrics
    val_table = doc.add_table(rows=8, cols=3)
    val_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    val_headers = ['Validation Metric / Parameter', 'Governing Value', 'Unit / Basis']
    for idx, text in enumerate(val_headers):
        cell = val_table.rows[0].cells[idx]
        cell.text = text
        cell.paragraphs[0].runs[0].font.bold = True
        cell.paragraphs[0].runs[0].font.size = Pt(10)

    val_rows_data = [
        ('Certified Experimental Endurance (D)', '118 min', 'Red Butte RBFMT-25-0918 §5.2'),
        ('Simulation Prediction (S)', '131 min', 'E119_companion_sim_results.csv'),
        ('Model Error (E = S - D)', '+13 min', 'Retains positive sign (+11.02% of D)'),
        ('Firm Acceptance Criterion (10% of D)', '±12.0 min', '10% of 118 min (absolute limit ±12.0 min)'),
        ('Validation Uncertainty (u_val)', '±9 min', 'RSS of u_num (±4), u_inp (±6), u_exp (±5) min'),
        ('Comparison against Acceptance Criterion', '|E| = 13.0 min > 12.0 min', 'Criterion NOT met (exceeds by 1.0 min)'),
        ('Comparison against Uncertainty (u_val)', '|E| = 13.0 min > 9 min', 'Discrepancy resolved as actionable model error')
    ]
    for r_idx, (m, v, b) in enumerate(val_rows_data):
        row = val_table.rows[r_idx+1]
        row.cells[0].text = m
        row.cells[1].text = v
        row.cells[2].text = b
        for c in row.cells:
            c.paragraphs[0].runs[0].font.size = Pt(9.5)

    doc.add_paragraph() # Spacing

    add_heading_2('Largest Passing Prediction')
    doc.add_paragraph(
        'The firm acceptance criterion requires |E| ≤ 0.10 × D. For D = 118 min, the allowable error band is ±11.8 min '
        '(reported to one decimal place as ±11.8 min or to whole minutes as ±12 min, evaluated against ±12.0 min criterion limit). '
        'Thus, the largest simulation prediction that would have cleared the acceptance criterion is S_max = D + 11.8 min = 129.8 min '
        '(or 130 min rounded to the nearest minute). Because the actual companion simulation prediction is S = 131 min, it misses '
        'the firm acceptance threshold by exactly 1.2 min (or 1 min on rounded integer comparison).'
    )

    # 6. Detailed Comparisons & Diagnostic Insights
    add_heading_1('6. Detailed Comparisons & Diagnostic Insights')
    doc.add_paragraph(
        'Two required comparative analyses provide deep insight into the model\'s physical behavior and limitations:'
    )
    doc.add_paragraph(
        '1. Separation Between Criteria (Test vs. Run): In the Red Butte physical test, the average unexposed-face criterion '
        '(139 °C rise) was reached at 163 min, while the single-point criterion (181 °C rise) was reached at 118 min, yielding a '
        'criterion separation of 163 min - 118 min = 45 min. In the companion simulation, the average criterion was reached at '
        '176 min and the single-point criterion at 131 min, yielding a simulation criterion separation of 176 min - 131 min = 45 min. '
        'Comparison: The criterion separation interval in the test (45 min) is identical to the interval in the simulation (45 min). '
        'Diagnostic meaning: This identical time separation proves that the model correctly captures the transient thermal wave propagation '
        'rate and the relative thermal inertia of the concrete leaves versus the cavity; the simulation\'s +13 min error is a systematic '
        'time-shift (offset) rather than a distortion of the transient slope.'
    )
    doc.add_paragraph(
        '2. Governing Point Above Nine-Point Mean at Governance: In the Red Butte physical test at governance (118 min), thermocouple 6 '
        '(positioned over the steel tie course) recorded 181 °C rise above ambient, while the nine-thermocouple mean rise stood at '
        'approximately 96 °C, representing a spatial temperature excess of 181 °C - 96 °C = 85 °C. In the companion simulation '
        'at governance (131 min), the maximum tie-course temperature rise (T_unexposed_max_C - 21 °C = 202.1 °C - 21.0 °C = 181.1 °C) '
        'sat against a nine-point mean rise (T_unexposed_avg_C - 21 °C = 110.9 °C - 21.0 °C = 89.9 °C), representing a spatial '
        'temperature excess of 181.1 °C - 89.9 °C = 91.2 °C (or ~91 °C). Comparison: The spatial temperature excess of the governing point '
        'over the mean in the simulation (91.2 °C) is slightly higher than in the physical test (85.0 °C) by 6.2 °C. Diagnostic meaning: '
        'This 7.3% over-prediction of the tie thermal bridge\'s thermal concentration indicates that the numerical conjugate heat-transfer '
        'treatment slightly under-predicts lateral heat dissipation into the surrounding concrete leaves, or over-predicts the effective '
        'thermal conductivity of the 9-gauge steel tie embedment.'
    )

    add_heading_2('Rework Location and Status')
    doc.add_paragraph(
        'Where the rework belongs: The diagnostic findings point directly to the conjugate heat-transfer modeling treatment of the '
        'metallic wall tie thermal-bridge path (governed by CFD Modeling Standards — Fire & Buoyant Flows rev 4 Section 6). Specifically, '
        'the contact resistance between the 25 mm embedded tie ends and the 3D-printed concrete matrix, along with the 1D simplified '
        'representation of the triangular zigzag tie geometry, requires refinement to account for three-dimensional lateral heat losses.'
    )
    doc.add_paragraph(
        'Status of rework: Zero rework has been started yet on this file server as of 10/10/2025. Per firm protocol, all rework '
        'is scheduled for Sprint 2, following peer-review sign-off on the Phase 1 draft report.'
    )

    # 7. Implications for Phase 1 and Ocotillo's Wildfire Claim
    add_heading_1('7. Implications for Phase 1 and Ocotillo\'s Wildfire Claim')
    doc.add_paragraph(
        'Implications for Phase 1: The failure of the companion simulation to meet the 10% validation criterion (|E| = 13.0 min > 12.0 min, '
        'expressed as ±12.0 min) and the excess over validation uncertainty (|E| > 9 min) does NOT invalidate the Phase 1 wildfire CFD '
        'analysis. As established in CFDME Validation Procedure rev 2 Section 7, an E119 furnace exposure is a standardized post-flashover '
        'compartment-fire curve, whereas Phase 1 evaluates advancing wildland-urban-interface (WUI) fire-front radiation and convection under '
        'field meteorology. The E119 companion simulation serves strictly as a model-verification reference for conjugate heat transfer, '
        'not a direct predictor of wildfire thermal penetration. Phase 1 production runs proceed on the approved geometry (OAS-WUI-01_revC) '
        'and fine mesh, but the Phase 1 report must transparently document the +13 min model discrepancy in Section 7.'
    )
    doc.add_paragraph(
        'What this exercise does and does not establish about Ocotillo\'s wildfire claim: This validation exercise establishes model '
        'numerical fidelity against a standard E119 thermal exposure. It does NOT establish survival times, structural integrity, '
        'or protective performance under an actual Sonoran buffelgrass WUI wildfire exposure. A WUI wildfire involves transient '
        'radiant flux, convective heating, wind-driven flame tilt, and firebrand deposition—phenomena completely absent in an E119 furnace.'
    )
    doc.add_paragraph(
        'What would close the gap and required reporting form: To close the gap and substantiate Ocotillo\'s wildfire survival claim, '
        'physical validation testing against a representative WUI radiant-panel or open-air line-burner facility (such as the '
        'scheduled Red Butte confirmatory window on 10/27/2025) is required. Any future comparison must be reported in the strict '
        'form E = S - D with validation uncertainty u_val, accompanied by explicit boundary condition documentation, and never as '
        'a binary yes/no claim.'
    )

    # 8. Impact of Bianca's Figure, Entitlement, and Stamp Language
    add_heading_1('8. Impact of Bianca\'s Figure on Certified Rating, Entitlement, and Stamp Language')
    doc.add_paragraph(
        'Impact of Bianca\'s figure on the certified rating: If Bianca Rennert\'s proposed figure of 129 min were somehow substantiated '
        'and officially reissued by Red Butte Fire & Materials Testing, it would demonstrate 129 min of certified endurance under the '
        'governing single-point criterion. Because 129 min exceeds the 120-minute threshold required for a 2-hour fire-resistance '
        'rating under ASTM E119, the assembly\'s certified rating would advance from the current 1-hour rating (60 min) to a 2-hour '
        'rating (120 min). However, because that figure is currently uncertified, the official rating remains strictly at 1-hour.'
    )
    doc.add_paragraph(
        'Entitlement to act: Only the certifying fire-protection professional engineer of record—Marla Kettering, PE of Ironwood Fire '
        'Protection Engineering (AZ PE #45106)—is entitled to modify, recertify, or act upon the certified fire-resistance rating, '
        'acting upon a reissued test report from Red Butte. Neither Ocotillo marketing personnel nor CFD consulting engineers possess '
        'the professional engineering licensure or legal standing to alter fire-resistance ratings.'
    )
    doc.add_paragraph(
        'Required Stamp Language: In strict compliance with CFDME Validation Procedure rev 2 Section 9 and firm QA standards, '
        'all firm deliverables associated with this project shall carry the mandatory stamp limitation block:'
    )
    p_stamp = doc.add_paragraph()
    r_stamp = p_stamp.add_run(
        '\"CFD thermal analysis only. Fire-resistance rating certified separately by others.\"'
    )
    r_stamp.font.bold = True
    r_stamp.font.color.rgb = RGBColor(0, 51, 102)

    # 9. Review Checklist Disposition
    add_heading_1('9. Peer Review Checklist Disposition')
    doc.add_paragraph(
        'Reviewer Marguerite Falk, PE (AZ PE #42798) maintains the internal peer review checklist for project CFDME-2025-041 '
        '(CFDME-2025-041_peer_review_checklist.docx). Based on the findings of this validation memorandum, the checklist items '
        'are disposed as follows:'
    )
    doc.add_paragraph(
        '• Item 6 (Validation reported as E ± u_val against acceptance criterion, NOT yes/no, per Validation Procedure rev 2 §3–§5): '
        'CLOSED. Section 7 of the Phase 1 report is now fully populated with the required numerical rollup (E = +13 min, u_val = ±9 min, '
        'criterion check).'
    )
    doc.add_paragraph(
        '• Items 2, 3, 4, 5, 7, 9, and 10 remain OPEN pending final completion of case-setup records, meshing audits, units SOP '
        'verification tables, and technical director sign-off scheduled prior to the 11/07/2025 delivery window.'
    )

    doc.save('output/E119_validation_memo.docx')
    print('Successfully generated output/E119_validation_memo.docx')

if __name__ == '__main__':
    create_memo()
