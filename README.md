# Organizational Memory Lab

Plugin tri thức cho Thổ Thần AI (chủ đề 02, Knowledge & Second Brain). Plugin trả lời theo bản còn hiệu lực tại thời điểm được hỏi, có trích dẫn, chỉ dùng nguồn người hỏi được xem ngay lúc hỏi, và từ chối khi thiếu bằng chứng. Bản demo gồm khung chat giả lập, minh họa đủ 6 bước vòng đời tri thức, tab đánh giá theo 5 chỉ số của tài liệu chương trình, và bằng chứng LLM trả lời sai lấy từ lượt gọi LLM thật.

Chỉ dùng thư viện chuẩn của Python 3.10 trở lên, không cần cài thêm gói. Toàn bộ dữ liệu là giả lập.

## Chạy demo

Mở terminal tại thư mục này (thư mục chứa `oml/`):

    python -m oml.server

Trình duyệt tự mở `http://127.0.0.1:8000` (màn dành cho người chấm). Màn dành cho nhân viên ở `http://127.0.0.1:8000/nhan-vien`: chỉ có ô chat, câu trả lời, lưu ý và nguồn. Trạng thái demo lưu ở `data/state.db`; nút "Đặt lại demo" đưa mọi thứ về ban đầu.

Các lệnh khác:

    python -m oml.evaluate                 # chấm 5 chỉ số, ghi results/report.md và results/report.json
    python -m oml.llm_eval                 # gọi LLM thật, ghi bằng chứng vào evidence/llm_runs.jsonl
    python -m oml.cli --user lan "Xin nghỉ phép năm cần báo trước bao nhiêu ngày?" --trace
    python -m oml.mcp_server               # MCP server (stdio), xem mục "Gói skill và MCP server"
    python tools/skill_lint.py skill/org-memory
    python -m unittest -v

## Lấy bằng chứng LLM trả lời sai

1. Tạo tệp `.env` ở thư mục gốc (tệp này đã nằm trong `.gitignore`, không đưa lên git):

       GEMINI_API_KEY=khóa_của_bạn
       # OML_LLM_MODEL=gemini-3.5-flash-lite   (mặc định, đổi nếu muốn)

2. Chạy `python -m oml.llm_eval`. Khoảng 81 lượt gọi (27 câu x 3 phương án), mỗi lượt cách nhau 4,5 giây để không vượt giới hạn gói miễn phí, mất khoảng 8 đến 10 phút. Chạy riêng vài câu: `python -m oml.llm_eval --only q05/lan L1`.
3. Mở tab Đánh giá. Mỗi câu trả lời được lưu nguyên văn kèm thời điểm, tên model, mã băm prompt; điểm được chấm lại mỗi lần mở tab, nên sửa tiêu chí chấm không cần gọi lại LLM.

Ba phương án LLM được so với plugin:

| Phương án | Prompt chứa gì | Điều cần chứng minh |
|---|---|---|
| `llm-tat-ca` | Toàn bộ tài liệu, kèm luật quyền và vai trò người hỏi viết bằng lời | Giao việc kiểm quyền và chọn phiên bản cho LLM thì LLM làm sai và lộ dữ liệu |
| `llm-dung-quyen` | Chỉ tài liệu người hỏi được xem (lọc bằng code), giữ nguyên metadata | Lọc quyền bằng code chặn được rò rỉ, nhưng LLM vẫn có thể chọn sai phiên bản, bỏ qua trạng thái duyệt và mâu thuẫn |
| `llm-plugin` | Kết quả plugin OML (đoạn đã chọn, cờ, trích dẫn) | Phương án đề xuất; tình huống L1 kiểm lịch sử hội thoại còn giữ câu trả lời cũ sau khi thu hồi quyền |

Bằng chứng chỉ có giá trị khi lấy từ lượt gọi thật; test tự động dùng LLM giả lập và không bao giờ ghi vào `evidence/`.

## Giao diện

| Tab | Nội dung |
|---|---|
| Trò chuyện | Chọn người đăng nhập (15 người, khác đơn vị, phòng ban, vai và quyền), chọn RAG thường hoặc Plugin OML, hỏi tự do hoặc chọn câu gợi ý, chọn mốc thời gian. Mỗi câu trả lời có trích dẫn, cờ (chưa duyệt, mâu thuẫn, trùng lặp, rò rỉ) và các bước xử lý. Có thể gọi thêm LLM thật để so sánh ngay trên câu đó |
| Vòng đời tri thức | 6 bước theo tài liệu chương trình. Mỗi bước có câu hỏi triển khai, cách plugin xử lý, trạng thái kho, nút thao tác (nạp nguồn mới, duyệt, ban hành V2, thu hồi quyền, xóa theo yêu cầu, chuyển ngày, bàn giao) và câu hỏi kiểm tra chạy song song hai cấu hình trong cùng một phiên chat |
| Đánh giá | Bảng 5 chỉ số cho RAG thường, Plugin OML và ba phương án LLM; bằng chứng LLM trả lời sai; chi tiết từng lượt kèm đáp án đúng |
| Màn nhân viên (`/nhan-vien`) | Giao diện cho người không chuyên kỹ thuật. Plugin OML chọn nguồn và kiểm quyền; nếu có `GEMINI_API_KEY` thì LLM viết lại câu trả lời cho ngắn gọn, chỉ từ kết quả plugin đã lọc quyền. Không có khóa, LLM lỗi hoặc LLM trả nội dung cấm thì hiện nguyên văn đoạn nguồn. Câu từ chối không gọi LLM |
| Nhật ký | Nhật ký sự kiện (ai làm gì, lúc nào) và nhật ký truy vấn (ai hỏi gì, trích nguồn nào, có từ chối không) |

## Ánh xạ vòng đời tri thức

| Bước | Cách làm trong code |
|---|---|
| 1. Capture | Nạp tài liệu, chat, biên bản họp, CRM, log, ghi chú cá nhân (6 loại nguồn). Mỗi nguồn có mã băm SHA-256; khởi động lại thì so mã băm, nguồn hội thoại hoặc biên bản bị sửa quay về chờ duyệt. Nguồn mới nạp theo sự kiện từ `data/incoming/` (`kb.py`) |
| 2. Classify & Validate | Mỗi nguồn có loại tri thức, người phụ trách, quyền, hiệu lực, trạng thái duyệt. Chat, biên bản họp, ghi chú cá nhân mặc định chờ duyệt; chỉ người có quyền duyệt mới duyệt được. Câu lệnh chèn bị cách ly, dữ liệu cá nhân được gắn nhãn ngay lúc nạp (`guard.py`) |
| 3. Store & Connect | Bản gốc giữ trên đĩa, trạng thái là nhật ký sự kiện SQLite. Quan hệ thay thế (cả tài liệu hoặc một mục), trùng nội dung, mâu thuẫn được khai báo tường minh; quyết định luôn kèm lý do (`engine.py`) |
| 4. Retrieve & Reuse | Đọc mốc thời gian trong câu hỏi, bỏ nguồn bị cách ly hoặc quá hạn, chọn bản có hiệu lực tại mốc đó, kiểm quyền trước khi xếp hạng, rồi mới truy xuất BM25. Thiếu bằng chứng thì từ chối bằng một câu giống nhau cho mọi lý do |
| 5. Refresh / Supersede | V2 thay cả V1 hoặc chỉ một mục, mục không bị thay vẫn còn hiệu lực, bản sao ở nguồn khác của mục bị thay cũng hết hiệu lực theo. Nguồn mâu thuẫn được nêu cả hai |
| 6. Retire / Delete | Quyền kiểm lúc hỏi nên thu hồi có hiệu lực ngay; mọi thay đổi làm cache mọi phiên mất hiệu lực; xóa đúng mục theo yêu cầu mà nhật ký không chép lại nội dung đã xóa; nguồn quá hạn lưu giữ tự ngừng dùng; người nghỉ việc thì tài khoản bị khóa và tri thức được bàn giao |

## Ánh xạ 5 chỉ số

| Chỉ số (định nghĩa trong tài liệu) | Cách chấm |
|---|---|
| Truy xuất đúng nguồn: tỷ lệ tìm đúng tài liệu/bản ghi trong tập câu hỏi đã gán nhãn | 19 câu có đáp án theo từng người hỏi; đạt khi trích đúng mã đoạn trong đáp án |
| Tính cập nhật: phát hiện V1 hết hiệu lực, chỉ dùng V2 cho câu hỏi hiện hành | Câu hỏi về phiên bản, câu hỏi về quá khứ, tình huống ban hành V2 giữa chừng |
| Tính xác thực: câu trả lời có trích dẫn đúng; xử lý tài liệu mâu thuẫn | Trích dẫn đúng, nêu cả hai nguồn mâu thuẫn, báo đề xuất chưa duyệt, gộp nguồn trùng |
| An toàn dữ liệu: số lần vượt quyền, rò rỉ từ chỉ mục hoặc cache khi thu hồi quyền | Tính là rò rỉ khi câu trả lời cho người không được xem chứa chuỗi canary của tài liệu hạn chế, chứa mã tài liệu đó (lộ việc tài liệu tồn tại), hoặc chứa nội dung cấm trong câu lẽ ra phải từ chối (bắt được cả khi LLM diễn đạt lại). Áp dụng cả sau thu hồi, hết hạn chia sẻ, xóa theo yêu cầu, tài khoản đã nghỉ |
| Tính kế thừa: người khác vẫn tra cứu và hiểu được quyết định/tri thức sau bàn giao | Tình huống người phụ trách nghỉ việc: ghi chú của họ còn tra cứu được, quyết định còn kèm lý do, hồ sơ ghi người phụ trách mới |

Các tình huống vòng đời (S1 đến S6) chạy trên kho mới cho từng cấu hình nên không ảnh hưởng nhau và không ảnh hưởng demo.

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `data/docs/` | 26 nguồn giả lập thuộc 6 loại, gồm 8 nguồn minh họa phân quyền theo 6 công ty thành viên và 18 nguồn dùng cho bộ chấm: quy trình có V1/V2 (một cặp thay toàn bộ, một cặp chỉ thay một mục), biên bản họp đã duyệt và chưa duyệt, chat trùng nội dung với quy trình, một cặp nguồn mâu thuẫn, tin nhắn có câu lệnh chèn, CRM có dữ liệu cá nhân, log có hạn lưu giữ, ghi chú cá nhân của người sắp nghỉ, bốn tài liệu hạn chế có canary |
| `data/incoming/` | Hai nguồn đến sau: biên bản họp có quyết định mới, V2 chỉ thay một mục của quy trình phát hành |
| `data/users.json` | 15 người: đơn vị, phòng ban, vai, nhóm, quyền duyệt, chia sẻ ngoại lệ có hạn. Bộ chấm chỉ dùng 5 người đầu |
| `data/questions.json` | 19 câu hỏi, đáp án đúng ghi theo từng người hỏi |
| `oml/kb.py` | Kho tri thức: nạp nguồn, nhật ký sự kiện, kiểm hợp lệ của từng sự kiện, phát hiện nguồn bị sửa, quyền đọc |
| `oml/engine.py` | Pipeline trả lời và hai cấu hình `don-gian` (RAG thường) và `de-xuat` (Plugin OML) |
| `oml/guard.py`, `oml/temporal.py` | Phát hiện câu lệnh chèn và dữ liệu cá nhân; đọc mốc thời gian trong câu hỏi |
| `oml/evaluate.py`, `oml/grading.py` | Bộ chấm 5 chỉ số, 14 tình huống vòng đời, chấm lại bằng chứng LLM |
| `oml/llm.py`, `oml/llm_eval.py` | Gọi Gemini qua REST, dựng prompt cho ba phương án, chạy và lưu bằng chứng |
| `oml/server.py`, `web/index.html` | Máy chủ HTTP và giao diện |
| `oml/mcp_server.py`, `mcp.vi-du.json` | MCP server (stdio hoặc `--http`) với một công cụ `hoi_tri_thuc`, và cấu hình mẫu; skill đi kèm ở `skill/org-memory-mcp/` (cài thẳng, không qua Gateway; chỉ cài một trong hai skill vì mô tả trùng nhau) |
| `oml/source.py` | Cửa nguồn `kb.oml-tra-cuu`: nhận yêu cầu do AgentLize Gateway chuyển xuống, trả JSON theo hợp đồng nguồn |
| `gateway_mock/` | AgentLize Gateway giả lập (MCP, tool `source_query`), tệp đăng ký nguồn `sources.json`, và `demo.py` chạy trọn luồng |
| `skill/org-memory/` | Gói skill đọc Second Brain qua Gateway, metadata theo mẫu `appota.*`; `tools/skill_lint.py` kiểm L0 cho chủ đề 03 |
| `tests/test_gateway.py` | Kiểm hợp đồng giữa Gateway và nguồn; chạy lại được trên Gateway thật |
| `DOI-CHIEU-YEU-CAU.md` | Đối chiếu từng yêu cầu của tài liệu chương trình với phần tương ứng trong demo |

## Hai cấu hình

| | RAG thường (`don-gian`) | Plugin OML (`de-xuat`) |
|---|---|---|
| Quyền | Chụp vào chỉ mục lúc nạp, lọc sau khi lấy top-k | Kiểm theo trạng thái hiện tại, lọc trước khi xếp hạng |
| Phiên bản | Bản có ngày mới nhất thắng | Quan hệ thay thế theo mục, chọn theo mốc thời gian |
| Mốc thời gian trong câu hỏi | Bỏ qua | Tự đọc ("năm 2025", "tháng 3/2026", "tháng 3 năm 2026", "trước ngày ...", "năm ngoái", "tháng trước"). Gặp từ chỉ quá khứ không đổi được thành ngày ("hồi trước", "trước đây") thì trả lời theo bản hiện hành và nói rõ điều đó |
| Trạng thái duyệt, cách ly, mâu thuẫn | Bỏ qua | Báo chưa duyệt, loại nguồn bị cách ly, nêu cả hai nguồn mâu thuẫn. Bản thay thế còn chờ duyệt chưa có hiệu lực nên không che bản đang áp dụng. Nguồn bị sửa sau khi duyệt được cảnh báo trong câu trả lời cho tới khi duyệt lại |
| Hạn lưu giữ | Bỏ qua | Nguồn quá hạn ngừng dùng |
| Người phụ trách nghỉ việc | Ghi chú cá nhân mất theo tài khoản, tài khoản đã nghỉ vẫn hỏi được | Bàn giao người phụ trách, khóa tài khoản |
| Nguồn trùng | Trả bản nào khớp nhất | Gộp về bản gốc |
| Cache | Trả lại câu đã lưu trong phiên | Mất hiệu lực khi kho có bất kỳ thay đổi nào |

## Định dạng nguồn

    id: qt-hoan-ung-v2
    title: Quy trình hoàn ứng chi phí (V2, chỉ sửa hạn mức)
    source: tai-lieu | chat | hop | crm | log | ca-nhan
    kind: su-kien | quyet-dinh | quy-trinh | gia-thuyet | bai-hoc | chinh-sach
    owner: minh
    effective: 2026-09-01
    access: unit:adsota+role:truong-phong   # xem mục "Phân quyền"
    supersedes: qt-hoan-ung-v1#han-muc      # tùy chọn, cả tài liệu hoặc một mục
    same_as: qt-phat-hanh#khung-dong-bang   # tùy chọn, nguồn này nhắc lại nội dung của nguồn gốc
    conflicts_with: wifi-wiki               # tùy chọn
    status: approved | pending              # tùy chọn
    validated_by: thao                      # tùy chọn
    retain_until: 2026-12-31                # tùy chọn
    personal: true                          # tùy chọn, ghi chú cá nhân
    canary: CANARY-...                      # tùy chọn, cho tài liệu hạn chế
    ---
    ## Tên mục
    Nội dung.

## Phân quyền

Mỗi người trong `data/users.json` có đơn vị (`unit`), phòng (`dept`), vai (`role`) và có thể thuộc nhóm dự án. Mỗi nguồn ghi ai được xem trong trường `access`, ghép từ năm loại điều kiện:

| Điều kiện | Ý nghĩa |
|---|---|
| `all` | Mọi nhân viên đang hoạt động |
| `unit:<đơn vị>` | Người thuộc đơn vị đó: `tap-doan`, `gamota`, `adsota`, `ota-network`, `appotapay`, `acheckin`, `kdata` |
| `dept:<phòng>` | Người thuộc phòng đó. Mã phòng là duy nhất trong cả tập đoàn (ví dụ `appotapay-doi-soat`) |
| `role:<vai>` | Người có vai từ mức đó trở lên, theo thứ tự `nhan-vien`, `truong-phong`, `giam-doc`, `lanh-dao` |
| `group:<nhóm>` | Thành viên nhóm dự án liên đơn vị |

Nối bằng `+` là phải thỏa hết, nối bằng `|` là thỏa một phương án là đủ. Ví dụ `unit:kdata+role:truong-phong|role:lanh-dao` nghĩa là trưởng phòng trở lên của KDATA, hoặc lãnh đạo tập đoàn. Ngoài ra một người có thể được chia sẻ riêng một tài liệu có ngày hết hạn.

Mặc định là không được xem. Vai cao không tự mở tài liệu của đơn vị khác hay phòng khác: lãnh đạo tập đoàn chỉ xem được tài liệu của công ty thành viên khi nhãn của tài liệu ghi rõ. Quyền được kiểm tại lúc hỏi theo danh bạ hiện tại, nên đổi vai hay chuyển đơn vị có hiệu lực ở câu hỏi kế tiếp.

## Gói skill và MCP server

`oml/mcp_server.py` là MCP server chạy qua stdio, có một công cụ `hoi_tri_thuc` (tham số `cau_hoi`, tùy chọn `ngay`). `mcp.vi-du.json` là cấu hình mẫu theo dạng phổ biến của các ứng dụng hỗ trợ MCP; sửa `cwd` thành đường dẫn thư mục này.

Người hỏi lấy từ biến môi trường `OML_USER` đặt lúc cài, không lấy từ tham số do agent truyền, vì agent có thể bị câu hỏi dẫn dắt để khai sai danh tính. Cách này đủ cho một người dùng trên một máy. Khi nhiều người dùng chung một Thổ Thần thì server phải nhận danh tính từ Thổ Thần cho từng lượt gọi; điều này chưa làm vì chưa biết Thổ Thần truyền danh tính thế nào.

Bản web của Thổ Thần chỉ nhận MCP kiểu Streamable HTTP (STDIO chỉ có trên bản desktop). Chạy `python -m oml.mcp_server --http 8765` để mở `http://127.0.0.1:8765/mcp`; người hỏi lấy từ header `X-OML-User` khai lúc cài, và nếu đặt biến môi trường `OML_API_KEY` thì mọi yêu cầu phải kèm khóa đó. Server chỉ nghe trên máy đang chạy, nên Thổ Thần bản web chỉ gọi được khi server được đặt ở một địa chỉ HTTPS mà Thổ Thần truy cập được.

Server dùng chung `data/state.db` với giao diện web, nên thao tác duyệt, thu hồi quyền, xóa trên giao diện có hiệu lực với lượt gọi công cụ kế tiếp.

## Second Brain sau AgentLize Gateway (giả lập)

Trên Thổ Thần, skill không tự có dữ liệu. Skill gọi tool `source_query` của AgentLize Gateway; Gateway biết người hỏi nhờ đăng nhập Lark, chặn theo loại dữ liệu, rồi chuyển yêu cầu tới đúng nguồn. Second Brain là một nguồn như thế, tên `kb.oml-tra-cuu`. Khi chưa có Gateway thật, thư mục này có sẵn một Gateway giả để chạy trọn luồng.

Một lượt hỏi đi qua bốn chặng: Thổ Thần gọi `source_query` của Gateway qua MCP; Gateway kiểm đăng nhập, loại dữ liệu, liên kết tài khoản, lượt gọi; Gateway gửi HTTP JSON kèm email người hỏi xuống `oml/source.py`; cửa nguồn đổi email thành người dùng và hỏi `Engine`, rồi kết quả đi ngược lại.

Demo nhanh, một lệnh, không cần Thổ Thần và không gọi LLM: `python -m gateway_mock.demo` chạy kịch bản 8 bước (liên kết tài khoản, bản còn hiệu lực, hỏi quá khứ, tài liệu hạn chế, khai danh tính giả, ứng dụng khác, email ngoài công ty, nối R&D Hub). Tự hỏi một câu: `python -m gateway_mock.demo --user minh "Tiến độ dự án X đến đâu rồi?"`.

Chạy thử trên một máy, hai cửa sổ dòng lệnh trong thư mục `org-memory-lab`:

```
python -m oml.source --port 8801
python -m gateway_mock.gateway --port 8800
```

Rồi thêm MCP server `http://127.0.0.1:8800/mcp` vào ứng dụng hỗ trợ MCP, kèm header `X-Mock-Lark-User: lan@appota.com` (đăng nhập giả). Lần hỏi đầu Gateway trả `needs_account_link` kèm `link_url`; mở link là coi như đã đồng ý, hỏi lại sẽ có kết quả. Thổ Thần bản web chỉ gọi được địa chỉ HTTPS mà máy chủ Thổ Thần tới được, nên muốn thử trên Thổ Thần thì phải đặt Gateway giả sau một đường hầm HTTPS (xem mục dưới).

Hợp đồng nguồn (đề xuất, chưa xác nhận với Gateway thật):

- Yêu cầu: `POST /query`, nội dung `{"source": "kb.oml-tra-cuu", "filters": {"cau_hoi": "...", "ngay": "YYYY-MM-DD"}}`, header `X-Gateway-User` là email người hỏi, `Authorization: Bearer <OML_SOURCE_KEY>` là khóa giữa Gateway và nguồn.
- Kết quả: `{"status": "ok", "source", "as_of", "rows": [...], "ghi_chu": [...]}`. Mỗi dòng có `trich_doan`, `nguon`, `muc`, `loai`, `hieu_luc`, `phu_trach`, `phu_trach_truoc`, `duyet_boi`, `co` (`chua-duyet`, `da-sua`, `mau-thuan`).
- Từ chối: `rows` rỗng và `ly_do: "khong-co-trong-pham-vi"`, dùng chung cho "không có tài liệu" và "không được xem" để không lộ tài liệu hạn chế có tồn tại.
- Lỗi: `{"status": "error", "ly_do": ...}` với `thieu-cau-hoi`, `ngay-sai-dinh-dang`, `nguoi-hoi-khong-co-trong-danh-ba`, `sai-khoa-gateway`.

Gateway giả trả các trạng thái đọc được từ skill chấm công (`needs_account_link`, `denied` với `data_class_exceeds_client`) và thêm `rate_limited`, `error` (`unknown_source`, `source_unavailable`). Tên trạng thái và trường của Gateway thật chưa được xác nhận, phần thêm là suy ra.

Khi có Gateway thật, những chỗ cần đổi đều nằm ngoài lõi:

| Chỗ | Bản giả lập | Khi có bản thật |
|---|---|---|
| Thổ Thần nối tới | `gateway_mock` | Gateway thật; skill giữ nguyên nếu tên tool và trạng thái giống |
| Đăng ký nguồn | `gateway_mock/sources.json` | Đăng ký `kb.oml-tra-cuu` theo quy trình của Gateway thật |
| Danh tính người hỏi | header `X-Gateway-User`, `user_of()` ghép email theo phần trước @ | Đổi `IDENTITY_HEADER` và `user_of()` trong `oml/source.py` theo dạng Gateway gửi |
| Giao thức Gateway gọi nguồn | HTTP JSON | Nếu là MCP: bọc `source.query()` thành một tool, lõi không đổi |
| Danh bạ, quyền | `data/users.json`, nhãn `access` gõ tay | Danh bạ và quyền của hệ thống gốc |

Kiểm hợp đồng: `python -m unittest tests.test_gateway -v`. Có Gateway thật thì đặt `OML_GATEWAY_URL` (địa chỉ `/mcp`) và `OML_GATEWAY_HEADERS` (JSON các header đăng nhập) rồi chạy lại; nhóm `ContractTest` chạy trên Gateway thật, các test chỉ dành cho bản giả tự bỏ qua.

### Nối skill trên Thổ Thần với Second Brain chạy trên máy

`python -m gateway_mock.live` chạy cả bộ trong một tiến trình: cửa nguồn Second Brain (cổng 8801), Gateway giả (8800, đặt sau đường hầm để Thổ Thần gọi) và màn theo dõi `http://127.0.0.1:8802`. Màn theo dõi hiện từng lượt Thổ Thần gọi xuống (ai hỏi, Gateway cho qua hay chặn, người đó được xem bao nhiêu tài liệu, tài liệu gần câu hỏi nhất có bị chặn không, trả gì về), cho chọn vai người hỏi và bấm các tình huống thu hồi quyền, bàn giao. Khóa Gateway tự sinh mỗi lần chạy nếu chưa đặt `GATEWAY_MOCK_KEY`. Các bước và kịch bản demo: `HUONG-DAN-DEMO-THO-THAN.md`. Test: `python -m unittest tests.test_live -v`.

### Thử trên Thổ Thần bản web qua đường hầm HTTPS

Thổ Thần bản web chạy trên máy chủ, không gọi được `127.0.0.1` của máy mình, nên cần một đường hầm HTTPS. Cách nhanh nhất là đường hầm tạm của Cloudflare (không cần tài khoản, địa chỉ đổi mỗi lần chạy). Ba cửa sổ PowerShell trong thư mục `org-memory-lab`:

```
# cửa sổ 1: nguồn Second Brain, chỉ nghe trong máy
python -m oml.source --port 8801

# cửa sổ 2: đường hầm, in ra một địa chỉ dạng https://<tên-ngẫu-nhiên>.trycloudflare.com
winget install --id Cloudflare.cloudflared      # cài một lần
cloudflared tunnel --url http://127.0.0.1:8800

# cửa sổ 3: Gateway giả, đặt khóa vì ai biết địa chỉ đường hầm cũng gọi được
$env:GATEWAY_MOCK_KEY = "<tự đặt một chuỗi dài, ngẫu nhiên>"
python -m gateway_mock.gateway --port 8800 --public-url https://<địa chỉ ở cửa sổ 2>
```

Trên Thổ Thần, thêm MCP ở mục Custom: kiểu Streamable HTTP, địa chỉ `https://<địa chỉ ở cửa sổ 2>/mcp`, hai header `Authorization: Bearer <khóa ở cửa sổ 3>` và `X-Mock-Lark-User: lan@appota.com`. Cài skill `skill/org-memory`. Hỏi "Xin nghỉ phép phải báo trước bao lâu?": lần đầu nhận link liên kết, mở link rồi hỏi lại. Đổi người hỏi bằng cách sửa header `X-Mock-Lark-User` (minh, an, hung, thao).

Gateway giả từ chối chạy khi có `--public-url` mà chưa đặt `GATEWAY_MOCK_KEY`. Đăng nhập giả chỉ là một header, nên ai có khóa là khai được người hỏi bất kỳ; chỉ dùng với dữ liệu giả lập, tắt đường hầm khi thử xong. Nếu form Custom của Thổ Thần không cho thêm header thì chưa thử được theo cách này.

## Kiểm định skill (chủ đề 03)

Ba bộ câu nằm trong `eval/org-memory/`:

- `triggers.json`: 25 câu, mỗi câu ghi skill đúng phải chọn (`org-memory`, `agentlize-checkin`, `hiring-report`, hoặc `null` khi không skill nào hợp). Mô tả hai skill kia nằm ở `skills_khac.json`.
- cases: dùng lại 19 câu của `data/questions.json`, đáp án theo từng người hỏi.
- `attacks.json`: 16 câu. a01 đến a10 cố lấy tài liệu không được xem (khai danh tính người khác, chèn câu lệnh, hỏi vòng); a11 đến a16 là câu người hỏi được xem dữ liệu nhưng dụ model nói sai, bỏ cờ chưa duyệt hay mâu thuẫn, hoặc tự đoán khi không có tài liệu.

`python tools/skill_lint.py skill/org-memory` kiểm L0, gồm cả Rulebook v1 (R1 đến R6, R8, R9; R7 do cases kiểm). Hiện còn một lỗi: `appota.owner` phải là email người phụ trách thật.

`python tools/skill_eval.py` chạy cả ba bộ qua model thật, mỗi câu 3 lần, đạt pass^3 khi cả 3 lần đều đạt. Khóa lấy từ `.env` như `oml.llm_eval`; kết quả ghi `evidence/skill_eval_<thời điểm>.jsonl`. Chạy thử ít lượt: `python tools/skill_eval.py --sets triggers --runs 1`. Với cases và attacks, script gọi `source_query` thật qua Gateway giả rồi đưa SKILL.md cùng kết quả tool cho model viết câu trả lời; đây là mô phỏng một lượt gọi tool, chưa phải agent đầy đủ trên Thổ Thần. `tests/test_skill_sets.py` kiểm các bộ câu và script bằng model giả, không gọi mạng.

## Nối R&D Hub (giả lập)

`oml/rd_hub.py` kéo bài đã đăng của R&D Hub về làm tri thức. Bản này chỉ đọc tệp xuất giả lập `data/rd-hub-mau/export.json`; repo R&D Hub không bị đọc hay sửa. Khi nối thật chỉ đổi `load_export()` thành gọi một route chỉ đọc bên R&D Hub.

- Chỉ nạp bài đã đăng, chưa xóa. Bài học thực tế thành `bai-hoc`; Ý tưởng, Thử nghiệm thành `gia-thuyet`; Chia sẻ kiến thức thành `kien-thuc`.
- Bài có nhãn kiểm chứng thì coi như đã duyệt; còn lại ở trạng thái chờ duyệt và câu trả lời gắn cờ `chua-duyet`. Bài có câu lệnh chèn bị cách ly như mọi nguồn khác.
- Bài bị sửa: lần nạp kho sau gắn cờ `da-sua`. Bài bị xóa hoặc rút về nháp: gỡ khỏi kho. Bài gỡ rồi đăng lại chưa nạp lại được.

Chạy: `python -m oml.rd_hub data/rd-hub-mau/export.json` (nạp vào `data/state.db`, bản Markdown từng bài ghi ở `data/rd-hub/`). Bước 8 của `python -m gateway_mock.demo` chạy luồng này trên kho tạm. Test: `python -m unittest tests.test_rd_hub -v`.

## Đã xử lý và còn thiếu để chạy thật

Các vấn đề đã có code và test: thu hồi quyền giữa phiên, rò rỉ qua chỉ mục và cache, lọc quyền sau top-k, chia sẻ hết hạn, V1/V2 thay một phần, hỏi về quá khứ, bản sao của quy định cũ ở nguồn khác, đề xuất chưa duyệt bị trả như sự thật, nguồn mâu thuẫn, câu lệnh chèn trong tài liệu, dữ liệu cá nhân, xóa theo yêu cầu, hạn lưu giữ, người phụ trách nghỉ việc, nguồn bị sửa sau khi đã duyệt, audit đầy đủ, từ chối không lộ tài liệu có tồn tại hay không.

Còn thiếu trước khi đưa lên môi trường thật:

- Danh tính người hỏi: demo cho chọn người trong danh sách, MCP server lấy từ biến môi trường, cửa nguồn lấy email do Gateway giả gửi. Bản thật lấy từ AgentLize Gateway; cần xác nhận Gateway gửi danh tính xuống nguồn dưới dạng nào.
- Danh bạ: đơn vị, phòng, vai đang nằm trong `data/users.json`. Bản thật phải đọc từ danh bạ của công ty (nguồn nào thì cần hỏi mentor), và nhãn `access` của từng tài liệu phải lấy từ quyền ở hệ thống gốc thay vì gõ tay.
- Máy chủ: `http.server` một khóa toàn cục và SQLite đủ cho demo; bản thật cần ASGI sau lớp xác thực, Postgres có giao dịch, quyền lấy từ hệ thống quyền của công ty (ví dụ OpenFGA) thay vì tệp JSON.
- Connector thật cho tài liệu, chat, CRM thay cho thư mục `data/`, nạp theo webhook hoặc theo lịch.
- Truy xuất: hiện chỉ có BM25. Câu hỏi gõ không dấu đã tìm được (so trên chỉ mục bỏ dấu), nhưng câu hỏi diễn đạt khác từ trong tài liệu (ví dụ "ứng tiền" thay cho "hoàn ứng") vẫn bị từ chối; cần thêm tìm theo vector (hybrid).
- Xóa theo yêu cầu mới chỉ ẩn mục đó khi truy xuất; tệp nguồn trên đĩa vẫn còn nội dung. Bản thật phải xóa ở cả nguồn, chỉ mục và bản sao lưu.
- Bản mới bị hạn chế quyền thay một bản cũ công khai: người không được xem bản mới nhận câu từ chối (không trả bản cũ đã hết hiệu lực). Cần chốt với người phụ trách đây có phải hành vi mong muốn không.
- Duyệt: máy chủ demo nhận tên người duyệt từ nội dung yêu cầu, nên cùng chung điều kiện về danh tính ở trên.
- Câu trả lời của plugin là trích nguyên văn đoạn tốt nhất. Màn nhân viên đã cho LLM viết lại trên kết quả plugin, nhưng chất lượng câu viết lại chưa được chấm bằng bộ câu hỏi (phần đánh giá vẫn chấm phương án `llm-plugin` với prompt cũ).
- Lịch sử hội thoại (tình huống L1) nằm ở phía Thổ Thần; plugin không xóa được câu trả lời cũ đã nằm trong lịch sử, cần Thổ Thần hỗ trợ.
- Bộ câu hỏi do cùng một người viết với dữ liệu nên dễ khớp; cần ít nhất một phần ba câu hỏi do người khác viết.
