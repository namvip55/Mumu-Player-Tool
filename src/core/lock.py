from __future__ import annotations

import ctypes
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Optional


def _sanitize_serial(serial: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", serial.strip())
    return cleaned or "default"


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32" or os.name == "nt":
        process_query_limited = 0x1000
        still_active = 259
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(process_query_limited, False, int(pid))
        if not handle:
            return ctypes.GetLastError() == 5
        try:
            code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == still_active
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


class SerialSessionLock:
    """File-based PID lock per MuMu serial to avoid concurrent control on one instance."""

    def __init__(self, logs_dir: Path, serial: str, game_id: str) -> None:
        self.logs_dir = Path(logs_dir)
        self.serial = serial
        self.game_id = game_id
        self.lock_path = self.logs_dir / ".locks" / f"{_sanitize_serial(serial)}.lock"
        self._acquired = False

    def _read_lock(self) -> Optional[dict]:
        if not self.lock_path.is_file():
            return None
        try:
            data = json.loads(self.lock_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except (OSError, json.JSONDecodeError, ValueError):
            return None

    def acquire(self) -> "SerialSessionLock":
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        existing = self._read_lock()
        if existing is not None:
            try:
                owner_pid = int(existing.get("pid", 0))
            except (TypeError, ValueError):
                owner_pid = 0
            owner_game = str(existing.get("game_id", "unknown"))
            if owner_pid != os.getpid() and _is_pid_alive(owner_pid):
                raise RuntimeError(
                    f"Serial '{self.serial}' đang được dùng bởi plugin '{owner_game}' (PID {owner_pid})."
                )
        payload = json.dumps(
            {"pid": os.getpid(), "game_id": self.game_id, "serial": self.serial},
            ensure_ascii=False,
        )
        fd, tmp_name = tempfile.mkstemp(dir=self.lock_path.parent, prefix=".lock_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp_name, self.lock_path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
        self._acquired = True
        return self

    def release(self) -> None:
        if not self._acquired:
            return
        existing = self._read_lock()
        if existing is not None:
            try:
                owner_pid = int(existing.get("pid", 0))
            except (TypeError, ValueError):
                owner_pid = 0
            if owner_pid not in (0, os.getpid()):
                self._acquired = False
                return
        try:
            self.lock_path.unlink(missing_ok=True)
        except OSError:
            pass
        self._acquired = False

    def __enter__(self) -> "SerialSessionLock":
        return self.acquire()

    def __exit__(self, *_args) -> None:
        self.release()
