from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import DEFAULT_PIPELINE_CONFIG_PATH, PipelineConfig
from .core.mumu import list_mumu_instances
from .core.registry import GameRegistry


def build_parser():
    parser = argparse.ArgumentParser(description="MUMU-TOOL")
    parser.add_argument("--mode", choices=["gui", "list-games", "list-instances", "probe", "demo", "live"], default="gui")
    parser.add_argument("--game")
    parser.add_argument("--config", type=Path, default=DEFAULT_PIPELINE_CONFIG_PATH)
    parser.add_argument("--adb-path")
    parser.add_argument("--adb-serial")
    parser.add_argument("--game-settings", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-execute", action="store_true")
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    if args.mode == "gui":
        from .ui.control_app import launch_control_center
        return launch_control_center(args.config)
    config = PipelineConfig.load(args.config)
    config.active_game = args.game or config.active_game
    if args.adb_path:
        config.emulator.adb_path = args.adb_path
    if args.adb_serial:
        config.emulator.adb_serial = args.adb_serial
    registry = GameRegistry()
    if args.mode == "list-games":
        for manifest in registry.list_manifests():
            print(f"{manifest.game_id}\t{manifest.display_name}")
        return 0
    if args.mode == "list-instances":
        for instance in list_mumu_instances(config.emulator.adb_path):
            print(f"{instance['serial']}\t{instance['label']}")
        return 0
    if not config.active_game:
        print("Select a plugin with --game", file=sys.stderr)
        return 2
    try:
        plugin = registry.load_plugin(config.active_game)
    except KeyError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    options = {"game_settings": args.game_settings, "dry_run": args.dry_run or args.no_execute}
    if args.mode == "probe":
        plugin.run_probe(config, **options)
    elif args.mode == "demo":
        plugin.run_demo(config, **options)
    else:
        plugin.run_live(config, execute=not options["dry_run"], **options)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
