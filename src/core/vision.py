from __future__ import annotations

import io
import subprocess
from pathlib import Path
from typing import Any, Tuple

from .device import EmulatorADBDevice


class MuMuScreenCapture:
    """Fast lossless ADB `exec-out screencap -p` wrapper for Vision-based game plugins."""

    def __init__(self, device: EmulatorADBDevice) -> None:
        self.device = device

    def capture_png_bytes(self, timeout: float = 5.0) -> bytes:
        adb = self.device.require_adb()
        serial = self.device.detect_serial()
        cmd = [adb, "-s", serial, "exec-out", "screencap", "-p"]
        kwargs: dict[str, Any] = {
            "capture_output": True,
            "timeout": timeout,
        }
        runner = self.device._runner
        if runner is subprocess.run:
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = runner(cmd, **kwargs)
        if getattr(proc, "returncode", 1) != 0:
            err = (getattr(proc, "stderr", b"") or b"").decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"Chụp màn hình MuMuPlayer thất bại ({serial}): {err}")
        data = getattr(proc, "stdout", b"") or b""
        if isinstance(data, str):
            data = data.encode("latin-1", errors="ignore")
        if not data:
            raise RuntimeError(f"MuMuPlayer ({serial}) trả về ảnh màn hình rỗng.")
        return data

    def save_screenshot(self, out_path: Path, timeout: float = 5.0) -> Path:
        data = self.capture_png_bytes(timeout=timeout)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(data)
        return out_path

    def capture_image(self, timeout: float = 5.0) -> Any:
        try:
            from PIL import Image
        except ImportError as exc:
            raise RuntimeError("Cần cài `Pillow` để phân tích ảnh Vision (`pip install Pillow`).") from exc
        raw = self.capture_png_bytes(timeout=timeout)
        return Image.open(io.BytesIO(raw)).convert("RGB")


def crop_region(img: Any, box: Tuple[int, int, int, int]) -> Any:
    """Crop `(left, top, right, bottom)` rectangle from a PIL image."""
    return img.crop(box)


def match_pixel_color(
    img: Any,
    x: int,
    y: int,
    target_rgb: Tuple[int, int, int],
    tolerance: int = 20,
) -> bool:
    """Check whether pixel `(x, y)` is within `tolerance` per channel of `target_rgb`."""
    if x < 0 or y < 0 or x >= img.width or y >= img.height:
        return False
    px = img.getpixel((x, y))
    if isinstance(px, (int, float)):
        r = g = b = int(px)
    elif len(px) >= 3:
        r, g, b = int(px[0]), int(px[1]), int(px[2])
    else:
        return False
    return (
        abs(r - target_rgb[0]) <= tolerance
        and abs(g - target_rgb[1]) <= tolerance
        and abs(b - target_rgb[2]) <= tolerance
    )


def mean_color_similarity(img_a: Any, img_b: Any, sample_size: Tuple[int, int] = (32, 32)) -> float:
    """Return normalized RGB similarity in [0.0, 1.0] between two PIL images without OpenCV."""
    from PIL import ImageChops, ImageStat

    a = img_a.convert("RGB").resize(sample_size)
    b = img_b.convert("RGB").resize(sample_size)
    diff = ImageChops.difference(a, b)
    mean = ImageStat.Stat(diff).mean
    if not mean:
        return 0.0
    return max(0.0, min(1.0, 1.0 - (sum(mean) / (len(mean) * 255.0))))


def scale_point(
    x: int,
    y: int,
    base_resolution: Tuple[int, int],
    actual_size: Tuple[int, int],
) -> Tuple[int, int]:
    """Scale `(x, y)` from `base_resolution` to `actual_size` and clamp within bounds."""
    bw, bh = int(base_resolution[0]), int(base_resolution[1])
    aw, ah = int(actual_size[0]), int(actual_size[1])
    if bw <= 0 or bh <= 0 or aw <= 0 or ah <= 0:
        raise ValueError(f"Invalid resolutions: base={base_resolution}, actual={actual_size}")
    sx = max(0, min(aw - 1, round(x * aw / bw)))
    sy = max(0, min(ah - 1, round(y * ah / bh)))
    return sx, sy


def scale_box(
    box: Tuple[int, int, int, int],
    base_resolution: Tuple[int, int],
    actual_size: Tuple[int, int],
) -> Tuple[int, int, int, int]:
    """Scale `(left, top, right, bottom)` from `base_resolution` to `actual_size`."""
    bw, bh = int(base_resolution[0]), int(base_resolution[1])
    aw, ah = int(actual_size[0]), int(actual_size[1])
    if bw <= 0 or bh <= 0 or aw <= 0 or ah <= 0:
        raise ValueError(f"Invalid resolutions: base={base_resolution}, actual={actual_size}")
    left, top, right, bottom = box
    return (
        max(0, min(aw, round(left * aw / bw))),
        max(0, min(ah, round(top * ah / bh))),
        max(0, min(aw, round(right * aw / bw))),
        max(0, min(ah, round(bottom * ah / bh))),
    )
