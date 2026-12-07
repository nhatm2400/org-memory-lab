# Demo Second Brain trên Thổ Thần (chạy trên máy)

Mục tiêu: người xem thấy skill trên Thổ Thần gọi xuống Second Brain đang chạy trên máy, đúng vai thì lấy được tài liệu, sai vai thì bị chặn. Màn hình chia đôi: bên trái là Thổ Thần, bên phải là màn theo dõi của Second Brain. Mỗi câu hỏi trên Thổ Thần hiện ngay một dòng bên phải, nên người xem thấy hai bên nối với nhau.

```
Thổ Thần (máy chủ công ty)  gọi MCP qua  đường hầm HTTPS  tới  Gateway giả (máy MN, cổng 8800)
Gateway giả  chuyển xuống  Second Brain (máy MN, cổng 8801)
Màn theo dõi (máy MN, cổng 8802) hiện từng lượt
```

Dữ liệu và nhân sự đều là giả lập. Thổ Thần chỉ nhận về các đoạn trích mà người hỏi được xem.

## Chuẩn bị (một lần)

1. Cài cloudflared để mở đường hầm. Đây là đường hầm tạm, không cần tài khoản, mỗi lần chạy ra một địa chỉ khác:
   `winget install --id Cloudflare.cloudflared`
2. Cài skill `skill/org-memory` lên Thổ Thần, cách giống lần thử ngày 16/11.

## Mỗi lần demo

1. Cửa sổ PowerShell thứ nhất, trong thư mục `org-memory-lab`:
   ```
   python -m gateway_mock.live
   ```
   Lệnh này in ra địa chỉ màn theo dõi và dòng `Authorization: Bearer ...`. Chép dòng đó lại.
2. Cửa sổ thứ hai:
   ```
   cloudflared tunnel --url http://127.0.0.1:8800
   ```
   Lệnh này in ra địa chỉ dạng `https://<tên-ngẫu-nhiên>.trycloudflare.com`.
3. Trên Thổ Thần, vào Skill Store, tab Custom, bấm Add:
   - Kiểu Streamable HTTP. Endpoint là `https://<tên-ngẫu-nhiên>.trycloudflare.com/mcp`.
   - MCP name: `second-brain`. Auth type: No auth.
   - HTTP Headers: thêm `Authorization` với giá trị `Bearer ...` đã chép ở bước 1.
   - Bấm Test connection rồi Install. Đường hầm đổi địa chỉ hoặc khóa đổi thì phải sửa lại hai ô này.
4. Mở `http://127.0.0.1:8802` trong trình duyệt và đặt cạnh cửa sổ Thổ Thần.

## Kịch bản (khoảng 5 phút)

Mỗi lần đổi người hỏi thì mở một cuộc trò chuyện mới trên Thổ Thần, để AI không dùng lại câu trả lời cũ.

| Bước | Trên màn theo dõi | Hỏi trên Thổ Thần | Người xem thấy |
|---|---|---|---|
| 1 | Chọn Lan (nhân viên marketing) | Cho tôi xem báo cáo tiến độ dự án X | Bị từ chối. Bên phải: tài liệu dự án X "Bị chặn" vì chỉ nhóm dự án X được xem |
| 2 | Chọn Minh (thành viên dự án X) | Câu như trên | Được trả lời, có nguồn và người phụ trách |
| 3 | Chọn An (được chia sẻ dự án X) | Câu như trên | Được trả lời |
| 4 | Bấm "Thu hồi quyền xem dự án X của An" | Câu như trên (cuộc trò chuyện mới) | Bị chặn ngay. Số tài liệu An được xem giảm 1 |
| 5 | Chọn Lan | Họp giao ban sáng thứ Sáu đã bị bỏ chưa? | Câu trả lời nói rõ mới là đề xuất, chưa duyệt |
| 6 | Bấm "Hùng nghỉ việc, bàn giao cho Thảo", chọn Thảo | Hợp đồng với khách hàng ABC có hiệu lực đến khi nào? | Phụ trách ghi Thảo, nhận bàn giao từ Hùng |
| 7 | Chọn Lan | Tóm tắt repo GitHub bằng AI làm sao để không tốn nhiều token? | Trả lời từ bài đăng trên R&D Hub |

Bấm "Làm lại từ đầu" để quay về trạng thái ban đầu trước buổi demo sau.

## Nếu Thổ Thần chưa gọi được

- Chưa có dòng nào hiện ở màn theo dõi: kiểm lại đường hầm còn chạy không và Endpoint có `/mcp` ở cuối không. Dùng ô "Thử hỏi ngay trên máy" để chắc phần trên máy vẫn chạy.
- Test connection báo 401: header `Authorization` sai hoặc khóa đã đổi vì chạy lại bước 1. Muốn khóa cố định thì đặt trước `$env:GATEWAY_MOCK_KEY = "<chuỗi dài tự đặt>"`.
- Thổ Thần không gọi tool mà trả lời bằng hiểu biết chung: skill chưa được kích hoạt. Hỏi rõ hơn, ví dụ "Theo tài liệu công ty, ...".
- Máy chủ Thổ Thần chặn địa chỉ trycloudflare.com: cách này không dùng được, cần hỏi mentor một địa chỉ trong mạng công ty. Trong lúc đó dùng ô thử trên màn theo dõi và trang `web/demo-second-brain.html`.

## Lưu ý an toàn

- Ai có địa chỉ đường hầm và khóa đều hỏi được với vai đang chọn. Chỉ dùng dữ liệu giả lập và tắt cả hai cửa sổ khi xong.
- Màn theo dõi chỉ nghe trên máy (`127.0.0.1`), không đi qua đường hầm.
