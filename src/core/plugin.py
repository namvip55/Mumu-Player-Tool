from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class GameManifest:
    """Metadata loaded from `games/<game_id>/manifest.json`."""

    game_id: str
    display_name: str
    subtitle: str
    package_names: List[str] = field(default_factory=list)
    perception_mode: str = "vision"  # "memory" | "vision" | "hybrid"
    development_only: bool = False
    entrypoint: str = ""
    resolution: Tuple[int, int] = (1280, 720)
    plugin_dir: Optional[Path] = None

    @classmethod
    def from_file(cls, path: Path) -> "GameManifest":
        raw = json.loads(path.read_text(encoding="utf-8"))
        res_raw = raw.get("resolution", [1280, 720])
        if not isinstance(res_raw, (list, tuple)) or len(res_raw) != 2:
            raise ValueError(f"Invalid resolution in {path}: {res_raw!r}")
        width, height = int(res_raw[0]), int(res_raw[1])
        if width <= 0 or height <= 0:
            raise ValueError(f"Resolution must be positive in {path}: {(width, height)!r}")
        return cls(
            game_id=str(raw["game_id"]),
            display_name=str(raw.get("display_name", raw["game_id"])),
            subtitle=str(raw.get("subtitle", "")),
            package_names=[str(p) for p in raw.get("package_names", [])],
            perception_mode=str(raw.get("perception_mode", "vision")),
            development_only=bool(raw.get("development_only", False)),
            entrypoint=str(raw.get("entrypoint", "")),
            resolution=(width, height),
            plugin_dir=path.parent,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "game_id": self.game_id,
            "display_name": self.display_name,
            "subtitle": self.subtitle,
            "package_names": list(self.package_names),
            "perception_mode": self.perception_mode,
            "development_only": self.development_only,
            "entrypoint": self.entrypoint,
            "resolution": list(self.resolution),
        }


@dataclass
class GenericGameState:
    """Normalized perception output shared across any MuMuPlayer game plugin."""

    game_id: str
    timestamp: float = field(default_factory=time.time)
    screen_label: str = "UNKNOWN"
    metrics: Dict[str, Any] = field(default_factory=dict)
    raw: Any = None


@dataclass
class GenericActionPlan:
    """Normalized decision emitted by a game plugin LLM/heuristic before ADB execution."""

    action: str
    params: Dict[str, Any] = field(default_factory=dict)
    thought: str = ""
    source: str = "rules"
    latency_ms: int = 0


class BaseGamePlugin(ABC):
    """Contract implemented by every game plugin under `games/<game_id>/`."""

    def __init__(self, manifest: GameManifest) -> None:
        self.manifest = manifest

    @abstractmethod
    def run_live(
        self,
        config: Any,
        execute: Optional[bool] = None,
        **kwargs: Any,
    ) -> Path:
        """Start the live loop on MuMuPlayer and return the JSONL log path."""

    @abstractmethod
    def run_demo(self, config: Any, **kwargs: Any) -> None:
        """Run an offline/mocked demonstration without touching MuMuPlayer."""

    @abstractmethod
    def run_probe(self, config: Any, **kwargs: Any) -> None:
        """Verify MuMuPlayer ADB connection and game-specific perception."""

    def observe(self, device: Any, screen: Any = None) -> GenericGameState:
        """Read current game state from RAM or screen capture."""
        return GenericGameState(game_id=self.manifest.game_id)

    def build_prompt(self, state: GenericGameState) -> str:
        """Optional LLM extension; ordinary tools do not need prompts."""
        return f"Game={state.game_id} Screen={state.screen_label} Metrics={state.metrics}"

    def decide(self, state: GenericGameState) -> GenericActionPlan:
        """Choose one action with game-specific code. Default is observation only."""
        return GenericActionPlan(action="wait", thought="No verified workflow for this state")

    def guard(self, state: GenericGameState, plan: GenericActionPlan) -> GenericActionPlan:
        """Validate/clamp a model decision with game-specific safety rules."""
        return plan

    def execute(self, plan: GenericActionPlan, shell: Any) -> List[str]:
        """Translate a guarded action plan into ADB shell operations."""
        return []
