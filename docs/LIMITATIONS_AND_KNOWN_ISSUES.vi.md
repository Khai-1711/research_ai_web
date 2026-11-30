# Khuyết điểm, Giới hạn & Khó khăn khi Sử dụng — Research AI Web

> 🌐 **Ngôn ngữ:** [English](LIMITATIONS_AND_KNOWN_ISSUES.md) | [한국어](LIMITATIONS_AND_KNOWN_ISSUES.ko.md) | **Tiếng Việt**
>
> 📚 **Tài liệu liên quan:** [README](../README.vi.md) · [Kiến trúc Hệ thống](ARCHITECTURE.vi.md) · [Thuật toán & Bài nghiên cứu tham khảo](ALGORITHMS_AND_RESEARCH.vi.md)

Tài liệu này tổng hợp thẳng thắn các **khuyết điểm kiến trúc, giới hạn kỹ thuật và khó khăn thực tế khi sử dụng** ở cả tầng **Backend** lẫn **Frontend** (được đối chiếu trực tiếp từ mã nguồn của `ban-main/webchat` và quy trình tích hợp với DSH Gemini Bridge), kèm mức độ ảnh hưởng và cách khắc phục thực dụng hiện tại.

---

## Phần 1 — Khuyết điểm & Giới hạn Backend + Tích hợp Bridge

### 1. Chế độ phi trạng thái `X-DSH-Ephemeral: 1` tạo nhiều luồng chat rác trên Gemini Web & làm thất lạc chi tiết ngữ cảnh dài
- **Cơ chế hiện tại (`app/bridge.py`, `app/prompts.py`):** Mọi lượt phân tích (`perspective`), chấm điểm (`judge`) và kiểm chứng câu (`claim_check`) gửi sang Bridge đều gắn `X-DSH-Ephemeral: 1`, mở một phiên Gemini Web mới thay vì nối tiếp một `cid` cố định. Toàn bộ lịch sử phòng do WebChat lưu cục bộ trong `data/rooms/<room_id>/` và nén lại mỗi lần gọi qua `format_conversation_history`.
- **Hệ quả:**
  - Trên tài khoản Gemini Web thật sẽ sinh nhiều cuộc trò chuyện đơn lẻ sau các phiên tranh luận nhiều AI.
  - Ở các cuộc nghiên cứu rất dài, các vòng cũ (không được ghim hồ sơ nghiên cứu) bị nén thành tóm tắt 1 dòng (`summary1Line`, tin nhắn người dùng bị cắt ở `240` ký tự ngoài vùng bảo toàn `MAX_PRESERVED_RESEARCH_CHARS = 16000`), và toàn bộ lịch sử vẫn chịu trần `MAX_HISTORY_CHARS = 8000` (Tiêu chuẩn) hoặc `MAX_DEEP_HISTORY_CHARS = 60000` (Chuyên sâu) → có thể rơi rớt chi tiết tinh tế và tốn nhiều ký tự đầu vào lặp lại hơn so với chat 1 phiên giữ state.

### 2. Phụ thuộc cookie Gemini Web không chính thức, khóa phần cứng DBSC & môi trường Desktop khi đăng nhập
- **Cơ chế hiện tại (`app/bridge.py`, cụm DSH Bridge ngoài):** Khi chạy qua Bridge miễn phí (không dùng API Key trả phí), hệ thống phụ thuộc hoàn toàn vào cookie Gemini Web của tài khoản Google.
- **Khó khăn thực tế:**
  - Google có thể làm hết hạn cookie bất ngờ, bật **Chrome DBSC** (khóa phiên vào phần cứng), đẩy về trang chuyển hướng đăng nhập (`boq_identityfrontendauthuiserver`) hoặc cắt luồng giữa chừng (mã lỗi `1213`).
  - Nút **`Đăng nhập 1 lần`** yêu cầu máy chủ chạy trong phiên Desktop Windows/macOS/Linux thật (qua `start_web.bat` / `python start.py`) để mở được cửa sổ trình duyệt; nếu chạy trong container/sandbox không có giao diện đồ họa thì quá trình đăng nhập thủ công sẽ lỗi.

### 3. Đã bỏ trần cứng 180s nhờ SSE Liveness, nhưng vẫn còn watchdog im lặng 90s & không nối lại luồng khi F5
- **Cơ chế hiện tại (`app/bridge.py:165-169`, `app/routes.py:375-430`, `src/utils/api.ts:20`):**
  - Các lượt nghiên cứu chạy qua SSE (`stream=True`, header `X-DSH-Research-Mode: 1`, kèm nhịp tim giữ kết nối từ backend khoảng `2.5s/lần`), nên tác vụ suy luận sâu vượt quá 180s không còn bị ngắt bởi timeout tổng cố định.
  - Tuy vậy, `BridgeClient` vẫn áp `idle_timeout_s` mặc định `90s` (`min(90.0, max(15.0, timeout_s))`) nếu phía Bridge/Gemini **im lặng hoàn toàn** không gửi bất kỳ byte hoặc nhịp `: dsh-status` nào, và trình duyệt áp `STREAM_IDLE_TIMEOUT_MS = 90_000`.
- **Khuyết điểm:** Nếu mạng đơ hoàn toàn quá `90s` không có heartbeat thì lượt chạy vẫn bị hủy; ngoài ra, nếu người dùng **F5 / tải lại trang hoặc đóng tab giữa chừng**, kết nối SSE của trình duyệt bị ngắt hẳn và **không có cơ chế gắn lại (re-attach)** vào lượt đang chạy dở trên backend.

### 4. Lưu trữ bằng tệp phẳng JSON cục bộ — chưa có khóa ghi đồng thời, phân quyền hay tìm kiếm toàn cục
- **Cơ chế hiện tại (`app/storage.py`):** Mỗi phòng được lưu thành thư mục trên đĩa (`meta.json`, `sources.json`, `events.jsonl`). Dù `meta.json` dùng `_atomic_write_json` (`os.replace`) để tránh hỏng file khi mất điện:
  - Không có khóa giao dịch (database lock) nếu mở **2 tab trình duyệt cùng sửa 1 phòng** đồng thời (có thể ghi đè trạng thái của nhau).
  - Không có đăng nhập người dùng, phân quyền hay đa người dùng (chỉ thiết kế chạy cá nhân trên `127.0.0.1`).
  - Chưa có chỉ mục tìm kiếm toàn văn xuyên suốt tất cả các phòng.

### 5. Giới hạn nguồn học thuật mở, trích xuất PDF & trang web JS
- **Cơ chế hiện tại (`app/research.py`):**
  - **arXiv**, **OpenAlex** và **Wikipedia** hoàn toàn miễn phí nhưng bài báo đóng phí (paywall) thường chỉ trả về **`Chỉ Tóm tắt`** (`abstract_only`).
  - Tự động nâng cấp toàn văn PDF giới hạn tối đa **3 nguồn mở đầu bảng**, đọc tối đa **20 trang** và cắt ở `16.000` ký tự (`MAX_FULLTEXT_EXCERPT_LEN`).
  - Tải PDF từ máy giới hạn **15 MB / 25 trang** và **từ chối PDF dạng ảnh quét (không có OCR)**.
  - Trình đọc URL công khai dùng HTTP client chống SSRF (`follow_redirects=False`, tối đa 5 hop), nên **không thực thi JavaScript** đối với các trang SPA/React hoặc các trang chặn bot (Cloudflare).

### 6. Đánh đổi của bộ Kiểm chứng (`verifier.py`), Claim-Check (`claim_check.py`) và Trọng tài (`judge.py`)
- **Kiểm chứng định lượng thuần regex (`app/verifier.py`):** Đối chiếu số liệu nhanh và tất định, nhưng có thể bỏ sót số viết bằng chữ, quy đổi đơn vị (`1.5 tỷ` vs `1,500 triệu`), hoặc cảnh báo khắt khe khi AI diễn giải lại con số.
- **Độ trễ và tốn quota từ Trọng tài đa lượt + Claim-Check (`app/judge.py`, `app/claim_check.py`):** Mặc định `DEFAULT_JUDGE_RUNS = 2` (tối đa `3`) chạy Trọng tài hoán vị thứ tự ứng viên, cộng thêm 1 lượt LLM cho `claimCheck` (mặc định bật) → mỗi lần bấm **Trọng tài chốt** phát sinh tới **3–4 lượt gọi AI**.
- **Cắt bớt trích đoạn khi Trọng tài/Claim-Check đọc nguồn:** Trọng tài nhận tối đa `MAX_JUDGE_SOURCE_EXCERPT = 6000` ký tự/nguồn và `claim_check.py` nhận tối đa `MAX_SOURCE_CHARS_FOR_CLAIMS = 4000` ký tự/nguồn, nên bằng chứng nằm ở phần cuối PDF dài `16.000` ký tự có thể nằm ngoài cửa sổ kiểm tra của Trọng tài.
- **Thiên vị cùng họ mô hình (`sameFamilyAsDebaters`):** Khi các AI tranh luận và Trọng tài đều dùng Gemini, backend có phát cảnh báo `same_family`, nhưng muốn giảm thiên vị thực sự người dùng vẫn phải tự cắm thêm nhà cung cấp khác (OpenAI, DeepSeek, Groq, Ollama…).

### 7. Chính sách model Bridge & độ ổn định của tài khoản Guest
- **Cơ chế hiện tại (`app/bridge.py:73`, `app/providers.py`):**
  - Model Hydrogen đã bị gỡ bỏ; mọi alias cũ chứa `hydrogen` bị ánh xạ ép về `gemini-neon` (`canonical_bridge_model`).
  - Khi dùng Bridge ở chế độ **Guest** (không còn danh sách model để chọn), hệ thống tự lùi về model mặc định của Gemini Web (`gemini-auto`/`unspecified`), nên chất lượng trả lời và độ sâu suy luận có thể dao động tùy trạng thái tài khoản Free/Guest/Pro.

---

## Phần 2 — Khuyết điểm & Khó khăn Frontend / UX (`src/`)

### 1. Phân mảnh lưu trữ giữa `localStorage` trình duyệt và `data/` trên máy chủ
- **Thực tế (`src/utils/themeAndExport.ts`, `src/utils/i18n.tsx`):** Dữ liệu phòng và Kho nguồn nằm ở server (`data/rooms/`), còn cấu hình (`maxConcurrency`, `judgeModel`, `judgeRuns`, `claimCheck`, `detailMode` dưới khóa `research_lab_settings_v2`), Preset tùy chỉnh (`research_lab_presets_v3`), ngôn ngữ UI (`research_lab_lang_v1`) và giao diện sáng/tối (`research_lab_theme_v2`) lại nằm trong **`localStorage` của trình duyệt**. Mở bằng trình duyệt khác hoặc hồ sơ ẩn danh sẽ mất cấu hình Trọng tài & preset tự tạo.

### 2. Hai nút `+` dễ gây nhầm lẫn cho người mới
- **Thực tế (`src/lab/ResearchLabApp.tsx:1564`, `src/lab/LeftDrawer.tsx`):**
  - Nút **`+ Thêm AI / gán acc`** ngay trên thanh chip phía trên khung chat mở **Cài đặt** (nơi thêm nhà cung cấp / cấu hình tài khoản Bridge).
  - Trong khi đó, thêm hoặc chỉnh sửa **góc nhìn (`@vai`) riêng của phòng** lại nằm ở tab **Góc nhìn** trong **Ngăn trái (`[`)**. Người mới rất dễ bấm nhầm khi chỉ muốn thêm một `@Phản_biện` vào phòng hiện tại.

### 3. Hỗ trợ 5 ngôn ngữ chưa phủ 100% chuỗi trạng thái động
- **Thực tế (`src/lab/GroupFeed.tsx:48-67`, `src/lab/ResearchLabApp.tsx:297`):** Dù thanh công cụ, nhãn nút và báo cáo hỗ trợ `VI / EN / ZH / JA / KO`, nhưng các dòng trạng thái SSE trực tiếp trong `formatLivePhaseText` (*"Đang chờ luồng Bridge nhả khóa phiên…"*), tiền tố tên phòng mặc định (`Phòng mới · …`) và một số thông báo lỗi từ backend vẫn đang hiển thị bằng **tiếng Việt**.

### 4. Bản xem trước khi đang chạy chỉ là đoạn text trôi, chưa stream Markdown đầy đủ
- **Thực tế (`app/bridge.py:706`, `src/lab/GroupFeed.tsx:752-812`):** Khi AI đang suy luận hoặc đang viết, khung trực tiếp chỉ hiển thị tối đa **420 ký tự cuối (`[-420:]`)** dạng văn bản thuần để chứng minh luồng còn sống, chứ chưa render Markdown/bảng GFM theo thời gian thực; toàn văn đẹp chỉ xuất hiện sau khi lượt đó hoàn tất.

### 5. Nghẽn đầu hàng (head-of-line blocking) trong chế độ Trò chuyện (`Chat mode`)
- **Thực tế (`src/lab/ResearchLabApp.tsx:798-801`):** Ở chế độ **Trò chuyện** (`Trò chuyện` vs `Nghiên cứu`), hệ thống chủ động ép `concurrency = 1` để AI #2 đọc được câu trả lời của AI #1 trước khi đáp lời. Nhược điểm là tổng thời gian chờ tăng tuyến tính theo số AI, và nếu AI #1 chậm hoặc lỗi timeout thì các AI phía sau bị giữ chờ theo.

### 6. Hộp thoại xác nhận gốc trình duyệt & thiếu thao tác nâng cao trên luồng chat
- **Thực tế (`src/lab/ResearchLabApp.tsx:403`):**
  - Xóa nhanh một góc nhìn (`×`) hiện vẫn dùng **`window.confirm` gốc của trình duyệt** thay vì modal đồng bộ giao diện.
  - Chưa có tính năng **rẽ nhánh hội thoại (branch/fork)** hay **sửa lại câu hỏi cũ để chạy lại từ một điểm giữa**.
  - Chưa hỗ trợ **kéo-thả file `.pdf` thẳng vào ô nhập** (vẫn phải bấm nút `URL / Tài liệu`).

### 7. Rào cản vận hành đa dịch vụ cục bộ đối với người mới
- Khi dùng kèm DSH Bridge, người dùng phải đảm bảo đúng cặp cổng đang chạy (WebChat `:3000`/`:3100`, Bridge Gateway `:10000`/`:11000`, các worker `acc1..N`), theo dõi trạng thái sync cookie, chỉnh `maxConcurrency` khớp với số `acc` khỏe; ngoài ra trên Dashboard riêng của Bridge, bấm nút đăng nhập lặp lại liên tục khi đang lỗi có thể làm chồng nhiều thông báo lỗi (toast).

---

## Phần 3 — Bảng Tóm tắt Mức độ & Cách Khắc phục Hiện tại

| Vấn đề | Tầng | Mức độ | Cách giảm thiểu hiệu quả nhất hiện nay |
| :--- | :--- | :---: | :--- |
| Cookie Gemini Web hết hạn / DBSC / lỗi `1213` | Backend / Bridge | **Cao** | Chạy bằng `start_web.bat` / `python start.py` trên Desktop thật; dùng `Sync ngầm` khi mở máy; dự phòng 1 **Gemini API Key** hoặc **OpenAI-compatible** trong Cài đặt. |
| F5 trình duyệt giữa chừng làm đứt SSE / Watchdog 90s | Backend & Frontend | **Cao** | Không tải lại tab khi thẻ AI vẫn đang có chấm xanh nhấp nháy; nếu chạy nhiều AI sâu, giảm `maxConcurrency` xuống khớp số `acc` khỏe để tránh xếp hàng lâu. |
| Ngữ cảnh dài bị nén tóm tắt / chi phí lặp lại (`X-DSH-Ephemeral`) | Backend | **Trung bình** | Luôn bật **Tài liệu Chuyên sâu** cho đề tài dài; ghim kết quả quan trọng bằng **Ghim vào Báo cáo** hoặc chuyển file lớn thành nguồn `[S#]` trong Kho nguồn. |
| Trọng tài + Claim-Check gọi nhiều lượt AI & cắt nguồn ở 6.000/4.000 ký tự | Backend | **Trung bình** | Khi cần nhanh hoặc tiết kiệm quota, hạ `judgeRuns = 1` hoặc tắt `claimCheck` trong Cài đặt; tách PDF lớn theo chương/trích đoạn trọng tâm. |
| Thiếu khóa ghi đa tab (`events.jsonl` / `meta.json`) | Backend | **Trung bình** | Chỉ mở 1 tab chỉnh sửa chính cho mỗi phòng; có thể mở thêm `/flow` ở tab khác (chỉ đọc qua SSE). |
| Cài đặt nằm ở `localStorage`, hai nút `+` dễ nhầm, chuỗi SSE tiếng Việt | Frontend / UX | **Nhỏ** | Giữ cố định 1 trình duyệt chính; nhớ quy tắc: **`+ Thêm AI / gán acc`** = Cài đặt tài khoản, **Ngăn trái `[`** = thêm/sửa `@vai` trong phòng. |
| Chậm theo chuỗi ở chế độ Trò chuyện (`concurrency = 1`) | Frontend | **Nhỏ** | Dùng **Nghiên cứu** khi muốn các AI chạy song song; trong **Trò chuyện**, chỉ bật 1–3 AI hoặc gọi đích danh `@vai`. |
