from __future__ import annotations

import subprocess
from typing import Callable, Dict, List, Optional

from .device import discover_emulator_adb


MUMU_BASE_PORT = 16384
MUMU_PORT_STEP = 32


def mumu_port_for_index(idx: int) -> str:
    """Return MuMuPlayer ADB serial for zero-based instance index (16384, 16416, ...)."""
    return f"127.0.0.1:{MUMU_BASE_PORT + max(0, int(idx)) * MUMU_PORT_STEP}"


def _format_instance_label(serial: str) -> str:
    if serial.startswith("127.0.0.1:"):
        try:
            port = int(serial.split(":", 1)[1])
            if port >= MUMU_BASE_PORT and (port - MUMU_BASE_PORT) % MUMU_PORT_STEP == 0:
                idx = (port - MUMU_BASE_PORT) // MUMU_PORT_STEP
                return f"MuMu #{idx} ({port})"
        except ValueError:
            pass
    return serial


def list_mumu_instances(
    adb_path: Optional[str] = None,
    runner: Optional[Callable[..., subprocess.CompletedProcess]] = None,
) -> List[Dict[str, str]]:
    """List connected MuMuPlayer instances via `adb devices`, safely returning [] on error."""
    resolved_adb = discover_emulator_adb(adb_path) or adb_path
    if not resolved_adb and runner is None:
        return []
    cmd = [resolved_adb or "adb", "devices"]
    exec_fn = runner or subprocess.run
    kwargs: Dict[str, object] = {
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": 3.0,
    }
    if runner is None:
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = exec_fn(cmd, **kwargs)
    except Exception:
        return []
    if getattr(proc, "returncode", 1) != 0:
        return []

    instances: List[Dict[str, str]] = []
    for raw in (getattr(proc, "stdout", "") or "").splitlines()[1:]:
        parts = raw.strip().split()
        if len(parts) >= 2 and parts[1] == "device":
            serial = parts[0]
            instances.append(
                {
                    "serial": serial,
                    "label": _format_instance_label(serial),
                    "status": parts[1],
                }
            )
    return instances
