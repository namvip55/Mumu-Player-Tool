# Kinh nghiệm xây tool MuMu

## Nhận diện

Chụp bằng adb exec-out screencap để lấy tọa độ Android thực, độc lập với khung
cửa sổ Windows và dải đen của giả lập. Đọc kích thước ảnh trước khi quy đổi tọa độ.

Chọn chữ, viền và nút cố định làm ảnh neo. Nhân vật, huy hiệu chiến thắng, ánh sáng
và hạt hiệu ứng có thể chuyển động dù màn hình có cùng ý nghĩa.
Hai vùng ổn định giúp phân biệt trạng thái tốt hơn một vùng có màu tương tự.
Kiểm thử trên nhiều ảnh cùng trạng thái và các trạng thái gần giống.

## Thực thi và kiểm chứng

Kiểm tra package đang ở phía trước trước khi bấm. Gửi một thao tác, quan sát lại
và xác nhận kết quả trước thao tác tiếp theo. Ghi thành công sau khi thấy chuyển
trạng thái, không dựa vào việc ghi lệnh vào stdin ADB.

Phân biệt trận đang diễn ra, hoạt ảnh kết thúc và bảng kết quả. Dùng trạng thái chờ
có timeout cho các khoảng chuyển cảnh đã khảo sát. Khi không nhận diện được thì
chờ một khoảng ngắn để ảnh ổn định, dừng nếu vẫn chưa rõ.

Không bấm lại ngay khi timeout. Thao tác trước có thể đã thành công.
Chạy thử chỉ quan sát và ghi dự định. Giới hạn số lượt, thời gian hoặc tài nguyên
phải được định nghĩa theo mục tiêu người dùng. Khi số dư hoặc chi phí không rõ,
dừng hành động tiêu tài nguyên thay vì suy đoán.

## Dữ liệu và giao diện

Mỗi game có README và cấu hình riêng. Ghi trạng thái hỗ trợ thực tế ngay khi bắt
đầu task và sau khi nghiệm thu. Tách dữ liệu người dùng và ảnh khảo sát khỏi Git.
Kiểm tra giao diện khi chưa có game và khi cửa sổ nhỏ. Tải font Unicode phù hợp
khi kiểm tra Qt offscreen trên Windows.
