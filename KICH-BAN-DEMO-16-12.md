# Kịch bản demo thứ Tư 16/12

Câu chuyện cần kể: một người trong team đăng tài liệu lên R&D Hub. Máy tự đọc tài liệu và rút ra một "thẻ tri thức" (tóm tắt, bảng số liệu, kèm câu gốc trích từ tài liệu). Thẻ được đưa sang Second Brain. Một người khác hỏi trên Thổ Thần và nhận đúng nội dung của thẻ đó, có ghi rõ lấy từ tài liệu nào. Sau đó quản trị rút quyền xem của An, và An hỏi lại thì không còn được trả lời. Cuối cùng COO xem màn theo dõi để biết ai đã hỏi gì.

## Trước giờ họp: mở 6 cửa sổ PowerShell

Mở Docker Desktop trước. Đặt sẵn một khóa cố định ở cửa sổ 4, để lỡ phải chạy lại thì không phải sửa cài đặt trên Thổ Thần.

| Cửa sổ | Mở trong thư mục | Gõ lệnh |
|---|---|---|
| 1. Cơ sở dữ liệu | `agentlize-headquarters` | `npm run db:up` |
| 2. R&D Hub | `agentlize-headquarters` | `npm run dev`, rồi mở http://localhost:3000 |
| 3. Bộ đọc tài liệu | `agentlize-headquarters` | khối lệnh A |
| 4. Second Brain | `org-memory-lab` | khối lệnh B |
| 5. Đường hầm cho Thổ Thần | thư mục nào cũng được | `cloudflared tunnel --url http://127.0.0.1:8800` |
| 6. Xuất thẻ | `agentlize-headquarters\worker` | khối lệnh C |

Khối lệnh A, chạy bộ đọc tài liệu. Dòng đầu nạp cấu hình từ tệp `.env` vào cửa sổ này mà không in ra màn hình:
```
Get-Content .env | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object { $k, $v = $_ -split '=', 2; Set-Item "env:$k" $v.Trim('"') }
$env:DATABASE_URL = $env:DATABASE_URL -replace '@localhost:', '@127.0.0.1:'
worker\.venv\Scripts\python.exe worker\consume_jobs.py
```
Nếu `.env` đặt `LLM_PROVIDER=fake` thì thẻ sinh ra chỉ là dữ liệu mẫu, không phải nội dung thật của tài liệu.

Khối lệnh B, chạy Second Brain:
```
$env:GATEWAY_MOCK_KEY = "<chuỗi dài tự đặt>"
python -m gateway_mock.live --rd-hub-export E:\FPTU\PRJ\Appota\rd-hub-export.json
```
Chạy kèm `--rd-hub-export` thì Second Brain lấy ngày hôm nay làm mốc, nên bài đăng trong tháng 12 được tính là đang có hiệu lực.

Khối lệnh C, xuất thẻ. Chạy lại mỗi khi bộ đọc tài liệu đọc xong một tài liệu mới:
```
Get-Content ..\.env | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object { $k, $v = $_ -split '=', 2; Set-Item "env:$k" $v.Trim('"') }
$env:DATABASE_URL = $env:DATABASE_URL -replace '@localhost:', '@127.0.0.1:'
.venv\Scripts\python.exe export_cards.py --out E:\FPTU\PRJ\Appota\rd-hub-export.json
```

Trên Thổ Thần desktop, sửa ô Endpoint thành `https://<địa chỉ hiện ở cửa sổ 5>.trycloudflare.com/mcp`. Thêm header `Authorization` với giá trị `Bearer <khóa đặt ở khối B>`, rồi bấm Test connection. Chi tiết từng bước có trong HUONG-DAN-DEMO-THO-THAN.md.

Mở http://127.0.0.1:8802 và đặt cạnh cửa sổ Thổ Thần. Bấm thử nút "Nạp bài mới từ R&D Hub" một lần.

## Sáu cảnh

Mở đầu câu hỏi bằng "Theo tài liệu công ty, ..." để Thổ Thần biết phải tra tài liệu. Đừng thêm "trên Second Brain" và đừng nhắc năm trong câu hỏi. Tôi đã thử: hai thứ này làm hệ thống không tìm ra câu trả lời, hoặc lấy nhầm bài khác. Mỗi lần đổi người hỏi thì mở một cuộc trò chuyện mới.

| Cảnh | Ai | Làm gì, nói gì | Chỉ cho người xem | Nếu trục trặc |
|---|---|---|---|---|
| 1 | Người đóng góp | Trên R&D Hub, tạo bài, tải một tệp lên (ví dụ báo cáo docx có bảng số liệu), gắn tệp vào bài rồi đăng | Bài đã đăng, tệp đang được xử lý | Dùng bài "Báo cáo ca biên về tăng trưởng kinh tế" có sẵn |
| 2 | Bộ đọc tài liệu | Cửa sổ 3 nhận tệp và đọc. Mở thẻ trên R&D Hub | Tóm tắt, bảng số liệu. Ý nào cũng kèm câu gốc trích từ tệp; ý nào không có câu gốc thì bị bỏ | Mở thẻ đã có sẵn, nói rằng bộ đọc tài liệu chạy ngầm |
| 3 | Người duyệt (chưa có) | Nói thẳng: hệ thống chưa có bước duyệt, nên thẻ sang Second Brain với nhãn "chưa được duyệt" | Nhãn chưa được duyệt sẽ hiện ở cảnh 4 | Slide kế hoạch: bổ sung người duyệt |
| 4 | Người dùng (Lan) | Chạy khối lệnh C, bấm "Nạp bài mới từ R&D Hub". Trên màn theo dõi chọn Lan. Hỏi trên Thổ Thần: "Theo tài liệu công ty, tăng trưởng GDP của Việt Nam và Thái Lan là bao nhiêu?" | Câu trả lời có bảng: Việt Nam 8.1 và 5.0, Thái Lan 2.5 và 1.9. Câu trả lời ghi rõ lấy từ bài nào trên R&D Hub, kèm nhãn chưa được duyệt. Màn theo dõi bên phải hiện ngay lượt hỏi này | Ô "Thử hỏi ngay trên máy", hoặc lệnh hỏi dự phòng ở dưới |
| 5 | Quản trị | Chọn An. Hỏi: "Theo tài liệu công ty, cho tôi xem báo cáo tiến độ dự án X" (An được trả lời). Bấm "Thu hồi quyền xem dự án X của An", mở trò chuyện mới, hỏi lại | Lần hỏi sau bị từ chối ngay. Màn theo dõi ghi báo cáo dự án X là "Bị chặn", số tài liệu An được xem giảm đi | Trang web/demo-second-brain.html, tình huống 4 |
| 6 | COO | Kéo màn theo dõi cho COO xem | Ai đã hỏi, được xem tài liệu nào, bị chặn tài liệu nào, nhận về gì. Câu trả lời nào cũng ghi rõ lấy từ tài liệu nào | Slide kết quả |

Câu thay thế cho cảnh 4: "Theo tài liệu công ty, nên dùng công cụ OCR nào cho hoá đơn scan?" hoặc "Theo tài liệu công ty, dân số đô thị của Indonesia chiếm bao nhiêu phần trăm?".

## Khi Thổ Thần hoặc đường hầm không chạy

Hỏi thẳng trên máy, trong thư mục `org-memory-lab`:
```
python tools/hoi_rd_hub.py --export E:\FPTU\PRJ\Appota\rd-hub-export.json --user lan "Tăng trưởng GDP của Việt Nam và Thái Lan là bao nhiêu?"
```
Nếu chưa xuất được tệp mới thì thay bằng `E:\FPTU\PRJ\Appota\rd-hub-export-thu.json`.

Muốn cho xem riêng phần trí nhớ của trợ lý (memory): chạy `python tools/demo_memory.py` rồi mở `web/demo-memory.html`.

## Xong buổi demo

Bấm "Làm lại từ đầu" (thẻ R&D Hub đã nạp vẫn còn). Tắt cửa sổ 5 trước tiên, vì ai có địa chỉ đường hầm và khóa đều hỏi được. Sau đó bấm Ctrl+C ở các cửa sổ còn lại.
