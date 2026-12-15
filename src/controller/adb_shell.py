from __future__ import annotations

import subprocess
from typing import Any, Callable, Optional


class PersistentADBShell:
    """Long-lived `adb -s <serial> shell` stdin pipe for zero-spawn touch/swipe execution."""

    def __init__(
        self,
        adb_path: str,
        serial: Optional[str] = None,
        popen_factory: Optional[Callable[..., Any]] = None,
    ) -> None:
        self.adb_path = adb_path
        self.serial = serial
        self._popen_factory = popen_factory or subprocess.Popen
        self._proc: Optional[Any] = None

    def _build_cmd(self) -> list[str]:
        cmd = [self.adb_path]
        if self.serial:
            cmd.extend(["-s", self.serial])
        cmd.append("shell")
        return cmd

    def _ensure_proc(self) -> Any:
        if self._proc is None or self._proc.poll() is not None:
            kwargs: dict[str, Any] = {
                "stdin": subprocess.PIPE,
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
            }
            if self._popen_factory is subprocess.Popen:
                kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            self._proc = self._popen_factory(self._build_cmd(), **kwargs)
        return self._proc

    def send(self, command: str) -> None:
        line = command.rstrip("\n") + "\n"
        for attempt in range(2):
            proc = self._ensure_proc()
            try:
                assert proc.stdin is not None
                proc.stdin.write(line)
                proc.stdin.flush()
                return
            except (BrokenPipeError, OSError):
                self.close()
                if attempt == 1:
                    raise

    def tap(self, x: int, y: int) -> str:
        cmd = f"input tap {int(x)} {int(y)}"
        self.send(cmd)
        return cmd

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 220) -> str:
        cmd = f"input swipe {int(x1)} {int(y1)} {int(x2)} {int(y2)} {max(1, int(duration_ms))}"
        self.send(cmd)
        return cmd

    def drag(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 550) -> str:
        cmd = f"input draganddrop {int(x1)} {int(y1)} {int(x2)} {int(y2)} {max(1, int(duration_ms))}"
        self.send(cmd)
        return cmd

    def close(self) -> None:
        if self._proc is None:
            return
        try:
            if self._proc.stdin is not None:
                try:
                    self._proc.stdin.write("exit\n")
                    self._proc.stdin.flush()
                except Exception:
                    pass
                self._proc.stdin.close()
        except Exception:
            pass
        try:
            self._proc.terminate()
            self._proc.wait(timeout=2.0)
        except Exception:
            pass
        self._proc = None

    def __enter__(self) -> "PersistentADBShell":
        self._ensure_proc()
        return self

    def __exit__(self, *_args) -> None:
        self.close()
