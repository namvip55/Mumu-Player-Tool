import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from games.template_vision.plugin import TemplateVisionGamePlugin
from scripts.new_tool import create
from src.config import PipelineConfig
from src.controller.adb_shell import PersistentADBShell
from src.core.device import EmulatorADBDevice
from src.core.lock import SerialSessionLock
from src.core.mumu import mumu_port_for_index
from src.core.plugin import GameManifest, GenericActionPlan, GenericGameState
from src.core.registry import GameRegistry
from src.core.vision import (
    crop_region,
    match_pixel_color,
    mean_color_similarity,
    scale_box,
    scale_point,
)


def _png_bytes(color=(10, 20, 30), size=(64, 64)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


class _FakePipe:
    def __init__(self, fail_first_write: bool = False) -> None:
        self.writes: list[str] = []
        self.fail_first_write = fail_first_write
        self.closed = False

    def write(self, data: str) -> None:
        if self.fail_first_write:
            self.fail_first_write = False
            raise BrokenPipeError("broken pipe")
        self.writes.append(data)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


class _FakePopen:
    def __init__(self, fail_first_write: bool = False) -> None:
        self.stdin = _FakePipe(fail_first_write=fail_first_write)
        self.terminated = False
        self.poll_value = None

    def poll(self):
        return self.poll_value

    def terminate(self) -> None:
        self.terminated = True
        self.poll_value = 0

    def wait(self, timeout=None) -> int:
        return 0

    def close(self) -> None:
        self.terminate()


class CoreTests(unittest.TestCase):
    def test_clean_registry_has_only_template(self):
        self.assertEqual(set(GameRegistry().discover()), {"template_vision"})

    def test_config_defaults_and_relative_logs(self):
        with tempfile.TemporaryDirectory() as temp:
            cfg = PipelineConfig.load(Path(temp) / "missing.json")
            self.assertFalse(cfg.controller.auto_execute)
            self.assertEqual(cfg.active_game, "")
            self.assertTrue(cfg.paths.logs_dir.is_absolute())

    def test_instance_ports(self):
        self.assertEqual(mumu_port_for_index(0), "127.0.0.1:16384")
        self.assertEqual(mumu_port_for_index(1), "127.0.0.1:16416")

    def test_scaffold_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shutil.copytree("games/template_vision", root / "games/template_vision")
            plugin = create(root, "sample", "Sample", "com.example.sample", "Observe")
            self.assertTrue((plugin / "README.md").is_file())
            manifest = GameRegistry(root / "games").get_manifest("sample")
            self.assertEqual(manifest.package_names, ["com.example.sample"])
            with self.assertRaises(FileExistsError):
                create(root, "sample", "Sample", "com.example.sample", "Observe")
            with self.assertRaises(ValueError):
                create(root, "../invalid", "Sample", "com.example.sample", "Observe")

    def test_template_demo_is_offline(self):
        result = subprocess.run(
            [sys.executable, "-m", "src.main", "--game", "template_vision", "--mode", "demo"],
            capture_output=True,
            text=True,
            encoding="utf8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("action=wait", result.stdout)

    def test_gui_empty_state(self):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PySide6.QtWidgets import QApplication
        from src.ui.qt_app import MuMuControlWindow

        app = QApplication.instance() or QApplication([])
        window = MuMuControlWindow()
        self.assertEqual(window.games.count(), 0)
        window.run("live")
        self.assertIn("plugin", window.log.toPlainText())
        window.close()

    def test_device_foreground_and_pid(self):
        calls = []

        def fake_runner(cmd, **kwargs):
            calls.append(cmd)
            joined = " ".join(cmd)
            if cmd[-1] == "devices":
                return subprocess.CompletedProcess(cmd, 0, stdout="List of devices attached\n127.0.0.1:16416\tdevice\n", stderr="")
            if "dumpsys window windows" in joined:
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    stdout="  mCurrentFocus=Window{123 u0 com.vendor.game/com.vendor.MainActivity}\n",
                    stderr="",
                )
            if "pidof com.vendor.game" in joined:
                return subprocess.CompletedProcess(cmd, 0, stdout="4321\n", stderr="")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        dev = EmulatorADBDevice(adb_path="adb.exe", serial=None, runner=fake_runner)
        self.assertEqual(dev.detect_serial(), "127.0.0.1:16416")
        self.assertEqual(dev.get_foreground_package(), "com.vendor.game")
        ok, current = dev.is_package_foreground(["com.vendor.game"])
        self.assertTrue(ok)
        self.assertEqual(current, "com.vendor.game")
        ok_other, _ = dev.is_package_foreground(["com.other.game"])
        self.assertFalse(ok_other)
        self.assertEqual(dev.find_pid(["com.missing", "com.vendor.game"]), ("com.vendor.game", 4321))

        def fallback_runner(cmd, **kwargs):
            joined = " ".join(cmd)
            if "dumpsys window windows" in joined:
                return subprocess.CompletedProcess(cmd, 0, stdout="mCurrentFocus=null\n", stderr="")
            if "dumpsys activity activities" in joined:
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    stdout="topResumedActivity=ActivityRecord{abc u0 com.fallback.app/.Home t7}\n",
                    stderr="",
                )
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        dev2 = EmulatorADBDevice(adb_path="adb.exe", serial="127.0.0.1:16384", runner=fallback_runner)
        self.assertEqual(dev2.get_foreground_package(), "com.fallback.app")

    def test_persistent_adb_shell_ops_and_retry(self):
        procs = [_FakePopen(fail_first_write=True), _FakePopen(fail_first_write=False)]
        idx = {"i": 0}

        def factory(cmd, **kwargs):
            proc = procs[idx["i"]]
            idx["i"] += 1
            return proc

        with PersistentADBShell("adb.exe", "127.0.0.1:16384", popen_factory=factory) as shell:
            self.assertEqual(shell.tap(10, 20), "input tap 10 20")
            self.assertEqual(shell.swipe(1, 2, 3, 4, duration_ms=150), "input swipe 1 2 3 4 150")
            self.assertEqual(shell.drag(5, 6, 7, 8, duration_ms=300), "input draganddrop 5 6 7 8 300")

        self.assertEqual(
            procs[1].stdin.writes,
            [
                "input tap 10 20\n",
                "input swipe 1 2 3 4 150\n",
                "input draganddrop 5 6 7 8 300\n",
                "exit\n",
            ],
        )
        self.assertTrue(procs[1].terminated)

    def test_vision_helpers(self):
        img_red = Image.new("RGB", (100, 100), (200, 10, 10))
        img_blue = Image.new("RGB", (100, 100), (10, 10, 200))
        img_gray = Image.new("L", (20, 20), 128)

        cropped = crop_region(img_red, (10, 10, 30, 40))
        self.assertEqual(cropped.size, (20, 30))

        self.assertTrue(match_pixel_color(img_red, 5, 5, (205, 12, 8), tolerance=10))
        self.assertFalse(match_pixel_color(img_red, 5, 5, (0, 255, 0), tolerance=10))
        self.assertFalse(match_pixel_color(img_red, -1, 5, (200, 10, 10), tolerance=10))
        self.assertFalse(match_pixel_color(img_red, 100, 5, (200, 10, 10), tolerance=10))
        self.assertTrue(match_pixel_color(img_gray, 5, 5, (128, 128, 128), tolerance=5))

        self.assertAlmostEqual(mean_color_similarity(img_red, img_red), 1.0, places=4)
        self.assertLess(mean_color_similarity(img_red, img_blue), 0.6)

        self.assertEqual(scale_point(640, 360, (1280, 720), (1920, 1080)), (960, 540))
        self.assertEqual(scale_box((100, 200, 300, 400), (1280, 720), (640, 360)), (50, 100, 150, 200))

    def test_serial_session_lock_conflict_and_isolation(self):
        with tempfile.TemporaryDirectory() as temp:
            logs_dir = Path(temp)
            lock_a = SerialSessionLock(logs_dir, "127.0.0.1:16384", "game_a")
            lock_b = SerialSessionLock(logs_dir, "127.0.0.1:16416", "game_b")
            with lock_a, lock_b:
                self.assertTrue(lock_a.lock_path.is_file())
                self.assertTrue(lock_b.lock_path.is_file())
            self.assertFalse(lock_a.lock_path.is_file())
            self.assertFalse(lock_b.lock_path.is_file())

            # Simulate another live process holding 127.0.0.1:16384
            lock_a.lock_path.parent.mkdir(parents=True, exist_ok=True)
            lock_a.lock_path.write_text(
                json.dumps({"pid": 999999, "game_id": "other_game", "serial": "127.0.0.1:16384"}),
                encoding="utf-8",
            )
            with patch("src.core.lock._is_pid_alive", return_value=True):
                with self.assertRaises(RuntimeError):
                    SerialSessionLock(logs_dir, "127.0.0.1:16384", "game_a").acquire()

            # Stale PID lock is recovered cleanly
            with patch("src.core.lock._is_pid_alive", return_value=False):
                with SerialSessionLock(logs_dir, "127.0.0.1:16384", "game_a") as recovered:
                    self.assertTrue(recovered.lock_path.is_file())
                self.assertFalse(recovered.lock_path.is_file())

    def test_registry_warns_on_invalid_and_mismatched_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            games_dir = Path(temp) / "games"
            (games_dir / "bad_json").mkdir(parents=True)
            (games_dir / "bad_json" / "manifest.json").write_text("{broken", encoding="utf-8")

            (games_dir / "folder_a").mkdir(parents=True)
            (games_dir / "folder_a" / "manifest.json").write_text(
                json.dumps({"game_id": "wrong_id", "display_name": "Wrong"}),
                encoding="utf-8",
            )

            stderr = io.StringIO()
            with redirect_stderr(stderr):
                discovered = GameRegistry(games_dir).discover()
            self.assertEqual(discovered, {})
            err_text = stderr.getvalue()
            self.assertIn("bad_json", err_text)
            self.assertIn("wrong_id", err_text)

    def test_template_plugin_guard_execute_and_run_live(self):
        manifest = GameManifest(
            game_id="sample_game",
            display_name="Sample",
            subtitle="Test",
            package_names=["com.example.game"],
            resolution=(1280, 720),
        )

        class TapPlugin(TemplateVisionGamePlugin):
            def decide(self, state: GenericGameState) -> GenericActionPlan:
                return GenericActionPlan(action="tap", params={"x": 9999, "y": -5}, thought="tap test")

        plugin = TapPlugin(manifest)
        wait_plan = plugin.guard(
            GenericGameState(game_id="sample_game"),
            GenericActionPlan(action="wait", params={"note": "keep"}),
        )
        self.assertEqual(wait_plan.params, {"note": "keep"})

        swipe_plan = plugin.guard(
            GenericGameState(game_id="sample_game"),
            GenericActionPlan(action="swipe", params={"x1": -10, "y1": 800, "x2": 1500, "y2": 100, "duration_ms": 0}),
        )
        self.assertEqual(swipe_plan.params, {"x1": 0, "y1": 719, "x2": 1279, "y2": 100, "duration_ms": 1})

        fake_shell = _FakePopen()
        with PersistentADBShell("adb.exe", "127.0.0.1:16384", popen_factory=lambda *a, **k: fake_shell) as shell:
            self.assertEqual(plugin.execute(GenericActionPlan(action="tap", params={"x": 12, "y": 34}), shell), ["Chạm (12,34)"])
            self.assertEqual(
                plugin.execute(GenericActionPlan(action="swipe", params={"x1": 1, "y1": 2, "x2": 3, "y2": 4, "duration_ms": 200}), shell),
                ["Vuốt (1,2)->(3,4)"],
            )
            self.assertEqual(
                plugin.execute(GenericActionPlan(action="drag", params={"x1": 5, "y1": 6, "x2": 7, "y2": 8, "duration_ms": 400}), shell),
                ["Kéo (5,6)->(7,8)"],
            )

        # Test run_live calls decide() and skips execution when foreground package mismatches
        with tempfile.TemporaryDirectory() as temp:
            cfg = SimpleNamespace(
                emulator=SimpleNamespace(adb_path="adb.exe", adb_serial="127.0.0.1:16384"),
                controller=SimpleNamespace(auto_execute=True),
                runtime=SimpleNamespace(poll_interval_sec=0.5),
                paths=SimpleNamespace(logs_dir=Path(temp)),
            )

            class FakeDevice:
                def __init__(self, *a, **k):
                    self.adb_path = "adb.exe"

                def detect_serial(self):
                    return "127.0.0.1:16384"

                def require_adb(self):
                    return "adb.exe"

                def is_package_foreground(self, pkgs):
                    return False, "com.android.launcher"

            class FakeCapture:
                def __init__(self, device):
                    pass

                def capture_png_bytes(self, timeout=5.0):
                    return _png_bytes()

            fake_live_shell = _FakePopen()
            with (
                patch.object(TapPlugin, "_build_device", return_value=FakeDevice()),
                patch("games.template_vision.plugin.MuMuScreenCapture", FakeCapture),
                patch("games.template_vision.plugin.PersistentADBShell", return_value=fake_live_shell),
                patch("games.template_vision.plugin.time.sleep", side_effect=KeyboardInterrupt),
            ):
                log_path = plugin.run_live(cfg, execute=True)

            self.assertEqual(fake_live_shell.stdin.writes, [])
            self.assertTrue(fake_live_shell.terminated)
            records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["action"], "tap")
            self.assertEqual(records[0]["params"], {"x": 1279, "y": 0})
            self.assertEqual(records[0]["ops"], [])
            self.assertEqual(records[0]["skipped_reason"], "foreground_mismatch:com.android.launcher")

            dry_cfg = SimpleNamespace(
                emulator=cfg.emulator,
                controller=cfg.controller,
                runtime=cfg.runtime,
                paths=SimpleNamespace(logs_dir=Path(temp) / "dry"),
            )
            with (
                patch.object(TapPlugin, "_build_device", return_value=FakeDevice()),
                patch("games.template_vision.plugin.MuMuScreenCapture", FakeCapture),
            ):
                dry_log = plugin.run_live(dry_cfg, execute=True, dry_run=True)
            dry_records = [json.loads(line) for line in dry_log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(dry_records), 1)
            self.assertEqual(dry_records[0]["ops"], [])
            self.assertNotIn("skipped_reason", dry_records[0])


if __name__ == "__main__":
    unittest.main()
