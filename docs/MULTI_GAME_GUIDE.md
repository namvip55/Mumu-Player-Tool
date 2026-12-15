# Xây tool cho game mới

1. Tạo bằng `python scripts/new_tool.py game_id "Tên game" com.vendor.game "Công việc"`.
2. Ghi mục tiêu, màn hình đầu, kết quả, giới hạn tài nguyên và điều kiện dừng vào
   games/game_id/README.md trước khi triển khai. Giữ trạng thái chưa kiểm chứng rõ ràng.
3. Dùng src/core/device.py và vision.py để khảo sát đúng instance Android.
4. Viết nhận diện, quyết định và xác minh kết quả trong plugin. Khung mẫu hiện
   chỉ quan sát và chờ, cần thêm luồng thực tế trước khi công bố tính năng.
5. Chạy demo, probe và live --dry-run trước khi thực thi luồng được người dùng yêu cầu.
6. Ghi kết quả test và nghiệm thu trên game vào README riêng. Khi đổi API dùng chung,
   cập nhật docs/ARCHITECTURE.md và hướng dẫn này.

Manifest gồm `game_id` (phải trùng tên thư mục `games/<game_id>`), `display_name`, `subtitle`, `package_names`, `perception_mode`, `resolution`, `entrypoint` theo dạng `module:Class`, và `development_only` (`true` để ẩn mẫu khỏi UI). Không để thông tin tài khoản hay đường dẫn máy cục bộ trong manifest.

Khi chạy thực tế, plugin kế thừa `TemplateVisionGamePlugin` sẽ tự khóa theo serial (`SerialSessionLock`) và đối chiếu `package_names` ở phía trước trước khi thực thi `tap`/`swipe`/`drag`, nên nhiều instance MuMu có thể chạy độc lập mà không xung đột.

[Những kinh nghiệm cần dùng](LESSONS.md)
