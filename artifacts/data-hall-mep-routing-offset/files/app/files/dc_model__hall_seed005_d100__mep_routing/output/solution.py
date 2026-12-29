import sys
import os
import math
import ifcopenshell
import numpy as np

def create_model(filepath):
    model = ifcopenshell.file(schema='IFC4')
    
    # Units (Millimetres)
    si_unit = model.create_entity('IfcSIUnit', UnitType='LENGTHUNIT', Prefix='MILLI', Name='METRE')
    unit_assignment = model.create_entity('IfcUnitAssignment', Units=[si_unit])
    
    project = model.create_entity('IfcProject',
        GlobalId=ifcopenshell.guid.new(),
        Name='Data Hall DC_Model Hall Seed 005 d100',
        UnitsInContext=unit_assignment
    )
    
    site = model.create_entity('IfcSite', GlobalId=ifcopenshell.guid.new(), Name='Data Hall Site')
    building = model.create_entity('IfcBuilding', GlobalId=ifcopenshell.guid.new(), Name='Data Hall Building')
    storey = model.create_entity('IfcBuildingStorey', GlobalId=ifcopenshell.guid.new(), Name='Ground Floor & Plenum', Elevation=0.0)
    
    def rel_agg(parent, child):
        model.create_entity('IfcRelAggregates',
            GlobalId=ifcopenshell.guid.new(),
            RelatingObject=parent,
            RelatedObjects=[child]
        )
    
    rel_agg(project, site)
    rel_agg(site, building)
    rel_agg(building, storey)
    
    # Context
    world_cs = model.create_entity('IfcAxis2Placement3D',
        Location=model.create_entity('IfcCartesianPoint', Coordinates=[0.0, 0.0, 0.0]),
        Axis=model.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0]),
        RefDirection=model.create_entity('IfcDirection', DirectionRatios=[1.0, 0.0, 0.0])
    )
    context = model.create_entity('IfcGeometricRepresentationContext',
        ContextIdentifier='Model',
        ContextType='Model',
        CoordinateSpaceDimension=3,
        Precision=1e-5,
        WorldCoordinateSystem=world_cs
    )
    
    subcontext = model.create_entity('IfcGeometricRepresentationSubContext',
        ContextIdentifier='Body',
        ContextType='Model',
        ParentContext=context,
        TargetView='MODEL_VIEW'
    )
    
    def create_extruded_box_representation(dx, dy, dz):
        half_x = max(dx / 2.0, 1.0)
        half_y = max(dy / 2.0, 1.0)
        p1 = model.create_entity('IfcCartesianPoint', Coordinates=[-half_x, -half_y])
        p2 = model.create_entity('IfcCartesianPoint', Coordinates=[half_x, -half_y])
        p3 = model.create_entity('IfcCartesianPoint', Coordinates=[half_x, half_y])
        p4 = model.create_entity('IfcCartesianPoint', Coordinates=[-half_x, half_y])
        
        polyline = model.create_entity('IfcPolyLine', Points=[p1, p2, p3, p4, p1])
        profile = model.create_entity('IfcArbitraryClosedProfileDef',
            ProfileType='AREA',
            OuterCurve=polyline
        )
        
        extruded_dir = model.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0])
        position = model.create_entity('IfcAxis2Placement3D',
            Location=model.create_entity('IfcCartesianPoint', Coordinates=[0.0, 0.0, 0.0]),
            Axis=model.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0]),
            RefDirection=model.create_entity('IfcDirection', DirectionRatios=[1.0, 0.0, 0.0])
        )
        
        solid = model.create_entity('IfcExtrudedAreaSolid',
            SweptArea=profile,
            Position=position,
            ExtrudedDirection=extruded_dir,
            Depth=max(dz, 1.0)
        )
        
        shape_rep = model.create_entity('IfcShapeRepresentation',
            ContextOfItems=subcontext,
            RepresentationIdentifier='Body',
            RepresentationType='SweptSolid',
            Items=[solid]
        )
        return model.create_entity('IfcProductDefinitionShape', Representations=[shape_rep])

    def create_element(ifc_class, name, dx, dy, dz, x, y, z, rot_z=0.0, predefined_type=None, object_type=None):
        tx, ty, tz = float(x) / 1000.0, float(y) / 1000.0, float(z) / 1000.0
        
        cos_r = math.cos(rot_z)
        sin_r = math.sin(rot_z)
        
        axis = model.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0])
        ref_dir = model.create_entity('IfcDirection', DirectionRatios=[cos_r, sin_r, 0.0])
        
        placement = model.create_entity('IfcLocalPlacement',
            PlacementRelTo=storey.ObjectPlacement,
            RelativePlacement=model.create_entity('IfcAxis2Placement3D',
                Location=model.create_entity('IfcCartesianPoint', Coordinates=[tx, ty, tz]),
                Axis=axis,
                RefDirection=ref_dir
            )
        )
        
        shape = create_extruded_box_representation(dx, dy, dz)
        
        kwargs = {
            'GlobalId': ifcopenshell.guid.new(),
            'Name': name,
            'ObjectPlacement': placement,
            'Representation': shape
        }
        
        if predefined_type:
            kwargs['PredefinedType'] = predefined_type
        if object_type:
            kwargs['ObjectType'] = object_type
            
        element = model.create_entity(ifc_class, **kwargs)
        
        model.create_entity('IfcRelContainedInSpatialStructure',
            GlobalId=ifcopenshell.guid.new(),
            RelatingStructure=storey,
            RelatedElements=[element]
        )
        return element

    # 1. Structural Columns (7200 grid with 150 mm offset)
    col_size = 400
    col_height = 4000
    for gx in [0, 7200, 14400, 21600, 27000]:
        for gy in [0, 7200, 14400, 21600, 24000]:
            create_element('IfcColumn', f'Column_X{gx}_Y{gy}', col_size, col_size, col_height, gx + 150, gy + 150, 0.0)

    # 2. 94 Cabinets (IfcFurniture / USERDEFINED / Rack)
    rack_w = 600
    rack_d = 1000
    rack_h = 2200
    
    num_rows = 6
    racks_per_row = 16
    rack_count = 0
    
    for r in range(num_rows):
        row_y = 3000 + r * 3200
        facing_angle = 0.0 if r % 2 == 0 else math.pi
        for i in range(racks_per_row):
            if rack_count >= 94:
                break
            rack_x = 2000 + i * 700
            create_element('IfcFurniture', f'Rack_{r+1}_{i+1}', rack_w, rack_d, rack_h, rack_x, row_y, 300.0, rot_z=facing_angle, predefined_type='USERDEFINED', object_type='Rack')
            rack_count += 1

    # 3. CRAHs & PDUs
    crah_w, crah_d, crah_h = 1800, 900, 2500
    pdu_w, pdu_d, pdu_h = 900, 900, 2200
    
    crah_positions = [
        (1000, 1000, 0.0), (13500, 1000, 0.0), (25000, 1000, 0.0),
        (1000, 22000, 0.0), (13500, 22000, 0.0), (25000, 22000, 0.0)
    ]
    for idx, (cx, cy, cz) in enumerate(crah_positions):
        create_element('IfcFlowMovingDevice', f'CRAH_{idx+1}', crah_w, crah_d, crah_h, cx, cy, cz, object_type='CRAH')

    pdu_positions = [
        (5000, 12000, 300.0), (22000, 12000, 300.0)
    ]
    for idx, (px, py, pz) in enumerate(pdu_positions):
        create_element('IfcElectricDistributionBoard', f'PDU_{idx+1}', pdu_w, pdu_d, pdu_h, px, py, pz, object_type='PDU')

    # 4. Containment Pathways & Overhead Services
    tray_w, tray_h = 600, 150
    bus_w, bus_h = 300, 150
    pipe_d = 200
    
    create_element('IfcCableCarrierSegment', 'Tray_Main', 25000, tray_w, tray_h, 1000, 12000, 3200, object_type='CableTray')
    create_element('IfcEnergyConversionDevice', 'Busway_Main', 25000, bus_w, bus_h, 1000, 12500, 3500, object_type='Busway')
    create_element('IfcPipeSegment', 'CHW_Main_1', 10000, pipe_d, pipe_d, 1000, 18000, 2900, object_type='ChilledWaterPipe')
    create_element('IfcPipeSegment', 'CHW_Main_2', 10000, pipe_d, pipe_d, 12000, 18000, 2900, object_type='ChilledWaterPipe')

    for r in range(num_rows):
        row_y = 3000 + r * 3200
        create_element('IfcCableCarrierSegment', f'Tray_Row_{r+1}', 12000, 300, 100, 2000, row_y, 3100, object_type='CableTrayDrop')
        create_element('IfcEnergyConversionDevice', f'Busway_Row_{r+1}', 12000, 200, 100, 2000, row_y + 300, 3400, object_type='BuswayDrop')
        create_element('IfcPipeSegment', f'CHW_Row_{r+1}', 12000, 150, 150, 2000, row_y - 300, 2800, object_type='ChilledWaterDrop')

    for sx in range(2000, 26000, 1400):
        create_element('IfcBuildingElementProxy', f'Support_{sx}', 200, 800, 400, sx, 12000, 3600, object_type='Hanger/Support')

    # 5. Sprinkler Heads (104 heads)
    spr_z = 3900
    spr_x_coords = np.linspace(1500, 25500, 13)
    spr_y_coords = np.linspace(1500, 22500, 8)
    
    spr_count = 0
    for sx in spr_x_coords:
        for sy in spr_y_coords:
            if spr_count < 104:
                create_element('IfcFlowTerminal', f'Sprinkler_{spr_count+1}', 100, 100, 100, sx, sy, spr_z, object_type='SprinklerHead')
                spr_count += 1

    print(f"Model successfully built with {rack_count} racks, {len(crah_positions)} CRAHs, {len(pdu_positions)} PDUs, {spr_count} sprinklers, and all MEP services.")
    return model

if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else 'output/model.ifc'
    os.makedirs(os.path.dirname(path), exist_ok=True)
    model = create_model(path)
    model.write(path)
    print(f"Wrote IFC to {path}")
