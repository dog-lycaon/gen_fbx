from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import yaml


GLOBAL_SETTING_KEYS = {
    "UpAxis",
    "UpAxisSign",
    "FrontAxis",
    "FrontAxisSign",
    "CoordAxis",
    "CoordAxisSign",
    "OriginalUpAxis",
    "OriginalUpAxisSign",
    "UnitScaleFactor",
    "OriginalUnitScaleFactor",
}
CONFIG_KEYS = {
    "creator",
    "fbx_header_version",
    "fbx_version",
    "definitions_version",
    "global_settings",
    "node_attribute",
    "model",
    "mesh",
    "id_ranges",
}
NODE_ATTRIBUTE_KEYS = {"size"}
MESH_KEYS = {"enabled", "radius"}
MODEL_KEYS = {
    "pre_rotation",
    "post_rotation",
    "scaling",
    "rotation_active",
    "inherit_type",
}
ID_RANGE_KEYS = {"node_attribute_start", "model_start"}


@dataclass(frozen=True)
class Config:
    creator: str
    fbx_header_version: int
    fbx_version: int
    definitions_version: int
    global_settings: dict[str, str]
    node_attribute_size: str
    pre_rotation: tuple[str, str, str]
    post_rotation: tuple[str, str, str]
    scaling: tuple[str, str, str]
    rotation_active: int
    inherit_type: int
    include_mesh: bool
    mesh_radius: str
    node_attribute_id_start: int
    model_id_start: int


def default_config() -> Config:
    return Config(
        creator="gen_fbx.py",
        fbx_header_version=1003,
        fbx_version=7400,
        definitions_version=100,
        global_settings={
            "UpAxis": "1",
            "UpAxisSign": "1",
            "FrontAxis": "2",
            "FrontAxisSign": "1",
            "CoordAxis": "0",
            "CoordAxisSign": "1",
            "OriginalUpAxis": "1",
            "OriginalUpAxisSign": "1",
            "UnitScaleFactor": "1",
            "OriginalUnitScaleFactor": "1",
        },
        node_attribute_size="1",
        pre_rotation=("0", "0", "0"),
        post_rotation=("0", "0", "0"),
        scaling=("1", "1", "1"),
        rotation_active=1,
        inherit_type=1,
        include_mesh=True,
        mesh_radius="0.4",
        node_attribute_id_start=1000,
        model_id_start=2000,
    )


def load_config(path: Path | None) -> Config:
    config = default_config()
    if path is None:
        return config
    if not path.exists():
        raise ValueError(f"{path}: config file not found")

    with path.open("r", encoding="utf-8") as config_file:
        raw = yaml.safe_load(config_file) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: config root must be an object")
    reject_unknown_keys(path, "config", raw, CONFIG_KEYS)

    global_settings = dict(config.global_settings)
    if "global_settings" in raw:
        ensure_object(path, "global_settings", raw["global_settings"])
        reject_unknown_keys(path, "global_settings", raw["global_settings"], GLOBAL_SETTING_KEYS)
        for key, value in raw["global_settings"].items():
            global_settings[key] = scalar_to_fbx_string(path, f"global_settings.{key}", value)

    node_attribute_size = config.node_attribute_size
    if "node_attribute" in raw:
        ensure_object(path, "node_attribute", raw["node_attribute"])
        reject_unknown_keys(path, "node_attribute", raw["node_attribute"], NODE_ATTRIBUTE_KEYS)
        if "size" in raw["node_attribute"]:
            node_attribute_size = scalar_to_fbx_string(path, "node_attribute.size", raw["node_attribute"]["size"])

    model: dict[str, object] = {
        "pre_rotation": config.pre_rotation,
        "post_rotation": config.post_rotation,
        "scaling": config.scaling,
        "rotation_active": config.rotation_active,
        "inherit_type": config.inherit_type,
    }
    if "model" in raw:
        ensure_object(path, "model", raw["model"])
        reject_unknown_keys(path, "model", raw["model"], MODEL_KEYS)
        for key in ("pre_rotation", "post_rotation", "scaling"):
            if key in raw["model"]:
                model[key] = parse_vec3(path, f"model.{key}", raw["model"][key])
        if "rotation_active" in raw["model"]:
            model["rotation_active"] = parse_int(path, "model.rotation_active", raw["model"]["rotation_active"])
        if "inherit_type" in raw["model"]:
            model["inherit_type"] = parse_int(path, "model.inherit_type", raw["model"]["inherit_type"])

    include_mesh = config.include_mesh
    mesh_radius = config.mesh_radius
    if "mesh" in raw:
        ensure_object(path, "mesh", raw["mesh"])
        reject_unknown_keys(path, "mesh", raw["mesh"], MESH_KEYS)
        if "enabled" in raw["mesh"]:
            include_mesh = parse_bool(path, "mesh.enabled", raw["mesh"]["enabled"])
        if "radius" in raw["mesh"]:
            mesh_radius = scalar_to_fbx_string(path, "mesh.radius", raw["mesh"]["radius"])

    node_attribute_id_start = config.node_attribute_id_start
    model_id_start = config.model_id_start
    if "id_ranges" in raw:
        ensure_object(path, "id_ranges", raw["id_ranges"])
        reject_unknown_keys(path, "id_ranges", raw["id_ranges"], ID_RANGE_KEYS)
        if "node_attribute_start" in raw["id_ranges"]:
            node_attribute_id_start = parse_int(path, "id_ranges.node_attribute_start", raw["id_ranges"]["node_attribute_start"])
        if "model_start" in raw["id_ranges"]:
            model_id_start = parse_int(path, "id_ranges.model_start", raw["id_ranges"]["model_start"])

    loaded = Config(
        creator=str(raw.get("creator", config.creator)),
        fbx_header_version=parse_int(path, "fbx_header_version", raw.get("fbx_header_version", config.fbx_header_version)),
        fbx_version=parse_int(path, "fbx_version", raw.get("fbx_version", config.fbx_version)),
        definitions_version=parse_int(path, "definitions_version", raw.get("definitions_version", config.definitions_version)),
        global_settings=global_settings,
        node_attribute_size=node_attribute_size,
        pre_rotation=model["pre_rotation"],  # type: ignore[arg-type]
        post_rotation=model["post_rotation"],  # type: ignore[arg-type]
        scaling=model["scaling"],  # type: ignore[arg-type]
        rotation_active=model["rotation_active"],  # type: ignore[arg-type]
        inherit_type=model["inherit_type"],  # type: ignore[arg-type]
        include_mesh=include_mesh,
        mesh_radius=mesh_radius,
        node_attribute_id_start=node_attribute_id_start,
        model_id_start=model_id_start,
    )
    validate_config(loaded, str(path))
    return loaded


def ensure_object(path: Path, key: str, value: object) -> None:
    if not isinstance(value, dict):
        raise ValueError(f"{path}: {key} must be an object")


def reject_unknown_keys(path: Path, key: str, value: dict[str, object], allowed: set[str]) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise ValueError(f"{path}: unknown {key} key(s): {', '.join(unknown)}")


def scalar_to_fbx_string(path: Path, key: str, value: object) -> str:
    if isinstance(value, bool):
        raise ValueError(f"{path}: {key} must be a number, not bool")
    if isinstance(value, (int, float)):
        return number_to_string(path, key, value)
    if isinstance(value, str):
        parse_float(path, key, value)
        return value
    raise ValueError(f"{path}: {key} must be a number")


def parse_vec3(path: Path, key: str, value: object) -> tuple[str, str, str]:
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"{path}: {key} must be an array of 3 numbers")
    return tuple(scalar_to_fbx_string(path, f"{key}[{index}]", item) for index, item in enumerate(value))


def parse_int(path: Path, key: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{path}: {key} must be an integer")
    return value


def parse_bool(path: Path, key: str, value: object) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{path}: {key} must be true or false")
    return value


def parse_float(path: Path | str, key: str, value: object) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{path}: {key} must be a finite number")
    if not math.isfinite(parsed):
        raise ValueError(f"{path}: {key} must be a finite number")
    return parsed


def number_to_string(path: Path, key: str, value: int | float) -> str:
    parsed = parse_float(path, key, value)
    if isinstance(value, int) or parsed.is_integer():
        return str(int(parsed))
    return format(parsed, ".15g")


def validate_config(config: Config, source: str) -> None:
    if '"' in config.creator or "\n" in config.creator or "\r" in config.creator:
        raise ValueError(f"{source}: creator must not contain quotes or line breaks")
    if config.fbx_header_version <= 0:
        raise ValueError(f"{source}: fbx_header_version must be positive")
    if config.fbx_version <= 0:
        raise ValueError(f"{source}: fbx_version must be positive")
    if config.definitions_version <= 0:
        raise ValueError(f"{source}: definitions_version must be positive")

    axis_keys = ("UpAxis", "FrontAxis", "CoordAxis")
    axes = [parse_axis_int(source, key, config.global_settings[key]) for key in axis_keys]
    if sorted(axes) != [0, 1, 2]:
        raise ValueError(f"{source}: UpAxis, FrontAxis, and CoordAxis must be a permutation of 0, 1, 2")

    for key in ("UpAxisSign", "FrontAxisSign", "CoordAxisSign", "OriginalUpAxisSign"):
        value = parse_axis_int(source, key, config.global_settings[key])
        if value not in (-1, 1):
            raise ValueError(f"{source}: {key} must be -1 or 1")

    for key in ("UnitScaleFactor", "OriginalUnitScaleFactor"):
        if parse_float(source, key, config.global_settings[key]) <= 0:
            raise ValueError(f"{source}: {key} must be greater than zero")

    if parse_axis_int(source, "OriginalUpAxis", config.global_settings["OriginalUpAxis"]) not in (0, 1, 2):
        raise ValueError(f"{source}: OriginalUpAxis must be 0, 1, or 2")
    parse_float(source, "node_attribute.size", config.node_attribute_size)
    for key, values in (
        ("model.pre_rotation", config.pre_rotation),
        ("model.post_rotation", config.post_rotation),
        ("model.scaling", config.scaling),
    ):
        for index, value in enumerate(values):
            parse_float(source, f"{key}[{index}]", value)
    if any(parse_float(source, f"model.scaling[{index}]", value) == 0 for index, value in enumerate(config.scaling)):
        raise ValueError(f"{source}: model.scaling values must not be zero")
    if config.node_attribute_id_start < 1 or config.model_id_start < 1:
        raise ValueError(f"{source}: id range starts must be positive")
    if config.node_attribute_id_start == config.model_id_start:
        raise ValueError(f"{source}: node_attribute_start and model_start must differ")
    if config.rotation_active not in (0, 1):
        raise ValueError(f"{source}: model.rotation_active must be 0 or 1")
    if config.inherit_type not in (0, 1, 2):
        raise ValueError(f"{source}: model.inherit_type must be 0, 1, or 2")
    if parse_float(source, "mesh.radius", config.mesh_radius) <= 0:
        raise ValueError(f"{source}: mesh.radius must be greater than zero")


def parse_axis_int(source: str, key: str, value: str) -> int:
    parsed = parse_float(source, key, value)
    if not parsed.is_integer():
        raise ValueError(f"{source}: {key} must be an integer")
    return int(parsed)
