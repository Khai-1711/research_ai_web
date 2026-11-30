# Kiến trúc Hệ thống — Research AI Web

> 🌐 **Ngôn ngữ:** [English](ARCHITECTURE.md) | [한국어](ARCHITECTURE.ko.md) | **Tiếng Việt**
>
> 📚 **Tài liệu liên quan:** [README](../README.vi.md) · [Thuật toán & Bài nghiên cứu tham khảo](ALGORITHMS_AND_RESEARCH.vi.md) · [Khuyết điểm & Khó khăn khi Sử dụng](LIMITATIONS_AND_KNOWN_ISSUES.vi.md)

Tài liệu này mô tả chi tiết kiến trúc đầu-cuối đã được kiểm chứng trong mã nguồn của **Research AI Web**, bao gồm giao diện React hai mặt phẳng tách biệt (`src/`), 11 module backend FastAPI đơn nhiệm vụ (`app/`), cụm đa tài khoản **DSH Gemini Bridge** ([dsh-gemini-bridge](https://github.com/Khai-1711/dsh-gemini-bridge)), hai tầng kiểm chứng trích dẫn/số liệu và câu khẳng định, truyền phát SSE Liveness theo thời gian thực, cơ chế lưu trữ theo dòng sự kiện (`events.jsonl` + SSE) và các ranh giới bảo mật.

---

## 1. Sơ đồ Kiến trúc Tổng thể

```mermaid
flowchart TB
    subgraph Browser["Trình duyệt (React 19 + TypeScript + Tailwind v4)"]
        UI1["Giao diện 1: Research Lab (/)<br/>Chat thích ứng 1..N · Markdown GFM · So sánh · Báo cáo · Kiểm chứng"]
        UI2["Giao diện 2: Visual AI Flow Map (/flow)<br/>Đồ thị chặng chỉ đọc · Làn thời gian · Phát lại"]
        EXT["Firefox MV2 Extension (bridge/extension/)<br/>Nạp Cookie 1-click + Tạo thêm acc động"]
    end

    subgraph WebChat["WebChat Backend — FastAPI (:3000) — app/ (11 module)"]
        ROUTES["routes.py<br/>Router HTTP/SSE (/api/*, /api/research/upload-pdf, heartbeat 2.5s) + SSE /events"]
        PROMPTS["prompts.py<br/>Ngữ cảnh 60.000 ký tự + Quy tắc [S#] vs [Suy luận từ S#] + Chat mode"]
        VERIFIER["verifier.py<br/>Kiểm chứng mã bịa & đối chiếu số liệu định lượng thuần Python"]
        CLAIM["claim_check.py<br/>Kiểm chứng mức câu ALCE + chốt trích dẫn nguyên văn"]
        JUDGE["judge.py<br/>Trọng tài ẩn danh đa lượt (judgeRuns) + X-Exclude-Lanes + Bảng Rubric"]
        STORE["storage.py<br/>Ghi nguyên tử meta.json + sources.json + append-only events.jsonl"]
        PROV["providers.py<br/>ProviderStore (providers.json) + Guest fallback + LaneNameStore"]
        RES["research.py<br/>arXiv + OpenAlex + Wikipedia + OA PDF Toàn văn + Upload PDF + Chống SSRF 5 bước"]
        BCLIENT["bridge.py<br/>SSE Liveness (X-DSH-Ephemeral: 1, X-DSH-Research-Mode: 1) + Neon alias + Retry"]
    end

    subgraph Bridge["Cụm DSH Gemini Bridge — dsh-gemini-bridge"]
        GW["Frontend Gateway (:10000)<br/>gateway_router.py (Sticky / Round-Robin Ephemeral / X-Exclude-Lanes / Profile Vault)"]
        W1["Worker acc1 (:10001)<br/>SingleChatManager + Ephemeral Isolation"]
        W2["Worker acc2 (:10002)<br/>SingleChatManager + Ephemeral Isolation"]
        WN["Worker accN (:1000N)<br/>Tạo động qua POST /v1/lanes/create"]
    end

    subgraph External["API ngoài & Kho học thuật mở"]
        GEMWEB["Gemini Web (gemini.google.com)"]
        EXTAPI["Gemini API chính thức / OpenAI / DeepSeek / Ollama"]
        ACAD["arXiv Atom/PDF · OpenAlex Works/OA · Wikipedia API · URL/PDF công khai"]
    end

    UI1 <-->|"HTTP JSON REST + Upload PDF"| ROUTES
    UI2 <-->|"EventSource (SSE) + GET /api/rooms"| ROUTES
    ROUTES --> PROMPTS
    ROUTES --> VERIFIER
    ROUTES --> JUDGE --> VERIFIER & CLAIM
    ROUTES --> STORE
    ROUTES --> RES --> ACAD
    ROUTES --> PROV
    JUDGE --> PROV
    PROV -->|"Bridge mặc định (Cân bằng tải)"| BCLIENT -->|"POST :10000/v1/chat/completions (stream=True)<br/>X-DSH-Ephemeral: 1 · X-DSH-Research-Mode: 1"| GW
    PROV -->|"Ghim acc1..N (Gọi thẳng)"| BCLIENT -.->|"Tra /v1/lanes -> Thẳng :1000X"| W1 & W2 & WN
    PROV -->|"gemini_api / openai_compat"| EXTAPI
    GW --> W1 & W2 & WN
    W1 & W2 & WN --> GEMWEB
    EXT -->|"POST /v1/lanes/:id/accounts/:slot/cookies<br/>POST /v1/lanes/create"| GW
```

---

## 2. Kiến trúc 2 Giao diện Tách biệt (Zero-Coupling Frontend — `src/`)

Toàn bộ giao diện được biên dịch thành 1 gói Vite (`dist/`) do FastAPI (`app/main.py`) phục vụ, nhưng tách bạch hoàn toàn về luồng trạng thái và trách nhiệm (`App.tsx`):

| Khía cạnh | Giao diện 1: Research Lab (`/`) | Giao diện 2: Visual AI Flow Map (`/flow`) |
| :--- | :--- | :--- |
| **File chính** | `src/lab/ResearchLabApp.tsx`, `GroupFeed.tsx`, `MarkdownText.tsx`, `Composer.tsx`, `LeftDrawer.tsx`, `RightDrawer.tsx`, `SettingsDrawer.tsx`, `SecondaryViews.tsx` | `src/flow/FlowMapApp.tsx`, `FlowCanvasSvg.tsx`, `SwimlaneView.tsx` |
| **Vai trò** | Đọc & thao tác: hỏi 1..N AI (chế độ Nghiên cứu song song hoặc Trò chuyện tuần tự `concurrency=1`), tạo phòng draft lười, gọi `@vai`/`@#nhóm`, nạp PDF cục bộ/URL, Deep Research, Phản biện chéo, Trọng tài ẩn danh, So sánh, Báo cáo, Kiểm chứng | Chỉ đọc (Read-only): quan sát trực quan đồ thị luồng thực thi, trục hội tụ, làn thời gian theo `acc1..accN`, tua lại từng bước |
| **Đồng bộ dữ liệu** | Streaming SSE Liveness (`90s` idle watchdog + xem trước `<= 420` ký tự) từ `/api/ai/perspective` & `/api/ai/synthesize`; lưu phòng qua `PATCH /api/rooms/{id}` và phát sự kiện qua `POST /api/rooms/{id}/flow-events` | Chỉ lắng nghe `EventSource("/api/rooms/{id}/events")` (sự kiện `snapshot` & `flow`) |
| **Bộ nhớ trình duyệt** | `localStorage` lưu tùy chọn giao diện & vận hành: chủ đề Sáng/Tối, ngôn ngữ 5 thứ tiếng, trạng thái bảng phụ, Preset và cấu hình luồng/Trọng tài | Đồng bộ chủ đề tức thì giữa các tab qua `window.addEventListener("storage")` |

---

## 3. Kiến trúc Backend WebChat (`app/` — 11 Module Đơn Nhiệm Vụ)

Backend được tách thành 11 module Python độc lập, dễ kiểm soát và kiểm thử riêng từng tầng:

1. **`main.py`**: Khởi tạo ứng dụng (`create_app`), nối `RoomStorage`, `BridgeClient`, `ProviderStore`, gắn `/assets` từ `dist/` và trả SPA fallback cho `/` và `/flow`.
2. **`config.py`**: Dataclass `Settings` nạp từ `.env` (mặc định `PORT=3000`, `BRIDGE_URL=http://127.0.0.1:10000`, `DEFAULT_MODEL=gemini-neon`, `BRIDGE_TIMEOUT_S=250.0`, `BRIDGE_MAX_RETRIES=2`; `BridgeClient` tính `idle_timeout_s` mặc định `90s`).
3. **`storage.py` (`RoomStorage`)**:
   - Lưu từng phòng bền vững trên đĩa tại `data/rooms/<room_id>/`: `meta.json` (ghi nguyên tử qua `os.replace`), `sources.json` (kho nguồn `[S1]..[Sk]`), và `events.jsonl` (NDJSON chỉ ghi nối thêm với `seq` tăng đơn điệu).
   - Duy trì hàng đợi `asyncio.Queue` theo từng `room_id` để đẩy SSE kèm nhịp `: ping` mỗi `20s`.
   - Khi `data/rooms/` trống, `ensure_default_room()` chỉ tạo duy nhất 1 phòng trống sạch (`room-default`).
4. **`providers.py` (`ProviderStore` & `LaneNameStore`)**:
   - Quản lý nguồn `bridge-local`, `bridge`, `gemini_api`, `openai_compat` trong `data/providers.json`; che toàn bộ API key (`mask_secret`: `AIza...9x2Q`).
   - Lọc bỏ `hydrogen` khi khám phá model Bridge, ưu tiên `gemini-neon` và fallback sang model mặc định Gemini Web (`gemini-auto`/`unspecified`) khi ở chế độ Guest không có danh sách model; quản lý tên gợi nhớ cho `acc1..accN` tại `data/lane_names.json`.
5. **`bridge.py` (`BridgeClient`)**:
   - **Gọi SSE Liveness phi trạng thái cô lập (`stream=True`, `X-DSH-Ephemeral: 1`, `X-DSH-Research-Mode: 1`)**: Gộp `system_instruction` + `user_prompt` vào 1 tin nhắn `role: "user"`, đọc từng khung SSE kèm dòng trạng thái `: dsh-status` (`thought_preview`, `reply_preview`, `<= 420` ký tự cuối) với `idle_timeout_s = 90s` thay cho trần cứng 180s; chuẩn hóa alias cũ sang `gemini-neon` (`canonical_bridge_model`).
   - **Hai chế độ định tuyến**: Tự động cân bằng tải qua Gateway `:10000` (đọc `X-Gateway-Lane`, `X-Actual-Model`, `X-Fallback-From`), hoặc **Ghim cứng tài khoản (`pinned_lane_id`)** kiểm tra `_is_loopback_url()` và fail-closed (`HTTP 502`) nếu acc đang TẮT.
   - **Proxy Profile Vault**: Chuyển tiếp các lệnh tạo luồng động (`/v1/lanes/create`), đăng nhập 1 lần (`/{id}/login`, `/{id}/finish-login`) và sync ngầm (`/{id}/sync`, `/sync-all`).
   - **Retry & JSON Repair**: Backoff hàm mũ tôn trọng `Retry-After` cho `{408, 429, 500, 502, 503, 504}`; phân tách và sửa JSON cân bằng ngoặc có `json_repair`.
6. **`research.py`**:
   - Truy vấn song song arXiv Atom XML, OpenAlex Works API (tái dựng abstract từ chỉ mục đảo ngược) và Wikipedia Search API (`asyncio.gather`), tự động nâng cấp tối đa 3 nguồn mở (arXiv / OpenAlex OA) lên **Toàn văn PDF** (tới 20 trang, `MAX_FULLTEXT_EXCERPT_LEN = 16000`).
   - Hỗ trợ đọc tệp `.pdf` tải lên từ máy (`extract_uploaded_pdf_source`, tối đa `15 MB`, `25` trang) và tải URL/PDF qua `_safe_get_following_redirects` (kiểm tra SSRF ở từng bước chuyển hướng tối đa `5` hop).
   - Gắn nhãn trung thực `contentLevel` (`full_text` | `abstract_only` | `excerpt`) và `charCount`.
7. **`prompts.py`**:
   - Quản lý ngân sách ngữ cảnh: chế độ Tiêu chuẩn (`MAX_HISTORY_CHARS = 8000`, `MAX_PERSPECTIVE_SOURCE_CHARS = 3000`) và chế độ Chuyên sâu (`MAX_DEEP_HISTORY_CHARS = 60000`, `MAX_PRESERVED_RESEARCH_CHARS = 16000`, `MAX_PERSPECTIVE_SOURCE_CHARS_DEEP = 12000`).
   - Hỗ trợ hai chế độ prompt **Nghiên cứu** (quy tắc `[S#]` vs `[Suy luận từ S#]`, đánh dấu `[TOÀN VĂN]`/`[CHỈ CÓ TÓM TẮT (ABSTRACT)]`) và **Trò chuyện** (`is_chat_mode_message`, văn phong tự nhiên, bị loại khỏi Trọng tài).
8. **`verifier.py`**:
   - Bộ kiểm chứng tất định thuần Python (`verify_perspective_turn`, `format_verification_for_judge`): phân loại `validCitations`, `inferredCitations`, `invalidCitations` (mã bịa), `abstractOnlyCited`, và đối chiếu các số liệu định lượng (`%`, số thập phân, cỡ mẫu `n=...`) trong câu gắn `[S#]` trực tiếp với văn bản gốc của nguồn được trích.
9. **`claim_check.py`**:
   - Kiểm chứng mức câu khẳng định kiểu ALCE (`run_claim_check`): lấy mẫu các câu có `[S#]`, hỏi 1 lượt LLM độc lập (tối đa `MAX_SOURCE_CHARS_FOR_CLAIMS = 4000` ký tự/nguồn) và áp chốt chặn tất định hạ xuống `unclear` nếu câu bằng chứng không xuất hiện nguyên văn trong nguồn.
10. **`judge.py`**:
   - Ánh xạ ẩn danh 2 chiều (`@handle ↔ Ứng viên A/B/C…`), chạy mặc định `DEFAULT_JUDGE_RUNS = 2` lượt (tối đa `3`) với thứ tự ứng viên hoán vị, loại bỏ tin nhắn chế độ Trò chuyện, thu thập `used_lanes` gửi `X-Exclude-Lanes`, cảnh báo cùng họ mô hình (`sameFamilyAsDebaters`), gắn `verifier.py` + gọi `claim_check.py`, và đặt cờ `fallbackScored` nếu thiếu điểm JSON.
11. **`routes.py`**: Router FastAPI cung cấp `/api/health`, `/api/lanes/*`, `/api/providers/*`, `/api/models`, `/api/rooms/*`, `/api/research/search`, `/api/research/upload-pdf`, cùng `_run_with_optional_sse` trên `/api/ai/perspective` và `/api/ai/synthesize` (phát status SSE + nhịp tim ~`2.5s/lần`).

---

## 4. Luồng Dữ liệu Đầu-Cuối

```mermaid
sequenceDiagram
    participant U as Người dùng (Lab UI)
    participant API as WebChat FastAPI (:3000)
    participant VER as verifier.py & judge.py
    participant ST as RoomStorage (events.jsonl + SSE)
    participant FM as Flow Map (/flow)
    participant BR as Bridge Gateway (:10000) / Worker ghim (:1000X)

    opt Nạp PDF / Deep Research
        U->>API: POST /api/research/upload-pdf hoặc /api/research/search
        API-->>U: Nguồn [S#] gắn nhãn Toàn văn / Chỉ Tóm tắt (tối đa 16.000 ký tự)
    end

    U->>API: POST /api/rooms/:id/flow-events (run_started)
    API->>ST: Ghi nối seq N & đẩy SSE
    ST-->>FM: event: flow (vẽ Chặng 0 + các AI bật/tắt)

    par Tối đa max_concurrency luồng song song (Chat mode ép concurrency=1)
        U->>API: POST /api/rooms/:id/flow-events (node_started)
        U->>API: POST /api/ai/perspective (Accept: text/event-stream, composerMode)
        API->>BR: POST /v1/chat/completions (stream=True, X-DSH-Ephemeral: 1, X-DSH-Research-Mode: 1)
        BR-->>U: event: status (: dsh-status + heartbeat 2.5s) -> khung xem trước trực tiếp
        API->>VER: verify_perspective_turn(content, sources) (nếu Research mode)
        API-->>U: event: result (content + verification + citedSourceIds + rawPrompt)
        U->>API: PATCH /api/rooms/:id (lưu tin nhắn, verification & audit)
        U->>API: POST /api/rooms/:id/flow-events (node_completed)
        ST-->>FM: event: flow (cập nhật nút, thời gian & đường nối)
    end

    opt Trọng tài ẩn danh đa lượt & Claim-Check (Blind Judge)
        U->>API: POST /api/ai/synthesize (judgeRuns=2, claimCheck=true)
        API->>VER: format_verification_for_judge(messages, sources)
        API->>BR: Chấm điểm hoán vị thứ tự + run_claim_check (X-DSH-Ephemeral: 1, X-Exclude-Lanes)
        BR-->>API: JSON tổng hợp (tự sửa nếu lỗi cú pháp nhẹ)
        API-->>U: Bảng điểm Rubric + Báo cáo + claimVerification + livingOutline
    end
```

---

## 5. Cụm DSH Gemini Bridge ([dsh-gemini-bridge](https://github.com/Khai-1711/dsh-gemini-bridge))

Phân hệ Bridge biến các phiên đăng nhập Gemini Web thành cụm worker chuẩn OpenAI (chạy song song cục bộ khi kết nối từ Research AI Web):

- **Frontend Gateway (`bridge/main.py`, `app/gateway_router.py`)**: Điều phối Sticky + Least-Inflight cho hội thoại dài, Round-Robin công bằng khi có header `X-DSH-Ephemeral: 1`, ưu tiên tránh danh sách `X-Exclude-Lanes`, hỗ trợ cooldown `15s` khi lỗi và proxy quản lý Profile Vault / tạo luồng động.
- **Worker Runtime (`app/gemini_runtime.py`, `app/session_pool.py`, `app/account_pool.py`, `app/gemini_session.py`, `app/streaming.py`)**:
  - Cô lập hoàn toàn các lượt `X-DSH-Ephemeral: 1` (không dùng lại `chat_session`, không đụng `FactLedger` bền vững, không thay đổi `default_model`, không kẹp `[GOAL]`/`_pending_handoff` và không ép tái tạo lại lượt).
  - Lớp `GeminiClient` chống self-deadlock khi `init()`, dọn thẻ UI XML nội bộ của Gemini Web (`<ElicitationsGroup>`, `<Elicitation>`) ở tầng stream (`streaming.py`) mà vẫn bảo toàn `<tool_call>` JSON.

---

## 6. Hợp đồng Dữ liệu Sự kiện (`events.jsonl`)

Mỗi dòng trong `events.jsonl` khai báo tường minh danh sách cạnh đầu vào (`inputs[]`), giúp `/flow` tự dựng đồ thị cho mọi kịch bản thực tế mà không cần hardcode luồng:

```json
{
  "seq": 4,
  "event_type": "node_completed",
  "run_id": "run-1795276408523",
  "room_id": "room-1795276408523",
  "timestamp": "2026-11-21T15:53:58.695Z",
  "payload": {
    "node_id": "stage1_p-research-1_run-1795276408523",
    "stage_index": 1,
    "stage_label": "Vòng 0 · Trả lời độc lập (1)",
    "actor": { "id": "p-research-1", "handle": "Nghiên_cứu", "kind": "ai", "enabled": true },
    "inputs": [
      { "from_node_id": "stage0_user_run-1795276408523", "kind": "prompt", "chars": 13, "source_ids": [] }
    ],
    "summary_1line": "...",
    "transport": { "lane_id": "acc1", "started_offset_s": 0.1, "elapsed_s": 14.0 }
  }
}
```

---

## 7. Ranh giới Bảo mật

1. **Tách biệt bí mật**: Cookie chỉ nằm trong `bridge/.env.acc*` và `bridge/.gemini_cookies_acc*/`; API key chỉ lưu trong `data/providers.json`. Tất cả bị chặn bởi `.gitignore` và không bao giờ ghi log dạng thô.
2. **Chống SSRF 5 chặng (`app/research.py`)**: Chặn giao thức ngoài HTTP(S), chặn IP loopback/nội bộ/link-local và tên miền `.local`/`.internal`, kiểm tra DNS trước khi kết nối, tắt redirect tự động (`follow_redirects=False`) và kiểm tra lại địa chỉ `Location` tối đa 5 chặng chuyển hướng.
3. **Giới hạn Upload PDF an toàn (`app/routes.py`, `app/research.py`)**: Kiểm tra ngưỡng `15 MB`, kiểm tra header `%PDF-`, và từ chối sạch PDF quét ảnh không có văn bản OCR.
4. **Kiểm tra Origin & Loopback (`bridge/app/control.py`, `bridge/app/lane_security.py`, `app/bridge.py`)**: Xác thực `Host`/`Origin` trên API điều khiển Bridge và khóa địa chỉ gọi thẳng khi ghim acc về đúng phạm vi loopback.
5. **Định tuyến ghim fail-closed**: Nếu ghim một AI vào acc đang TẮT hoặc mất kết nối, hệ thống trả lỗi `HTTP 502` rõ ràng thay vì tự âm thầm chạy sang tài khoản Google khác.
