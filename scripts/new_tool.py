"""Create an observation-only game plugin and its documentation."""
import argparse
import json
import keyword
import re
import tempfile
from pathlib import Path


def create(root: Path, game: str, title: str, package: str, task: str) -> Path:
    if not re.fullmatch(r"[a-z][a-z0-9_]*", game) or keyword.iskeyword(game):
        raise ValueError("Use a lowercase Python identifier for game_id")
    if not re.fullmatch(r"[A-Za-z][\w]*(?:\.[A-Za-z][\w]*)+", package):
        raise ValueError("Expected an Android package name")
    games = root / "games"
    target = games / game
    if target.exists():
        raise FileExistsError(target)
    template = games / "template_vision"
    manifest = json.loads((template / "manifest.json").read_text(encoding="utf-8"))
    manifest.update(game_id=game, display_name=title, subtitle=task, package_names=[package],
                    entrypoint=f"games.{game}.plugin:GameTool", development_only=False)
    with tempfile.TemporaryDirectory(dir=games) as temp:
        stage = Path(temp) / game
        stage.mkdir()
        (stage / "__init__.py").touch()
        (stage / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (stage / "plugin.py").write_text(
            "from games.template_vision.plugin import TemplateVisionGamePlugin\n\n\n"
            "class GameTool(TemplateVisionGamePlugin):\n"
            '    """Observe only until the game workflow has been verified."""\n', encoding="utf-8")
        (stage / "README.md").write_text(
            f"# {title}\n\nPackage Android `{package}`.\n\n## Công việc\n\n"
            f"- {task} — đang khảo sát.\n\n## Kiểm tra trên MuMu\n\n"
            f"```powershell\npython -m src.main --game {game} --mode probe\n"
            f"python -m src.main --game {game} --mode live --dry-run\n```\n\n"
            "## Nghiệm thu\n\nChưa kiểm chứng thao tác trên game. Ghi trạng thái đầu, "
            "kết quả mong đợi, giới hạn tài nguyên và điều kiện dừng trước khi bật thực thi.\n",
            encoding="utf-8")
        stage.rename(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("game_id", "title", "package", "task"):
        parser.add_argument(argument)
    args = parser.parse_args()
    print(create(Path(__file__).resolve().parents[1], args.game_id, args.title, args.package, args.task))
