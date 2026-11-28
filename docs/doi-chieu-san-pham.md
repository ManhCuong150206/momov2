# ScamShield có thể học gì từ các sản phẩm khác?

Đối chiếu ngày 28/11/2026. Phạm vi là chức năng được nhà cung cấp mô tả công khai và những luồng có trong mã nguồn của bản demo. Tài liệu công khai chỉ cho thấy một phần sản phẩm nên chưa đủ để kết luận một ý tưởng là độc quyền trên thị trường.

| Sản phẩm | Chức năng được công bố | Ý nghĩa với bài thi |
| --- | --- | --- |
| [ScamShield Singapore](https://www.scamshield.gov.sg/check-for-scams/how-to-check-for-scams-on-scamshield-app/) | Kiểm tra số, tin nhắn, liên kết và ảnh chụp tin nhắn, tham khảo phản ánh cộng đồng. | Dùng bằng chứng để giải thích cảnh báo. Demo đã phân tích tin và ảnh, nhưng chưa có nguồn phản ánh cộng đồng được xác minh. |
| [MoMo](https://www.momo.vn/tin-tuc/thong-cao-bao-chi/momo-cung-chinh-phu-xay-dung-phan-xa-kiem-truoc-8964) | Cảnh báo tài khoản nhận và tạo khoảng dừng trước giao dịch có tín hiệu rủi ro. | Đặt kết quả đối chiếu ngay ở bước xác nhận, nơi người dùng còn có thể sửa số tiền hoặc dừng lại. |
| [Stripe Refunds](https://docs.stripe.com/refunds) | Gắn lần hoàn với khoản thanh toán gốc và cho hoàn nhiều lần trong giới hạn tổng tiền. | Áp dụng cho ví mô phỏng để phát hiện yêu cầu đòi lại nhiều hơn số đã nhận, kể cả khi người đòi trả dùng đúng tài khoản. |

## Đã triển khai trong ví mô phỏng

Trong **Tổng quan → Lịch sử giao dịch**, bấm **Đối chiếu hoàn tiền** cạnh một khoản đến. Ví hiển thị số gốc, số đã hoàn qua đối chiếu và số còn có thể hoàn trước khi xác nhận. Nếu người nhận khác người gửi, luồng chuyển sang gửi hồ sơ cho nhân viên như trước.

Ví dụ, nhận 200.000đ và đã hoàn 75.000đ qua luồng này. Nếu có người đòi lại 200.000đ, màn hình cho thấy chỉ còn 125.000đ. Máy chủ cũng kiểm tra khi ghi sổ, kể cả khi hai cửa sổ xác nhận cùng lúc. Một giao dịch thông thường hay giao dịch cũ thiếu liên kết có thể có mục đích khác nên hệ thống chỉ cộng các lần hoàn có liên kết rõ ràng. Người dùng vẫn cần kiểm tra lịch sử nếu đã trả bằng cách khác.

## Hai hướng để thử tiếp

Lượt WaterCrawl ngày 28/11 ghi nhận trường hợp khoản hoàn đang chờ thì phát sinh tranh chấp trong [tài liệu hoàn tiền của Stripe](https://docs.stripe.com/refunds). Bản mô phỏng có hồ sơ xác minh gắn với giao dịch. Vì vậy, khi mở **Đối chiếu hoàn tiền**, ví hiển thị trạng thái hồ sơ của đúng giao dịch và nút mở hồ sơ. Nếu nhân viên cập nhật kết luận trong lúc người dùng đang xem, thông báo đổi theo. Đây là dữ liệu nội bộ của ví mô phỏng. Ý tưởng lối thoát nhanh khi bị thúc ép được ưu tiên thấp hơn vì luồng hiện tại đã cho phép gửi ca tới nhân viên.

1. **Phiếu đối chiếu cho nhân viên.** Tách từng khẳng định trong yêu cầu (“tôi đã gửi 3 triệu”, “hãy trả vào ví B”) thành ba trạng thái *sổ ví xác nhận*, *mâu thuẫn*, *chưa đủ dữ liệu*. Nhân viên mở từng dòng để xem bằng chứng. Thử bằng các ca có cùng lời nhắn nhưng khác người gửi hoặc số tiền, đo tỷ lệ kết luận đúng và thời gian tìm thấy mâu thuẫn.
2. **Bài tập tình huống có đối chứng.** Cho người dùng xử lý hai yêu cầu có lời nhắn giống nhau, nhưng một khoản tiền đã hoàn và một khoản còn nguyên. Đo riêng tỷ lệ chặn đúng yêu cầu bất thường và tỷ lệ cản nhầm yêu cầu hợp lệ. Cách này phù hợp để kiểm tra giá trị của dữ liệu giao dịch bên cạnh điểm AI.
