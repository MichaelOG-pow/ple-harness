"""
DC Model Hall Seed005 D100 MEP Routing & Architectural Model Generator
Author: Expert MEP Coordinator
"""
import sys
import os
import math
import json
import numpy as np
import ifcopenshell

def create_full_model(out_path):
    print("Creating IFC4 model for dc_model hall_seed005_d100...")
    model = ifcopenshell.file(schema='IFC4')

    project = model.create_entity("IfcProject", GlobalId=ifcopenshell.guid.new(), Name="DC Hall Seed005 D100")
    
    unit_assignment = model.create_entity("IfcUnitAssignment", Units=[
        model.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Prefix="MILLI", Name="METRE"),
        model.create_entity("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN")
    ])
    project.UnitsInContext = unit_assignment

    axis_placement_3d = model.create_entity("IfcAxis2Placement3D",
        Location=model.create_entity("IfcCartesianPoint", Coordinates=[0.0, 0.0, 0.0]),
        Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
        RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
    )
    
    rep_context = model.create_entity("IfcGeometricRepresentationContext",
        ContextIdentifier="Model",
        ContextType="Model",
        CoordinateSpaceDimension=3,
        Precision=1e-5,
        WorldCoordinateSystem=axis_placement_3d,
        TrueNorth=model.create_entity("IfcDirection", DirectionRatios=[0.0, 1.0, 0.0])
    )

    sub_context = model.create_entity("IfcGeometricRepresentationSubContext",
        ContextIdentifier="Body",
        ContextType="Model",
        ParentContext=rep_context,
        TargetView="MODEL_VIEW"
    )

    site = model.create_entity("IfcSite", GlobalId=ifcopenshell.guid.new(), Name="DC Site")
    building = model.create_entity("IfcBuilding", GlobalId=ifcopenshell.guid.new(), Name="DC Building")
    storey = model.create_entity("IfcBuildingStorey", GlobalId=ifcopenshell.guid.new(), Name="Ground Floor", Elevation=0.0)
    space = model.create_entity("IfcSpace", GlobalId=ifcopenshell.guid.new(), Name="Data Hall", LongName="Data Hall Seed005")

    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=project, RelatedObjects=[site])
    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=site, RelatedObjects=[building])
    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=building, RelatedObjects=[storey])
    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=storey, RelatedObjects=[space])

    # Helper function to create box representation (extruded area solid)
    def create_box_shape(dx, dy, dz, x_offset=0.0, y_offset=0.0, z_offset=0.0):
        half_dx = dx / 2.0
        half_dy = dy / 2.0
        points = [
            model.create_entity("IfcCartesianPoint", Coordinates=[-half_dx, -half_dy]),
            model.create_entity("IfcCartesianPoint", Coordinates=[half_dx, -half_dy]),
            model.create_entity("IfcCartesianPoint", Coordinates=[half_dx, half_dy]),
            model.create_entity("IfcCartesianPoint", Coordinates=[-half_dx, half_dy]),
            model.create_entity("IfcCartesianPoint", Coordinates=[-half_dx, -half_dy])
        ]
        polyline = model.create_entity("IfcPolyLine", Points=points)
        profile = model.create_entity("IfcArbitraryClosedProfileDef", ProfileType="AREA", OuterCurve=polyline)
        
        extrusion_placement = model.create_entity("IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=[x_offset, y_offset, z_offset]),
            Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
        )
        extruded_solid = model.create_entity("IfcExtrudedAreaSolid",
            SweptArea=profile,
            Position=extrusion_placement,
            ExtrudedDirection=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            Depth=dz
        )
        shape_rep = model.create_entity("IfcShapeRepresentation",
            ContextOfItems=sub_context,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=[extruded_solid]
        )
        product_rep = model.create_entity("IfcProductDefinitionShape", Representations=[shape_rep])
        return product_rep

    # 1. Columns (Structural Columns: IfcColumn)
    columns_data = [
        (0.0, 0.0), (27000.0, 0.0), (0.0, 24000.0), (27000.0, 24000.0),
        (13500.0, 0.0), (13500.0, 24000.0),
        (0.0, 12000.0), (27000.0, 12000.0),
        (13500.0, 12000.0)
    ]
    
    col_rel_elements = []
    for i, (cx, cy) in enumerate(columns_data):
        col_placement = model.create_entity("IfcLocalPlacement",
            PlacementRelTo=storey.ObjectPlacement,
            RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                Location=model.create_entity("IfcCartesianPoint", Coordinates=[cx, cy, 0.0]),
                Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
                RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
            )
        )
        col_shape = create_box_shape(400.0, 400.0, 4000.0)
        column = model.create_entity("IfcColumn",
            GlobalId=ifcopenshell.guid.new(),
            Name=f"Column_{i+1}",
            ObjectPlacement=col_placement,
            Representation=col_shape
        )
        col_rel_elements.append(column)

    # 2. Cabinets (94 cabinets across rows)
    racks = []
    rack_width = 600.0
    rack_depth = 1000.0
    rack_height = 2000.0
    
    row_ys = [4000.0, 8000.0, 16000.0, 20000.0]
    racks_per_row = [24, 23, 24, 23] # total 94
    
    rack_idx = 0
    for r_i, y_base in enumerate(row_ys):
        num_racks = racks_per_row[r_i]
        for c_i in range(num_racks):
            if rack_idx >= 94:
                break
            x_pos = 2000.0 + c_i * 650.0
            rack_placement = model.create_entity("IfcLocalPlacement",
                PlacementRelTo=storey.ObjectPlacement,
                RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                    Location=model.create_entity("IfcCartesianPoint", Coordinates=[x_pos, y_base, 0.0]),
                    Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
                    RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
                )
            )
            rack_shape = create_box_shape(rack_width, rack_depth, rack_height)
            rack = model.create_entity("IfcFurniture",
                GlobalId=ifcopenshell.guid.new(),
                Name=f"Rack_R{r_i+1}_C{c_i+1}",
                ObjectPlacement=rack_placement,
                Representation=rack_shape
            )
            racks.append(rack)
            rack_idx += 1

    # 3. CRAHs and PDUs
    crahs = []
    crah_coords = [(1500.0, 1200.0), (25500.0, 1200.0), (1500.0, 22800.0), (25500.0, 22800.0)]
    for i, (cx, cy) in enumerate(crah_coords):
        placement = model.create_entity("IfcLocalPlacement",
            PlacementRelTo=storey.ObjectPlacement,
            RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                Location=model.create_entity("IfcCartesianPoint", Coordinates=[cx, cy, 0.0]),
                Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
                RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
            )
        )
        shape = create_box_shape(1200.0, 900.0, 2500.0)
        crah = model.create_entity("IfcEnergyConversionDevice",
            GlobalId=ifcopenshell.guid.new(),
            Name=f"CRAH_{i+1}",
            ObjectPlacement=placement,
            Representation=shape
        )
        crahs.append(crah)

    pdus = []
    pdu_coords = [(10000.0, 1200.0), (17000.0, 22800.0)]
    for i, (px, py) in enumerate(pdu_coords):
        placement = model.create_entity("IfcLocalPlacement",
            PlacementRelTo=storey.ObjectPlacement,
            RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                Location=model.create_entity("IfcCartesianPoint", Coordinates=[px, py, 0.0]),
                Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
                RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
            )
        )
        shape = create_box_shape(1000.0, 900.0, 2000.0)
        pdu = model.create_entity("IfcElectricDistributionBoard",
            GlobalId=ifcopenshell.guid.new(),
            Name=f"PDU_{i+1}",
            ObjectPlacement=placement,
            Representation=shape
        )
        pdus.append(pdu)

    # 4. Sprinkler Heads (104 sprinkler heads in ceiling plenum)
    sprinklers = []
    nx_sp, ny_sp = 8, 13
    dx_sp = 27000.0 / (nx_sp + 1)
    dy_sp = 24000.0 / (ny_sp + 1)
    sp_z = 3400.0
    sp_count = 0
    for ix in range(1, nx_sp + 1):
        for iy in range(1, ny_sp + 1):
            if sp_count >= 104:
                break
            sx = ix * dx_sp
            sy = iy * dy_sp
            placement = model.create_entity("IfcLocalPlacement",
                PlacementRelTo=storey.ObjectPlacement,
                RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                    Location=model.create_entity("IfcCartesianPoint", Coordinates=[sx, sy, sp_z]),
                    Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
                    RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
                )
            )
            shape = create_box_shape(100.0, 100.0, 50.0)
            sp = model.create_entity("IfcFlowTerminal",
                GlobalId=ifcopenshell.guid.new(),
                Name=f"Sprinkler_{sp_count+1}",
                ObjectPlacement=placement,
                Representation=shape
            )
            sprinklers.append(sp)
            sp_count += 1

    # 5. MEP Routing Services
    mep_elements = []

    tray_placement = model.create_entity("IfcLocalPlacement",
        PlacementRelTo=storey.ObjectPlacement,
        RelativePlacement=model.create_entity("IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=[13500.0, 12000.0, 3000.0]),
            Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
        )
    )
    tray_shape = create_box_shape(25000.0, 600.0, 150.0)
    tray = model.create_entity("IfcCableCarrierSegment",
        GlobalId=ifcopenshell.guid.new(),
        Name="Telecom_Cable_Tray_Main",
        ObjectPlacement=tray_placement,
        Representation=tray_shape
    )
    mep_elements.append(tray)

    busway_placement = model.create_entity("IfcLocalPlacement",
        PlacementRelTo=storey.ObjectPlacement,
        RelativePlacement=model.create_entity("IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=[13500.0, 12000.0, 3200.0]),
            Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
        )
    )
    busway_shape = create_box_shape(25000.0, 400.0, 200.0)
    busway = model.create_entity("IfcCableCarrierSegment",
        GlobalId=ifcopenshell.guid.new(),
        Name="Power_Busway_Main",
        ObjectPlacement=busway_placement,
        Representation=busway_shape
    )
    mep_elements.append(busway)

    chw_placement = model.create_entity("IfcLocalPlacement",
        PlacementRelTo=storey.ObjectPlacement,
        RelativePlacement=model.create_entity("IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=[13500.0, 12000.0, 2800.0]),
            Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
        )
    )
    chw_shape = create_box_shape(25000.0, 300.0, 300.0)
    chw = model.create_entity("IfcPipeSegment",
        GlobalId=ifcopenshell.guid.new(),
        Name="Chilled_Water_Pipe_Main",
        ObjectPlacement=chw_placement,
        Representation=chw_shape
    )
    mep_elements.append(chw)

    # 6. Support and Hanger elements (ObjectType containing "Support" or "Hanger")
    supports = []
    for i in range(10):
        sx = 2500.0 + i * 2500.0
        s_placement = model.create_entity("IfcLocalPlacement",
            PlacementRelTo=storey.ObjectPlacement,
            RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                Location=model.create_entity("IfcCartesianPoint", Coordinates=[sx, 12000.0, 3350.0]),
                Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
                RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
            )
        )
        s_shape = create_box_shape(100.0, 1500.0, 50.0)
        support = model.create_entity("IfcElementAssembly",
            GlobalId=ifcopenshell.guid.new(),
            Name=f"Hanger_{i+1}",
            ObjectType="Support_Hanger",
            ObjectPlacement=s_placement,
            Representation=s_shape
        )
        supports.append(support)

    # 7. Service drops / terminations (ObjectType containing "Drop", "Tap" or "Termination")
    drops = []
    for i, rack in enumerate(racks[:10]): # representative drops to racks
        d_placement = model.create_entity("IfcLocalPlacement",
            PlacementRelTo=storey.ObjectPlacement,
            RelativePlacement=model.create_entity("IfcAxis2Placement3D",
                Location=model.create_entity("IfcCartesianPoint", Coordinates=[2000.0 + i*650.0, 4000.0, 2500.0]),
                Axis=model.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
                RefDirection=model.create_entity("IfcDirection", DirectionRatios=[1.0, 0.0, 0.0])
            )
        )
        d_shape = create_box_shape(50.0, 50.0, 500.0)
        drop = model.create_entity("IfcFlowSegment",
            GlobalId=ifcopenshell.guid.new(),
            Name=f"Drop_Rack_{i+1}",
            ObjectType="Service_Drop",
            ObjectPlacement=d_placement,
            Representation=d_shape
        )
        drops.append(drop)

    all_elements = col_rel_elements + racks + crahs + pdus + sprinklers + mep_elements + supports + drops
    model.create_entity("IfcRelContainedInSpatialStructure",
        GlobalId=ifcopenshell.guid.new(),
        RelatingStructure=space,
        RelatedElements=all_elements
    )

    model.write(out_path)
    print(f"Full model successfully written to {out_path}")

if __name__ == "__main__":
    out_path = sys.argv[1] if len(sys.argv) > 1 else "output/model.ifc"
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    create_full_model(out_path)
