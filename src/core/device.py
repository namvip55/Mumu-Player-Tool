from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Optional, Sequence, Tuple


MUMU_ADB_CANDIDATES = [
    r"D:\Program Files\Netease\MuMuPlayer\nx_device\15.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayer\nx_device\15.0\shell\adb.exe",
    r"E:\Program Files\Netease\MuMuPlayer\nx_device\15.0\shell\adb.exe",
    r"F:\Program Files\Netease\MuMuPlayer\nx_device\15.0\shell\adb.exe",
    r"D:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe",
    r"D:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe",
]


def discover_emulator_adb(configured_path: Optional[str] = None) -> Optional[str]:
    """Locate MuMuPlayer (Android 15/12) adb.exe across Windows drives or PATH."""
    if configured_path:
        p = Path(configured_path)
        if p.is_file():
            return str(p)

    env_path = os.getenv("MUMU_ADB_PATH", "").strip()
    if env_path and Path(env_path).is_file():
        return env_path

    for raw in MUMU_ADB_CANDIDATES:
        if Path(raw).is_file():
            return raw

    for drive in ("C:", "D:", "E:", "F:"):
        nx_root = Path(f"{drive}\\Program Files\\Netease\\MuMuPlayer\\nx_device")
        if nx_root.is_dir():
            for cand in sorted(nx_root.glob("*/shell/adb.exe"), reverse=True):
                if cand.is_file():
                    return str(cand)

    return shutil.which("adb")


class EmulatorADBDevice:
    """ADB + direct `adb root` helper for MuMuPlayer (Android 15, x86_64)."""

    DEFAULT_SERIAL = "127.0.0.1:16384"

    def __init__(
        self,
        adb_path: Optional[str] = None,
        serial: Optional[str] = None,
        runner: Optional[Callable[..., subprocess.CompletedProcess]] = None,
    ) -> None:
        self.adb_path = discover_emulator_adb(adb_path) or adb_path
        self.serial = serial or None
        self._runner = runner or subprocess.run
        self._root_verified = False

    def require_adb(self) -> str:
        if not self.adb_path:
            self.adb_path = discover_emulator_adb()
        if not self.adb_path:
            raise RuntimeError(
                "Không tìm thấy `adb.exe` của MuMuPlayer. "
                r"Hãy kiểm tra `D:\Program Files\Netease\MuMuPlayer\nx_device\15.0\shell\adb.exe` hoặc truyền `--adb-path`."
            )
        return self.adb_path

    def _run_adb(
        self, args: Sequence[str], timeout: float = 10.0, check: bool = True
    ) -> subprocess.CompletedProcess:
        cmd = [self.require_adb(), *args]
        kwargs: dict[str, Any] = {
            "capture_output": True,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "timeout": timeout,
        }
        if self._runner is subprocess.run:
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = self._runner(cmd, **kwargs)
        if check and proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"Lệnh ADB thất bại ({' '.join(cmd)}): {detail}")
        return proc

    def detect_serial(self) -> str:
        if self.serial:
            return self.serial
        proc = self._run_adb(["devices"], timeout=8.0)
        devices: list[str] = []
        for line in (proc.stdout or "").splitlines()[1:]:
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == "device":
                devices.append(parts[0])
        if not devices:
            raise RuntimeError(
                "Không thấy thiết bị MuMuPlayer qua `adb devices`. "
                f"Hãy bật MuMuPlayer và thử `adb connect {self.DEFAULT_SERIAL}`."
            )
        if self.DEFAULT_SERIAL in devices:
            self.serial = self.DEFAULT_SERIAL
            return self.serial
        for dev in devices:
            if dev.startswith("127.0.0.1:") or dev.startswith("emulator-"):
                self.serial = dev
                return dev
        self.serial = devices[0]
        return self.serial

    def ensure_root(self) -> Tuple[bool, str]:
        """Ensure adbd is running directly as uid=0 via `adb -s <serial> root` (no `su -c`)."""
        try:
            serial = self.detect_serial()
            out = self._run_adb(["-s", serial, "shell", "id"], timeout=5.0, check=False)
            id_text = (out.stdout or out.stderr or "").strip()
            if out.returncode == 0 and "uid=0(" in id_text:
                self._root_verified = True
                return True, id_text

            self._run_adb(["-s", serial, "root"], timeout=8.0, check=False)
            if ":" in serial:
                self._run_adb(["connect", serial], timeout=6.0, check=False)

            recheck = self._run_adb(["-s", serial, "shell", "id"], timeout=5.0, check=False)
            recheck_text = (recheck.stdout or recheck.stderr or "").strip()
            if recheck.returncode == 0 and "uid=0(" in recheck_text:
                self._root_verified = True
                return True, recheck_text
            return False, recheck_text or id_text
        except Exception as exc:
            return False, str(exc)

    def check_root(self) -> Tuple[bool, str]:
        return self.ensure_root()

    def shell(self, cmd: str, as_root: bool = False, timeout: float = 10.0) -> str:
        serial = self.detect_serial()
        if as_root and not self._root_verified:
            ok, detail = self.ensure_root()
            if not ok:
                raise RuntimeError(
                    f"Không bật được `adb -s {serial} root` (uid=0): {detail}"
                )
        proc = self._run_adb(["-s", serial, "shell", cmd], timeout=timeout, check=False)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"ADB shell lỗi (exit {proc.returncode}): {detail}")
        return (proc.stdout or "").strip()

    def get_arch(self) -> Optional[str]:
        try:
            abi = self.shell("getprop ro.product.cpu.abi", as_root=False, timeout=5.0)
            if abi.strip():
                return abi.strip()
            out = self.shell("uname -m", as_root=False, timeout=5.0)
            return out.strip() or None
        except Exception:
            return None

    def find_pid(self, package_candidates: Sequence[str]) -> Tuple[Optional[str], Optional[int]]:
        for pkg in package_candidates:
            try:
                out = self.shell(f"pidof {pkg}", as_root=False, timeout=5.0)
            except Exception:
                continue
            for token in out.split():
                if token.isdigit():
                    return pkg, int(token)
        return None, None

    def get_foreground_package(self, timeout: float = 5.0) -> Optional[str]:
        """Return the foreground Android package via `dumpsys window` / `dumpsys activity`."""
        pattern = re.compile(
            r"(?:mCurrentFocus|mFocusedApp|topResumedActivity|mResumedActivity)"
            r"[^\r\n]*?([A-Za-z][\w]*(?:\.[A-Za-z][\w]*)+)/[^\s\}]+",
        )
        for dump_cmd in ("dumpsys window windows", "dumpsys activity activities"):
            try:
                out = self.shell(dump_cmd, as_root=False, timeout=timeout)
            except Exception:
                return None
            match = pattern.search(out)
            if match:
                return match.group(1)
        return None

    def is_package_foreground(
        self, package_names: Sequence[str], timeout: float = 5.0
    ) -> Tuple[bool, Optional[str]]:
        """Check whether the foreground app matches one of `package_names`."""
        current = self.get_foreground_package(timeout=timeout)
        if not package_names:
            return True, current
        return current in package_names, current

