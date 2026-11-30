# Limitations, Trade-Offs & Known Issues — Research AI Web

> 🌐 **Language:** **English** | [한국어](LIMITATIONS_AND_KNOWN_ISSUES.ko.md) | [Tiếng Việt](LIMITATIONS_AND_KNOWN_ISSUES.vi.md)
>
> 📚 **Related Docs:** [README](../README.md) · [System Architecture](ARCHITECTURE.md) · [Algorithms & Research References](ALGORITHMS_AND_RESEARCH.md)

This document provides an honest, source-verified inventory of **architectural trade-offs, technical limits, and day-to-day UX/operational difficulties** across both the **Backend** and **Frontend** of `ban-main/webchat` (including its integration boundary with DSH Gemini Bridge), along with practical workarounds.

---

## Part 1 — Backend & Bridge Integration Limitations

### 1. Stateless `X-DSH-Ephemeral: 1` Spawns Separate Gemini Web Threads & Compresses Long History
- **Current behavior (`app/bridge.py`, `app/prompts.py`):** Every perspective turn, Judge pass, and claim-check call sends `X-DSH-Ephemeral: 1`, creating a fresh isolated Gemini Web turn instead of resuming a persistent remote chat `cid`. WebChat stores conversation state locally in `data/rooms/<room_id>/` and re-compiles context on each call via `format_conversation_history`.
- **Consequences:**
  - Multi-round councils create many standalone entries in your Gemini Web sidebar history.
  - Older unpinned rounds are compressed into 1-line summaries (`summary1Line`, with user prompts truncated to `240` chars outside preserved research dossiers `MAX_PRESERVED_RESEARCH_CHARS = 16000`), bounded by `MAX_HISTORY_CHARS = 8000` (Standard) or `MAX_DEEP_HISTORY_CHARS = 60000` (Deep). Very long sessions therefore resend more input characters and can lose subtle phrasing from distant turns.

### 2. Fragility of Unofficial Gemini Web Cookies, Chrome DBSC & Desktop Login Requirement
- **Current behavior (`app/bridge.py`, companion DSH Bridge):** Running free Gemini Web accounts through Bridge relies on browser session cookies rather than an official API contract.
- **Practical difficulties:**
  - Google cookies can expire unexpectedly, bind to hardware via **Chrome DBSC**, trigger auth redirects (`boq_identityfrontendauthuiserver`), or terminate streams mid-generation (`1213`).
  - Interactive **`Đăng nhập 1 lần`** requires running in a real local Desktop session (`start_web.bat` / `python start.py`) so Chrome/browser windows can open cleanly; headless or sandboxed environments cannot complete interactive login.

### 3. No Fixed 180s Cutoff Anymore, but 90s Idle Watchdog & Non-Resumable SSE Streams Remain
- **Current behavior (`app/bridge.py:165-169`, `app/routes.py:375-430`, `src/utils/api.ts:20`):**
  - Perspective and Judge endpoints stream over SSE (`stream=True`, `X-DSH-Research-Mode: 1`, backend liveness heartbeats every ~`2.5s`), removing the old hard 180s ceiling for long thinking models.
  - However, `BridgeClient` still enforces an `idle_timeout_s` of `90s` (`min(90.0, max(15.0, timeout_s))`) if Bridge emits **zero bytes/heartbeats**, and the frontend enforces `STREAM_IDLE_TIMEOUT_MS = 90_000`.
- **Limitation:** Complete network/upstream silence beyond `90s` aborts the turn, and refreshing (`F5`) or closing the browser tab aborts the active SSE connection—there is **no server-side job re-attachment** after reload.

### 4. Flat-File JSON Storage Without Multi-Writer Locking, Auth, or Global Search
- **Current behavior (`app/storage.py`):** Each room persists on disk (`meta.json`, `sources.json`, `events.jsonl`). Even though `meta.json` uses `_atomic_write_json` (`os.replace`) to prevent partial writes:
  - There is **no database/file lock** against concurrent writes from two open Lab tabs editing the same room at once.
  - There is **no user authentication or multi-tenancy** (strictly designed for single-user `127.0.0.1` localhost use).
  - There is **no cross-room full-text search index**.

### 5. Open Academic Retrieval, PDF Extraction & JS-Page Ceilings
- **Current behavior (`app/research.py`):**
  - Zero-key APIs (**arXiv**, **OpenAlex**, **Wikipedia**) frequently return **`abstract_only`** for paywalled journals.
  - Automatic full-text PDF upgrade is capped at the top **3 open-access candidates**, up to **20 pages** and `16,000` characters (`MAX_FULLTEXT_EXCERPT_LEN`).
  - Local `.pdf` upload is capped at **15 MB / 25 pages** and rejects image-only scanned PDFs (no OCR pipeline).
  - Public URL fetching uses a plain SSRF-guarded HTTP client (`follow_redirects=False`, max 5 hops) without headless browser execution, so JS-rendered SPAs or anti-bot sites (e.g., Cloudflare) cannot be scraped.

### 6. Verifier, Claim-Check & Blind Judge Trade-Offs
- **Regex-based numeric audit (`app/verifier.py`):** Deterministic regex checks (`%`, decimals, `n=...`) are fast and predictable, but cannot match spelled-out numbers, unit conversions, or paraphrased statistics cleanly.
- **Latency/quota multiplier (`app/judge.py`, `app/claim_check.py`):** Default `DEFAULT_JUDGE_RUNS = 2` (up to `3`) runs permutation-debiasing Judge passes, plus 1 extra LLM call for `claimCheck` (enabled by default) → each **Trọng tài chốt** triggers up to **3–4 AI calls**.
- **Source truncation inside Judge & Claim-Check:** Judge reads up to `MAX_JUDGE_SOURCE_EXCERPT = 6000` chars per source and `claim_check.py` reads up to `MAX_SOURCE_CHARS_FOR_CLAIMS = 4000` chars per source, so evidence near the end of a 16,000-char PDF excerpt falls outside Judge/claim-check verification.
- **Same-family self-preference (`sameFamilyAsDebaters`):** When debaters and Judge all run Gemini models, WebChat surfaces a transparent `same_family` warning, but eliminating model-family bias still requires configuring an external provider (OpenAI, DeepSeek, Groq, Ollama, etc.).

### 7. Bridge Model Policy & Guest Tier Variability
- **Current behavior (`app/bridge.py:73`, `app/providers.py`):** Legacy `hydrogen` model aliases are normalized to `gemini-neon` (`canonical_bridge_model`). Guest Bridge sessions without selectable models fall back to Gemini Web's default (`gemini-auto`/`unspecified`), so reasoning depth and latency vary by account tier (Guest/Free/Pro).

---

## Part 2 — Frontend & UX Limitations (`src/`)

### 1. Split State Between Browser `localStorage` and Server `data/`
- **Reality (`src/utils/themeAndExport.ts`, `src/utils/i18n.tsx`):** Rooms and sources live on the backend (`data/rooms/`), whereas UI settings (`maxConcurrency`, `judgeModel`, `judgeRuns`, `claimCheck`, `detailMode` under `research_lab_settings_v2`), custom presets (`research_lab_presets_v3`), UI language (`research_lab_lang_v1`), and theme (`research_lab_theme_v2`) live in **browser `localStorage`**. Opening the app in a different browser or incognito profile loses UI/Judge preferences.

### 2. Two Separate `+` Entry Points Confuse First-Time Users
- **Reality (`src/lab/ResearchLabApp.tsx:1564`, `src/lab/LeftDrawer.tsx`):**
  - Clicking **`+ Thêm AI / gán acc`** on the top role bar opens **Settings** (AI providers & Bridge accounts).
  - Adding or editing **room perspectives (`@handle`)** happens inside the **Left Drawer (`[`) → Perspectives tab**. First-time users often click the top chip expecting to add a perspective to the room.

### 3. Partial Hardcoded Vietnamese in Dynamic Streaming Status & Default Room Titles
- **Reality (`src/lab/GroupFeed.tsx:48-67`, `src/lab/ResearchLabApp.tsx:297`):** Static UI labels, reports, and Flow Map support 5 languages (`VI / EN / ZH / JA / KO`), but dynamic SSE phase descriptions in `formatLivePhaseText`, the default new-room title prefix `Phòng mới · …`, and some backend error strings remain Vietnamese.

### 4. Plain-Text Rolling Tail Preview Instead of Incremental Markdown Streaming
- **Reality (`app/bridge.py:706`, `src/lab/GroupFeed.tsx:752-812`):** While an AI turn is active, the live status card renders only a plain-text rolling tail (`<= 420` chars) to show liveness rather than incrementally formatting full Markdown/GFM tables until the turn finishes.

### 5. Head-of-Line Latency in Sequential Chat Mode
- **Reality (`src/lab/ResearchLabApp.tsx:798-801`):** In **Chat (`Trò chuyện`)** mode, the frontend forces `concurrency = 1` so AI #2 sees AI #1's reply. If AI #1 is slow or stalls, every subsequent AI waits sequentially behind it.

### 6. Native `window.confirm` & Missing Composer Conveniences
- **Reality (`src/lab/ResearchLabApp.tsx:403`):**
  - Removing an AI role (`×`) triggers a native browser `window.confirm` dialog rather than an in-app modal.
  - Conversations are strictly linear (no turn editing or branch/fork from an earlier message).
  - No drag-and-drop PDF upload directly onto the composer textarea.

### 7. Multi-Service Local Setup Overhead
- Using WebChat with DSH Bridge requires running and aligning multiple local ports (WebChat `:3000`/`:3100`, Bridge Gateway `:10000`/`:11000`, workers `acc1..N`), keeping cookies synced, and matching `maxConcurrency` to healthy accounts. Clicking login repeatedly on the standalone Bridge dashboard during failures can also stack toast alerts.

---

## Part 3 — Severity & Practical Workarounds Summary

| Issue | Layer | Severity | Best Practical Workaround |
| :--- | :--- | :---: | :--- |
| Cookie expiry / DBSC / `1213` stream cuts | Backend / Bridge | **High** | Launch on real Desktop (`start_web.bat` / `python start.py`), run `Sync ngầm`, and keep a **Gemini API** or **OpenAI-compatible** provider as fallback. |
| Browser reload kills SSE / 90s zero-byte idle watchdog | Backend & Frontend | **High** | Avoid refreshing while the green pulse dot is active; keep `maxConcurrency <= healthyWorkers` to avoid queue starvation. |
| Long history compression & Gemini sidebar clutter (`X-DSH-Ephemeral`) | Backend | **Medium** | Keep **Tài liệu Chuyên sâu** active for deep threads; pin key claims or upload distilled evidence as `[S#]` sources. |
| Multi-run Judge + Claim-Check latency & 6k/4k source caps | Backend | **Medium** | Lower `judgeRuns = 1` or disable `claimCheck` in Settings when iterating quickly; split massive PDFs into focused excerpts. |
| No concurrent multi-tab room locking | Backend | **Medium** | Edit a room from one Lab tab at a time; use a second tab only for read-only `/flow` observation. |
| `localStorage`-only settings, dual `+` confusion, partial dynamic VI text | Frontend / UX | **Low** | Stick to one browser profile; remember top **`+`** = providers/accounts, **Left Drawer (`[`)** = room `@roles`. |
| Sequential wait in Chat mode (`concurrency = 1`) | Frontend | **Low** | Use **Research (`Nghiên cứu`)** mode for parallel speed, or tag 1–2 `@handles` in Chat mode. |
