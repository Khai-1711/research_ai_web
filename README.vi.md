# Research AI Web — Phòng Nghiên Cứu Đa AI & Bản Đồ Luồng Trực Quan

> 🌐 **Ngôn ngữ:** [English](README.md) | [한국어](README.ko.md) | **Tiếng Việt**
>
> 📚 **Tài liệu chuyên sâu:** [Kiến trúc Hệ thống](docs/ARCHITECTURE.vi.md) · [Thuật toán & Bài nghiên cứu tham khảo](docs/ALGORITHMS_AND_RESEARCH.vi.md) · [Khuyết điểm & Khó khăn khi Sử dụng](docs/LIMITATIONS_AND_KNOWN_ISSUES.vi.md)
>
> 🔗 **Kho mã nguồn:** https://github.com/Khai-1711/research_ai_web · **Bridge đi kèm:** https://github.com/Khai-1711/dsh-gemini-bridge

**Research AI Web** là không gian nghiên cứu đa góc nhìn AI chạy hoàn toàn cục bộ (*local-first*), đi kèm bản đồ trực quan hóa luồng dữ liệu theo thời gian thực. Hệ thống kết hợp **Phòng Nghiên cứu thích ứng 1 → N AI** (`http://127.0.0.1:3000`), **Bản đồ Luồng AI trực quan độc lập** (`http://127.0.0.1:3000/flow`), giao diện **5 ngôn ngữ (`VI / EN / ZH / JA / KO`)**, hai chế độ **Nghiên cứu** vs **Trò chuyện**, truyền phát **SSE Liveness** kèm xem trước suy luận trực tiếp (không còn trần cứng `180s`), bộ truy xuất học thuật mở không cần API key (**arXiv**, **OpenAlex**, **Wikipedia**, tự nâng cấp PDF toàn văn, trích xuất URL/PDF chống SSRF 5 chặng, nạp `.pdf` từ máy tới `15 MB`), hai tầng kiểm chứng (**`verifier.py`** định lượng + **`claim_check.py`** mức câu kiểu ALCE), Trọng tài ẩn danh đa lượt, và hỗ trợ cắm đa nguồn AI (**DSH Gemini Bridge** đa tài khoản cô lập, **Gemini API chính thức**, hoặc API **OpenAI-compatible**).

---

## Tính năng nổi bật

### 1. Phòng Nghiên cứu & Trò chuyện Đa AI (`/`)
- **Hai chế độ trong một phòng — Nghiên cứu (`Nghiên cứu`) vs. Trò chuyện (`Trò chuyện`):**
  - **Chế độ Nghiên cứu:** Các AI chạy song song theo `maxConcurrency`, giữ nghiêm ngặt quy tắc `[S#]` vs `[Suy luận từ S#]`, đối chiếu số liệu và được đưa vào chấm điểm Trọng tài.
  - **Chế độ Trò chuyện:** Các AI chạy **tuần tự (`concurrency = 1`)** để AI sau đọc trọn vẹn câu trả lời của AI trước giống một nhóm chat tự nhiên, dùng prompt nhẹ không ép `"Kết luận:"`, và tự động **loại trừ khỏi đầu vào của Trọng tài** (`is_chat_mode_message`).
- **Linh hoạt 1 → N góc nhìn AI & UX gọn nhẹ:**
  - Chuyển đổi `Thẻ gọn` ↔ `Mở tất cả`, bật/tắt vai trò hoặc cụm `#tag`, xóa nhanh từng AI ngay trên thanh chip hoặc từng thẻ bằng nút `×` (kèm hộp thoại xác nhận), gõ `@` để mở menu gợi ý chọn vai bằng bàn phím (`ArrowUp`/`ArrowDown`/`Enter`/`Tab`/`Escape`, hỗ trợ bộ gõ IME), tạo phòng mới dạng **draft lười (Lazy Draft)** chỉ lưu xuống đĩa khi có tin nhắn hoặc nguồn đầu tiên, và đóng nhanh ngăn **Cài đặt** bằng `Esc` hoặc bấm ra nền tối.
- **SSE Liveness & Xem trước trực tiếp (Không còn giới hạn 180s):**
  - WebChat gọi Bridge qua luồng SSE (`stream=True`, header `X-DSH-Ephemeral: 1` + `X-DSH-Research-Mode: 1`) với nhịp tim giữ kết nối ~`2.5s/lần` và watchdog im lặng `90s`. Khi AI đang suy luận sâu hoặc đang viết, thẻ tiến độ hiện chấm xanh nhấp nháy cùng **khung xem trước trực tiếp** (tối đa `420` ký tự cuối của phần suy nghĩ nháp/trả lời).
- **Chính sách Model Neon mặc định & Fallback Guest (`app/bridge.py`, `app/providers.py`):**
  - Mặc định sử dụng **`gemini-neon`** trên Bridge (các model Hydrogen cũ đã được gỡ bỏ và mọi alias cũ đều ánh xạ về `gemini-neon`). Khi tài khoản Bridge đang ở chế độ **Guest** (không có danh sách model để chọn), hệ thống tự dùng model mặc định của Gemini Web (`gemini-auto`/`unspecified`), hoặc cho phép cắm **Gemini API Key** / **OpenAI-compatible** (OpenAI, DeepSeek, Groq, Ollama, llama.cpp).
- **Cô lập phiên & Trọng tài ẩn danh đa lượt (`X-DSH-Ephemeral` + `X-Exclude-Lanes`):**
  - Mỗi lượt hỏi gửi `X-DSH-Ephemeral: 1` để tránh rò rỉ ngữ cảnh/ledger giữa các luồng Bridge.
  - Trọng tài ẩn danh chạy mặc định **`judgeRuns = 2` lượt** (tối đa `3`) với thứ tự ứng viên đảo chiều để giảm thiên vị vị trí, gửi `X-Exclude-Lanes` để tránh tài khoản vừa tranh luận, cảnh báo nếu cùng họ mô hình (`sameFamilyAsDebaters`), và chạy thêm lớp **`claim_check.py`** kiểm chứng câu bằng chứng nguyên văn.
- **Deep Research Toàn văn PDF & Nạp PDF cục bộ:**
  - Tìm kiếm song song **arXiv**, **OpenAlex** và **Wikipedia**, tự nâng cấp tới 3 nguồn mở đầu bảng lên **Toàn văn PDF** (`pypdf`, tối đa 20 trang / `16.000` ký tự), nạp PDF cục bộ tới **15 MB / 25 trang**, đọc URL công khai chống SSRF 5 chặng và gắn nhãn trung thực `Toàn văn` / `Chỉ Tóm tắt` / `Trích đoạn`.
- **Giao diện 5 ngôn ngữ & Tự khớp ngôn ngữ trả lời:**
  - Chuyển đổi toàn bộ giao diện (trừ một số trạng thái động) giữa **Tiếng Việt / English / 中文 / 日本語 / 한국어** (tự đồng bộ giữa các tab); AI và Trọng tài tự động trả lời theo ngôn ngữ câu hỏi của bạn.

### 2. Bản đồ Luồng AI Trực quan Độc lập (`/flow`)
- **Tách biệt hoàn toàn (Zero Coupling):** Không chia sẻ DOM hay trạng thái React với Lab UI; chỉ lắng nghe SSE (`/api/rooms/{id}/events`) từ tệp `events.jsonl`.
- **Đồ thị Chặng & Trục hội tụ (Convergence Bus):** Hiển thị luồng trái→phải (`Đầu vào → Hội đồng N AI → Trọng tài → Trả về Bạn`), tự chuyển sang **Trục hội tụ dọc** từ 5 AI trở lên kèm tô sáng nhánh thượng/hạ nguồn.
- **Làn thời gian (Swimlane) & Phát lại từng bước:** Theo dõi thời gian chạy song song/tuần tự trên từng `acc1..accN`, tua lại sự kiện và soi prompt thô.

---

## Khuyết điểm, Giới hạn & Khó khăn khi Sử dụng (Backend & Frontend)

> 📄 Xem bản phân tích chi tiết kèm file/hằng số cụ thể tại: **[Khuyết điểm & Khó khăn khi Sử dụng](docs/LIMITATIONS_AND_KNOWN_ISSUES.vi.md)**.

### Tóm tắt phía Backend & Tích hợp Bridge
- **Tốn ngữ cảnh lặp & tạo nhiều chat đơn trên Gemini Web (`X-DSH-Ephemeral: 1`):** Vì không giữ `cid` từ xa, WebChat gửi lại lịch sử phòng cục bộ mỗi lượt; hội thoại rất dài bị nén vòng cũ thành tóm tắt 1 dòng (`summary1Line`, user prompt cũ cắt ở `240` ký tự ngoài vùng bảo toàn) dưới trần `60.000` ký tự (Chuyên sâu) / `8.000` ký tự (Tiêu chuẩn), dễ rơi chi tiết nhỏ và tạo nhiều phiên lẻ trong sidebar Gemini Web.
- **Rủi ro từ cookie Gemini Web không chính thức:** Khi không dùng API Key trả phí, phiên Bridge có thể hết hạn cookie, vướng Chrome DBSC, chuyển hướng đăng nhập hoặc đứt luồng (`1213`). Thao tác `Đăng nhập 1 lần` yêu cầu chạy máy chủ trên Desktop thật (không hoạt động trong môi trường sandbox ẩn).
- **Watchdog im lặng 90s & không nối lại SSE khi F5:** Dù đã bỏ trần cứng `180s`, nếu Bridge im lặng hoàn toàn quá `90s` luồng vẫn hủy; tải lại trang (`F5`) giữa chừng sẽ ngắt SSE và không re-attach lại vào lượt đang chạy.
- **Lưu trữ file phẳng & chưa có đa người dùng:** Dữ liệu ở `data/rooms/<room_id>/` chưa có khóa ghi đồng thời giữa nhiều tab Lab, chưa có đăng nhập/phân quyền và chưa có tìm kiếm toàn cục giữa các phòng.
- **Giới hạn nguồn học thuật & Trọng tài:** Bài đóng phí chỉ có `abstract_only`; PDF máy chỉ nhận tối đa `15 MB / 25 trang` và không hỗ trợ OCR cho PDF scan ảnh; URL động JS không đọc được; Trọng tài đa lượt (`judgeRuns=2`) + `claimCheck` làm chậm và tốn 3–4 lượt gọi AI mỗi lần chốt, đồng thời mỗi nguồn đưa vào Trọng tài/Claim-Check bị cắt ở `6.000` / `4.000` ký tự.

### Tóm tắt phía Frontend / UX
- **Phân mảnh lưu trữ:** Phòng/nguồn nằm trên đĩa server (`data/`), còn cấu hình (`maxConcurrency`, `judgeModel`, `judgeRuns`, `claimCheck`, `detailMode`), preset tùy chỉnh và ngôn ngữ nằm trong `localStorage` của trình duyệt — đổi trình duyệt khác sẽ mất cài đặt.
- **Hai điểm `+` dễ gây nhầm:** Nút `+ Thêm AI / gán acc` trên thanh chip mở **Cài đặt** (tài khoản/API), còn thêm `@vai` vào phòng lại nằm ở tab Góc nhìn trong **Ngăn trái (`[`)**.
- **Một số chuỗi động vẫn giữ tiếng Việt:** Nhãn tĩnh hỗ trợ 5 ngôn ngữ nhưng chuỗi trạng thái SSE trực tiếp (`formatLivePhaseText`) và tiền tố `Phòng mới · …` hiện vẫn dùng tiếng Việt.
- **Bản xem trước live là text thô & Chat mode tuần tự:** Khi đang chạy chỉ hiện `420` ký tự cuối dạng plain text (hết lượt mới render Markdown đầy đủ); ở chế độ Trò chuyện (`concurrency = 1`), AI #1 chậm sẽ kéo các AI sau chờ theo.
- **Thiếu thao tác nâng cao trên UI:** Xóa vai trò vẫn dùng `window.confirm` gốc trình duyệt; chưa có rẽ nhánh hội thoại (fork), sửa prompt giữa luồng để chạy lại, hay kéo-thả file `.pdf` trực tiếp vào khung nhập.

---

## Hướng dẫn sử dụng giao diện Web (Từ A–Z)

### Bước 1 — Khởi động & Kết nối AI (`⚙️ Cài đặt`)
1. Mở trình duyệt tại `http://127.0.0.1:3000`.
2. Bấm **Cài đặt** (bánh răng góc trên bên phải) để xem kết nối Bridge (`acc1..accN`) hoặc bấm **Thêm AI** để gắn **Gemini API Key** / **OpenAI-compatible**.
3. Với Bridge: bấm **Đăng nhập 1 lần** → đăng nhập Google/Gemini trên cửa sổ trình duyệt vừa mở → bấm **Xong & Sync** (các lần sau chỉ cần **Sync ngầm** hoặc **Sync tất cả**). Nếu không chọn model hoặc dùng Guest, hệ thống tự fallback về model mặc định của Gemini Web.
4. Chỉnh **Số luồng chạy song song (`maxConcurrency`)** không vượt quá số `acc` đang khỏe khi dùng chế độ Nghiên cứu. Có thể bấm `Esc` hoặc bấm vùng nền tối bên ngoài để đóng nhanh bảng Cài đặt.

### Bước 2 — Tạo Phòng & Phân công Hội đồng AI
1. Mở ngăn trái (**`[`**) để chuyển phòng, đổi tên/xóa phòng, tạo phòng từ mẫu (phòng mới là draft lười — không lưu rác lên đĩa nếu bạn chưa nhắn gì hoặc chưa nạp nguồn).
2. Thêm/bật/tắt `@tên_AI` trong ngăn trái hoặc trên thanh **Phân công AI:**, bấm nút `×` nếu muốn bỏ bớt góc nhìn khỏi phòng, chọn model (`gemini-neon`, `gemini-carbon`, hoặc model từ API Key) và bộ chọn **Trọng tài** ở bên phải.

### Bước 3 — Nạp Nguồn & Bằng chứng Học thuật (`]`)
Mở **Kho nguồn (`]`)** để theo dõi `[S1]..[Sk]`:
1. **Deep Research:** Nhập chủ đề → bấm **Deep Research** (arXiv, OpenAlex, Wikipedia + tự nâng cấp tối đa 3 PDF mở).
2. **Tệp PDF / URL / Đoạn trích (`URL / Tài liệu`):** Chọn file `.pdf` có lớp chữ tới **15 MB**, dán URL công khai hoặc văn bản trích đoạn.
3. Kiểm tra huy hiệu **`Toàn văn`**, **`Chỉ Tóm tắt`**, hoặc **`Trích đoạn`** trên từng nguồn.

### Bước 4 — Chọn chế độ Nghiên cứu / Trò chuyện & Chạy
1. Chọn giữa **Nghiên cứu** (song song, quy tắc trích dẫn `[S#]`, tính vào Trọng tài) và **Trò chuyện** (chạy tuần tự để AI đáp nối tiếp nhau, không ép khuôn báo cáo, loại trừ khỏi Trọng tài).
2. Khi viết câu hỏi có thể gõ `@` và dùng phím mũi tên + `Enter`/`Tab` để chèn nhanh `@tên_AI` hoặc `@#nhóm`.
3. Dùng **Chạy trọn quy trình** (Deep Research → Phân tích → Phản biện → Trọng tài) hoặc chạy từng bước (**Gửi** → **Tự tranh luận vòng tiếp** → **Trọng tài chốt**). Khi đang chạy có thể theo dõi khung xem trước trực tiếp hoặc bấm **Dừng** bất cứ lúc nào.

### Bước 5 — Kiểm chứng Kết quả & Quan sát `/flow`
- Bấm vào thẻ `[S#]` để nhảy tới nguồn tương ứng; kiểm tra hộp **Kiểm chứng tự động** (`Số liệu khớp: X/Y`) và báo cáo **Claim-Check** mức câu trên tab **Báo cáo**.
- Mở **Flow Map** (`/flow`) để theo dõi DAG thực thi, làn thời gian `acc1..accN` và phát lại sự kiện.

---

## Cấu trúc thư mục (`ban-main/webchat`)

```text
research_ai_web/
├── app/                         # Backend Python FastAPI (:3000) — 11 module đơn nhiệm vụ
│   ├── main.py                  # Điểm vào FastAPI, gắn /api/* và phục vụ SPA từ dist/
│   ├── config.py                # Cấu hình Settings nạp từ .env (DEFAULT_MODEL=gemini-neon)
│   ├── bridge.py                # BridgeClient SSE Liveness (X-DSH-Ephemeral: 1, X-DSH-Research-Mode: 1), alias Neon, retry & JSON repair
│   ├── providers.py             # ProviderStore (Bridge / Gemini API / OpenAI-compat), Guest model fallback & LaneNameStore
│   ├── research.py              # Tìm kiếm song song arXiv/OpenAlex/Wikipedia, nâng cấp PDF toàn văn, đọc URL/PDF chống SSRF
│   ├── verifier.py              # Kiểm chứng [S#] vs [Suy luận từ S#] và đối chiếu số liệu định lượng thuần Python
│   ├── claim_check.py           # Kiểm chứng mức câu kiểu ALCE với chốt chặn trích dẫn nguyên văn
│   ├── prompts.py               # Quản lý ngữ cảnh (60.000 ký tự Chuyên sâu), tách prompt Nghiên cứu vs Trò chuyện
│   ├── judge.py                 # Trọng tài ẩn danh đa lượt (judgeRuns), Rubric 3 trục, X-Exclude-Lanes & cảnh báo cùng họ mô hình
│   ├── routes.py                # Router HTTP/SSE (/api/*, /api/research/upload-pdf, heartbeat 2.5s)
│   └── storage.py               # Lưu trữ nguyên tử trên đĩa (meta.json, sources.json, events.jsonl) & SSE pub/sub
├── src/                         # Frontend React 19 + TypeScript + Tailwind v4
│   ├── App.tsx                  # Bộ định tuyến 2 giao diện (/ và /flow) + đồng bộ chủ đề
│   ├── lab/                     # Giao diện Research Lab (ResearchLabApp, GroupFeed, MarkdownText, Composer, Drawers, SecondaryViews)
│   ├── flow/                    # Giao diện Flow Map độc lập (FlowMapApp, FlowCanvasSvg, SwimlaneView)
│   ├── utils/                   # api.ts (SSE Liveness watchdog 90s), citations.ts, i18n.tsx, localesCjk.ts, researchLabels.ts, themeAndExport.ts
│   ├── presets.ts               # Mẫu khởi tạo phòng 1 AI và 2 AI (mặc định gemini-neon)
│   └── types.ts                 # Kiểu dữ liệu TypeScript dùng chung
├── tests/                       # 5 bộ kiểm thử Python (74 tests)
│   ├── test_backend.py          # 30 tests: Bridge, SSE Liveness, Profile Vault, PDF/SSRF, Judge & Storage
│   ├── test_chat_mode.py        # 8 tests: Chế độ Trò chuyện tuần tự & loại trừ khỏi Judge
│   ├── test_model_alias.py      # 2 tests: Chuẩn hóa alias sang gemini-neon & không báo fallback giả
│   ├── test_multilingual_regression.py  # 18 tests: Hồi quy đa ngôn ngữ VI/ZH/JA/KO & cảnh báo cấu trúc
│   └── test_research_rigor.py   # 16 tests: Nhóm trích dẫn, làm tròn số liệu, claim-check, hoán vị Judge & họ mô hình
├── tests_fe/
│   └── citations.test.mts       # 2 unit tests frontend parser trích dẫn (node --test)
├── docs/
│   ├── ARCHITECTURE.md / .ko.md / .vi.md
│   ├── ALGORITHMS_AND_RESEARCH.md / .ko.md / .vi.md
│   └── LIMITATIONS_AND_KNOWN_ISSUES.md / .ko.md / .vi.md
├── requirements.txt             # Thư viện Python (kèm pypdf trích xuất PDF)
├── package.json                 # Thư viện React + Vite + TypeScript
├── .env.example                 # File cấu hình mẫu (DEFAULT_MODEL=gemini-neon)
├── README.md / README.ko.md / README.vi.md
```

---

## Khởi chạy nhanh

### Yêu cầu môi trường
- **Python 3.12+**
- **Node.js 22+** (để build giao diện React; Vite 8 yêu cầu Node 22+)
- **Nguồn AI (chọn 1 hoặc dùng song song):**
  - Cụm **DSH Gemini Bridge** đa tài khoản ([Khai-1711/dsh-gemini-bridge](https://github.com/Khai-1711/dsh-gemini-bridge)) chạy cục bộ (mặc định `http://127.0.0.1:10000`), **và/hoặc**
  - **Gemini API Key** / **API chuẩn OpenAI** thêm trực tiếp trong ngăn **Cài đặt**.

### 1. Cài thư viện & Build giao diện (trong `webchat/`)
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
npm install
npm run build
```

### 2. Cấu hình & Chạy máy chủ
```bash
cp .env.example .env
python -m app.main
```
Mở trên trình duyệt:
- **Phòng Nghiên cứu (Research Lab):** `http://127.0.0.1:3000`
- **Bản đồ Luồng AI (Flow Map):** `http://127.0.0.1:3000/flow`

### 3. Chạy toàn bộ kiểm thử tự động & kiểm tra build
```bash
pytest tests/ -q
node --test tests_fe/citations.test.mts
npx tsc --noEmit
npm run build
```

---

## Kiểm thử tự động đã xác minh

- **`pytest tests/ -q` — 74/74 passed** (qua 5 tệp test: `test_backend.py` [30], `test_chat_mode.py` [8], `test_model_alias.py` [2], `test_multilingual_regression.py` [18], `test_research_rigor.py` [16]).
- **`node --test tests_fe/citations.test.mts` — 2/2 passed** (mở rộng dải trích dẫn `[S1-S3]`, tách token nội tuyến đa ngôn ngữ).
- **`npx tsc --noEmit` & `npm run build`** — biên dịch sạch không lỗi TypeScript.
