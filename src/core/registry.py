from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Dict, List

from ..config import ROOT_DIR
from .plugin import BaseGamePlugin, GameManifest


class GameRegistry:
    """Discovers and dynamically loads game plugins under `games/*/manifest.json`."""

    def __init__(self, games_dir: Path = ROOT_DIR / "games") -> None:
        self.games_dir = games_dir

    def discover(self) -> Dict[str, GameManifest]:
        manifests: Dict[str, GameManifest] = {}
        if not self.games_dir.is_dir():
            return manifests
        for manifest_path in sorted(self.games_dir.glob("*/manifest.json")):
            try:
                manifest = GameManifest.from_file(manifest_path)
            except Exception as exc:
                print(f"[registry] Bỏ qua manifest lỗi {manifest_path}: {exc}", file=sys.stderr)
                continue
            if manifest.game_id != manifest_path.parent.name:
                print(
                    f"[registry] Bỏ qua '{manifest_path}': game_id '{manifest.game_id}' "
                    f"không khớp thư mục '{manifest_path.parent.name}'.",
                    file=sys.stderr,
                )
                continue
            if manifest.game_id in manifests:
                print(
                    f"[registry] Bỏ qua manifest trùng game_id '{manifest.game_id}': {manifest_path}",
                    file=sys.stderr,
                )
                continue
            manifests[manifest.game_id] = manifest

        return dict(sorted(manifests.items()))

    def list_manifests(self) -> List[GameManifest]:
        return list(self.discover().values())

    def get_manifest(self, game_id: str) -> GameManifest:
        manifests = self.discover()
        if game_id not in manifests:
            raise KeyError(f"Không tìm thấy game plugin '{game_id}' trong {self.games_dir}")
        return manifests[game_id]

    def load_plugin(self, game_id: str) -> BaseGamePlugin:
        manifest = self.get_manifest(game_id)
        if ":" not in manifest.entrypoint:
            raise ValueError(
                f"Entrypoint không hợp lệ cho '{game_id}': '{manifest.entrypoint}' (cần dạng 'module:Class')"
            )
        module_path, class_name = manifest.entrypoint.split(":", 1)
        module = importlib.import_module(module_path)
        cls = getattr(module, class_name)
        return cls(manifest)
