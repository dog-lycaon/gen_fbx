from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path
from typing import Any


JSON_CHUNK = 0x4E4F534A
TRANSLATION_SCALE = 100.0


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract a VRM 1.0 humanoid rest pose as gen_fbx bone text.")
    parser.add_argument("input", type=Path, help="Input .vrm/.glb file")
    parser.add_argument("output", type=Path, help="Output skeleton text file")
    parser.add_argument("--scale", type=float, default=TRANSLATION_SCALE, help="Translation scale applied to meters")
    parser.add_argument(
        "--translation-mode",
        choices=("world-delta", "local"),
        default="world-delta",
        help="Use VRM world positions converted to parent deltas, or raw local translations",
    )
    args = parser.parse_args()

    gltf = read_glb_json(args.input)
    bones = get_vrm1_humanoid_bones(gltf)
    nodes = gltf["nodes"]
    parents = build_parent_map(nodes)
    node_to_bone = {bone["node"]: name for name, bone in bones.items()}
    world_matrices = build_world_matrices(nodes, parents)

    ordered_nodes = topological_humanoid_nodes(nodes, bones)
    lines = [
        f"# Extracted from {args.input.name} humanoid rest pose",
        f"# translation_mode={args.translation_mode} scale={format_number(args.scale)}",
        "# name parent tx ty tz rx ry rz",
        "root - 0 0 0 0 0 0",
    ]

    for node_index in ordered_nodes:
        bone_name = node_to_bone[node_index]
        node = nodes[node_index]
        parent_name = nearest_humanoid_parent_name(node_index, parents, node_to_bone) or "root"
        parent_index = nearest_humanoid_parent_index(node_index, parents, node_to_bone)
        tx, ty, tz = extract_translation(node_index, parent_index, world_matrices, node, args.scale, args.translation_mode)
        rx, ry, rz = quat_to_euler_xyz(node.get("rotation", [0, 0, 0, 1]))
        lines.append(
            f"{bone_name} {parent_name} "
            f"{format_number(tx)} {format_number(ty)} {format_number(tz)} "
            f"{format_number(rx)} {format_number(ry)} {format_number(rz)}"
        )

    with args.output.open("w", encoding="utf-8", newline="\n") as output_file:
        output_file.write("\n".join(lines) + "\n")


def read_glb_json(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"{path}: not a binary glTF/VRM file")
    version, length = struct.unpack_from("<II", data, 4)
    if version != 2 or length != len(data):
        raise ValueError(f"{path}: unsupported or malformed GLB header")

    offset = 12
    while offset + 8 <= len(data):
        chunk_length, chunk_type = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset : offset + chunk_length]
        offset += chunk_length
        if chunk_type == JSON_CHUNK:
            return json.loads(chunk.decode("utf-8"))
    raise ValueError(f"{path}: JSON chunk not found")


def get_vrm1_humanoid_bones(gltf: dict[str, Any]) -> dict[str, dict[str, int]]:
    extensions = gltf.get("extensions", {})
    if "VRMC_vrm" not in extensions:
        raise ValueError("Only VRM 1.0 files with VRMC_vrm are supported")
    return extensions["VRMC_vrm"]["humanoid"]["humanBones"]


def build_parent_map(nodes: list[dict[str, Any]]) -> dict[int, int]:
    parents: dict[int, int] = {}
    for parent_index, node in enumerate(nodes):
        for child_index in node.get("children", []):
            parents[child_index] = parent_index
    return parents


def topological_humanoid_nodes(nodes: list[dict[str, Any]], bones: dict[str, dict[str, int]]) -> list[int]:
    target_nodes = {bone["node"] for bone in bones.values()}
    ordered: list[int] = []

    def walk(node_index: int) -> None:
        if node_index in target_nodes:
            ordered.append(node_index)
        for child_index in nodes[node_index].get("children", []):
            walk(child_index)

    for node_index, node in enumerate(nodes):
        if "children" in node and all(node_index not in other.get("children", []) for other in nodes):
            walk(node_index)
    return ordered


def nearest_humanoid_parent_name(
    node_index: int,
    parents: dict[int, int],
    node_to_bone: dict[int, str],
) -> str | None:
    parent_index = nearest_humanoid_parent_index(node_index, parents, node_to_bone)
    return None if parent_index is None else node_to_bone[parent_index]


def nearest_humanoid_parent_index(
    node_index: int,
    parents: dict[int, int],
    node_to_bone: dict[int, str],
) -> int | None:
    parent_index = parents.get(node_index)
    while parent_index is not None:
        if parent_index in node_to_bone:
            return parent_index
        parent_index = parents.get(parent_index)
    return None


def extract_translation(
    node_index: int,
    parent_index: int | None,
    world_matrices: dict[int, list[list[float]]],
    node: dict[str, Any],
    scale: float,
    mode: str,
) -> tuple[float, float, float]:
    if mode == "local":
        value = node.get("translation", [0, 0, 0])
        return (value[0] * scale, value[1] * scale, value[2] * scale)

    position = matrix_translation(world_matrices[node_index])
    parent_position = (0.0, 0.0, 0.0) if parent_index is None else matrix_translation(world_matrices[parent_index])
    return (
        (position[0] - parent_position[0]) * scale,
        (position[1] - parent_position[1]) * scale,
        (position[2] - parent_position[2]) * scale,
    )


def build_world_matrices(nodes: list[dict[str, Any]], parents: dict[int, int]) -> dict[int, list[list[float]]]:
    roots = [index for index in range(len(nodes)) if index not in parents]
    world_matrices: dict[int, list[list[float]]] = {}

    def walk(node_index: int, parent_matrix: list[list[float]]) -> None:
        local_matrix = node_local_matrix(nodes[node_index])
        world_matrix = multiply_matrix(parent_matrix, local_matrix)
        world_matrices[node_index] = world_matrix
        for child_index in nodes[node_index].get("children", []):
            walk(child_index, world_matrix)

    for root_index in roots:
        walk(root_index, identity_matrix())
    return world_matrices


def node_local_matrix(node: dict[str, Any]) -> list[list[float]]:
    if "matrix" in node:
        return gltf_matrix_to_row_major(node["matrix"])
    translation = node.get("translation", [0, 0, 0])
    rotation = node.get("rotation", [0, 0, 0, 1])
    scale = node.get("scale", [1, 1, 1])
    return multiply_matrix(translation_matrix(translation), multiply_matrix(quat_matrix(rotation), scale_matrix(scale)))


def identity_matrix() -> list[list[float]]:
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def gltf_matrix_to_row_major(values: list[float]) -> list[list[float]]:
    return [[values[column * 4 + row] for column in range(4)] for row in range(4)]


def translation_matrix(value: list[float]) -> list[list[float]]:
    matrix = identity_matrix()
    matrix[0][3] = value[0]
    matrix[1][3] = value[1]
    matrix[2][3] = value[2]
    return matrix


def scale_matrix(value: list[float]) -> list[list[float]]:
    matrix = identity_matrix()
    matrix[0][0] = value[0]
    matrix[1][1] = value[1]
    matrix[2][2] = value[2]
    return matrix


def quat_matrix(value: list[float]) -> list[list[float]]:
    x, y, z, w = normalized_quat(value)
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 0.0],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 0.0],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def multiply_matrix(left: list[list[float]], right: list[list[float]]) -> list[list[float]]:
    return [
        [sum(left[row][index] * right[index][column] for index in range(4)) for column in range(4)]
        for row in range(4)
    ]


def matrix_translation(matrix: list[list[float]]) -> tuple[float, float, float]:
    return (matrix[0][3], matrix[1][3], matrix[2][3])


def quat_to_euler_xyz(value: list[float]) -> tuple[float, float, float]:
    x, y, z, w = normalized_quat(value)
    if x == 0 and y == 0 and z == 0 and w == 0:
        return (0.0, 0.0, 0.0)

    r00 = 1 - 2 * (y * y + z * z)
    r01 = 2 * (x * y - z * w)
    r02 = 2 * (x * z + y * w)
    r11 = 1 - 2 * (x * x + z * z)
    r12 = 2 * (y * z - x * w)
    r21 = 2 * (y * z + x * w)
    r22 = 1 - 2 * (x * x + y * y)

    ry = math.asin(clamp(r02, -1.0, 1.0))
    cy = math.cos(ry)
    if abs(cy) > 1e-6:
        rx = math.atan2(-r12, r22)
        rz = math.atan2(-r01, r00)
    else:
        rx = math.atan2(r21, r11)
        rz = 0.0
    return (math.degrees(rx), math.degrees(ry), math.degrees(rz))


def normalized_quat(value: list[float]) -> tuple[float, float, float, float]:
    x, y, z, w = value
    length = math.sqrt(x * x + y * y + z * z + w * w)
    if length == 0:
        return (0.0, 0.0, 0.0, 0.0)
    return (x / length, y / length, z / length, w / length)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def format_number(value: float) -> str:
    if abs(value) < 0.0000005:
        value = 0.0
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return text if text else "0"


if __name__ == "__main__":
    main()
