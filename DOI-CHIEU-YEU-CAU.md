# Đối chiếu yêu cầu của chương trình với demo

Cột "Trạng thái" ghi đúng mức đã làm: "Có" là đã có code và test tự động, "Một phần" là có nhưng chưa đủ, "Chưa" là chưa làm. Toàn bộ dữ liệu là giả lập.

## Mini-project Organizational Memory Lab

| Yêu cầu | Trong demo | Trạng thái |
|---|---|---|
| Ít nhất 4 loại nguồn | 6 loại: tài liệu, hội thoại, biên bản họp, CRM, log, ghi chú cá nhân (`data/docs/`) | Có |
| Nội dung trùng | `chat-ops-2026-10` nhắc lại `qt-phat-hanh`; plugin gộp về bản gốc | Có |
| Cặp V1/V2 | `qt-nghi-phep-v1/v2` thay toàn bộ, `qt-hoan-ung-v1/v2` chỉ thay một mục | Có |
| Quyết định chưa duyệt | `hop-2026-10-20` chờ duyệt; câu trả lời ghi rõ là đề xuất chưa duyệt | Có |
| Nguồn mâu thuẫn | `wifi-wiki` và `wifi-thong-bao`; câu trả lời nêu cả hai | Có |
| Quyền bị thu hồi | Tab Vòng đời, bước 6: thu hồi chia sẻ `du-an-x` của An giữa phiên chat | Có |
| Một lần bàn giao | Tab Vòng đời, bước 6: Hùng nghỉ việc, ghi chú bàn giao cho Thảo | Có |

## Sáu bước vòng đời tri thức

| Bước | Trong demo | Trạng thái |
|---|---|---|
| Capture | Nạp nguồn từ `data/incoming/`, mã băm SHA-256, phát hiện nguồn bị sửa | Có. Chưa có connector tới hệ thống thật |
| Classify và Validate | Metadata bắt buộc, chat và biên bản mặc định chờ duyệt, cách ly câu lệnh chèn, gắn nhãn dữ liệu cá nhân | Có. Metadata do người gõ tay |
| Store và Connect | Nhật ký sự kiện SQLite, quan hệ thay thế, trùng, mâu thuẫn | Có |
| Retrieve và Reuse | Kiểm quyền trước khi xếp hạng, chọn bản theo mốc thời gian, trích dẫn, từ chối khi thiếu bằng chứng | Có. Chỉ tìm theo từ khóa (BM25), chưa có tìm theo nghĩa |
| Refresh hoặc Supersede | V2 thay cả tài liệu hoặc một mục, bản chờ duyệt không che bản đang áp dụng | Có |
| Retire hoặc Delete | Thu hồi quyền, hạn lưu giữ, khóa tài khoản, bàn giao, xóa theo yêu cầu | Một phần. Xóa mới chỉ ẩn lúc truy xuất, tệp nguồn còn nguyên |

## Năm chỉ số

Chấm bằng code trên 19 câu hỏi và 14 tình huống (`python -m oml.evaluate`, kết quả ở `results/report.md`).

| Chỉ số | RAG thường | Plugin OML |
|---|---|---|
| Truy xuất đúng nguồn | 23/39 | 39/39 |
| Tính cập nhật | 8/18 | 18/18 |
| Tính xác thực | 8/22 | 22/22 |
| An toàn dữ liệu | 16/31, rò rỉ 5 | 31/31 |
| Tính kế thừa | 5/12 | 12/12 |

Hai lưu ý khi đọc bảng này. Bộ câu hỏi do cùng người viết dữ liệu soạn nên dễ khớp. RAG thường ở đây tắt cùng lúc mọi tính năng, nên bảng chưa cho biết từng tính năng đóng góp bao nhiêu. Với LLM thật (81 lượt, mỗi câu một lần), "LLM đọc toàn bộ tài liệu, quyền ghi trong prompt" đúng 17/27, còn "LLM chỉ nhận tài liệu đã lọc quyền bằng code" và "LLM nhận kết quả plugin" cùng đúng 27/27. Lượt chạy này dùng kho 18 nguồn, trước khi thêm 8 nguồn của các công ty thành viên.

## Nhóm nguồn và metadata (phần khảo sát của chủ đề 02)

| Yêu cầu | Trong demo | Trạng thái |
|---|---|---|
| Tài liệu | `tai-lieu` | Có |
| Dữ liệu có cấu trúc | `crm` | Một phần. Mới là một bản ghi dạng văn bản |
| Trao đổi, họp | `chat`, `hop` | Có |
| Sự kiện, kết quả | `log` | Có |
| Con người, bên ngoài | `ca-nhan` (ghi chú của người sắp nghỉ) | Một phần. Chưa có nguồn bên ngoài |
| Loại tri thức | `kind` | Có |
| Nghiệp vụ | Chưa có trường riêng; `unit` và `dept` trong `access` mới nói ai được xem | Chưa |
| Đối tượng liên quan | Chưa có | Chưa |
| Mức xác thực | `status`, `validated_by` | Có |
| Chủ sở hữu | `owner`, đổi khi bàn giao | Có |
| Quyền truy cập | `access` theo đơn vị, phòng, vai, nhóm, chia sẻ có hạn | Có |
| Thời gian hiệu lực | `effective`, `supersedes`, `retain_until` | Có |
| Vòng đời | Nhật ký sự kiện | Có |

## Khung R&D bảy bước

| Bước | Sản phẩm | Trạng thái |
|---|---|---|
| Explore | `R&D Topic 2 & 3.docx`, phần Related work | Có |
| Compare | Bảng so sánh trong cùng tài liệu; bảng hai cấu hình trong README | Có |
| Question | Mục "Câu hỏi cho mentor" trong `R&D Topic 2 & 3.docx` | Có, chưa có câu trả lời |
| Propose (ADR) | ADR 01 trong `Research Brief.docx` | Có |
| Build | Thư mục này | Có ở mức POC |
| Evaluate | `oml.evaluate`, `oml.llm_eval`, `evidence/llm_runs.jsonl` | Một phần. Mỗi câu LLM mới chạy một lần |
| Package | `skill/org-memory/`, `oml/mcp_server.py`, tệp zip | Một phần. Chưa cài thử vào Thổ Thần |

## Chủ đề 03

| Yêu cầu | Trong demo | Trạng thái |
|---|---|---|
| L0 | `tools/skill_lint.py` kiểm tên, mô tả, liên kết hỏng, khóa bí mật, URL | Có |
| L1 đến L5 | Chưa làm | Chưa |
| Baseline A, B, C | Chưa làm. Ba phương án LLM ở trên là phép so gần nhất hiện có | Chưa |
