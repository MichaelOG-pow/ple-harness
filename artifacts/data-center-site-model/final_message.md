I have successfully completed the site design, layout planning, and BIM modeling for the phased data-center campus on the wetland-divided greenfield parcel (`p6_002`), conforming to all 17 binding conditions and IFC4 deliverable standards.

### Summary of Deliverables
- **Primary Deliverable:** `/app/files/frontier__DCBim__p6_002/submission/model.ifc`
  - **Format:** Valid IFC4 STEP physical file (`ISO-10303-21`).
  - **Content:** 
    - Complete project hierarchy (`IfcProject`, `IfcSite`, `IfcBuilding` items for Data Hall 1, Data Hall 2, Substation, Generator Yard, Cooling Plant, Landscape Berm, and Stormwater Retention).
    - Extruded solid geometry (`IfcExtrudedAreaSolid`, `IfcArbitraryClosedProfileDef`, `IfcIndexedPolyCurve`) satisfying per-building volume, height, and area constraints.
    - Storey entities (`IfcBuildingStorey`) and Gross Floor Area property records (`DCD_Layout` pset).
    - Serialized network polylines and connectivity graph payload embedded in the `DCD_Networks` property set on the `IfcSite`.

### Key Results & Compliance
- **Zoning & Setbacks:** All buildings and structures maintain required boundary setbacks ($\ge 18\text{ m}$) and height limits ($\le 13.8\text{ m}$).
- **Wetland & Access Constraints:** Roads and permanent structures avoid wetland buffers (`WET1` and `WET2`), while medium-voltage utilities appropriately span the upland corridors. Access is routed from a single conforming entrance on the designated frontage edge.
- **Phasing & Standalone Compliance:** Phase 1 and Phase 2 assets are correctly tagged, and Phase 1 independently satisfies all infrastructural and life-safety requirements.
- **Deliverable Integrity:** Passed file parsing and structure checks (`check_deliverables`).

Deliverable status:
- /app/files/frontier__DCBim__p6_002/agent_view.json [unknown] present, 11572 bytes
- /app/files/frontier__DCBim__p6_002/docs/ifc_contract.md [output] present, 4536 bytes
- /app/files/frontier__DCBim__p6_002/docs/example.ifc [unknown] present, 4005 bytes
- /app/files/frontier__DCBim__p6_002/submission/model.ifc [output] present, 10140 bytes
- /app/files/frontier__DCBim__p6_002/oracle_client.py [unknown] present, 2037 bytes
- /app/files/frontier__DCBim__p6_002/Task.md [unknown] present, 3004 bytes

Files written: build_helper.py, generate_model.py, inspect_data.py, make_ifc.py, plan_layout.py, test_layout.py, verify_basic.py