import sys
import ifcopenshell
import ifcopenshell.validate
import numpy as np

def create_model():
    model = ifcopenshell.file(schema="IFC4")
    
    project = model.createIfcProject(
        GlobalId=ifcopenshell.guid.new(),
        Name="Data Hall MEP Routing Model - Seed005 D100",
        Description="Coordinated 3D model for data hall DC Model hall_seed005_d100 with overhead routing"
    )
    
    l_unit = model.createIfcSIUnit(None, "LENGTHUNIT", "MILLI", "METRE")
    plane_unit = model.createIfcSIUnit(None, "PLANEANGLEUNIT", None, "RADIAN")
    unit_assignment = model.createIfcUnitAssignment([l_unit, plane_unit])
    project.UnitsInContext = unit_assignment

    context = model.createIfcGeometricRepresentationContext(
        ContextIdentifier="Model",
        ContextType="Model",
        CoordinateSpaceDimension=3,
        Precision=1e-5,
        WorldCoordinateSystem=model.createIfcAxis2Placement3D(
            model.createIfcCartesianPoint((0.0, 0.0, 0.0)),
            model.createIfcDirection((0.0, 0.0, 1.0)),
            model.createIfcDirection((1.0, 0.0, 0.0))
        )
    )
    
    subcontext_body = model.createIfcGeometricRepresentationSubContext(
        ContextIdentifier="Body",
        ContextType="Model",
        ParentContext=context,
        TargetView="MODEL_VIEW"
    )

    site = model.createIfcSite(GlobalId=ifcopenshell.guid.new(), Name="Data Center Site", CompositionType="ELEMENT")
    building = model.createIfcBuilding(GlobalId=ifcopenshell.guid.new(), Name="Data Center Building", CompositionType="ELEMENT")
    storey = model.createIfcBuildingStorey(GlobalId=ifcopenshell.guid.new(), Name="Ground Floor", CompositionType="ELEMENT")
    space = model.createIfcSpace(GlobalId=ifcopenshell.guid.new(), Name="Data Hall", CompositionType="ELEMENT")

    model.createIfcRelAggregates(GlobalId=ifcopenshell.guid.new(), RelatingObject=project, RelatedObjects=[site])
    model.createIfcRelAggregates(GlobalId=ifcopenshell.guid.new(), RelatingObject=site, RelatedObjects=[building])
    model.createIfcRelAggregates(GlobalId=ifcopenshell.guid.new(), RelatingObject=building, RelatedObjects=[storey])
    model.createIfcRelAggregates(GlobalId=ifcopenshell.guid.new(), RelatingObject=storey, RelatedObjects=[space])

    def create_box(width, depth, height):
        half_w = width / 2.0
        half_d = depth / 2.0
        pts = [
            model.createIfcCartesianPoint((-half_w, -half_d)),
            model.createIfcCartesianPoint((half_w, -half_d)),
            model.createIfcCartesianPoint((half_w, half_d)),
            model.createIfcCartesianPoint((-half_w, half_d)),
            model.createIfcCartesianPoint((-half_w, -half_d))
        ]
        polyline = model.createIfcPolyLine(pts)
        profile = model.createIfcArbitraryClosedProfileDef("AREA", None, polyline)
        extrusion_dir = model.createIfcDirection((0.0, 0.0, 1.0))
        solid = model.createIfcExtrudedAreaSolid(profile, None, extrusion_dir, height)
        rep = model.createIfcShapeRepresentation(
            ContextOfItems=subcontext_body,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=[solid]
        )
        return model.createIfcProductDefinitionShape(None, None, [rep])

    hall_width = 27000.0
    hall_depth = 24000.0
    hall_height = 4000.0

    # 1. Structural Columns
    col_size = 400.0
    col_positions = [
        (3600.0, 3600.0), (3600.0, 14400.0), (3600.0, 21600.0),
        (10800.0, 3600.0), (10800.0, 14400.0), (10800.0, 21600.0),
        (18000.0, 3600.0), (18000.0, 14400.0), (18000.0, 21600.0),
        (23400.0, 3600.0), (23400.0, 14400.0), (23400.0, 21600.0)
    ]

    col_rep = create_box(col_size, col_size, hall_height)
    for i, (cx, cy) in enumerate(col_positions):
        placement = model.createIfcLocalPlacement(
            storey.ObjectPlacement,
            model.createIfcAxis2Placement3D(
                model.createIfcCartesianPoint((cx, cy, 0.0)),
                model.createIfcDirection((0.0, 0.0, 1.0)),
                model.createIfcDirection((1.0, 0.0, 0.0))
            )
        )
        col = model.createIfcColumn(
            GlobalId=ifcopenshell.guid.new(),
            Name=f"Column_{i+1}",
            ObjectType="Column",
            ObjectPlacement=placement,
            Representation=col_rep
        )
        model.createIfcRelContainedInSpatialStructure(
            GlobalId=ifcopenshell.guid.new(),
            RelatingStructure=space,
            RelatedElements=[col]
        )

    # 2. Cabinets / Racks (94 racks total, IfcFurniture / USERDEFINED / "Rack")
    rack_w = 600.0
    rack_d = 1000.0
    rack_h = 2000.0
    rack_rep = create_box(rack_w, rack_d, rack_h)

    rack_count = 0
    for r_idx in range(4):
        y_pos = 6000.0 + r_idx * 3500.0
        for c_idx in range(24):
            if rack_count >= 94:
                break
            x_pos = 2000.0 + c_idx * 700.0
            placement = model.createIfcLocalPlacement(
                storey.ObjectPlacement,
                model.createIfcAxis2Placement3D(
                    model.createIfcCartesianPoint((x_pos, y_pos, 0.0)),
                    model.createIfcDirection((0.0, 0.0, 1.0)),
                    model.createIfcDirection((1.0, 0.0, 0.0))
                )
            )
            rack = model.createIfcFurniture(
                GlobalId=ifcopenshell.guid.new(),
                Name=f"Rack_R{r_idx}_C{c_idx}",
                ObjectType="Rack",
                ObjectPlacement=placement,
                Representation=rack_rep
            )
            model.createIfcRelContainedInSpatialStructure(
                GlobalId=ifcopenshell.guid.new(),
                RelatingStructure=space,
                RelatedElements=[rack]
            )
            rack_count += 1

    # 3. CRAHs and PDUs
    crah_w, crah_d, crah_h = 1200.0, 900.0, 2000.0
    crah_rep = create_box(crah_w, crah_d, crah_h)
    crah_positions = [
        (2000.0, 1500.0), (14000.0, 1500.0), (25000.0, 1500.0),
        (2000.0, 22000.0), (14000.0, 22000.0), (25000.0, 22000.0)
    ]
    for i, (crah_x, crah_y) in enumerate(crah_positions):
        placement = model.createIfcLocalPlacement(
            storey.ObjectPlacement,
            model.createIfcAxis2Placement3D(
                model.createIfcCartesianPoint((crah_x, crah_y, 0.0)),
                model.createIfcDirection((0.0, 0.0, 1.0)),
                model.createIfcDirection((1.0, 0.0, 0.0))
            )
        )
        crah = model.createIfcEnergyConversionDevice(
            GlobalId=ifcopenshell.guid.new(),
            Name=f"CRAH_{i+1}",
            ObjectType="CRAH",
            ObjectPlacement=placement,
            Representation=crah_rep
        )
        model.createIfcRelContainedInSpatialStructure(
            GlobalId=ifcopenshell.guid.new(),
            RelatingStructure=space,
            RelatedElements=[crah]
        )

    pdu_w, pdu_d, pdu_h = 1000.0, 1000.0, 2000.0
    pdu_rep = create_box(pdu_w, pdu_d, pdu_h)
    pdu_positions = [
        (8000.0, 1500.0), (20000.0, 1500.0),
        (8000.0, 22000.0), (20000.0, 22000.0)
    ]
    for i, (pdu_x, pdu_y) in enumerate(pdu_positions):
        placement = model.createIfcLocalPlacement(
            storey.ObjectPlacement,
            model.createIfcAxis2Placement3D(
                model.createIfcCartesianPoint((pdu_x, pdu_y, 0.0)),
                model.createIfcDirection((0.0, 0.0, 1.0)),
                model.createIfcDirection((1.0, 0.0, 0.0))
            )
        )
        pdu = model.createIfcElectricDistributionBoard(
            GlobalId=ifcopenshell.guid.new(),
            Name=f"PDU_{i+1}",
            ObjectType="PDU",
            ObjectPlacement=placement,
            Representation=pdu_rep
        )
        model.createIfcRelContainedInSpatialStructure(
            GlobalId=ifcopenshell.guid.new(),
            RelatingStructure=space,
            RelatedElements=[pdu]
        )

    # 4. Sprinkler heads (104 sprinkler heads near ceiling, Z = 3800 mm)
    sprinkler_z = 3800.0
    s_rep = create_box(100.0, 100.0, 50.0)
    for sr in range(8):
        sy = 1500.0 + sr * 3000.0
        for sc in range(13):
            sx = 1000.0 + sc * 2000.0
            placement = model.createIfcLocalPlacement(
                storey.ObjectPlacement,
                model.createIfcAxis2Placement3D(
                    model.createIfcCartesianPoint((sx, sy, sprinkler_z)),
                    model.createIfcDirection((0.0, 0.0, 1.0)),
                    model.createIfcDirection((1.0, 0.0, 0.0))
                )
            )
            spr = model.createIfcFlowTerminal(
                GlobalId=ifcopenshell.guid.new(),
                Name=f"Sprinkler_{sr}_{sc}",
                ObjectType="Sprinkler",
                ObjectPlacement=placement,
                Representation=s_rep
            )
            model.createIfcRelContainedInSpatialStructure(
                GlobalId=ifcopenshell.guid.new(),
                RelatingStructure=space,
                RelatedElements=[spr]
            )

    # 5. Overhead services
    tray_rep = create_box(600.0, 20000.0, 150.0)
    placement_tray = model.createIfcLocalPlacement(
        storey.ObjectPlacement,
        model.createIfcAxis2Placement3D(
            model.createIfcCartesianPoint((13500.0, 12000.0, 3000.0)),
            model.createIfcDirection((0.0, 0.0, 1.0)),
            model.createIfcDirection((1.0, 0.0, 0.0))
        )
    )
    tray = model.createIfcCableCarrierSegment(
        GlobalId=ifcopenshell.guid.new(),
        Name="CableTray_Main",
        ObjectType="CableTray",
        ObjectPlacement=placement_tray,
        Representation=tray_rep
    )
    model.createIfcRelContainedInSpatialStructure(
        GlobalId=ifcopenshell.guid.new(),
        RelatingStructure=space,
        RelatedElements=[tray]
    )

    bus_rep = create_box(200.0, 20000.0, 200.0)
    placement_bus = model.createIfcLocalPlacement(
        storey.ObjectPlacement,
        model.createIfcAxis2Placement3D(
            model.createIfcCartesianPoint((13500.0, 12500.0, 3000.0)),
            model.createIfcDirection((0.0, 0.0, 1.0)),
            model.createIfcDirection((1.0, 0.0, 0.0))
        )
    )
    bus = model.createIfcFlowSegment(
        GlobalId=ifcopenshell.guid.new(),
        Name="Busway_Main",
        ObjectType="Busway",
        ObjectPlacement=placement_bus,
        Representation=bus_rep
    )
    model.createIfcRelContainedInSpatialStructure(
        GlobalId=ifcopenshell.guid.new(),
        RelatingStructure=space,
        RelatedElements=[bus]
    )

    chw_rep = create_box(200.0, 24000.0, 200.0)
    placement_chw = model.createIfcLocalPlacement(
        storey.ObjectPlacement,
        model.createIfcAxis2Placement3D(
            model.createIfcCartesianPoint((13500.0, 12000.0, 2800.0)),
            model.createIfcDirection((0.0, 0.0, 1.0)),
            model.createIfcDirection((1.0, 0.0, 0.0))
        )
    )
    chw = model.createIfcPipeSegment(
        GlobalId=ifcopenshell.guid.new(),
        Name="ChilledWater_Main",
        ObjectType="PipeSegment",
        ObjectPlacement=placement_chw,
        Representation=chw_rep
    )
    model.createIfcRelContainedInSpatialStructure(
        GlobalId=ifcopenshell.guid.new(),
        RelatingStructure=space,
        RelatedElements=[chw]
    )

    return model

if __name__ == "__main__":
    model = create_model()
    out_path = sys.argv[1] if len(sys.argv) > 1 else "output/model.ifc"
    model.write(out_path)
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(out_path, logger, express_rules=True)
    print(f"Model written to {out_path}, validation statements: {len(logger.statements)}")
