from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional

from src.controller.adb_shell import PersistentADBShell
from src.core.device import EmulatorADBDevice
from src.core.lock import SerialSessionLock, _sanitize_serial
from src.core.mumu import list_mumu_instances
from src.core.plugin import BaseGamePlugin, GenericActionPlan, GenericGameState
from src.core.vision import MuMuScreenCapture


class TemplateVisionGamePlugin(BaseGamePlugin):
    """Reference Vision-mode plugin template for adding any new game on MuMuPlayer."""

    def _build_device(self, config: Any) -> EmulatorADBDevice:
        return EmulatorADBDevice(
            adb_path=config.emulator.adb_path,
            serial=config.emulator.adb_serial,
        )

    def observe(self, device: Any, screen: Any = None) -> GenericGameState:
        capture = screen or MuMuScreenCapture(device)
        png_bytes = capture.capture_png_bytes(timeout=5.0)
        return GenericGameState(
            game_id=self.manifest.game_id,
            screen_label="MUMU_SCREEN",
            metrics={
                "bytes": len(png_bytes),
                "resolution": f"{self.manifest.resolution[0]}x{self.manifest.resolution[1]}",
            },
            raw=png_bytes,
        )

    def guard(self, state: GenericGameState, plan: GenericActionPlan) -> GenericActionPlan:
        w, h = self.manifest.resolution
        if plan.action == "tap":
            plan.params["x"] = max(0, min(w - 1, int(plan.params.get("x", w // 2))))
            plan.params["y"] = max(0, min(h - 1, int(plan.params.get("y", h // 2))))
        elif plan.action in ("swipe", "drag"):
            for key, limit, default in (
                ("x1", w - 1, w // 2),
                ("y1", h - 1, h // 2),
                ("x2", w - 1, w // 2),
                ("y2", h - 1, h // 2),
            ):
                plan.params[key] = max(0, min(limit, int(plan.params.get(key, default))))
            default_dur = 220 if plan.action == "swipe" else 550
            plan.params["duration_ms"] = max(1, int(plan.params.get("duration_ms", default_dur)))
        return plan

    def execute(self, plan: GenericActionPlan, shell: Any) -> List[str]:
        if shell is None:
            return []
        if plan.action == "tap":
            x = int(plan.params.get("x", 0))
            y = int(plan.params.get("y", 0))
            shell.tap(x, y)
            return [f"Chạm ({x},{y})"]
        if plan.action == "swipe":
            x1 = int(plan.params.get("x1", 0))
            y1 = int(plan.params.get("y1", 0))
            x2 = int(plan.params.get("x2", 0))
            y2 = int(plan.params.get("y2", 0))
            dur = int(plan.params.get("duration_ms", 220))
            shell.swipe(x1, y1, x2, y2, duration_ms=dur)
            return [f"Vuốt ({x1},{y1})->({x2},{y2})"]
        if plan.action == "drag":
            x1 = int(plan.params.get("x1", 0))
            y1 = int(plan.params.get("y1", 0))
            x2 = int(plan.params.get("x2", 0))
            y2 = int(plan.params.get("y2", 0))
            dur = int(plan.params.get("duration_ms", 550))
            shell.drag(x1, y1, x2, y2, duration_ms=dur)
            return [f"Kéo ({x1},{y1})->({x2},{y2})"]
        return []

    def run_probe(self, config: Any, **kwargs: Any) -> None:
        device = self._build_device(config)
        instances = list_mumu_instances(config.emulator.adb_path)
        print("=" * 68)
        print(f"Probe Game Plugin: {self.manifest.display_name} ({self.manifest.game_id})")
        print(f"  Perception   : {self.manifest.perception_mode}")
        print(f"  Target ADB   : {device.adb_path} | Serial: {config.emulator.adb_serial}")
        print(f"  MuMu Online  : {len(instances)} instance(s) -> {instances}")
        try:
            serial = device.detect_serial()
            fg_pkg = device.get_foreground_package()
            img = MuMuScreenCapture(device).capture_image(timeout=5.0)
            print(f"  Serial Check : OK ({serial})")
            print(f"  Foreground   : {fg_pkg or 'unknown'}")
            print(f"  Screenshot   : {img.width}x{img.height}")
        except Exception as exc:
            print(f"  Device Check : chưa sẵn sàng ({exc})")
        print("=" * 68)

    def run_demo(self, config: Any, **kwargs: Any) -> None:
        state = GenericGameState(
            game_id=self.manifest.game_id,
            screen_label="DEMO_MENU",
            metrics={"bytes": 102400, "fps": "30"},
        )
        plan = self.guard(
            state,
            GenericActionPlan(action="wait", params={}, thought="Demo khung mẫu Vision đa game"),
        )
        print(f"[DEMO:{self.manifest.game_id}] {state.screen_label}")
        print(f"[DEMO:{self.manifest.game_id}] Kế hoạch: action={plan.action} ({plan.thought})")

    def run_live(
        self,
        config: Any,
        execute: Optional[bool] = None,
        **kwargs: Any,
    ) -> Path:
        print(f"[PROGRESS 20%] Đang khởi tạo plugin {self.manifest.display_name}...", flush=True)
        device = self._build_device(config)
        serial = device.detect_serial()
        capture = MuMuScreenCapture(device)
        effective_execute = (
            config.controller.auto_execute if execute is None else execute
        ) and not bool(kwargs.get("dry_run", False))

        print(f"[PROGRESS 60%] Đang kết nối Vision & ADB ({serial})...", flush=True)
        config.paths.logs_dir.mkdir(parents=True, exist_ok=True)
        safe_serial = _sanitize_serial(serial)
        log_file = (
            config.paths.logs_dir
            / f"{self.manifest.game_id}_{safe_serial}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"
        )
        shell: Optional[PersistentADBShell] = None
        with SerialSessionLock(config.paths.logs_dir, serial, self.manifest.game_id):
            if effective_execute:
                shell = PersistentADBShell(adb_path=device.require_adb(), serial=serial)

            print("[PROGRESS 100%] Sẵn sàng theo dõi màn hình MuMuPlayer!", flush=True)
            print(
                f"Đang chạy Vision plugin '{self.manifest.game_id}' trên {serial} "
                f"(execute={effective_execute})... Nhấn Ctrl+C để dừng."
            )
            try:
                while True:
                    try:
                        state = self.observe(device, screen=capture)
                        plan = self.guard(state, self.decide(state))
                        ops: List[str] = []
                        skipped_reason = ""
                        if effective_execute and plan.action != "wait":
                            if self.manifest.package_names:
                                ok_pkg, fg_pkg = device.is_package_foreground(self.manifest.package_names)
                                if not ok_pkg:
                                    skipped_reason = f"foreground_mismatch:{fg_pkg}"
                                    print(
                                        f"[WARN] Bỏ qua '{plan.action}' vì app phía trước là '{fg_pkg}', "
                                        f"cần {self.manifest.package_names}.",
                                        flush=True,
                                    )
                                else:
                                    ops = self.execute(plan, shell)
                            else:
                                ops = self.execute(plan, shell)
                        entry = {
                            "timestamp": state.timestamp,
                            "game_id": self.manifest.game_id,
                            "serial": serial,
                            "screen_label": state.screen_label,
                            "bytes": state.metrics.get("bytes", 0),
                            "action": plan.action,
                            "params": plan.params,
                            "ops": ops,
                        }
                        if skipped_reason:
                            entry["skipped_reason"] = skipped_reason
                        with log_file.open("a", encoding="utf-8") as fh:
                            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
                        if kwargs.get("dry_run", False):
                            break
                    except Exception as exc:
                        raise RuntimeError(f"Observation failed: {exc}") from exc
                    time.sleep(max(0.5, float(config.runtime.poll_interval_sec)))
            except KeyboardInterrupt:
                pass
            finally:
                if shell is not None:
                    shell.close()
        return log_file
