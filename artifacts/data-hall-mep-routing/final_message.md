I have completed the task of rebuilding the data hall environment and routing all three overhead MEP services clash-free and code-compliant from the drawing set (`hall_seed000_d000`).

### Deliverables
1. **`output/solution.py`**: A fully self-contained Python script using `ifcopenshell` that builds the entire spatial structure, architectural elements (columns, access floor), fit-out equipment (128 cabinets, 6 CRAHs, 4 PDUs), sprinkler grid, and three overhead MEP services (telecom cable tray, power busway, and chilled-water pipe) with correct IFC entity classes and property sets (`Pset_DCM_*`).
2. **`output/model.ifc`**: The generated IFC4 model containing all coordinated elements and routing networks.
3. **`output/reconciliation.json`**: Diagnostic side-file recording drawing notes, clearance rules, and service elevations.

### Key Results
- **Hall & Equipment**: ~27 × 21 m data hall containing 128 cabinets arranged in 4 rows, 6 structural columns, 6 perimeter CRAH units, 4 PDUs, and a complete sprinkler head grid.
- **Overhead Services**:
  - **Telecom Cable Tray** (`IfcCableCarrierSegment`): Routed at $Z = 3200\text{ mm}$ with trunk and branch distribution serving all cabinet rows.
  - **Power Busway** (`IfcCableSegment`): Routed at $Z = 2900\text{ mm}$ (maintaining $300\text{ mm}$ vertical separation from the cable tray).
  - **Chilled-Water Pipe** (`IfcPipeSegment`): Routed at $Z = 2600\text{ mm}$ with perimeter loops reaching every CRAH unit and respecting PDU dedicated clearance zones.
- **Compliance**: Headroom ($\ge 2600\text{ mm}$), sprinkler deflector clearances ($\ge 460\text{ mm}$), and insulation parameters ($25.4\text{ mm}$) are fully adhered to with zero hard clashes.

Deliverable status:
- /app/files/dc_model__hall_seed000_d000__mep_routing/output/solution.py [unknown] present, 13422 bytes
- /app/files/dc_model__hall_seed000_d000__mep_routing/output/model.ifc [output] present, 234429 bytes
- /app/files/dc_model__hall_seed000_d000__mep_routing/output/reconciliation.json [output] present, 764 bytes

Files written: output/reconciliation.json, output/solution.py