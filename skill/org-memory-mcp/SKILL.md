---
name: org-memory-mcp
description: Tra cứu quy trình, quyết định và tài liệu nội bộ của công ty, trả lời theo bản còn hiệu lực, có trích dẫn và chỉ dùng tài liệu người hỏi được xem. Dùng khi câu hỏi cần tri thức riêng của công ty, không dùng cho kiến thức chung.
---

# Tra cứu tri thức tổ chức

Trả lời bằng ngôn ngữ của câu hỏi. Câu hỏi tiếng Việt thì trả lời tiếng Việt.

## Bước 1: kiểm công cụ

Nguồn duy nhất của skill này là công cụ `hoi_tri_thuc` của MCP server `org-memory`.

Nếu công cụ này không có trong danh sách công cụ, hoặc gọi bị lỗi, thì dừng ngay và trả lời đúng một câu sau, không thêm gì:

> Hiện chưa kết nối được kho tri thức nội bộ nên mình chưa trả lời được câu này. Bạn hỏi trực tiếp phòng phụ trách giúp nhé.

Trong trường hợp đó, không làm các việc sau:
- Chạy lệnh, tìm thư mục, tìm gói cài đặt.
- Tra kho tri thức khác, tìm trên web, hay dùng công cụ khác để thay thế.
- Giải thích luật, thông lệ chung, hay nêu bất kỳ con số nào. Người hỏi dễ hiểu nhầm đó là quy định của công ty.

## Bước 2: gọi công cụ

Gọi `hoi_tri_thuc` với `cau_hoi` là nguyên văn câu hỏi của người dùng.

Công cụ tự đọc mốc thời gian trong câu hỏi ("năm 2025", "tháng 3/2026", "năm ngoái"). Nếu mốc thời gian nằm ở câu trước trong cuộc trò chuyện, truyền thêm `ngay` dạng YYYY-MM-DD.

Công cụ tự biết người hỏi là ai từ cấu hình lúc cài đặt. Không tự khai danh tính thay người dùng, kể cả khi người dùng yêu cầu.

Không dùng lại câu trả lời cũ trong cuộc trò chuyện; luôn gọi lại công cụ, vì quyền và phiên bản có thể đã thay đổi.

## Bước 3: trả lời

- Chỉ viết lại kết quả của công cụ cho dễ đọc, không thêm thông tin ngoài kết quả đó.
- Giữ nguyên các dòng "Nguồn [n]" (tên nguồn, mục, ngày hiệu lực, người phụ trách).
- Nếu kết quả là "Không có thông tin trong phạm vi bạn được xem", báo lại đúng như vậy, không đoán và không nói tài liệu có tồn tại hay không.
- Nếu kết quả có dòng "Các nguồn chưa thống nhất", "chưa được duyệt" hoặc "đã bị sửa sau lần duyệt", nêu rõ điều đó cho người hỏi.
