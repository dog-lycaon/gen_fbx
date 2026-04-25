from __future__ import annotations

import math

from config_loader import Config
from skeleton import Bone

MESH_NAME = "SimpleCharacterMesh"


def csv3(values: tuple[str, str, str]) -> str:
    return ",".join(values)


def emit_node_attribute(attr_id: int, name: str, config: Config) -> str:
    return f'''    NodeAttribute: {attr_id}, "NodeAttribute::{name}", "Skeleton" {{
        TypeFlags: "Skeleton"
        Properties70:  {{
            P: "Size", "double", "Number", "",{config.node_attribute_size}
        }}
    }}
'''


def emit_model(model_id: int, bone: Bone, config: Config) -> str:
    return f'''    Model: {model_id}, "Model::{bone.name}", "LimbNode" {{
        Version: 232
        Properties70:  {{
            P: "Lcl Translation", "Lcl Translation", "", "A",{csv3(bone.translation)}
            P: "Lcl Rotation", "Lcl Rotation", "", "A",{csv3(bone.rotation)}
            P: "PreRotation", "Vector3D", "Vector", "",{csv3(config.pre_rotation)}
            P: "PostRotation", "Vector3D", "Vector", "",{csv3(config.post_rotation)}
            P: "Lcl Scaling", "Lcl Scaling", "", "A",{csv3(config.scaling)}
            P: "RotationActive", "bool", "", "",{config.rotation_active}
            P: "InheritType", "enum", "", "",{config.inherit_type}
        }}
        Shading: T
        Culling: "CullingOff"
    }}
'''


def emit_mesh_model(model_id: int, name: str) -> str:
    return f'''    Model: {model_id}, "Model::{name}", "Mesh" {{
        Version: 232
        Properties70:  {{
            P: "Lcl Translation", "Lcl Translation", "", "A",0,0,0
            P: "Lcl Rotation", "Lcl Rotation", "", "A",0,0,0
            P: "Lcl Scaling", "Lcl Scaling", "", "A",1,1,1
        }}
        Shading: T
        Culling: "CullingOff"
    }}
'''


def emit_mesh_geometry(geometry_id: int, name: str, bones: list[Bone], config: Config) -> str:
    vertices, polygon_indices = build_bone_connection_mesh(bones, float(config.mesh_radius))
    vertex_values = ",".join(format_mesh_number(value) for vertex in vertices for value in vertex)
    index_values = ",".join(str(value) for value in polygon_indices)
    return f'''    Geometry: {geometry_id}, "Geometry::{name}", "Mesh" {{
        Vertices: *{len(vertices) * 3} {{
            a: {vertex_values}
        }}
        PolygonVertexIndex: *{len(polygon_indices)} {{
            a: {index_values}
        }}
        GeometryVersion: 124
    }}
'''


def build_bone_connection_mesh(bones: list[Bone], radius: float) -> tuple[list[tuple[float, float, float]], list[int]]:
    positions = get_world_positions(bones)
    vertices: list[tuple[float, float, float]] = []
    polygon_indices: list[int] = []
    for bone in bones:
        if bone.parent is None or not should_emit_mesh_segment(bone):
            continue
        add_segment_prism(vertices, polygon_indices, positions[bone.parent], positions[bone.name], radius)
    return vertices, polygon_indices


def should_emit_mesh_segment(bone: Bone) -> bool:
    if bone.parent == "root" and bone.name == "Hips":
        return False
    return not bone.name.endswith("_End")


def get_world_positions(bones: list[Bone]) -> dict[str, tuple[float, float, float]]:
    bones_by_name = {bone.name: bone for bone in bones}
    positions: dict[str, tuple[float, float, float]] = {}

    def resolve(name: str) -> tuple[float, float, float]:
        if name in positions:
            return positions[name]
        bone = bones_by_name[name]
        local = tuple(float(value) for value in bone.translation)
        if bone.parent is None:
            positions[name] = local
        else:
            parent = resolve(bone.parent)
            positions[name] = add_vec(parent, local)
        return positions[name]

    for bone in bones:
        resolve(bone.name)
    return positions


def add_segment_prism(
    vertices: list[tuple[float, float, float]],
    polygon_indices: list[int],
    start_point: tuple[float, float, float],
    end_point: tuple[float, float, float],
    radius: float,
) -> None:
    axis = sub_vec(end_point, start_point)
    length = vec_length(axis)
    if length == 0:
        return
    direction = scale_vec(axis, 1 / length)
    reference = (0.0, 1.0, 0.0) if abs(direction[1]) < 0.9 else (1.0, 0.0, 0.0)
    side = normalize_vec(cross_vec(direction, reference))
    up = normalize_vec(cross_vec(direction, side))
    side = scale_vec(side, radius)
    up = scale_vec(up, radius)
    start = len(vertices)
    start_ring = [
        add_vec(start_point, side),
        add_vec(start_point, up),
        sub_vec(start_point, side),
        sub_vec(start_point, up),
    ]
    end_ring = [
        add_vec(end_point, side),
        add_vec(end_point, up),
        sub_vec(end_point, side),
        sub_vec(end_point, up),
    ]
    vertices.extend(start_ring + end_ring)
    faces = [
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (3, 7, 4, 0),
        (0, 1, 2, 3),
        (4, 7, 6, 5),
    ]
    for face in faces:
        polygon_indices.extend(start + index for index in face[:-1])
        polygon_indices.append(-(start + face[-1]) - 1)


def add_vec(left: tuple[float, float, float], right: tuple[float, float, float]) -> tuple[float, float, float]:
    return (left[0] + right[0], left[1] + right[1], left[2] + right[2])


def sub_vec(left: tuple[float, float, float], right: tuple[float, float, float]) -> tuple[float, float, float]:
    return (left[0] - right[0], left[1] - right[1], left[2] - right[2])


def scale_vec(value: tuple[float, float, float], scale: float) -> tuple[float, float, float]:
    return (value[0] * scale, value[1] * scale, value[2] * scale)


def cross_vec(left: tuple[float, float, float], right: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        left[1] * right[2] - left[2] * right[1],
        left[2] * right[0] - left[0] * right[2],
        left[0] * right[1] - left[1] * right[0],
    )


def vec_length(value: tuple[float, float, float]) -> float:
    return math.sqrt(value[0] * value[0] + value[1] * value[1] + value[2] * value[2])


def normalize_vec(value: tuple[float, float, float]) -> tuple[float, float, float]:
    length = vec_length(value)
    if length == 0:
        raise ValueError("cannot normalize a zero-length vector")
    return scale_vec(value, 1 / length)


def format_mesh_number(value: float | int) -> str:
    parsed = float(value)
    if parsed.is_integer():
        return str(int(parsed))
    return format(parsed, ".15g")


def emit_fbx(bones: list[Bone], config: Config) -> str:
    validate_id_ranges(bones, config)
    attr_ids = {bone.name: config.node_attribute_id_start + index for index, bone in enumerate(bones)}
    model_ids = {bone.name: config.model_id_start + index for index, bone in enumerate(bones)}
    mesh_model_id: int | None = None
    mesh_geometry_id: int | None = None
    if config.include_mesh:
        mesh_model_id, mesh_geometry_id = assign_mesh_ids(attr_ids, model_ids)
    mesh_count = 2 if config.include_mesh else 0
    object_count = len(bones) * 2 + mesh_count

    lines: list[str] = [
        "; FBX 7.4.0 project file",
        "; Generated ASCII FBX skeleton",
        "FBXHeaderExtension:  {",
        f"    FBXHeaderVersion: {config.fbx_header_version}",
        f"    FBXVersion: {config.fbx_version}",
        f'    Creator: "{config.creator}"',
        "}",
        "",
        "GlobalSettings:  {",
        "    Version: 1000",
        "    Properties70:  {",
        f'        P: "UpAxis", "int", "Integer", "",{config.global_settings["UpAxis"]}',
        f'        P: "UpAxisSign", "int", "Integer", "",{config.global_settings["UpAxisSign"]}',
        f'        P: "FrontAxis", "int", "Integer", "",{config.global_settings["FrontAxis"]}',
        f'        P: "FrontAxisSign", "int", "Integer", "",{config.global_settings["FrontAxisSign"]}',
        f'        P: "CoordAxis", "int", "Integer", "",{config.global_settings["CoordAxis"]}',
        f'        P: "CoordAxisSign", "int", "Integer", "",{config.global_settings["CoordAxisSign"]}',
        f'        P: "OriginalUpAxis", "int", "Integer", "",{config.global_settings["OriginalUpAxis"]}',
        f'        P: "OriginalUpAxisSign", "int", "Integer", "",{config.global_settings["OriginalUpAxisSign"]}',
        f'        P: "UnitScaleFactor", "double", "Number", "",{config.global_settings["UnitScaleFactor"]}',
        f'        P: "OriginalUnitScaleFactor", "double", "Number", "",{config.global_settings["OriginalUnitScaleFactor"]}',
        "    }",
        "}",
        "",
        "Definitions:  {",
        f"    Version: {config.definitions_version}",
        f"    Count: {object_count}",
        '    ObjectType: "Model" {',
        f"        Count: {len(bones) + (1 if config.include_mesh else 0)}",
        "    }",
        '    ObjectType: "NodeAttribute" {',
        f"        Count: {len(bones)}",
        "    }",
    ]
    if config.include_mesh:
        lines.extend(
            [
                '    ObjectType: "Geometry" {',
                "        Count: 1",
                "    }",
            ]
        )
    lines.extend(["}", "", "Objects:  {", ""])

    for bone in bones:
        lines.append(emit_node_attribute(attr_ids[bone.name], bone.name, config))
        lines.append("")

    for bone in bones:
        lines.append(emit_model(model_ids[bone.name], bone, config))
        lines.append("")

    if config.include_mesh:
        if mesh_model_id is None or mesh_geometry_id is None:
            raise ValueError("mesh ids were not assigned")
        lines.append(emit_mesh_geometry(mesh_geometry_id, MESH_NAME, bones, config))
        lines.append("")
        lines.append(emit_mesh_model(mesh_model_id, MESH_NAME))
        lines.append("")

    lines.extend(["}", "", "Connections:  {"])

    for bone in bones:
        lines.append(f'    C: "OO",{attr_ids[bone.name]},{model_ids[bone.name]}')

    if config.include_mesh:
        if mesh_model_id is None or mesh_geometry_id is None:
            raise ValueError("mesh ids were not assigned")
        lines.append(f'    C: "OO",{mesh_geometry_id},{mesh_model_id}')
        root_bone_id = model_ids[get_root_bone_name(bones)]
        lines.append(f'    C: "OO",{mesh_model_id},{root_bone_id}')
    lines.append("")
    for bone in bones:
        parent_id = 0 if bone.parent is None else model_ids[bone.parent]
        lines.append(f'    C: "OO",{model_ids[bone.name]},{parent_id}')

    lines.extend(["}", ""])
    fbx_text = "\n".join(lines)
    validate_generated_fbx(fbx_text, bones, attr_ids, model_ids, config, mesh_model_id, mesh_geometry_id)
    return fbx_text


def assign_mesh_ids(attr_ids: dict[str, int], model_ids: dict[str, int]) -> tuple[int, int]:
    next_id = max([0, *attr_ids.values(), *model_ids.values()]) + 1
    return next_id, next_id + 1


def get_root_bone_name(bones: list[Bone]) -> str:
    for bone in bones:
        if bone.parent is None:
            return bone.name
    raise ValueError("skeleton has no root bone")


def validate_id_ranges(bones: list[Bone], config: Config) -> None:
    attr_range = set(range(config.node_attribute_id_start, config.node_attribute_id_start + len(bones)))
    model_range = set(range(config.model_id_start, config.model_id_start + len(bones)))
    overlap = attr_range & model_range
    if overlap:
        first = min(overlap)
        raise ValueError(f"config: node attribute and model id ranges overlap at {first}")


def validate_generated_fbx(
    fbx_text: str,
    bones: list[Bone],
    attr_ids: dict[str, int],
    model_ids: dict[str, int],
    config: Config,
    mesh_model_id: int | None,
    mesh_geometry_id: int | None,
) -> None:
    expected_count = len(bones)
    mesh_count = 2 if config.include_mesh else 0
    if count_lines(fbx_text, "    NodeAttribute: ") != expected_count:
        raise ValueError("generated FBX validation failed: NodeAttribute count mismatch")
    if count_lines(fbx_text, "    Model: ") != expected_count + (1 if config.include_mesh else 0):
        raise ValueError("generated FBX validation failed: Model count mismatch")
    if count_lines(fbx_text, "    Geometry: ") != (1 if config.include_mesh else 0):
        raise ValueError("generated FBX validation failed: Geometry count mismatch")
    if count_lines(fbx_text, '    C: "OO",') != expected_count * 2 + mesh_count:
        raise ValueError("generated FBX validation failed: connection count mismatch")
    if f"    Count: {expected_count * 2 + mesh_count}" not in fbx_text:
        raise ValueError("generated FBX validation failed: Definitions Count mismatch")

    ids = list(attr_ids.values()) + list(model_ids.values())
    if config.include_mesh:
        if mesh_model_id is None or mesh_geometry_id is None:
            raise ValueError("generated FBX validation failed: missing mesh ids")
        ids.extend([mesh_model_id, mesh_geometry_id])
    if len(ids) != len(set(ids)):
        raise ValueError("generated FBX validation failed: duplicate object id")

    if config.include_mesh:
        root_bone_id = model_ids[get_root_bone_name(bones)]
        if f'    C: "OO",{mesh_geometry_id},{mesh_model_id}' not in fbx_text:
            raise ValueError("generated FBX validation failed: missing mesh Geometry connection")
        if f'    C: "OO",{mesh_model_id},{root_bone_id}' not in fbx_text:
            raise ValueError("generated FBX validation failed: missing mesh Model connection")

    for bone in bones:
        attr_connection = f'    C: "OO",{attr_ids[bone.name]},{model_ids[bone.name]}'
        if attr_connection not in fbx_text:
            raise ValueError(f"generated FBX validation failed: missing NodeAttribute connection for {bone.name}")
        parent_id = 0 if bone.parent is None else model_ids[bone.parent]
        parent_connection = f'    C: "OO",{model_ids[bone.name]},{parent_id}'
        if parent_connection not in fbx_text:
            raise ValueError(f"generated FBX validation failed: missing parent connection for {bone.name}")

    root_connections = [
        line for line in fbx_text.splitlines()
        if line.startswith('    C: "OO",') and line.endswith(",0")
    ]
    if len(root_connections) != 1:
        raise ValueError("generated FBX validation failed: expected exactly one root model connection")


def count_lines(text: str, prefix: str) -> int:
    return sum(1 for line in text.splitlines() if line.startswith(prefix))
