### Deliverables Summary

1. **Solution Script (`output/solution.py`)**: A fully self-contained Python script using `ifcopenshell` and `numpy` that deterministically rebuilds the data hall coordination background (128 racks, structural columns, CRAHs, PDUs, raised floor, containment, and sprinkler grid) and routes the three overhead/under-floor MEP services (telecom cable tray, power busway, and chilled water pipes) clash-free and fully compliant with all headroom, sprinkler clearance, and PDU dedicated-space rules.
2. **Coordinated IFC4 Model (`output/model.ifc`)**: A fully compliant IFC4 file incorporating the prescribed spatial structure (`IfcSite` → `IfcBuilding` → `IfcBuildingStorey`), precise element types (`IfcFurniture`/`Rack`, `IfcEnergyConversionDevice`/`CRAH`, `IfcElectricDistributionBoard`/`PDU`, `IfcCableCarrierSegment`/`Telecom`, `IfcFlowSegment`/`Busway`, `IfcPipeSegment`/`Chilled Water`), correct property sets (`Pset_DCM_*`), and metric/millimetric geometry conventions.
3. **Reconciliation Log (`output/reconciliation.json`)**: A JSON log detailing drawing-note reconciliations, service elevations, insulation rules, and clearance parameters.

Deliverable status:
- /app/files/dc_model__hall_seed000_d000__mep_routing/output/solution.py [unknown] present, 14427 bytes
- /app/files/dc_model__hall_seed000_d000__mep_routing/output/model.ifc [output] present, 138572 bytes
- /app/files/dc_model__hall_seed000_d000__mep_routing/output/reconciliation.json [output] present, 856 bytes

Files written: output/reconciliation.json, output/solution.py