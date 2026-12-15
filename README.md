# MUMU-TOOL

Bộ khung Python để xây và chạy tool game Android trên MuMuPlayer.

## Bắt đầu

```powershell
python -m pip install -r requirements.txt
python -m src.main --mode gui
python scripts/new_tool.py my_game "Tên game" com.vendor.game "Công việc đầu tiên"
python -m src.main --game my_game --mode demo
python -m src.main --mode list-instances
python -m src.main --game my_game --adb-serial 127.0.0.1:16384 --mode probe
python -m src.main --game my_game --adb-serial 127.0.0.1:16384 --mode live --dry-run
```

App khởi động với danh sách game trống. Tạo plugin rồi bấm Tải lại game.
Mỗi game có README và cấu hình riêng. Chọn serial, kiểm tra, chạy thử rồi chạy tool.
Dừng phiên bằng nút Dừng hoặc Ctrl+C trong CLI.

## Thành phần dùng chung

- `src/core/device.py` kết nối ADB, kiểm tra thiết bị và package đang ở phía trước.
- `src/core/lock.py` giữ khóa theo serial (`SerialSessionLock`) để tránh xung đột khi chạy nhiều tool cùng lúc.
- `src/core/mumu.py` phát hiện các instance MuMu.
- `src/core/vision.py` chụp ảnh Android, so khớp vùng ảnh và quy đổi tọa độ theo độ phân giải.
- `src/core/plugin.py` và `registry.py` định nghĩa và nạp plugin.
- `src/controller/adb_shell.py` gửi thao tác tap, swipe, drag.
- `games/template_vision/` là mẫu quan sát, ẩn khỏi danh sách game trong app.
- `scripts/new_tool.py` tạo plugin cùng README.
- `.agents/skills/` hướng dẫn xây và vận hành tool.

[Thêm game](docs/MULTI_GAME_GUIDE.md) · [Kinh nghiệm thực tế](docs/LESSONS.md) · [Vận hành](docs/SETUP_AND_RUNBOOK.md).

## Kiểm tra

`python -X utf8 -m unittest discover -s tests -v`
