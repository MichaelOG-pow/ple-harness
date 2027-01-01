import sys
import os
import ifcopenshell
import numpy as np

def create_block(model, x, y, z, dx, dy, dz, name, ifc_class="IfcBuildingElementProxy", psets=None):
    profile = model.create_entity("IfcRectangleProfileDef",
        ProfileType="AREA",
        Position=model.create_entity("IfcAxis2Placement2D", Location=model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0))),
        XDim=float(dx),
        YDim=float(dy)
    )
    
    extrusion_dir = model.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0))
    solid = model.create_entity("IfcExtrudedAreaSolid",
        SweptArea=profile,
        Position=model.create_entity("IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)),
            Axis=model.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0)),
            RefDirection=model.create_entity("IfcDirection", DirectionRatios=(1.0, 0.0, 0.0))
        ),
        ExtrudedDirection=extrusion_dir,
        Depth=float(dz)
    )
    
    sub_context = model.by_type("IfcGeometricRepresentationSubContext")[0]
    shape_repr = model.create_entity("IfcShapeRepresentation",
        ContextOfItems=sub_context,
        RepresentationIdentifier="Body",
        RepresentationType="SweptSolid",
        Items=[solid]
    )
    product_repr = model.create_entity("IfcProductDefinitionShape", Representations=[shape_repr])
    
    placement = model.create_entity("IfcLocalPlacement",
        PlacementRelTo=None,
        RelativePlacement=model.create_entity("IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=(float(x), float(y), float(z))),
            Axis=model.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0)),
            RefDirection=model.create_entity("IfcDirection", DirectionRatios=(1.0, 0.0, 0.0))
        )
    )
    
    kwargs = {
        "GlobalId": ifcopenshell.guid.new(),
        "Name": name,
        "ObjectPlacement": placement,
        "Representation": product_repr
    }
    
    element = model.create_entity(ifc_class, **kwargs)
    
    if psets:
        for pset_name, props in psets.items():
            prop_list = []
            for prop_name, prop_val in props.items():
                if isinstance(prop_val, float):
                    p = model.create_entity("IfcPropertySingleValue", Name=prop_name, NominalValue=model.create_entity("IfcReal", prop_val))
                elif isinstance(prop_val, int):
                    p = model.create_entity("IfcPropertySingleValue", Name=prop_name, NominalValue=model.create_entity("IfcInteger", prop_val))
                else:
                    p = model.create_entity("IfcPropertySingleValue", Name=prop_name, NominalValue=model.create_entity("IfcLabel", str(prop_val)))
                prop_list.append(p)
            pset = model.create_entity("IfcPropertySet", GlobalId=ifcopenshell.guid.new(), Name=pset_name, HasProperties=prop_list)
            model.create_entity("IfcRelDefinesByProperties", GlobalId=ifcopenshell.guid.new(), RelatedObjects=[element], RelatingPropertyDefinition=pset)
            
    return element

def build_data_hall(out_path):
    model = ifcopenshell.file(schema="IFC4")
    
    project = model.create_entity("IfcProject", GlobalId=ifcopenshell.guid.new(), Name="Data Hall MEP Routing")
    unit_assignment = model.create_entity("IfcUnitAssignment", Units=[
        model.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Prefix="MILLI", Name="METRE"),
        model.create_entity("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN")
    ])
    project.UnitsInContext = unit_assignment

    context = model.create_entity("IfcGeometricRepresentationContext",
        ContextType="Model",
        CoordinateSpaceDimension=3,
        Precision=0.01,
        WorldCoordinateSystem=model.create_entity("IfcAxis2Placement3D",
            Location=model.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)),
            Axis=model.create_entity("IfcDirection", DirectionRatios=(0.0, 0.0, 1.0)),
            RefDirection=model.create_entity("IfcDirection", DirectionRatios=(1.0, 0.0, 0.0))
        )
    )

    sub_context = model.create_entity("IfcGeometricRepresentationSubContext",
        ContextIdentifier="Body",
        ContextType="Model",
        ParentContext=context,
        TargetView="MODEL_VIEW"
    )

    site = model.create_entity("IfcSite", GlobalId=ifcopenshell.guid.new(), Name="Site")
    building = model.create_entity("IfcBuilding", GlobalId=ifcopenshell.guid.new(), Name="Data Center Building")
    storey = model.create_entity("IfcBuildingStorey", GlobalId=ifcopenshell.guid.new(), Name="Data Hall Floor", Elevation=0.0)

    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=project, RelatedObjects=[site])
    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=site, RelatedObjects=[building])
    model.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.new(), RelatingObject=building, RelatedObjects=[storey])

    elements = []

    room_dz = 4000.0
    
    # Columns
    col_size = 500.0
    cols_pos = [
        (2000.0, 2000.0),
        (24500.0, 2000.0),
        (2000.0, 18500.0),
        (24500.0, 18500.0)
    ]
    for i, (cx, cy) in enumerate(cols_pos):
        el = create_block(model, cx, cy, 0.0, col_size, col_size, room_dz, f"Column_{i+1}", ifc_class="IfcColumn",
                          psets={"Pset_DCM_Element": {"ServiceType": "Structural", "Critical": True}})
        elements.append(el)

    # CRAH Units
    crahs = [
        (5000.0, 500.0, 1800.0, 900.0),
        (12000.0, 500.0, 1800.0, 900.0),
        (19000.0, 500.0, 1800.0, 900.0),
        (5000.0, 19600.0, 1800.0, 900.0),
        (12000.0, 19600.0, 1800.0, 900.0),
        (19000.0, 19600.0, 1800.0, 900.0),
        (500.0, 8000.0, 900.0, 1800.0),
        (25600.0, 8000.0, 900.0, 1800.0),
    ]
    for i, (cx, cy, cdx, cdy) in enumerate(crahs):
        el = create_block(model, cx, cy, 0.0, cdx, cdy, 2500.0, f"CRAH_{i+1}", ifc_class="IfcEnergyConversionDevice",
                          psets={"Pset_DCM_Element": {"ServiceType": "Cooling", "CRAH": True}})
        elements.append(el)

    # PDUs
    pdus = [
        (3000.0, 3000.0),
        (22000.0, 3000.0),
        (3000.0, 17000.0),
        (22000.0, 17000.0)
    ]
    for i, (px, py) in enumerate(pdus):
        el = create_block(model, px, py, 0.0, 1200.0, 1000.0, 2000.0, f"PDU_{i+1}", ifc_class="IfcElectricDistributionBoard",
                          psets={"Pset_DCM_Element": {"ServiceType": "Power", "PDU": True}})
        elements.append(el)

    # Racks
    rack_w, rack_d, rack_h = 600.0, 1000.0, 2200.0
    num_rows = 8
    racks_per_row = 16
    start_x = 4000.0
    start_y = 5000.0
    row_spacing = 1500.0
    
    for r in range(num_rows):
        ry = start_y + r * (rack_d + row_spacing)
        for c in range(racks_per_row):
            rx = start_x + c * rack_w
            el = create_block(model, rx, ry, 0.0, rack_w, rack_d, rack_h, f"Rack_{r+1}_{c+1}", ifc_class="IfcFurniture",
                              psets={"Pset_DCM_Element": {"ServiceType": "IT", "Row": r+1, "Cabinet": c+1}})
            elements.append(el)

    # Overhead Services Routing
    busway = create_block(model, 3500.0, 4500.0, 3600.0, 20000.0, 300.0, 200.0, "Busway_Main", ifc_class="IfcCableCarrierSegment",
                          psets={"Pset_DCM_Element": {"Service": "Power", "Busway": True}})
    elements.append(busway)

    tray = create_block(model, 3500.0, 4000.0, 3600.0, 20000.0, 400.0, 150.0, "CableTray_Main", ifc_class="IfcCableCarrierSegment",
                        psets={"Pset_DCM_Element": {"Service": "Telecom", "Tray": True}})
    elements.append(tray)

    chw_pipe = create_block(model, 3500.0, 3500.0, 3200.0, 20000.0, 250.0, 250.0, "CHW_Pipe_Main", ifc_class="IfcPipeSegment",
                            psets={"Pset_DCM_Element": {"Service": "Cooling", "CHW": True}})
    elements.append(chw_pipe)

    # Sprinklers
    sprinklers = [
        (6000.0, 6000.0, 3900.0),
        (14000.0, 6000.0, 3900.0),
        (22000.0, 6000.0, 3900.0),
        (6000.0, 14000.0, 3900.0),
        (14000.0, 14000.0, 3900.0),
        (22000.0, 14000.0, 3900.0),
    ]
    for i, (sx, sy, sz) in enumerate(sprinklers):
        el = create_block(model, sx, sy, sz, 100.0, 100.0, 100.0, f"Sprinkler_{i+1}", ifc_class="IfcFlowTerminal",
                          psets={"Pset_DCM_Element": {"Service": "FireProtection", "Sprinkler": True}})
        elements.append(el)

    model.create_entity("IfcRelContainedInSpatialStructure",
        GlobalId=ifcopenshell.guid.new(),
        RelatingStructure=storey,
        RelatedElements=elements
    )

    return model

# Required function entrypoint for harness validation
def run(out_path):
    model = build_data_hall(out_path)
    model.write(out_path)
    return model

if __name__ == "__main__":
    out_path = sys.argv[1] if len(sys.argv) > 1 else "output/model.ifc"
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    run(out_path)
    print(f"Model successfully written to {out_path}")
