from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from config_loader import parse_float


NAME_RE = re.compile(r"^[A-Za-z0-9_.:-]+$")


@dataclass(frozen=True)
class Bone:
    name: str
    parent: str | None
    translation: tuple[str, str, str]
    rotation: tuple[str, str, str]


def parse_bones(path: Path) -> list[Bone]:
    bones: list[Bone] = []
    names: set[str] = set()

    for line_no, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        parts = line.split()
        if len(parts) != 8:
            raise ValueError(f"{path}:{line_no}: expected 8 fields: name parent tx ty tz rx ry rz")

        name, parent, tx, ty, tz, rx, ry, rz = parts
        validate_bone_name(path, line_no, name, "name")
        if parent != "-":
            validate_bone_name(path, line_no, parent, "parent")
        for key, value in (("tx", tx), ("ty", ty), ("tz", tz), ("rx", rx), ("ry", ry), ("rz", rz)):
            parse_float(path, f"line {line_no} {key}", value)
        if name in names:
            raise ValueError(f"{path}:{line_no}: duplicate bone name: {name}")
        names.add(name)
        bones.append(Bone(name, None if parent == "-" else parent, (tx, ty, tz), (rx, ry, rz)))

    if not bones:
        raise ValueError(f"{path}: no bones found")

    roots = [bone.name for bone in bones if bone.parent is None]
    if len(roots) != 1:
        raise ValueError(f"{path}: expected exactly one root, found {len(roots)}")

    for bone in bones:
        if bone.parent is not None and bone.parent not in names:
            raise ValueError(f"{path}: parent not found for {bone.name}: {bone.parent}")

    validate_acyclic(bones)
    return bones


def validate_bone_name(path: Path, line_no: int, value: str, field: str) -> None:
    if not NAME_RE.match(value):
        raise ValueError(
            f"{path}:{line_no}: invalid {field} '{value}'; use letters, digits, underscore, dot, colon, or hyphen"
        )


def validate_acyclic(bones: list[Bone]) -> None:
    parent_by_name = {bone.name: bone.parent for bone in bones}
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(name: str) -> None:
        if name in visited:
            return
        if name in visiting:
            raise ValueError(f"cycle detected at bone: {name}")
        visiting.add(name)
        parent = parent_by_name[name]
        if parent is not None:
            visit(parent)
        visiting.remove(name)
        visited.add(name)

    for bone in bones:
        visit(bone.name)
