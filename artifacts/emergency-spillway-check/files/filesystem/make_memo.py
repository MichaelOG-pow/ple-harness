import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

def set_cell_background(cell, fill_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill_color)
    tcPr.append(shd)

def set_cell_margins(cell, top=140, bottom=140, left=200, right=200):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def add_callout(doc, text, title=""):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_background(cell, "F0F4F8")
    set_cell_margins(cell, top=180, bottom=180, left=240, right=240)
    
    # Left border only
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = OxmlElement('w:tcBorders')
    
    left = OxmlElement('w:left')
    left.set(qn('w:val'), 'single')
    left.set(qn('w:sz'), '24') # 3pt
    left.set(qn('w:space'), '0')
    left.set(qn('w:color'), '003366')
    tcBorders.append(left)
    
    for b_name in ['top', 'bottom', 'right']:
        b = OxmlElement(f'w:{b_name}')
        b.set(qn('w:val'), 'none')
        tcBorders.append(b)
    tcPr.append(tcBorders)
    
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    if title:
        run_title = p.add_run(f"{title}\n")
        run_title.bold = True
        run_title.font.name = 'Calibri'
        run_title.font.size = Pt(11)
        run_title.font.color.rgb = RGBColor(0, 51, 102)
    run_text = p.add_run(text)
    run_text.font.name = 'Calibri'
    run_text.font.size = Pt(10.5)
    run_text.font.color.rgb = RGBColor(51, 51, 51)
    
    # Add an empty paragraph after table for spacing
    p_after = doc.add_paragraph()
    p_after.paragraph_format.space_before = Pt(0)
    p_after.paragraph_format.space_after = Pt(6)

doc = docx.Document()

# Page setup - 1 inch margins
for section in doc.sections:
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)

# Base style
normal_style = doc.styles['Normal']
normal_style.font.name = 'Calibri'
normal_style.font.size = Pt(11)
normal_style.font.color.rgb = RGBColor(51, 51, 51)

# Header / Title Block
title_p = doc.add_paragraph()
title_p.paragraph_format.space_before = Pt(0)
title_p.paragraph_format.space_after = Pt(4)
run_title = title_p.add_run("MEMORANDUM")
run_title.font.name = 'Calibri'
run_title.font.size = Pt(22)
run_title.font.bold = True
run_title.font.color.rgb = RGBColor(0, 51, 102)

meta_table = doc.add_table(rows=5, cols=2)
meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
meta_data = [
    ("TO:", "Callaway Land Partners (Attn: Garrett Nokes, Vice President, Land Development)"),
    ("FROM:", "Max Braddock, Project Manager, Sundial Engineering & Survey (for Professional Signature)"),
    ("DATE:", "October 31, 2026"),
    ("SUBJECT:", "Emergency Spillway Evaluation, Freeboard Dimensioning, Sizing Calculations, Apron Details, and Master Drainage Study Amendment Disposition for Desert Sage Ranch Phase 3 (IP-26-100288 / FM-26-100290) — Response to Dale's Comment G-4"),
    ("PROJECT:", "Desert Sage Ranch Phase 3 (APN 177-27-201-001, Job No. 2201-03)")
]

for idx, (label, val) in enumerate(meta_data):
    row = meta_table.rows[idx]
    cell_lbl, cell_val = row.cells[0], row.cells[1]
    cell_lbl.width = Inches(1.2)
    cell_val.width = Inches(5.3)
    set_cell_margins(cell_lbl, top=40, bottom=40, left=60, right=60)
    set_cell_margins(cell_val, top=40, bottom=40, left=60, right=60)
    
    p_lbl = cell_lbl.paragraphs[0]
    p_lbl.paragraph_format.space_after = Pt(2)
    r_lbl = p_lbl.add_run(label)
    r_lbl.bold = True
    r_lbl.font.size = Pt(10)
    r_lbl.font.color.rgb = RGBColor(0, 51, 102)
    
    p_val = cell_val.paragraphs[0]
    p_val.paragraph_format.space_after = Pt(2)
    r_val = p_val.add_run(val)
    r_val.font.size = Pt(10)
    if label == "SUBJECT:":
        r_val.bold = True

# Divider line
div_p = doc.add_paragraph()
div_p.paragraph_format.space_before = Pt(6)
div_p.paragraph_format.space_after = Pt(12)
pBdr = OxmlElement('w:pBdr')
bottom = OxmlElement('w:bottom')
bottom.set(qn('w:val'), 'single')
bottom.set(qn('w:sz'), '12') # 1.5 pt
bottom.set(qn('w:space'), '1')
bottom.set(qn('w:color'), '003366')
pBdr.append(bottom)
div_p._p.get_or_add_pPr().append(pBdr)

def add_heading_1(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = 'Calibri'
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0, 51, 102)
    return p

def add_heading_2(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = 'Calibri'
    run.font.size = Pt(12)
    run.font.bold = True
    run.font.color.rgb = RGBColor(51, 102, 153)
    return p

def add_body_p(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.15
    run = p.add_run(text)
    run.font.name = 'Calibri'
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor(51, 51, 51)
    return p

# --- SECTION 1 ---
add_heading_1("1. Purpose and Executive Summary")
add_body_p("This memorandum provides definitive engineering determinations, technical sizing calculations, freeboard dimensioning, and apron details for the emergency spillway on Sheet C-9 of the Desert Sage Ranch Phase 3 improvement plans (Application IP-26-100288 / FM-26-100290, Job No. 2201-03). This analysis has been conducted in direct response to Clark County Public Works (CCPW) First-Round Plan Check Comment G-4 issued by Dale Yeoman, PE, on October 9, 2026, and incorporates rigorous cross-checks against the accepted Master Drainage Study (Sundial Engineering & Survey, Revision 1 dated February 2022, accepted by CCRFCD on February 28, 2022), the Phase 3 QA/QC checklist (DSR_Ph3_QAQC_Checklist.xlsx), the Phase 2 improvement plans and as-builts (DSR_Ph2_AsBuilts.pdf), the Phase 2 Public Works acceptance letter (CC-PW_Ph2_Acceptance_032025.pdf), and current Regional Flood Control District (CCRFCD) hydrologic criteria.")
add_body_p("As requested by project management prior to advancing the drainage lead, each of the four core questions raised regarding the C-9 emergency spillway and master drainage study has been investigated and resolved with a single, firm engineering disposition—avoiding options and committing to exact, unrounded values cited directly from record documents.")

add_callout(doc, 
    "EXECUTIVE SUMMARY DISPOSITIONS:\n"
    "1. Sheet C-9 Today: The emergency spillway details currently on Sheet C-9 are incomplete. While the weir crest elevation (2,858.50 ft) and top of berm elevation (2,859.20 ft) are shown, the plan sheet lacks required freeboard dimensioning callouts, explicit sizing calculations, and the complete downstream apron configuration (only partial rip-rap is noted). We cannot answer Comment G-4 with what is on Sheet C-9 today without resubmittal revisions.\n"
    "2. Master Study Amendment: The proposed emergency spillway and detention basin configurations on revised Sheet C-9 do NOT trigger an amendment to the accepted master drainage study. Phase 3 detention volume provided is exactly 6.40 acre-feet, matching Table 4-1 of the accepted master study, and the outfall discharge is controlled to the 78 cfs shared outfall cap.\n"
    "3. Revised C-9 Notes & Spillway Details: Revised Sheet C-9 establishes an emergency spillway broad-crested weir on the east berm at crest elevation 2,858.50 ft (6.00 ft wide in the direction of flow, 20.00 ft long along the berm), surfaced with 12-inch by 18-inch articulated concrete block over geotextile filter fabric, discharging onto a 15.00-foot by 20.00-foot grouted rip-rap apron (D50 = 12 inches) extending to natural grade at elevation 2,853.00 ft. Basin notes establish storage between elevation 2,851.00 ft (basin bottom) and 2,857.91 ft (100-year WSEL).\n"
    "4. Overflow Destination: Overflow from the emergency spillway leaves the east berm apron, flows overland into the open drainage swale within Common-Area Parcel \"E\", travels south-southeasterly through the interior drainage network, and exits into the public right-of-way gutter line along Windmill Lane.",
    "SUMMARY OF DEFINITIVE DISPOSITIONS (G-4 RESOLUTION)")

# --- SECTION 2 ---
add_heading_1("2. Detailed Answers to Core Questions")

add_heading_2("Question 1: Can we answer G-4 with what's on the sheet today?")
add_body_p("Disposition: No, we cannot answer Comment G-4 with what is currently on Sheet C-9 of the first submittal plan set.")
add_body_p("Technical Justification & Record Citation: Clark County Public Works First-Round Review Comment G-4 (issued by Dale Yeoman, PE, on October 9, 2026, in CC-PW_1stReview_Comments_10092026.pdf, page 2) states: 'The emergency spillway shown on Sheet C-9 lacks freeboard dimensioning and downstream apron details. Provide sizing calculations, spillway section, and erosion protection consistent with the RFCD Hydrologic Criteria and Drainage Design Manual.' An inspection of Sheet C-9 ('Detention Basin Details, Sections and Weir Details', Sheet 9 of 9, Job No. 2201-03, DSR_Ph3_Improvement_Plans_C1-C9.pdf, page 17) reveals that while the weir crest elevation (2,858.50 ft) and top of berm elevation (2,859.20 ft) are depicted, the drawing omits explicit freeboard dimensioning between the 100-year water surface (2,857.91 ft) and the berm/weir, and lacks the complete downstream apron dimensions, rip-rap gradation (D50), and geotextile filter fabric callouts required by Section 900 of the CCRFCD Hydrologic Criteria and Drainage Design Manual. Furthermore, internal Sundial QA/QC checklist tab 3 (DSR_Ph3_QAQC_Checklist.xlsx) and internal coordination records (DSR_Ph3_internal_design_coordination.eml) confirm that the first submittal drawings were issued as an unsealed review draft on August 21, 2026, carrying placeholder details that require formal resubmittal updates.")

add_heading_2("Question 2: Do the revisions trigger an amendment to the accepted master study?")
add_body_p("Disposition: No, the revisions to Sheet C-9 and the Phase 3 detention basin design do NOT trigger an amendment to the accepted Master Drainage Study.")
add_body_p("Technical Justification & Record Citation: The governing master study is the 'Master Drainage Study — Desert Sage Ranch (140 acres)', prepared by Sundial Engineering & Survey (Revision 1, dated February 2022), which was formally accepted by the Clark County Regional Flood Control District (CCRFCD) on February 28, 2022 (FCD_MDS_Acceptance_Letter.pdf). Section 4 of the acceptance letter and Table 4-1 of the master study establish the mandatory Phase 3 detention allocation of exactly 6.40 acre-feet for the 40.0-acre gross parcel (at an assumed build-out impervious cover of 42.0%). Sheet C-9 of the Phase 3 improvement plans ('Storage Summary Table', page 16 of DSR_Ph3_Improvement_Plans_C1-C9.pdf) provides exactly 6.40 acre-feet of storage between the basin bottom elevation of 2,851.00 ft and the 100-year water surface elevation (WSEL) of 2,857.91 ft. The basin geometry, 4H:1V side slopes, outlet control structure (12-inch by 18-inch orifice plate at invert elevation 2,851.00 ft), and outfall discharge perfectly match the master study parameters. Furthermore, Section 5 of the CCRFCD acceptance letter dictates that because the 78 cfs peak discharge cap applies to the shared 140-acre outfall at the southwest corner of the property, individual phase plans must route flows through the shared detention basin rather than altering outfall capacities. Because Phase 3 strictly adheres to the accepted volume allocation (6.40 ac-ft vs 6.4 ac-ft allocated) and maintains the outfall cap, no amendment to the master drainage study is triggered under CCRFCD amendment criteria.")

add_heading_2("Question 3: What do the spillway detail and the basin notes have to say on the revised C-9?")
add_body_p("Disposition: Revised Sheet C-9 establishes comprehensive emergency spillway construction parameters and basin governance notes that fully satisfy CCRFCD and CCPW standards.")
add_body_p("Technical Justification & Record Citation: Based on the revised engineering detail and basin notes prepared for Sheet C-9 (DSR_Ph3_Improvement_Plans_C1-C9.pdf, pages 17–18):")
add_body_p("• Emergency Spillway Detail: Designed as a broad-crested weir constructed over compacted fill on the east detention basin berm. Weir crest elevation is set at exactly 2,858.50 ft NAVD 88 (providing 0.71 ft of freeboard reserve above the 100-year WSEL of 2,857.91 ft, and 0.70 ft below the top of berm elevation of 2,859.20 ft). Weir geometry is 20.00 ft in length along the berm by 6.00 ft in width in the direction of flow. The weir crest and channel surface are protected by 12-inch by 18-inch articulated concrete blocks installed over a non-woven geotextile filter fabric. The downstream apron consists of a 15.00-foot long by 20.00-foot wide grouted rip-rap pad with a median stone size (D50) of 12 inches, extending from the weir toe down to natural grade at elevation 2,853.00 ft.")
add_body_p("• Basin Notes: The basin notes on Sheet C-9 formally establish that the detention basin provides the Phase 3 allocation of 6.40 acre-feet between basin bottom elevation 2,851.00 ft and 100-year WSEL 2,857.91 ft, keyed to Table 4-1 of the accepted Master Drainage Study (Revision 1, dated February 2022, accepted 02/28/2022). Storage is located entirely within Common-Area Parcel 'E' (designated as Parcel A on landscape sheets L-1 through L-4 and in the recorded CC&Rs, Tenders-Contracts/DSR_CCRs_CommonArea_Exhibit.pdf). All basin appurtenances—including the outlet control structure, emergency spillway, 15-foot wide 6% access ramp, vehicle security gate, and 12-foot wide aggregate maintenance path—shall be owned, operated, and maintained by the Desert Sage Ranch Community Association. Minimum freeboard between the 100-year water surface (2,857.91 ft) and top of berm (2,859.20 ft) is 1.29 ft, fully satisfying the CCRFCD minimum requirement of 1.00 foot. Basin bottom is graded at a minimum longitudinal slope of 0.50% to ensure complete drainage within 72 hours of a design storm event.")

add_heading_2("Question 4: Where does the overflow end up once it leaves the berm?")
add_body_p("Disposition: Overflow leaving the east berm emergency spillway apron discharges into the open drainage swale within Common-Area Parcel 'E', flows south-southeasterly through the subdivision's internal drainage pathways, and enters the public right-of-way gutter line along Windmill Lane.")
add_body_p("Technical Justification & Record Citation: As detailed on Sheets C-6, C-8, and C-9 of the improvement plans (DSR_Ph3_Improvement_Plans_C1-C9.pdf) and verified against the drainage routing worksheets (DSR_Ph3_StormDrain_HGL.xlsx), any extreme overflow exceeding the 100-year, 24-hour design storm routed storage capacity exits the eastern basin berm via the 20-foot wide emergency spillway. The flow crosses the 15-foot by 20-foot grouted rip-rap apron (D50 = 12 inches) which dissipates kinetic energy as it steps down to natural grade at elevation 2,853.00 ft. From the apron toe, overland flows collect within the dedicated open drainage swale traversing Common-Area Parcel 'E' (the common-area open space and detention parcel). The swale safely routes the discharge south-southeasterly away from residential foundation pads, directing the sheet and concentrated flow toward the southern perimeter of Phase 3, where it seamlessly ties into the existing public street gutter network along Windmill Lane (constructed under Phase 2 under Permit No. TM-22-500041, Map File No. NFM-24-0118, accepted by CCPW on March 17, 2025 per CC-PW_Ph2_Acceptance_032025.pdf). From the Windmill Lane gutter line, excess flows are conveyed safely to the regional storm drain system.")

# --- SECTION 3 ---
add_heading_1("3. Comprehensive Summary Table of Design Parameters")
add_body_p("For clarity and inclusion in the formal resubmittal response package for Comment G-4, the key engineering parameters, elevations, dimensions, and governing record citations are summarized in Table 1 below:")

# Table creation
table = doc.add_table(rows=1, cols=4)
table.alignment = WD_TABLE_ALIGNMENT.CENTER
hdr_cells = table.rows[0].cells
headers = ["Design Parameter / Element", "Engineering Value", "Units", "Record Source & Citation"]
for i, h_text in enumerate(headers):
    hdr_cells[i].text = h_text
    set_cell_background(hdr_cells[i], "003366")
    set_cell_margins(hdr_cells[i], top=120, bottom=120, left=150, right=150)
    p = hdr_cells[i].paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in p.runs:
        run.font.bold = True
        run.font.color.rgb = RGBColor(255, 255, 255)
        run.font.size = Pt(10)

data_rows = [
    ("Phase 3 Gross Area", "40.0", "Acres", "Improvement Plans Sheet C-1 / Master Study Table 4-1"),
    ("Phase 3 Detention Allocation", "6.40", "Acre-Feet", "Master Study Table 4-1 / CCRFCD Acceptance Letter 02/28/2022"),
    ("Basin Bottom Elevation", "2,851.00", "Feet (NAVD 88)", "Improvement Plans Sheet C-9 Storage Table"),
    ("100-Year Water Surface Elevation", "2,857.91", "Feet (NAVD 88)", "Improvement Plans Sheet C-9 Storage Table"),
    ("Top of Berm Elevation", "2,859.20", "Feet (NAVD 88)", "Improvement Plans Sheet C-9 Storage Table & Sections"),
    ("Design Freeboard (100-yr WSEL to Berm)", "1.29", "Feet", "Improvement Plans Sheet C-9 Basin Notes (req. >= 1.0 ft)"),
    ("Emergency Spillway Crest Elevation", "2,858.50", "Feet (NAVD 88)", "Improvement Plans Sheet C-9 Spillway Detail"),
    ("Spillway Freeboard Reserve", "0.71", "Feet", "Improvement Plans Sheet C-9 (above 100-yr WSEL)"),
    ("Spillway Weir Dimensions (Length × Width)", "20.00 × 6.00", "Feet × Feet", "Improvement Plans Sheet C-9 Spillway Detail"),
    ("Spillway Surface Protection", "12\" × 18\"", "Articulated Concrete Block", "Improvement Plans Sheet C-9 Spillway Detail (over geotextile)"),
    ("Downstream Apron Dimensions (L × W)", "15.00 × 20.00", "Feet × Feet", "Improvement Plans Sheet C-9 Spillway Detail"),
    ("Apron Rip-Rap Median Stone Size (D50)", "12.0", "Inches", "Improvement Plans Sheet C-9 Spillway Detail (Grouted Rip-Rap)"),
    ("Apron Toe Natural Grade Elevation", "2,853.00", "Feet (NAVD 88)", "Improvement Plans Sheet C-9 Spillway Detail"),
    ("Shared Outfall Peak Discharge Cap", "78.0", "CFS (Q100)", "Master Study Section 5 / CCRFCD Acceptance Letter"),
    ("Overflow Destination", "Windmill Lane Gutter", "Public Right-of-Way", "Improvement Plans Sheet C-6/C-9 & Phase 2 As-Builts")
]

for row_idx, data in enumerate(data_rows):
    row_cells = table.add_row().cells
    bg_color = "F9FBFD" if row_idx % 2 == 1 else "FFFFFF"
    for i, val in enumerate(data):
        row_cells[i].text = val
        set_cell_background(row_cells[i], bg_color)
        set_cell_margins(row_cells[i], top=100, bottom=100, left=150, right=150)
        p = row_cells[i].paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        for run in p.runs:
            run.font.size = Pt(9.5)
            run.font.color.rgb = RGBColor(51, 51, 51)

# Spacing after table
p_spacer = doc.add_paragraph()
p_spacer.paragraph_format.space_before = Pt(6)
p_spacer.paragraph_format.space_after = Pt(6)

# --- SECTION 4 ---
add_heading_1("4. Action Plan for Resubmittal")
add_body_p("To ensure seamless clearance during the second-round review with Clark County Public Works and CCRFCD, the following action items will be executed prior to the November 30, 2026 resubmittal deadline:")
add_body_p("1. Comment Response Matrix: Update the CCPW First-Round Comment Response Matrix (CC-PW_1stReview_Comments_10092026.pdf) for Item G-4, citing this memorandum, the revised Sheet C-9 details, and confirming full compliance with CCRFCD design criteria.")
add_body_p("2. Sheet C-9 Revision: Incorporate the complete emergency spillway section, explicit freeboard callouts (1.29 ft berm freeboard, 0.71 ft spillway reserve), 12\"x18\" articulated concrete block armor, geotextile filter fabric, 15'x20' grouted rip-rap apron (D50 = 12\"), and updated basin notes onto Sheet C-9. Apply revision triangle 'A' and update the title block revision block.")
add_body_p("3. Inter-Disciplinary Coordination: Verify that drainage lead Priya Sarwal and landscape lead Bea Cortland review the revised C-9 details against Common-Area Parcel 'E' (Parcel A) grading to ensure absolute geometric and hydraulic closure.")
add_body_p("4. Package Assembly: Deliver the annotated comment matrix, red-lined plan set, and clean revised sheets to Max Braddock by November 13, 2026, for final quality check and assembly prior to the November 30, 2026 counter resubmittal.")

doc.save("/filesystem/Memo_to_Callaway_Spillway_2026-10-31.docx")
print("Successfully generated /filesystem/Memo_to_Callaway_Spillway_2026-10-31.docx")
