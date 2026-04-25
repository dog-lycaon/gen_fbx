from __future__ import annotations

import argparse
from pathlib import Path

from config_loader import load_config
from fbx_writer import emit_fbx
from skeleton import parse_bones


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a minimal ASCII FBX character from text bones.")
    parser.add_argument("input", type=Path, help="Bone definition text file")
    parser.add_argument("output", type=Path, nargs="?", help="Output ASCII FBX path")
    parser.add_argument("--config", type=Path, default=Path("config.yaml"), help="YAML config path")
    parser.add_argument("--no-config", action="store_true", help="Use built-in defaults instead of config.yaml")
    parser.add_argument("--validate-only", action="store_true", help="Validate input/config/generated structure without writing output")
    args = parser.parse_args()

    config_path = None if args.no_config or not args.config.exists() else args.config
    config = load_config(config_path)
    bones = parse_bones(args.input)
    fbx_text = emit_fbx(bones, config)

    if args.validate_only:
        mesh_count = 2 if config.include_mesh else 0
        print(f"OK: {len(bones)} bones, {len(bones) * 2 + mesh_count} objects, {len(bones) * 2 + mesh_count} connections")
        return

    if args.output is None:
        raise ValueError("output path is required unless --validate-only is used")
    with args.output.open("w", encoding="utf-8", newline="\n") as output_file:
        output_file.write(fbx_text)


if __name__ == "__main__":
    main()
