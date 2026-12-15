from .device import EmulatorADBDevice
from .lock import SerialSessionLock
from .mumu import MUMU_BASE_PORT, MUMU_PORT_STEP, list_mumu_instances, mumu_port_for_index
from .plugin import (
    BaseGamePlugin,
    GameManifest,
    GenericActionPlan,
    GenericGameState,
)
from .registry import GameRegistry
from .vision import (
    MuMuScreenCapture,
    crop_region,
    match_pixel_color,
    mean_color_similarity,
    scale_box,
    scale_point,
)

__all__ = [
    "BaseGamePlugin",
    "EmulatorADBDevice",
    "GameManifest",
    "GameRegistry",
    "GenericActionPlan",
    "GenericGameState",
    "MUMU_BASE_PORT",
    "MUMU_PORT_STEP",
    "MuMuScreenCapture",
    "SerialSessionLock",
    "crop_region",
    "list_mumu_instances",
    "match_pixel_color",
    "mean_color_similarity",
    "mumu_port_for_index",
    "scale_box",
    "scale_point",
]
