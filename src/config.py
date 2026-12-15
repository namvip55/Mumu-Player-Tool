from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PIPELINE_CONFIG_PATH = ROOT_DIR / "configs" / "pipeline.json"


@dataclass
class PipelineConfig:
    active_game: str = ""
    emulator: SimpleNamespace = field(default_factory=lambda: SimpleNamespace(adb_path=None, adb_serial="127.0.0.1:16384"))
    controller: SimpleNamespace = field(default_factory=lambda: SimpleNamespace(auto_execute=False))
    runtime: SimpleNamespace = field(default_factory=lambda: SimpleNamespace(poll_interval_sec=1.0))
    paths: SimpleNamespace = field(default_factory=lambda: SimpleNamespace(logs_dir=ROOT_DIR / "logs"))

    @classmethod
    def load(cls, config_path: Path = DEFAULT_PIPELINE_CONFIG_PATH) -> "PipelineConfig":
        raw = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}
        emulator = raw.get("emulator", {})
        log_path = Path(raw.get("paths", {}).get("logs_dir", "logs"))
        interval = float(raw.get("runtime", {}).get("poll_interval_sec", 1.0))
        if not 0.1 <= interval <= 60:
            raise ValueError("poll_interval_sec must be between 0.1 and 60")
        return cls(
            active_game=os.getenv("MUMU_TOOL_GAME", raw.get("active_game", "")),
            emulator=SimpleNamespace(
                adb_path=os.getenv("MUMU_ADB_PATH", emulator.get("adb_path")) or None,
                adb_serial=os.getenv("MUMU_ADB_SERIAL", emulator.get("adb_serial")) or None,
            ),
            controller=SimpleNamespace(auto_execute=bool(raw.get("controller", {}).get("auto_execute", False))),
            runtime=SimpleNamespace(poll_interval_sec=interval),
            paths=SimpleNamespace(logs_dir=log_path if log_path.is_absolute() else ROOT_DIR / log_path),
        )
