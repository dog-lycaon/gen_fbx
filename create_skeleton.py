from __future__ import annotations

import argparse
from pathlib import Path

import vrm_gltf as vrm
from fbx_writer import get_world_positions
from skeleton import Bone, parse_bones


SCALE = 100.0

DIRECT_MAP = {
    "Hips": "hips",
    "Spine": "spine",
    "Neck": "neck",
    "Head": "head",
    "LeftShoulder": "leftShoulder",
    "LeftArm": "leftUpperArm",
    "LeftForeArm": "leftLowerArm",
    "LeftHand": "leftHand",
    "RightShoulder": "rightShoulder",
    "RightArm": "rightUpperArm",
    "RightForeArm": "rightLowerArm",
    "RightHand": "rightHand",
    "LeftUpLeg": "leftUpperLeg",
    "LeftLeg": "leftLowerLeg",
    "LeftFoot": "leftFoot",
    "LeftToeBase": "leftToes",
    "RightUpLeg": "rightUpperLeg",
    "RightLeg": "rightLowerLeg",
    "RightFoot": "rightFoot",
    "RightToeBase": "rightToes",
    "LeftThumb1": "leftThumbMetacarpal",
    "LeftThumb2": "leftThumbProximal",
    "LeftThumb3": "leftThumbDistal",
    "LeftIndex1": "leftIndexProximal",
    "LeftIndex2": "leftIndexIntermediate",
    "LeftIndex3": "leftIndexDistal",
    "LeftMiddle1": "leftMiddleProximal",
    "LeftMiddle2": "leftMiddleIntermediate",
    "LeftMiddle3": "leftMiddleDistal",
    "LeftRing1": "leftRingProximal",
    "LeftRing2": "leftRingIntermediate",
    "LeftRing3": "leftRingDistal",
    "LeftLittle1": "leftLittleProximal",
    "LeftLittle2": "leftLittleIntermediate",
    "LeftLittle3": "leftLittleDistal",
    "RightThumb1": "rightThumbMetacarpal",
    "RightThumb2": "rightThumbProximal",
    "RightThumb3": "rightThumbDistal",
    "RightIndex1": "rightIndexProximal",
    "RightIndex2": "rightIndexIntermediate",
    "RightIndex3": "rightIndexDistal",
    "RightMiddle1": "rightMiddleProximal",
    "RightMiddle2": "rightMiddleIntermediate",
    "RightMiddle3": "rightMiddleDistal",
    "RightRing1": "rightRingProximal",
    "RightRing2": "rightRingIntermediate",
    "RightRing3": "rightRingDistal",
    "RightLittle1": "rightLittleProximal",
    "RightLittle2": "rightLittleIntermediate",
    "RightLittle3": "rightLittleDistal",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Keep a template skeleton but align matching bone positions to a VRM.")
    parser.add_argument("vrm", type=Path, help="Input .vrm/.glb file")
    parser.add_argument("template", type=Path, help="Template skeleton text file")
    parser.add_argument("output", type=Path, help="Output skeleton text file")
    parser.add_argument("--scale", type=float, default=SCALE, help="Translation scale applied to meters")
    args = parser.parse_args()

    template_bones = parse_bones(args.template)
    original_positions = get_world_positions(template_bones)
    vrm_positions = load_vrm_humanoid_positions(args.vrm, args.scale)

    target_positions: dict[str, tuple[float, float, float]] = {"root": original_positions["root"]}
    target_positions.update(build_direct_targets(vrm_positions))
    target_positions.update(build_spine_targets(vrm_positions))
    target_positions.update(build_end_targets(original_positions, target_positions))

    output_bones = []
    for bone in template_bones:
        if bone.name == "root":
            output_bones.append(bone)
            continue
        parent_position = target_positions.get(bone.parent or "root", original_positions[bone.parent or "root"])
        if bone.name in target_positions:
            world_position = target_positions[bone.name]
            translation = sub_vec(world_position, parent_position)
        else:
            original_parent_position = original_positions[bone.parent or "root"]
            translation = sub_vec(original_positions[bone.name], original_parent_position)
        output_bones.append(
            Bone(
                bone.name,
                bone.parent,
                tuple(vrm.format_number(value) for value in translation),
                bone.rotation,
            )
        )

    write_bones(args.output, output_bones, args.vrm.name, args.template.name)


def load_vrm_humanoid_positions(path: Path, scale: float) -> dict[str, tuple[float, float, float]]:
    gltf = vrm.read_glb_json(path)
    nodes = gltf["nodes"]
    human_bones = vrm.get_vrm1_humanoid_bones(gltf)
    parents = vrm.build_parent_map(nodes)
    matrices = vrm.build_world_matrices(nodes, parents)
    positions = {}
    for name, human_bone in human_bones.items():
        position = vrm.matrix_translation(matrices[human_bone["node"]])
        positions[name] = (position[0] * scale, position[1] * scale, position[2] * scale)
    return positions


def build_direct_targets(vrm_positions: dict[str, tuple[float, float, float]]) -> dict[str, tuple[float, float, float]]:
    return {
        template_name: vrm_positions[vrm_name]
        for template_name, vrm_name in DIRECT_MAP.items()
        if vrm_name in vrm_positions
    }


def build_spine_targets(vrm_positions: dict[str, tuple[float, float, float]]) -> dict[str, tuple[float, float, float]]:
    spine = vrm_positions["spine"]
    chest = vrm_positions["chest"]
    upper_chest = vrm_positions["upperChest"]
    return {
        "Spine1": lerp_vec(spine, chest, 1 / 3),
        "Spine2": lerp_vec(spine, chest, 2 / 3),
        "Spine3": chest,
        "Spine4": lerp_vec(chest, upper_chest, 1 / 3),
        "Spine5": lerp_vec(chest, upper_chest, 2 / 3),
        "Spine6": upper_chest,
    }


def build_end_targets(
    original_positions: dict[str, tuple[float, float, float]],
    target_positions: dict[str, tuple[float, float, float]],
) -> dict[str, tuple[float, float, float]]:
    targets = {}
    for name in ("LeftToeBase_End", "RightToeBase_End", "LeftHand_End", "RightHand_End", "Head_End"):
        source_parent = name.rsplit("_", 1)[0]
        if source_parent in target_positions:
            targets[name] = add_vec(target_positions[source_parent], sub_vec(original_positions[name], original_positions[source_parent]))

    for prefix in (
        "LeftThumb",
        "LeftIndex",
        "LeftMiddle",
        "LeftRing",
        "LeftLittle",
        "RightThumb",
        "RightIndex",
        "RightMiddle",
        "RightRing",
        "RightLittle",
    ):
        third = f"{prefix}3"
        fourth = f"{prefix}4"
        second = f"{prefix}2"
        if second in target_positions and third in target_positions:
            targets[fourth] = add_vec(target_positions[third], sub_vec(target_positions[third], target_positions[second]))
    return targets


def write_bones(path: Path, bones: list[Bone], vrm_name: str, template_name: str) -> None:
    lines = [
        f"# Template skeleton from {template_name}; matching positions aligned to {vrm_name}",
        "# name parent tx ty tz rx ry rz",
    ]
    for bone in bones:
        parent = "-" if bone.parent is None else bone.parent
        lines.append(
            f"{bone.name} {parent} "
            f"{bone.translation[0]} {bone.translation[1]} {bone.translation[2]} "
            f"{bone.rotation[0]} {bone.rotation[1]} {bone.rotation[2]}"
        )
    with path.open("w", encoding="utf-8", newline="\n") as output_file:
        output_file.write("\n".join(lines) + "\n")


def lerp_vec(
    left: tuple[float, float, float],
    right: tuple[float, float, float],
    amount: float,
) -> tuple[float, float, float]:
    return (
        left[0] + (right[0] - left[0]) * amount,
        left[1] + (right[1] - left[1]) * amount,
        left[2] + (right[2] - left[2]) * amount,
    )


def add_vec(left: tuple[float, float, float], right: tuple[float, float, float]) -> tuple[float, float, float]:
    return (left[0] + right[0], left[1] + right[1], left[2] + right[2])


def sub_vec(left: tuple[float, float, float], right: tuple[float, float, float]) -> tuple[float, float, float]:
    return (left[0] - right[0], left[1] - right[1], left[2] - right[2])


if __name__ == "__main__":
    main()
