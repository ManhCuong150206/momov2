# Kịch bản video demo ScamShield (tối đa 3:00)

Quay **trên URL công khai thật** (đề yêu cầu sản phẩm chạy thật). Xuất `docs/demo.mp4`, 1080p, có phụ đề tiếng Việt.

## Chuẩn bị trước khi quay

- Chuẩn bị một bản thử riêng với dữ liệu mới. Bản công khai không bật đặt lại dữ liệu toàn cục.
- Hai cửa sổ trình duyệt cạnh nhau: trái là giả lập điện thoại (DevTools, 390×844) đăng nhập `user_demo`; phải là máy tính đăng nhập `staff_demo_1`. Mật khẩu `Demo@1234`.
- Tải sẵn ảnh `mau_wrong.png` từ link **Ảnh mẫu để thử** dưới ô chat.
- Kiểm tra chatbot đang dùng Bedrock (câu trả lời không giống hệt bản mẫu). Nếu Bedrock lỗi lúc quay, bản mẫu vẫn chạy nhưng nên quay lại.
- Tắt thông báo hệ điều hành, phóng to chữ trình duyệt 110%.

## Kịch bản

| Thời gian | Màn hình | Lời thoại (đọc chậm, khoảng 150 từ/phút) |
|---|---|---|
| 0:00-0:15 | Slide 2 (vấn đề) | "Kẻ gian chuyển một khoản tiền vào tài khoản của bạn, rồi một người khác nhắn là chuyển nhầm, đòi bạn trả sang một tài khoản khác. Nếu chậm, họ dọa báo công an. Người nhận phải quyết định ngay, một mình." |
| 0:15-0:30 | Điện thoại: màn ví → bấm **Mô phỏng kịch bản lừa đảo** | "ScamShield là ví mô phỏng có ba lớp bảo vệ. Tôi mô phỏng một giao dịch từ tài khoản lạ." |
| 0:30-0:45 | Cảnh báo người lạ hiện ra, phóng to danh sách dấu hiệu | "Chưa tới một giây, ví cảnh báo: lần đầu chuyển, chưa kết bạn, không trong danh bạ, tài khoản mới tạo, chưa từng liên hệ. Cảnh báo này không chờ AI." |
| 0:45-1:20 | Trợ lý AI: dán tin "Anh ơi em chuyển nhầm, chuyển lại giúp em vào tài khoản khác, không em báo công an", đính kèm ảnh, tích đồng ý, **Phân tích** | "Tôi dán tin nhắn và gửi ảnh chụp màn hình. Ảnh chỉ được xử lý khi tôi đồng ý. Hệ thống đọc chữ tiếng Việt trong ảnh và nhận ra đây là tin 'chuyển nhầm'." |
| 1:20-1:45 | Thẻ rủi ro (điểm, yếu tố đóng góp), câu trả lời đang stream, link nguồn Bộ Công an | "Điểm rủi ro do các mô hình học máy tính, kèm từng yếu tố đóng góp. Sau đó AI mới giải thích: không tự chuyển lại tiền, giữ bằng chứng, liên hệ nhân viên, và dẫn khuyến cáo của Bộ Công an. AI không được quyền thay đổi điểm." |
| 1:45-2:00 | **Kiểm tra người nhận tiền trả lại** → nhập ví `0987000222`, `3.000.000` → **Kiểm tra giao dịch** → **Gửi cho nhân viên kiểm tra** | "Tin nhắn yêu cầu trả sang ví khác. ScamShield đối chiếu hai tài khoản, chặn chuyển trả và gửi chi tiết cho nhân viên." |
| 2:00-2:35 | Máy tính: hàng đợi ca → mở ca → lướt yếu tố đóng góp, bằng chứng + OCR, tra cứu SĐT, đồ thị liên kết với nhóm đồng bọn | "Nhân viên thấy ca theo ca trực, sắp theo rủi ro. Trong ca có bằng chứng, chữ đọc từ ảnh, tra cứu số điện thoại, và đồ thị cho thấy tài khoản này dùng chung thiết bị với một tài khoản khác: gợi ý nhóm đồng bọn." |
| 2:35-2:50 | Bấm **Nguy hiểm** → chuyển sang điện thoại: thông báo hiện không cần tải lại | "Nhân viên kết luận nguy hiểm. Tài khoản người chuyển bị chặn chuyển tiền đi, và người dùng nhận hướng dẫn ngay trong app, chỉ sau vài phần mười giây." |
| 2:50-3:00 | Slide 1 hoặc màn hình kết với URL và tài khoản dùng thử | "ScamShield: cảnh báo sớm, AI giải thích có căn cứ, con người quyết định. Dữ liệu trong demo là dữ liệu giả. Mời bạn dùng thử tại địa chỉ trên màn hình." |

## Kiểm tra trước khi nộp

- Thời lượng ≤ 3:00 (`ffprobe -v error -show_entries format=duration -of csv=p=0 docs/demo.mp4`).
- Không lộ: thanh địa chỉ có token, DevTools tab Network, file `.env`, email cá nhân, thông báo riêng.
- Chữ trên màn hình đọc được ở 720p.
- Sau khi quay, dừng bản thử dùng riêng nếu không còn dùng.
