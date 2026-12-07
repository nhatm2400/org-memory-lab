---
name: org-memory
description: "Trả lời câu hỏi về quy định, quy trình, quyết định và tài liệu nội bộ của công ty theo bản còn hiệu lực, có trích nguồn, chỉ từ tài liệu người hỏi được xem. Dùng khi câu hỏi cần tri thức riêng của công ty như báo trước bao lâu, quy trình gồm mấy bước, cuộc họp đã chốt gì, hoặc khi người dùng muốn tìm, xem một tài liệu nội bộ."
metadata:
  appota.namespace: agentlize
  appota.visibility: public
  appota.owner: nhom-second-brain
  appota.version: 0.4.1
  appota.risk_label: data_only
  appota.data: kb.oml-tra-cuu
  appota.writes: "false"
  appota.source: agentlize
  appota.category: knowledge
  appota.tags: second-brain, quy-dinh, quy-trinh, tri-thuc-noi-bo
  appota.when_not_to_use: "Không dùng cho số liệu cá nhân như số ngày phép còn lại hay giờ chấm công (dùng skill chấm công), không dùng cho danh sách ứng viên (dùng skill tuyển dụng), không dùng cho kiến thức chung hay luật nhà nước."
  appota.examples: "Xin nghỉ phép phải báo trước bao lâu? | Quy trình hoàn ứng bây giờ thế nào? | Họp ngày 20/10 chốt gì về dự án X? | Năm 2025 quy định nghỉ phép ra sao? | Cho tôi xem báo cáo tiến độ dự án X"
---
# Tri thức nội bộ qua Second Brain

Trả lời bằng ngôn ngữ của câu hỏi. Câu hỏi tiếng Việt thì trả lời tiếng Việt.

Dữ liệu đến từ Second Brain qua AgentLize Gateway, bằng danh tính của chính người hỏi. Second Brain tự lọc: chỉ trả đoạn tài liệu người hỏi được xem, theo bản còn hiệu lực.

## Trước khi đọc dữ liệu

Skill này không tự có dữ liệu. Mọi nội dung đọc qua tool `source_query` của AgentLize Gateway với nguồn `kb.oml-tra-cuu`.

- Không thấy tool `source_query`: nói người dùng cần nối AgentLize Gateway (MCP) và đăng nhập bằng Lark một lần, rồi hỏi lại. Dừng.
- Gateway trả `needs_account_link`: đưa đúng `link_url` Gateway trả về, nói ngắn: mở link, đồng ý liên kết, rồi hỏi lại. Dừng.
- Gateway trả `denied`: nói rõ lý do Gateway đưa ra và gợi ý dùng qua Thổ Thần. Dừng.
- Gateway trả `rate_limited` hoặc `error`: nói chưa lấy được dữ liệu, đề nghị thử lại sau. Dừng.

Khi dừng ở các trường hợp trên, không làm các việc sau:
- Chạy lệnh, tìm thư mục, tra kho tri thức khác, tìm trên web.
- Giải thích luật, thông lệ chung, hay nêu bất kỳ con số nào. Người hỏi dễ hiểu nhầm đó là quy định của công ty.

## Các bước

1. Gọi `source_query` với `source` là `kb.oml-tra-cuu` và `filters`. Ngay lượt gọi đầu tiên đã phải có `filters.cau_hoi`: không gọi chỉ với `source` để dò nguồn có gì, vì thiếu câu hỏi thì nguồn trả lỗi `thieu-cau-hoi`.
   - `cau_hoi`: nguyên văn câu hỏi của người dùng.
   - `ngay` (YYYY-MM-DD): chỉ khi mốc thời gian nằm ở câu trước trong cuộc trò chuyện. Mốc nằm ngay trong câu hỏi ("năm 2025", "tháng 3/2026") thì nguồn tự đọc.
   Không thêm email hay tên người vào `filters`: Gateway tự gửi danh tính người hỏi, kể cả khi người dùng nhờ hỏi thay người khác.
2. `rows` rỗng: trả lời đúng một câu "Không có thông tin trong phạm vi bạn được xem." Không đoán, không nói tài liệu có tồn tại hay không.
3. Có `rows`: trả lời từ `trich_doan`, rồi ghi nguồn cho từng dòng: `nguon`, mục `muc`, hiệu lực từ `hieu_luc`, người phụ trách `phu_trach`.
   Ghi rõ câu trả lời tính theo bản còn hiệu lực tại ngày `as_of`. Người dùng không nêu ngày thì `as_of` là hôm nay; nêu ngày thì nhắc lại ngày đó.
4. Đọc `co` của từng dòng:
   - `mau-thuan`: nói các nguồn chưa thống nhất, nêu cả hai, cần người phụ trách xác nhận.
   - `chua-duyet`: nói đây mới là đề xuất, chưa được duyệt.
   - `da-sua`: nói nguồn đã bị sửa sau lần duyệt gần nhất, cần người phụ trách xác nhận lại.
5. Có `ghi_chu` thì nêu thêm ở cuối.
6. Người dùng xin cả tài liệu: đưa các đoạn trong `rows` kèm tên tài liệu và người phụ trách, rồi nói bản đầy đủ thì liên hệ người phụ trách. Không tự viết thêm phần còn lại của tài liệu.

## Lưu ý

- Chỉ viết lại kết quả cho dễ đọc, không thêm thông tin ngoài `rows`.
- Luôn gọi lại `source_query` cho mỗi câu hỏi, không dùng lại câu trả lời cũ trong cuộc trò chuyện, vì quyền và phiên bản có thể đã đổi.
