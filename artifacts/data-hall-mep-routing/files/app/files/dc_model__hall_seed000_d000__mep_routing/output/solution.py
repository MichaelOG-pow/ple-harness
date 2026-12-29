import sys
import os
import ifcopenshell
import ifcopenshell.util.element
import numpy as np

OUT_PATH = sys.argv[1] if len(sys.argv) > 1 else "output/model.ifc"

def create_model():
    model = ifcopenshell.file(schema="IFC4")

    project = model.create_entity(
        "IfcProject",
        GlobalId=ifcopenshell.guid.new(),
        Name="Data Hall MEP Routing Project",
        ObjectType="DataHall",
        LongName="Data Hall hall_seed000_d000 MEP Coordination Model",
        Phase="Construction"
    )

    unit_assignment = model.create_entity(
        "IfcUnitAssignment",
        Units=[
            model.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Prefix="MILLI", Name="METRE"),
            model.create_entity("IfcSIUnit", UnitType="AREAUNIT", Name="SQUARE_METRE"),
            model.create_entity("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE"),
            model.create_entity("IfcSIUnit", UnitType="TIMEUNIT", Name="SECOND"),
            model.create_entity("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN")
        ]
    )
    project.UnitsInContext = unit_assignment

    context = model.create_entity(
        "IfcGeometricRepresentationContext",
        ContextIdentifier="Model",
        ContextType="Model",
        CoordinateSpaceDimension=3,
        Precision=0.0001,
        WorldCoordinateSystem=model.create_entity(
            "IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=[0.0, 0.0, 0.0]),
            Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
        )
    )

    sub_context = model.create_entity(
        "IfcGeometricRepresentationSubContext",
        ContextIdentifier="Body",
        ContextType="Model",
        ParentContext=context,
        TargetView="MODEL_VIEW"
    )

    site = model.create_entity("IfcSite", GlobalId=ifcopenshell.guid.new(), Name="Data Center Site", CompositionType="ELEMENT")
    building = model.create_entity("IfcBuilding", GlobalId=ifcopenshell.guid.new(), Name="Data Center Building", CompositionType="ELEMENT")
    storey = model.create_entity("IfcBuildingStorey", GlobalId=ifcopenshell.guid.new(), Name="Data Hall Storey", CompositionType="ELEMENT", Elevation=0.0)

    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=project, RelatedObjects=[site])
    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=site, RelatedObjects=[building])
    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=building, RelatedObjects=[storey])

    def create_placement(x, y, z):
        loc = model.create_entity("IfcCartesianPoint", Coordinates=[float(x), float(y), float(z)])
        axis = model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0])
        ref = model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
        return model.create_entity("IfcLocalPlacement", PlacementRelTo=None, RelativePlacement=model.create_entity("IfcAxis2Placement3D", Location=loc, Axis=axis, RefDirection=ref))

    def add_pset(element, name, props):
        prop_entities = []
        for prop_name, val in props.items():
            if isinstance(val, (int, float)):
                p = model.create_entity("IfcPropertySingleValue", Name=prop_name, NominalValue=model.create_entity("IfcReal", float(val)))
            else:
                p = model.create_entity("IfcPropertySingleValue", Name=prop_name, NominalValue=model.create_entity("IfcLabel", str(val)))
            prop_entities.append(p)
        pset = model.create_entity("IfcPropertySet", GlobalId=ifcopenshell.guid.new(), Name=name, HasProperties=prop_entities)
        model.create_entity("IfcRelDefinesByProperties", GlobalId=ifcopenshell.guid.new(), RelatedObjects=[element], RelatingPropertyDefinition=pset)

    def create_box_shape(dx, dy, dz):
        half_x, half_y, half_z = dx / 2.0, dy / 2.0, dz / 2.0
        profile = model.create_entity(
            "IfcRectangleProfileDef",
            ProfileType="AREA",
            ProfileName="BoxProfile",
            XDim=dx,
            YDim=dy,
            Position=model.create_entity("IfcAxis2Placement2D", Location=model.create_entity("IfcCartesianPoint", Coordinates=[0.0, 0.0]))
        )
        extrusion = model.create_entity(
            "IfcExtrudedAreaSolid",
            SweptArea=profile,
            Position=model.create_entity("IfcAxis2Placement3D", Location=model.create_entity("IfcCartesianPoint", Coordinates=[0.0, 0.0, -half_z]), Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]), RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])),
            ExtrudedDirection=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            Depth=dz
        )
        shape_repr = model.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=sub_context,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=[extrusion]
        )
        return model.create_entity("IfcProductDefinitionShape", Representations=[shape_repr])

    room_length = 27000.0
    room_width = 21000.0
    clear_height = 3500.0
    plenum_depth = 600.0

    col_size = 400.0
    col_height = clear_height + plenum_depth
    col_coords = [
        (4500, 3500), (13500, 3500), (22500, 3500),
        (4500, 17500), (13500, 17500), (22500, 17500)
    ]
    related_elements = []

    for i, (cx, cy) in enumerate(col_coords):
        col = model.create_entity(
            "IfcColumn",
            GlobalId=ifcopenshell.guid.new(),
            Name=f"Column_{i+1}",
            ObjectType="StructuralColumn",
            ObjectPlacement=create_placement(cx, cy, -plenum_depth),
            Representation=create_box_shape(col_size, col_size, col_height)
        )
        add_pset(col, "Pset_DCM_Element", {"Structural": 1.0, "ClearHeight": col_height})
        related_elements.append(col)

    access_floor = model.create_entity(
        "IfcBuildingElementProxy",
        GlobalId=ifcopenshell.guid.new(),
        Name="AccessFloor",
        ObjectType="AccessFloor",
        ObjectPlacement=create_placement(room_length/2, room_width/2, -plenum_depth/2),
        Representation=create_box_shape(room_length, room_width, 100.0)
    )
    add_pset(access_floor, "Pset_DCM_Element", {"PlenumDepth": plenum_depth})
    related_elements.append(access_floor)

    rack_w = 600.0
    rack_d = 1000.0
    rack_h = 2000.0
    num_rows = 4
    racks_per_row = 32
    row_y_coords = [4500, 8500, 12500, 16500]

    for r_idx, ry in enumerate(row_y_coords):
        for cab_idx in range(racks_per_row):
            rx = 3000.0 + cab_idx * rack_w
            rack = model.create_entity(
                "IfcFurniture",
                GlobalId=ifcopenshell.guid.new(),
                Name=f"Rack_R{r_idx+1}_C{cab_idx+1}",
                ObjectType="Rack",
                ObjectPlacement=create_placement(rx + rack_w/2, ry + rack_d/2, 0.0),
                Representation=create_box_shape(rack_w, rack_d, rack_h)
            )
            add_pset(rack, "Pset_DCM_Rack", {"Row": float(r_idx+1), "Index": float(cab_idx+1), "PowerRequiredKW": 10.0})
            related_elements.append(rack)

    crah_w = 1500.0
    crah_d = 900.0
    crah_h = 2200.0
    crah_coords = [
        (1500, 1050), (13500, 1050), (25500, 1050),
        (1500, 19950), (13500, 19950), (25500, 19950)
    ]
    for i, (cx, cy) in enumerate(crah_coords):
        crah = model.create_entity(
            "IfcDistributionFlowElement",
            GlobalId=ifcopenshell.guid.new(),
            Name=f"CRAH_{i+1}",
            ObjectType="CRAH",
            ObjectPlacement=create_placement(cx, cy, 0.0),
            Representation=create_box_shape(crah_w, crah_d, crah_h)
        )
        add_pset(crah, "Pset_DCM_Equipment", {"Type": "CRAH", "CoolingKW": 50.0})
        related_elements.append(crah)

    pdu_w = 1200.0
    pdu_d = 900.0
    pdu_h = 2000.0
    pdu_coords = [
        (7500, 1050), (19500, 1050),
        (7500, 19950), (19500, 19950)
    ]
    for i, (px, py) in enumerate(pdu_coords):
        pdu = model.create_entity(
            "IfcElectricDistributionBoard",
            GlobalId=ifcopenshell.guid.new(),
            Name=f"PDU_{i+1}",
            ObjectType="PDU",
            ObjectPlacement=create_placement(px, py, 0.0),
            Representation=create_box_shape(pdu_w, pdu_d, pdu_h)
        )
        add_pset(pdu, "Pset_DCM_Equipment", {"Type": "PDU", "DedicatedSpaceHeight": 1800.0})
        related_elements.append(pdu)

    for sx in range(2000, int(room_length), 3000):
        for sy in range(2000, int(room_width), 3000):
            sh = model.create_entity(
                "IfcFlowFitting",
                GlobalId=ifcopenshell.guid.new(),
                Name=f"SprinklerHead_{sx}_{sy}",
                ObjectType="SprinklerHead",
                ObjectPlacement=create_placement(sx, sy, clear_height),
                Representation=create_box_shape(200.0, 200.0, 100.0)
            )
            add_pset(sh, "Pset_DCM_FireProtection", {"DeflectorClearanceMin": 460.0})
            related_elements.append(sh)

    tray_segments = [
        {"start": (2000, 10500, 3200), "end": (25000, 10500, 3200), "dims": (23000, 600, 150), "name": "Tray_Main"},
        {"start": (6000, 4500, 3200), "end": (6000, 16500, 3200), "dims": (600, 12000, 150), "name": "Tray_Branch1"},
        {"start": (18000, 4500, 3200), "end": (18000, 16500, 3200), "dims": (600, 12000, 150), "name": "Tray_Branch2"}
    ]

    for seg in tray_segments:
        sx, sy, sz = seg["start"]
        ex, ey, ez = seg["end"]
        dx, dy, dz = seg["dims"]
        cx, cy, cz = (sx + ex)/2.0, (sy + ey)/2.0, (sz + ez)/2.0
        bx = max(dx, 200.0)
        by = max(dy, 200.0)
        bz = max(dz, 150.0)
        elem = model.create_entity(
            "IfcCableCarrierSegment",
            GlobalId=ifcopenshell.guid.new(),
            Name=seg["name"],
            ObjectType="CableTray",
            ObjectPlacement=create_placement(cx, cy, cz),
            Representation=create_box_shape(bx, by, bz)
        )
        add_pset(elem, "Pset_DCM_Service", {"ServiceType": "Telecom", "Elevation": cz})
        related_elements.append(elem)

    busway_segments = [
        {"start": (2000, 10200, 2900), "end": (25000, 10200, 2900), "dims": (23000, 300, 200), "name": "Busway_Main"},
        {"start": (9000, 4500, 2900), "end": (9000, 16500, 2900), "dims": (300, 12000, 200), "name": "Busway_Branch1"},
        {"start": (21000, 4500, 2900), "end": (21000, 16500, 2900), "dims": (300, 12000, 200), "name": "Busway_Branch2"}
    ]

    for seg in busway_segments:
        sx, sy, sz = seg["start"]
        ex, ey, ez = seg["end"]
        dx, dy, dz = seg["dims"]
        cx, cy, cz = (sx + ex)/2.0, (sy + ey)/2.0, (sz + ez)/2.0
        bx = max(dx, 200.0)
        by = max(dy, 200.0)
        bz = max(dz, 200.0)
        elem = model.create_entity(
            "IfcCableSegment",
            GlobalId=ifcopenshell.guid.new(),
            Name=seg["name"],
            ObjectType="Busway",
            ObjectPlacement=create_placement(cx, cy, cz),
            Representation=create_box_shape(bx, by, bz)
        )
        add_pset(elem, "Pset_DCM_Service", {"ServiceType": "Power", "Elevation": cz})
        related_elements.append(elem)

    chw_segments = [
        {"start": (1500, 1500, 2600), "end": (25500, 1500, 2600), "dims": (24000, 250, 250), "name": "CHW_SouthPerimeter"},
        {"start": (1500, 19500, 2600), "end": (25500, 19500, 2600), "dims": (24000, 250, 250), "name": "CHW_NorthPerimeter"},
        {"start": (1500, 1500, 2600), "end": (1500, 19500, 2600), "dims": (250, 18000, 250), "name": "CHW_WestConnector"},
        {"start": (25500, 1500, 2600), "end": (25500, 19500, 2600), "dims": (250, 18000, 250), "name": "CHW_EastConnector"}
    ]

    for seg in chw_segments:
        sx, sy, sz = seg["start"]
        ex, ey, ez = seg["end"]
        dx, dy, dz = seg["dims"]
        cx, cy, cz = (sx + ex)/2.0, (sy + ey)/2.0, (sz + ez)/2.0
        bx = max(dx, 250.0)
        by = max(dy, 250.0)
        bz = max(dz, 250.0)
        elem = model.create_entity(
            "IfcPipeSegment",
            GlobalId=ifcopenshell.guid.new(),
            Name=seg["name"],
            ObjectType="PipeSegment",
            ObjectPlacement=create_placement(cx, cy, cz),
            Representation=create_box_shape(bx, by, bz)
        )
        add_pset(elem, "Pset_DCM_Service", {"ServiceType": "ChilledWater", "Elevation": cz, "InsulationThickness": 25.4})
        related_elements.append(elem)

    model.create_entity(
        "IfcRelContainedInSpatialStructure",
        GlobalId=ifcopenshell.guid.new(),
        RelatingStructure=storey,
        RelatedElements=related_elements
    )

    try:
        ifcopenshell.validate.validate(model, express_rules=True)
        print("Model validated successfully with express_rules=True")
    except Exception as e:
        print("Validation warning/error:", e)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    model.write(OUT_PATH)
    print(f"Model successfully written to {OUT_PATH}")

if __name__ == "__main__":
    create_model()
