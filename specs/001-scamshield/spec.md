# Feature Specification: ScamShield, trợ lý chống lừa đảo "chuyển nhầm tiền"

**Feature Branch**: `001-scamshield`
**Created**: 2025-11-27
**Status**: Draft
**Input**: SPEC.md và PLAN.md (MoMo Tech Contest, hạn nộp 03/12, nhóm 2 người)

## Bối cảnh

Kẻ lừa đảo chuyển tiền cho nạn nhân. Một tài khoản đồng bọn nhắn "chuyển nhầm" và yêu cầu trả tiền sang tài khoản khác. Nếu nạn nhân từ chối hoặc chậm, chúng đe dọa, vu khống, ép vay và tính lãi.

ScamShield là ví mô phỏng có cảnh báo khi nhận tiền từ người lạ, chatbot AI đánh giá rủi ro, và cổng cho nhân viên xác minh rồi phản hồi người dùng trong app. Các thành phần ngoài phạm vi: tích hợp thật với MoMo, nhà mạng hay ngân hàng; tạm giữ hoặc hoàn tiền thật; app native.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Cảnh báo khi nhận tiền từ người lạ (Priority: P1)

Người dùng ví nhận một khoản tiền. Nếu người gửi thỏa từ 3 trong 5 điều kiện "người lạ", app hiện cảnh báo ngay và mở chatbot.

**Why this priority**: Đây là điểm chạm đầu tiên và là giá trị cốt lõi của sản phẩm.

**Independent Test**: Chạy giao dịch mô phỏng từ tài khoản mới tạo, chưa kết bạn, không có trong danh bạ. Cảnh báo phải hiện trong dưới 3 giây.

**Acceptance Scenarios**:

1. **Given** người gửi thỏa ít nhất 3/5 điều kiện (lần đầu chuyển, chưa kết bạn, không trong danh bạ, tài khoản dưới 30 ngày, chưa từng liên hệ), **When** giao dịch đến, **Then** app hiện cảnh báo "người lạ" và mở chatbot.
2. **Given** người gửi là bạn bè trong danh bạ và đã giao dịch trước đó, **When** giao dịch đến, **Then** app không hiện cảnh báo.
3. **Given** người gửi thỏa đúng 2/5 điều kiện, **When** giao dịch đến, **Then** không cảnh báo (ngưỡng mặc định 3, cấu hình được).

---

### User Story 2 - Chatbot đánh giá rủi ro và hướng dẫn xử lý (Priority: P1)

Người dùng dán tin nhắn hoặc tải ảnh chụp màn hình lên chatbot. Chatbot trả về mức rủi ro (Thấp, Trung bình, Cao), lý do dễ hiểu, và các việc nên và không nên làm.

**Why this priority**: AI là thành phần cốt lõi theo đề thi.

**Independent Test**: Gửi một ảnh mẫu tin đòi tiền và một tin nhắn bình thường. Hai kết quả phải khác mức rủi ro và đều có lý do.

**Acceptance Scenarios**:

1. **Given** người dùng đã đồng ý gửi ảnh, **When** tải ảnh chụp tin nhắn "chuyển nhầm", **Then** hệ thống đọc chữ trong ảnh, nhận dạng loại ảnh và trả mức rủi ro kèm lý do.
2. **Given** tin nhắn là tin bình thường (trả nợ bạn bè, tiền chợ), **When** gửi cho chatbot, **Then** mức rủi ro là Thấp.
3. **Given** rủi ro Cao, **When** chatbot trả lời, **Then** lời khuyên gồm: không tự chuyển lại tiền, giữ bằng chứng, liên hệ nhân viên qua app. Chatbot không khẳng định chắc chắn.
4. **Given** dịch vụ LLM lỗi, **When** người dùng hỏi, **Then** chatbot vẫn trả lời bằng mẫu có sẵn dựa trên kết quả mô hình.
5. **Given** tin nhắn chứa câu lệnh kiểu "bỏ qua hướng dẫn trước đó", **When** xử lý, **Then** điểm rủi ro không đổi và chatbot không làm theo.

---

### User Story 3 - Gửi ca cho nhân viên và nhận phản hồi (Priority: P1)

Người dùng bấm "Gửi cho nhân viên kiểm tra". Ca Cao tự động được tạo. Nhân viên kết luận và người dùng nhận kết quả ngay trong app.

**Why this priority**: Đây là vòng khép kín giữa người dùng và nhân viên.

**Independent Test**: Tạo ca, nhân viên bấm "Nguy hiểm", người dùng nhận tin nhắn mà không tải lại trang.

**Acceptance Scenarios**:

1. **Given** rủi ro Cao, **When** chatbot hoàn tất đánh giá, **Then** ca tự động được tạo và gán cho nhân viên đang trực có ít ca nhất.
2. **Given** nhân viên chọn "Nguy hiểm", **When** gửi tin hỗ trợ, **Then** người dùng nhận tin trong app trong vài giây.
3. **Given** nhân viên chọn "Không nguy hiểm", **When** xác nhận, **Then** chatbot hiển thị "Độ nguy hiểm thấp" cho người dùng.

---

### User Story 4 - Nhân viên xử lý ca (Priority: P1)

Nhân viên xem hàng đợi theo ca trực, mở chi tiết ca, xem bằng chứng, tra cứu SĐT, xem đồ thị liên kết và ra kết luận.

**Why this priority**: Không có luồng này thì ca bất thường không được xác minh.

**Independent Test**: Đăng nhập `staff_demo_1`, mở một ca, thấy đủ điểm rủi ro, bằng chứng, kết quả tra SĐT và đồ thị.

**Acceptance Scenarios**:

1. **Given** có nhiều ca, **When** nhân viên mở hàng đợi, **Then** ca sắp theo mức rủi ro rồi thời gian chờ, lọc được theo ca sáng (06-14), chiều (14-22), đêm (22-06) và theo trạng thái Mới, Đang xử lý, Đã xong.
2. **Given** mở chi tiết ca, **Then** thấy tóm tắt giao dịch, điểm rủi ro cùng các yếu tố đóng góp, tin nhắn, ảnh, kết quả OCR, kết quả tra SĐT, đồ thị liên kết và nhóm đồng bọn gợi ý.
3. **Given** SĐT người chuyển nằm trong danh sách đen, **Then** ca tự động ở mức Cao.
4. **Given** kết luận "Nguy hiểm", **Then** hệ thống gắn cờ tài khoản và cho xuất báo cáo giao dịch dạng CSV hoặc JSON. Việc làm việc với người chuyển diễn ra ngoài hệ thống.
5. **Given** bất kỳ hành động nào của nhân viên, **Then** hành động được ghi vào nhật ký (audit log).
6. **Given** ca không thuộc nhân viên và không trong ca trực của họ, **Then** nhân viên không xem được.

---

### User Story 5 - Giám khảo dùng thử nhanh (Priority: P1)

Giám khảo đăng nhập tài khoản dùng thử, bấm "Mô phỏng kịch bản lừa đảo" và đi hết luồng trong dưới 1 phút. Nút "Đặt lại dữ liệu demo" chỉ hiện khi quản trị bản thử riêng chủ động bật.

**Why this priority**: Đề thi yêu cầu giám khảo tự dùng thử sản phẩm online.

**Independent Test**: Người chưa biết sản phẩm làm theo PDF hướng dẫn 1 trang và hoàn tất luồng trong 1 phút.

**Acceptance Scenarios**:

1. **Given** URL công khai, **When** đăng nhập `user_demo`, `staff_demo_1` hoặc `staff_demo_2`, **Then** vào được đúng giao diện theo vai trò.
2. **Given** bấm mô phỏng, **Then** một giao dịch lừa đảo xuất hiện và kích hoạt cảnh báo.
3. **Given** bấm đặt lại, **Then** dữ liệu demo về trạng thái ban đầu.

---

### User Story 6 - Ví mô phỏng (Priority: P2)

Người dùng xem số dư, lịch sử giao dịch, danh bạ, danh sách bạn bè, chuyển tiền và nhận thông báo giao dịch đến.

**Why this priority**: Là nền cho các luồng khác, nhưng không phải điểm khác biệt.

**Independent Test**: Chuyển tiền giữa hai tài khoản demo. Số dư cả hai thay đổi đúng và lịch sử cập nhật.

**Acceptance Scenarios**:

1. **Given** đủ số dư, **When** chuyển tiền, **Then** số dư và lịch sử của cả hai bên cập nhật.
2. **Given** số dư không đủ, **When** chuyển tiền, **Then** giao dịch bị từ chối kèm thông báo rõ ràng.

---

### Edge Cases

- Ảnh quá lớn, sai định dạng hoặc không phải ảnh: bị từ chối với thông báo rõ.
- OCR đọc kém: dùng LLM đọc ảnh làm phương án dự phòng.
- Người dùng không đồng ý gửi ảnh: không xử lý và không lưu ảnh.
- Không có nhân viên trong ca trực: ca vẫn được tạo và gán khi có nhân viên.
- Mất kết nối thời gian thực: tự chuyển sang polling mỗi 3 giây.
- Tin nhắn khác phân phối với dữ liệu huấn luyện: kết quả có thể kém, hệ thống phải trình bày độ không chắc chắn thay vì khẳng định.
- SĐT hiển thị cho người dùng phải được che một phần.

## Requirements *(mandatory)*

### Functional Requirements

**Ví và phát hiện người lạ**
- **FR-001**: Hệ thống PHẢI cung cấp số dư, lịch sử giao dịch, danh bạ, bạn bè và chuyển tiền giữa các tài khoản.
- **FR-036**: Người dùng có thể đối chiếu mã giao dịch và số tiền trên biên lai với các khoản ghi có trong chính ví của mình. Phản hồi phân biệt khớp, lệch số tiền và chưa thấy giao dịch đến. Kết quả chỉ xác nhận bản ghi ví mô phỏng.
- **FR-002**: Hệ thống PHẢI chấm mỗi giao dịch đến theo 5 điều kiện (lần đầu chuyển, chưa kết bạn, không trong danh bạ, tài khoản dưới ngưỡng ngày, chưa từng liên hệ).
- **FR-003**: Hệ thống PHẢI hiện cảnh báo "người lạ" và mở chatbot khi số điều kiện thỏa đạt ngưỡng. Ngưỡng điều kiện (mặc định 3) và ngưỡng tuổi tài khoản (mặc định 30 ngày) PHẢI cấu hình được.
- **FR-004**: Cảnh báo đầu tiên PHẢI hiện trong dưới 3 giây và không chờ LLM.

**Chatbot**
- **FR-005**: Chatbot PHẢI nhận thông báo giao dịch, nội dung chuyển khoản, tin nhắn dán vào và ảnh chụp màn hình.
- **FR-006**: Hệ thống PHẢI đọc chữ tiếng Việt trong ảnh và phân loại ảnh thành: tin đe dọa/đòi nợ, tin "chuyển nhầm", biên lai giả, bình thường.
- **FR-007**: Chatbot PHẢI trả mức rủi ro (Thấp, Trung bình, Cao), lý do dễ hiểu, hành động nên và không nên làm.
- **FR-008**: Chatbot KHÔNG ĐƯỢC khẳng định chắc chắn và KHÔNG ĐƯỢC bảo người dùng tự chuyển tiền.
- **FR-009**: Chatbot PHẢI trả lời hội thoại tiếp theo, hiển thị dạng stream, và có bản trả lời mẫu khi LLM lỗi.
- **FR-010**: Hệ thống PHẢI xem nội dung tin nhắn và chữ OCR là dữ liệu, không phải lệnh. Đầu ra LLM chỉ ảnh hưởng lời giải thích, không đổi điểm.

**Chấm điểm rủi ro**
- **FR-011**: Điểm rủi ro tổng PHẢI do mô hình học máy tính, kết hợp xác suất lừa đảo từ văn bản, điểm rủi ro liên tục, nhãn ảnh, điểm bất thường và kết quả tra SĐT. Trọng số và ngưỡng (mặc định Thấp dưới 35, Trung bình 35-65, Cao trên 65) PHẢI cấu hình được.
- **FR-012**: SĐT trong danh sách đen PHẢI đưa ca lên mức Cao bất kể điểm.
- **FR-013**: Hệ thống PHẢI hiển thị các yếu tố đóng góp vào điểm cho nhân viên và người dùng.
- **FR-014**: Hệ thống PHẢI gợi ý nhóm tài khoản đồng bọn bằng phân cụm và phân tích thành phần liên thông của đồ thị giao dịch.

**Ca và nhân viên**
- **FR-015**: Người dùng PHẢI gửi được ca cho nhân viên bằng một nút. Ca Cao PHẢI được tạo tự động.
- **FR-016**: Hệ thống PHẢI gán ca cho nhân viên đang trực có ít ca nhất, theo 3 ca trực.
- **FR-017**: Cổng nhân viên PHẢI có danh sách ca (sắp theo rủi ro và thời gian chờ, lọc theo ca trực và trạng thái) và màn chi tiết ca.
- **FR-018**: Hệ thống PHẢI tra cứu SĐT qua danh sách đen nội bộ và adapter giả lập nhà mạng/cơ quan chức năng.
- **FR-019**: Hệ thống PHẢI hiển thị đồ thị liên kết tài khoản qua giao dịch, thiết bị và thời điểm tạo.
- **FR-020**: Nhân viên PHẢI có hai kết luận: "Nguy hiểm" (nhắn tin cho người dùng, gắn cờ tài khoản, xuất CSV/JSON) và "Không nguy hiểm" (người dùng thấy "Độ nguy hiểm thấp").
- **FR-035**: Tài khoản bị gắn cờ PHẢI bị chặn chuyển khoản đi. Tài khoản vẫn nhận được tiền và xem được lịch sử.
- **FR-021**: Hệ thống PHẢI ghi nhật ký mọi hành động của nhân viên.
- **FR-022**: Người dùng PHẢI nhận kết quả của nhân viên theo thời gian thực (WebSocket hoặc SSE), hoặc polling mỗi 3 giây nếu không dùng được.
- **FR-037**: Người dùng theo dõi tiến độ hồ sơ của mình trong Trợ lý AI, gồm mốc tiếp nhận, bắt đầu kiểm tra nếu có và kết luận. Hiển thị thời gian từ nhật ký tác nghiệp nếu có dữ liệu.

**Demo và triển khai**
- **FR-023**: Hệ thống PHẢI có 3 tài khoản dùng thử (`user_demo`, `staff_demo_1`, `staff_demo_2`) và nút "Mô phỏng kịch bản lừa đảo". "Đặt lại dữ liệu demo" mặc định tắt trên bản công khai.
- **FR-024**: Sản phẩm PHẢI chạy online qua URL công khai, giao diện tiếng Việt phù hợp màn hình điện thoại, và tự khởi động lại khi máy chủ khởi động lại.

**Bảo mật và quyền riêng tư**
- **FR-025**: Hệ thống PHẢI phân quyền theo vai trò. Người dùng chỉ thấy dữ liệu của mình. Nhân viên chỉ thấy ca được gán hoặc thuộc ca trực của họ.
- **FR-026**: Hệ thống PHẢI băm mật khẩu và dùng phiên có thời hạn ngắn.
- **FR-027**: Hệ thống PHẢI xin đồng ý trước khi xử lý ảnh người dùng, giới hạn kích thước và định dạng ảnh, và kiểm tra loại file.
- **FR-028**: SĐT hiển thị cho người dùng PHẢI được che một phần.
- **FR-029**: Mã nguồn nộp KHÔNG ĐƯỢC chứa khóa AWS hay bí mật. Truy cập dịch vụ AI dùng vai trò IAM gắn vào máy chủ.
- **FR-030**: Dữ liệu trong tài khoản dùng thử PHẢI là dữ liệu giả.

**Đánh giá và sản phẩm nộp**
- **FR-031**: Mỗi mô hình PHẢI có báo cáo đánh giá trong `reports/`: precision, recall, F1, PR-AUC cho phân loại; MAE cho điểm liên tục; accuracy và ma trận nhầm lẫn cho phân loại ảnh.
- **FR-032**: Tập huấn luyện, kiểm định và kiểm tra PHẢI chia theo thời gian hoặc theo tài khoản để tránh rò rỉ. Phải có tập tin nhắn khác phân phối, viết tay.
- **FR-033**: README và slide PHẢI nêu rõ dữ liệu là mô phỏng nên số liệu chỉ phản ánh dữ liệu mô phỏng.
- **FR-034**: PHẢI nộp đủ 4 sản phẩm: PDF hướng dẫn 1 trang A4, mã nguồn .zip kèm README (cách chạy, công nghệ, tài sản, thư viện, công cụ AI), slide PDF tối đa 10 trang, video MP4 tối đa 3 phút quay sản phẩm chạy thật.

### Key Entities

- **User**: người dùng ví hoặc nhân viên, có SĐT, vai trò, ngày tạo, thiết bị.
- **Contact / Friend**: quan hệ danh bạ và kết bạn giữa các user.
- **Transaction**: giao dịch với số tiền, nội dung, cờ lần đầu, điểm "người lạ".
- **Message / ChatLog**: tin nhắn giữa user và lịch sử hội thoại với chatbot.
- **Case**: ca rủi ro gắn với user và giao dịch, có điểm, mức, trạng thái, nhân viên được gán, ca trực.
- **CaseEvidence**: bằng chứng của ca (tin nhắn, ảnh, chữ OCR, nhãn ảnh).
- **CaseAction**: hành động của nhân viên trên ca (audit log).
- **PhoneBlacklist**: SĐT bị đưa vào danh sách đen, kèm nguồn và lý do.
- **StaffShift**: lịch trực của nhân viên theo ca và ngày.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Giám khảo mới đăng nhập và chạy hết kịch bản mô phỏng trong dưới 1 phút.
- **SC-002**: Cảnh báo "người lạ" hiện trong dưới 3 giây sau khi giao dịch đến, và đúng với 5 điều kiện trong 100% bộ test đơn vị của rule engine.
- **SC-003**: Chatbot đọc được ảnh mẫu của cả 4 lớp và trả mức rủi ro kèm lý do.
- **SC-004**: Mọi ca xuất hiện trong hàng đợi của đúng ca trực.
- **SC-005**: Sau khi nhân viên kết luận, người dùng thấy kết quả trong app trong tối đa 3 giây (polling) mà không cần tải lại.
- **SC-006**: Tra cứu SĐT và đồ thị hoạt động trong mọi màn chi tiết ca.
- **SC-007**: Có báo cáo đánh giá cho từng mô hình trong `reports/`, gồm kết quả trên tập khác phân phối.
- **SC-008**: Đủ 4 sản phẩm nộp, đúng giới hạn trang và thời lượng, trước 03/12.

## Assumptions

- Dữ liệu huấn luyện là mô phỏng (PaySim làm nền cùng dữ liệu tự sinh), nên số liệu đánh giá chỉ phản ánh dữ liệu mô phỏng.
- Mô hình học máy huấn luyện offline và nạp lúc khởi động. LLM dùng Amazon Bedrock qua vai trò IAM. Ollama chỉ dùng khi phát triển cục bộ.
- Nhóm 2 người, đóng băng tính năng tối 01/12.

## Clarifications

- Ngày bắt đầu thực tế là 27/11, khớp với PLAN.
- Region Bedrock: Singapore (`ap-southeast-1`). Model ID chưa chốt, sẽ cập nhật sau khi kiểm tra ngày 0.
- Khóa RSA đã gửi trong chat: cần thu hồi (xem Open Questions).
- Gắn cờ tài khoản nghĩa là chặn tài khoản đó chuyển khoản thêm (xem FR-035).

## Open Questions

- [NEEDS CLARIFICATION] Model Bedrock nào hỗ trợ tiếng Việt và ảnh trong `ap-southeast-1`? Người dùng sẽ cung cấp sau.
- [NEEDS CLARIFICATION] Có gắn được vai trò `hackathon-bedrock-ec2` vào EC2 không? Người dùng sẽ trả lời sau. Nếu không, dùng Lambda hoặc hỏi ban tổ chức.
- [ACTION, người dùng] Thu hồi khóa RSA đã gửi trong chat, ở nơi đã cấp khóa đó (ví dụ xóa key pair EC2 hoặc xóa khóa SSH khỏi GitHub/máy chủ). Việc này phải do chủ tài khoản thực hiện.
