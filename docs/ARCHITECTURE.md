# Kiến trúc

CLI và giao diện Qt nạp plugin qua `GameRegistry`. Mỗi `manifest.json` mô tả `game_id` (khớp tên thư mục), `package_names`, `resolution` và `entrypoint` của game. Plugin triển khai `probe`, `demo` và `live`.

Vòng chạy dùng: quan sát (`observe`) → quyết định (`decide`) → kiểm tra biên (`guard`) → xác minh package phía trước → thao tác (`execute`) → ghi log theo serial.
`SerialSessionLock` (`src/core/lock.py`) khóa theo từng serial trong `logs/.locks/` để ngăn hai tiến trình cùng điều khiển một instance MuMu, trong khi vẫn cho phép chạy song song nhiều game trên các instance khác nhau (`16384`, `16416`, ...).

Thiết bị, khóa phiên và xử lý ảnh dùng chung nằm trong `src/core/`. Bộ điều khiển ADB nằm trong `src/controller/`. Quy tắc và tài nguyên riêng của từng game nằm trong `games/<game_id>/`.

App Qt hỗ trợ khởi động khi chưa có plugin, tìm nhanh instance MuMu đang chạy, chọn file ADB/cấu hình riêng, theo dõi log và dừng phiên an toàn (`terminate` trước `kill`). Các công việc dài chạy ngoài tiến trình UI.
