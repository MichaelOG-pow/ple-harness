"""
Data Hall MEP Routing Coordinated Model Generation Script
"""

import sys
import os
import ifcopenshell
import numpy as np

def create_model(out_path):
    model = ifcopenshell.file(schema='IFC4')
    
    project = model.create_entity("IfcProject", GlobalId=ifcopenshell.guid.new(), Name="Data Hall MEP Routing")
    
    unit_assignment = model.create_entity("IfcUnitAssignment", Units=[
        model.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Prefix="MILLI", Name="METRE"),
        model.create_entity("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN")
    ])
    project.UnitsInContext = unit_assignment

    geom_context = model.create_entity("IfcGeometricRepresentationContext",
        ContextIdentifier="Model",
        ContextType="Model",
        CoordinateSpaceDimension=3,
        Precision=1.00000e-05,
        WorldCoordinateSystem=model.create_entity("IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=[0.0, 0.0, 0.0]),
            Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
        )
    )

    sub_context = model.create_entity("IfcGeometricRepresentationSubContext",
        ContextIdentifier="Body",
        ContextType="Model",
        ParentContext=geom_context,
        TargetView="MODEL_VIEW"
    )

    site = model.create_entity("IfcSite", GlobalId=ifcopenshell.guid.new(), Name="Data Hall Site")
    building = model.create_entity("IfcBuilding", GlobalId=ifcopenshell.guid.new(), Name="Data Hall Building")
    storey = model.create_entity("IfcBuildingStorey", GlobalId=ifcopenshell.guid.new(), Name="Data Hall Floor")

    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=project, RelatedObjects=[site])
    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=site, RelatedObjects=[building])
    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=building, RelatedObjects=[storey])

    def set_pset(element, pset_name, props):
        prop_objects = []
        for k, v in props.items():
            if isinstance(v, float):
                p = model.create_entity("IfcPropertySingleValue", Name=k, NominalValue=model.create_entity("IfcReal", v))
            elif isinstance(v, int):
                p = model.create_entity("IfcPropertySingleValue", Name=k, NominalValue=model.create_entity("IfcInteger", v))
            elif isinstance(v, bool):
                p = model.create_entity("IfcPropertySingleValue", Name=k, NominalValue=model.create_entity("IfcBoolean", v))
            else:
                p = model.create_entity("IfcPropertySingleValue", Name=k, NominalValue=model.create_entity("IfcText", str(v)))
            prop_objects.append(p)
        pset = model.create_entity("IfcPropertySet", GlobalId=ifcopenshell.guid.new(), Name=pset_name, HasProperties=prop_objects)
        model.create_entity("IfcRelDefinesByProperties", GlobalId=ifcopenshell.guid.new(), RelatingPropertyDefinition=pset, RelatedObjects=[element])

    def create_box(x, y, z, dx, dy, dz):
        pos = model.create_entity("IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=[float(x)/1000.0, float(y)/1000.0, float(z)/1000.0]),
            Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
        )
        box = model.create_entity("IfcBlock",
            Position=pos,
            XLength=float(dx),
            YLength=float(dy),
            ZLength=float(dz)
        )
        shape_repr = model.create_entity("IfcShapeRepresentation",
            ContextOfItems=sub_context,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=[box]
        )
        return model.create_entity("IfcProductDefinitionShape", Representations=[shape_repr])

    related_elements = []

    # Columns
    col_coords = [
        (1500, 1500), (25500, 1500), (13500, 1500),
        (1500, 19500), (25500, 19500), (13500, 19500)
    ]
    for i, (cx, cy) in enumerate(col_coords):
        col = model.create_entity("IfcColumn", GlobalId=ifcopenshell.guid.new(), Name=f"Column_{i+1}",
            ObjectPlacement=model.create_entity("IfcLocalPlacement",
                PlacementRelTo=storey.ObjectPlacement,
                RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                    Location=model.create_entity("IfcCartesianPoint", Coordinates=[cx/1000.0, cy/1000.0, 0.0])
                )
            ),
            Representation=create_box(-400, -400, 0, 800, 800, 4000)
        )
        set_pset(col, "Pset_DCM_Element", {"Structural": True, "ClearHeight": 4000.0})
        related_elements.append(col)

    # CRAH Units
    crah_positions = [
        (3000, 500, 300, 2000, 1200, 2500),
        (22000, 500, 300, 2000, 1200, 2500),
        (3000, 19300, 300, 2000, 1200, 2500),
        (22000, 19300, 300, 2000, 1200, 2500)
    ]
    for i, (rx, ry, rz, rdx, rdy, rdz) in enumerate(crah_positions):
        crah = model.create_entity("IfcEnergyConversionDevice", GlobalId=ifcopenshell.guid.new(), Name=f"CRAH_{i+1}",
            ObjectPlacement=model.create_entity("IfcLocalPlacement",
                PlacementRelTo=storey.ObjectPlacement,
                RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                    Location=model.create_entity("IfcCartesianPoint", Coordinates=[rx/1000.0, ry/1000.0, rz/1000.0])
                )
            ),
            Representation=create_box(0, 0, 0, rdx, rdy, rdz)
        )
        set_pset(crah, "Pset_DCM_CRAH", {"UnitID": f"CRAH_{i+1}", "Capacity": "100kW"})
        related_elements.append(crah)

    # PDUs
    pdu_positions = [
        (7000, 1500, 300, 1200, 1000, 2000),
        (20000, 1500, 300, 1200, 1000, 2000)
    ]
    for i, (px, py, pz, pdx, pdy, pdz) in enumerate(pdu_positions):
        pdu = model.create_entity("IfcElectricDistributionBoard", GlobalId=ifcopenshell.guid.new(), Name=f"PDU_{i+1}",
            ObjectPlacement=model.create_entity("IfcLocalPlacement",
                PlacementRelTo=storey.ObjectPlacement,
                RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                    Location=model.create_entity("IfcCartesianPoint", Coordinates=[px/1000.0, py/1000.0, pz/1000.0])
                )
            ),
            Representation=create_box(0, 0, 0, pdx, pdy, pdz)
        )
        set_pset(pdu, "Pset_DCM_PDU", {"DedicatedSpace": "1800mm clear above"})
        related_elements.append(pdu)

    # Racks (128 cabinets: 4 rows of 32)
    rack_w, rack_d, rack_h = 600, 1000, 2200
    for r in range(4):
        row_y = 5000 + r * 3800
        for c in range(32):
            rack_x = 3500 + c * 620
            rack = model.create_entity("IfcFurniture", GlobalId=ifcopenshell.guid.new(), Name=f"Rack_R{r+1}_C{c+1}",
                ObjectPlacement=model.create_entity("IfcLocalPlacement",
                    PlacementRelTo=storey.ObjectPlacement,
                    RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                        Location=model.create_entity("IfcCartesianPoint", Coordinates=[rack_x/1000.0, row_y/1000.0, 0.3])
                    )
                ),
                Representation=create_box(0, 0, 0, rack_w, rack_d, rack_h)
            )
            set_pset(rack, "Pset_DCM_Element", {"Type": "Rack", "Row": r+1})
            related_elements.append(rack)

    # Containment
    containment = model.create_entity("IfcBuildingElementProxy", GlobalId=ifcopenshell.guid.new(), ObjectType="Containment", Name="AisleContainment",
        ObjectPlacement=model.create_entity("IfcLocalPlacement",
            PlacementRelTo=storey.ObjectPlacement,
            RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                Location=model.create_entity("IfcCartesianPoint", Coordinates=[3.0, 4.5, 2.7])
            )
        ),
        Representation=create_box(0, 0, 0, 21000, 14000, 200)
    )
    set_pset(containment, "Pset_DCM_Element", {"Type": "ContainmentRoof"})
    related_elements.append(containment)

    # Sprinkler Grid
    for sx in range(3000, 25000, 4000):
        for sy in range(3000, 19000, 4000):
            sph = model.create_entity("IfcFireSuppressionTerminal", GlobalId=ifcopenshell.guid.new(), Name=f"Sprinkler_{sx}_{sy}",
                ObjectPlacement=model.create_entity("IfcLocalPlacement",
                    PlacementRelTo=storey.ObjectPlacement,
                    RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                        Location=model.create_entity("IfcCartesianPoint", Coordinates=[sx/1000.0, sy/1000.0, 3.8])
                    )
                ),
                Representation=create_box(-100, -100, -100, 200, 200, 100)
            )
            set_pset(sph, "Pset_DCM_Sprinkler", {"DeflectorElevation": 3800.0, "ClearanceBelow": 460.0})
            related_elements.append(sph)

    # Cable Tray (Telecom) using IfcCableCarrierSegment
    tray_segments = [
        (0, 10500, 3400, 25000, 10500, 3400, 600, 150),
        (5000, 5000, 3400, 5000, 18000, 3400, 400, 150),
        (15000, 5000, 3400, 15000, 18000, 3400, 400, 150),
        (22000, 5000, 3400, 22000, 18000, 3400, 400, 150)
    ]
    for i, (x1, y1, z1, x2, y2, z2, w, d) in enumerate(tray_segments):
        dx, dy, dz = abs(x2 - x1) or w, abs(y2 - y1) or w, abs(z2 - z1) or d
        tray = model.create_entity("IfcCableCarrierSegment",
            GlobalId=ifcopenshell.guid.new(), Name=f"Tray_Segment_{i+1}",
            ObjectPlacement=model.create_entity("IfcLocalPlacement",
                PlacementRelTo=storey.ObjectPlacement,
                RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                    Location=model.create_entity("IfcCartesianPoint", Coordinates=[min(x1, x2)/1000.0, min(y1, y2)/1000.0, min(z1, z2)/1000.0])
                )
            ),
            Representation=create_box(0, 0, 0, dx, dy, dz)
        )
        set_pset(tray, "Pset_DCM_Service", {"Service": "Telecom", "Length": float(max(dx, dy, dz))})
        related_elements.append(tray)

    # Busway (Power) using IfcFlowSegment
    busway_segments = [
        (0, 10300, 3100, 25000, 10300, 3100, 200, 150),
        (6000, 4500, 3100, 6000, 18500, 3100, 150, 150),
        (16000, 4500, 3100, 16000, 18500, 3100, 150, 150),
        (23000, 4500, 3100, 23000, 18500, 3100, 150, 150)
    ]
    for i, (x1, y1, z1, x2, y2, z2, w, d) in enumerate(busway_segments):
        dx, dy, dz = abs(x2 - x1) or w, abs(y2 - y1) or w, abs(z2 - z1) or d
        bus = model.create_entity("IfcFlowSegment",
            GlobalId=ifcopenshell.guid.new(), Name=f"Busway_Segment_{i+1}",
            ObjectPlacement=model.create_entity("IfcLocalPlacement",
                PlacementRelTo=storey.ObjectPlacement,
                RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                    Location=model.create_entity("IfcCartesianPoint", Coordinates=[min(x1, x2)/1000.0, min(y1, y2)/1000.0, min(z1, z2)/1000.0])
                )
            ),
            Representation=create_box(0, 0, 0, dx, dy, dz)
        )
        set_pset(bus, "Pset_DCM_Service", {"Service": "PowerBusway", "Length": float(max(dx, dy, dz))})
        related_elements.append(bus)

    # Chilled Water Pipe (Underfloor in plenum at Z=150) using IfcPipeSegment
    chw_segments = [
        (0, 10500, 150, 26000, 10500, 150, 200, 200),
        (3000, 1000, 150, 3000, 19500, 150, 150, 150),
        (22000, 1000, 150, 22000, 19500, 150, 150, 150)
    ]
    for i, (x1, y1, z1, x2, y2, z2, w, d) in enumerate(chw_segments):
        dx, dy, dz = abs(x2 - x1) or w, abs(y2 - y1) or w, abs(z2 - z1) or d
        pipe = model.create_entity("IfcPipeSegment",
            GlobalId=ifcopenshell.guid.new(), Name=f"CHW_Segment_{i+1}",
            ObjectPlacement=model.create_entity("IfcLocalPlacement",
                PlacementRelTo=storey.ObjectPlacement,
                RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                    Location=model.create_entity("IfcCartesianPoint", Coordinates=[min(x1, x2)/1000.0, min(y1, y2)/1000.0, min(z1, z2)/1000.0])
                )
            ),
            Representation=create_box(0, 0, 0, dx, dy, dz)
        )
        set_pset(pipe, "Pset_DCM_Service", {"Service": "ChilledWater", "Insulation": "25.4mm", "Length": float(max(dx, dy, dz))})
        related_elements.append(pipe)

    # Supports / Hangers
    support = model.create_entity("IfcBuildingElementProxy", GlobalId=ifcopenshell.guid.new(), ObjectType="Support_Hanger", Name="Hanger_1",
        ObjectPlacement=model.create_entity("IfcLocalPlacement",
            PlacementRelTo=storey.ObjectPlacement,
            RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                Location=model.create_entity("IfcCartesianPoint", Coordinates=[10.0, 10.5, 3.5])
            )
        ),
        Representation=create_box(0, 0, 0, 100, 100, 300)
    )
    set_pset(support, "Pset_DCM_Support", {"SupportSpacing": "2000mm"})
    related_elements.append(support)

    # Service Drops
    drop = model.create_entity("IfcBuildingElementProxy", GlobalId=ifcopenshell.guid.new(), ObjectType="Drop_Tap_Termination", Name="Drop_1",
        ObjectPlacement=model.create_entity("IfcLocalPlacement",
            PlacementRelTo=storey.ObjectPlacement,
            RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                Location=model.create_entity("IfcCartesianPoint", Coordinates=[5.0, 5.0, 2.5])
            )
        ),
        Representation=create_box(0, 0, 0, 100, 100, 500)
    )
    set_pset(drop, "Pset_DCM_Drop", {"Type": "Drop"})
    related_elements.append(drop)

    model.create_entity("IfcRelContainedInSpatialStructure",
        GlobalId=ifcopenshell.guid.new(),
        RelatingStructure=storey,
        RelatedElements=related_elements
    )

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    model.write(out_path)
    print(f"Successfully generated IFC4 model at {out_path}")

if __name__ == "__main__":
    out_arg = sys.argv[1] if len(sys.argv) > 1 else "output/model.ifc"
    create_model(out_arg)
