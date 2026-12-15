from ..config import DEFAULT_PIPELINE_CONFIG_PATH


def launch_control_center(config_path=DEFAULT_PIPELINE_CONFIG_PATH):
    from .qt_app import launch_qt_control_center
    return launch_qt_control_center(config_path)


if __name__ == "__main__":
    raise SystemExit(launch_control_center())
