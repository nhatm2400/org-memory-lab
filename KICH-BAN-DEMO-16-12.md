# Kịch bản demo full luồng, thứ Tư 16/12

Luồng: người đóng góp đăng tài liệu lên R&D Hub → worker bóc tách thành thẻ → xuất thẻ → Second Brain nạp → hỏi trên Thổ Thần → quản trị thu hồi quyền → COO xem màn theo dõi.

## Chuẩn bị trước giờ họp (PowerShell, 6 cửa sổ)

Bật Docker Desktop trước. Đặt khóa cố định ở cửa sổ 4 để không phải sửa Thổ Thần mỗi lần chạy lại.

| Cửa sổ | Thư mục | Lệnh |
|---|---|---|
| 1. DB | `agentlize-headquarters` | `npm run db:up` |
| 2. R&D Hub | `agentlize-headquarters` | `npm run dev` rồi mở http://localhost:3000 |
| 3. Worker | `agentlize-headquarters` | xem khối lệnh A bên dưới |
| 4. Second Brain | `org-memory-lab` | xem khối lệnh B bên dưới |
| 5. Đường hầm | bất kỳ | `cloudflared tunnel --url http://127.0.0.1:8800` |
| 6. Xuất thẻ | `agentlize-headquarters\worker` | xem khối lệnh C bên dưới |

Khối lệnh A, worker (nạp biến từ `.env` vào cửa sổ này, không in ra):
```
Get-Content .env | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object { $k, $v = $_ -split '=', 2; Set-Item "env:$k" $v.Trim('"') }
$env:DATABASE_URL = $env:DATABASE_URL -replace '@localhost:', '@127.0.0.1:'
worker\.venv\Scripts\python.exe worker\consume_jobs.py
```
`AI_WORKER_PYTHON` chỉ dùng cho e2e, chạy worker tay thì gọi thẳng python của `worker\.venv` như trên. `LLM_PROVIDER` lấy theo `.env`; nếu là `fake` thì thẻ chỉ là dữ liệu giả.

Khối lệnh B, Second Brain:
```
$env:GATEWAY_MOCK_KEY = "<chuỗi dài tự đặt>"
python -m gateway_mock.live --rd-hub-export E:\FPTU\PRJ\Appota\rd-hub-export.json
```
Có `--rd-hub-export` thì ngày hệ thống của kho là hôm nay, nên bài tháng 12 có hiệu lực.

Khối lệnh C, xuất thẻ (chạy lại sau mỗi lần worker bóc tách xong):
```
Get-Content ..\.env | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object { $k, $v = $_ -split '=', 2; Set-Item "env:$k" $v.Trim('"') }
$env:DATABASE_URL = $env:DATABASE_URL -replace '@localhost:', '@127.0.0.1:'
.venv\Scripts\python.exe export_cards.py --out E:\FPTU\PRJ\Appota\rd-hub-export.json
```

Trên Thổ Thần desktop: sửa Endpoint thành `https://<địa-chỉ-cửa-sổ-5>.trycloudflare.com/mcp`, header `Authorization: Bearer <khóa ở khối B>`, rồi Test connection (chi tiết ở HUONG-DAN-DEMO-THO-THAN.md). Mở http://127.0.0.1:8802 đặt cạnh Thổ Thần. Bấm "Nạp bài mới từ R&D Hub" một lần cho chắc.

## 6 cảnh

Câu hỏi bắt đầu bằng "Theo tài liệu công ty, ..." để Thổ Thần gọi skill. Không thêm "trên Second Brain" và không ghi năm vào câu: đã đo, hai thứ này làm kho từ chối nhầm hoặc kéo nhầm bài khác. Mỗi lần đổi người hỏi thì mở cuộc trò chuyện mới.

| Cảnh | Ai | Làm gì, nói gì | Chỉ trên màn hình | Nếu lỗi |
|---|---|---|---|---|
| 1 | Người đóng góp | Trên R&D Hub, tạo bài, tải tệp (ví dụ báo cáo docx có bảng số liệu), gắn tệp vào bài rồi đăng | Bài ở trạng thái đã đăng, nguồn đang xử lý | Dùng bài "Báo cáo ca biên về tăng trưởng kinh tế" đã có sẵn |
| 2 | Worker | Cửa sổ 3 nhận việc, bóc tách. Mở thẻ trên R&D Hub | Tóm tắt, bảng số liệu, mỗi ý có trích dẫn nguyên văn từ tệp, ý không khớp bị loại | Mở thẻ đã bóc sẵn; nói rõ worker chạy nền |
| 3 | Người duyệt (chưa có) | Nói: hệ thống chưa có người duyệt, thẻ vào Second Brain với nhãn "chưa được duyệt" | Nhãn chưa được duyệt ở cảnh 4 | Slide 8: phương án B thêm cột người duyệt |
| 4 | Người dùng (Lan) | Chạy khối C, bấm "Nạp bài mới từ R&D Hub". Trên màn theo dõi chọn Lan. Hỏi trên Thổ Thần: "Theo tài liệu công ty, tăng trưởng GDP của Việt Nam và Thái Lan là bao nhiêu?" | Câu trả lời có bảng Việt Nam 8.1 và 5.0, Thái Lan 2.5 và 1.9, nguồn là bài R&D Hub, nhãn chưa được duyệt; bên phải hiện lượt hỏi | Ô "Thử hỏi ngay trên máy", hoặc lệnh dự phòng ở dưới |
| 5 | Quản trị | Chọn An. Hỏi: "Theo tài liệu công ty, cho tôi xem báo cáo tiến độ dự án X" (trả lời được). Bấm "Thu hồi quyền xem dự án X của An", mở trò chuyện mới, hỏi lại | Lần sau bị chặn ngay; bên phải tài liệu dự án X chuyển "Bị chặn", số tài liệu An được xem giảm | Trang web/demo-second-brain.html tình huống 4 |
| 6 | COO | Kéo màn theo dõi cho COO xem | Ai hỏi, được xem gì, bị chặn gì, trả gì về; mỗi câu trả lời đều có nguồn | Slide 8 |

Câu dự phòng cho cảnh 4: "Theo tài liệu công ty, nên dùng công cụ OCR nào cho hoá đơn scan?" hoặc "Theo tài liệu công ty, dân số đô thị của Indonesia chiếm bao nhiêu phần trăm?".

## Lệnh hỏi dự phòng (không cần Thổ Thần, đường hầm hay màn theo dõi)

Trong `org-memory-lab`:
```
python tools/hoi_rd_hub.py --export E:\FPTU\PRJ\Appota\rd-hub-export.json --user lan "Tăng trưởng GDP của Việt Nam và Thái Lan là bao nhiêu?"
```
Nếu chưa xuất được tệp mới thì dùng `E:\FPTU\PRJ\Appota\rd-hub-export-thu.json`. Demo riêng phần memory: `python tools/demo_memory.py` rồi mở `web/demo-memory.html`.

## Sau buổi demo

Bấm "Làm lại từ đầu" (thẻ R&D Hub đã nạp vẫn giữ). Tắt cửa sổ 5 trước tiên vì ai có địa chỉ đường hầm và khóa đều hỏi được, rồi Ctrl+C các cửa sổ còn lại.
