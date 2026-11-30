# Research AI Web — Multi-Agent Research Lab & Visual AI Flow Map

> 🌐 **Language:** **English** | [한국어](README.ko.md) | [Tiếng Việt](README.vi.md)
>
> 📚 **Documentation:** [System Architecture](docs/ARCHITECTURE.md) · [Algorithms & Research References](docs/ALGORITHMS_AND_RESEARCH.md) · [Limitations & Known Issues](docs/LIMITATIONS_AND_KNOWN_ISSUES.md)
>
> 🔗 **Repository:** https://github.com/Khai-1711/research_ai_web · **Companion Bridge:** https://github.com/Khai-1711/dsh-gemini-bridge

**Research AI Web** is a local-first multi-perspective AI research workspace and real-time execution visualizer. It combines an adaptive **1 → N AI Research Lab** (`http://127.0.0.1:3000`), an independent **Visual AI Flow Map** (`http://127.0.0.1:3000/flow`), a **5-language UI (`VI / EN / ZH / JA / KO`)** with automatic reply-language matching, dual **Research** and **Chat** composer modes, **SSE Liveness** with live thinking/reply preview (removing the legacy `180s` hard cutoff), zero-API-key academic retrieval (**arXiv**, **OpenAlex**, **Wikipedia**, OA full-text PDF upgrade, 5-hop SSRF-guarded URL/PDF parsing, and local `.pdf` upload up to `15 MB`), two verification layers (**`verifier.py`** quantitative check + ALCE-style **`claim_check.py`**), permutation-debiased Blind Judge, and pluggable AI providers (**DSH Gemini Bridge**, **Gemini Official API**, and **OpenAI-compatible** endpoints).

---

## Key Features

### 1. Adaptive Multi-Agent Research & Chat Lab (`/`)
- **Dual Modes in One Room — Research (`Nghiên cứu`) vs. Chat (`Trò chuyện`):**
  - **Research mode:** Runs perspectives in parallel up to `maxConcurrency`, enforces strict `[S#]` vs. `[Suy luận từ S#]` citation rules, performs numeric checks, and feeds Blind Judge synthesis.
  - **Chat mode:** Runs active perspectives **sequentially (`concurrency = 1`)** so AI #2 responds to AI #1 naturally, uses a lighter conversational prompt without forced `"Conclusion:"` templates, and is **excluded from Blind Judge scoring** (`is_chat_mode_message`).
- **1 → N AI Perspectives & Refined UX:**
  - Switch `Compact` (`Thẻ gọn`) ↔ `Expand All` (`Mở tất cả`), toggle individual AIs or `#tag` groups, remove an AI directly via visible `×` buttons with confirmation, use `@` mention autocomplete with full keyboard navigation (`ArrowUp`/`ArrowDown`/`Enter`/`Tab`/`Escape`, IME-safe), create **Lazy Draft rooms** (persisted to disk only upon first message or source), and dismiss **Settings** via `Esc` or backdrop click.
- **SSE Liveness & Live Preview (No Fixed 180s Cutoff):**
  - WebChat calls Bridge over SSE (`stream=True`, `X-DSH-Ephemeral: 1`, `X-DSH-Research-Mode: 1`) with ~`2.5s` backend heartbeats and a `90s` zero-byte idle watchdog. Active cards show a pulsing green indicator plus a **live tail preview** (up to `420` chars of current thought draft or reply).
- **Neon-Default Bridge Policy & Guest Model Fallback (`app/bridge.py`, `app/providers.py`):**
  - Uses **`gemini-neon`** as the default Bridge model (Hydrogen models removed; legacy `hydrogen` aliases map cleanly to `gemini-neon`). When a Bridge account is in **Guest** mode with no selectable model list, discovery falls back automatically to Gemini Web's default (`gemini-auto`/`unspecified`). External **Gemini API Key** and **OpenAI-compatible** providers (OpenAI, DeepSeek, Groq, Ollama, llama.cpp) are supported side-by-side.
- **Stateless Isolation & Multi-Run Blind Judge (`X-DSH-Ephemeral` + `X-Exclude-Lanes`):**
  - Every turn sends `X-DSH-Ephemeral: 1` so Bridge workers do not leak sessions or handoff ledgers across perspectives/rooms.
  - Blind Judge runs `judgeRuns = 2` passes by default (max `3`) with permuted candidate ordering, sends `X-Exclude-Lanes` to avoid debater accounts, warns on same-family bias (`sameFamilyAsDebaters`), and pairs with **`claim_check.py`** to downgrade unsupported claims lacking verbatim source quotes.
- **Full-Text Deep Research & Local PDF Upload:**
  - Queries **arXiv**, **OpenAlex**, and **Wikipedia** concurrently, upgrades up to 3 open-access candidates to **Full-Text PDF** (`pypdf`, up to 20 pages / `16,000` chars), accepts local `.pdf` files up to **15 MB / 25 pages**, validates public URLs across 5 redirect hops against SSRF, and tags every source `full_text` / `abstract_only` / `excerpt`.
- **5-Language Interface + Automatic Reply Language:**
  - Switch static UI across **Tiếng Việt / English / 中文 / 日本語 / 한국어** (synced across tabs); AIs and Judge automatically respond in the language of your prompt.

### 2. Independent Visual AI Flow Map (`/flow`)
- **Zero-Coupling Live Visualization:** Shares zero React state or DOM with the Chat UI; subscribes exclusively via SSE (`/api/rooms/{id}/events`) backed by `events.jsonl`.
- **Stage Graph & Convergence Bus:** Renders left-to-right stages (`Input → N AI Council → Judge → Output`), automatically switching to a vertical **Convergence Bus** for 5+ perspectives with causal upstream/downstream highlighting.
- **Swimlane Timeline & Step Replay:** Inspect parallel vs. sequential execution across `acc1..accN`, replay execution step-by-step, and inspect raw prompts.

---

## Limitations & Known Difficulties (Backend & Frontend)

> 📄 Read the full source-verified breakdown with file references and workarounds in **[Limitations & Known Issues](docs/LIMITATIONS_AND_KNOWN_ISSUES.md)**.

### Backend & Bridge Integration Summary
- **Repeated context & Gemini Web sidebar clutter (`X-DSH-Ephemeral: 1`):** Because turns do not resume a persistent remote `cid`, WebChat re-sends local room history every turn; long threads compress older unpinned turns into 1-line summaries (`summary1Line`, user prompts capped at `240` chars outside deep dossiers) under `60,000` chars (Deep) / `8,000` chars (Standard), which can lose subtle older phrasing and leave standalone entries in Gemini Web history.
- **Unofficial Gemini Web cookie fragility:** Without paid API keys, Bridge runs depend on browser cookies and are vulnerable to expiry, Chrome DBSC binding, auth redirects, or mid-stream `1213` cuts. Interactive `Đăng nhập 1 lần` requires running on a real local Desktop session (it fails inside headless sandboxes).
- **90s zero-byte idle watchdog & non-resumable SSE streams:** Even without the 180s ceiling, `90s` of total upstream silence aborts a turn, and refreshing (`F5`) mid-run drops the SSE stream without server-side re-attachment.
- **Flat-file JSON storage without multi-tab locking:** `data/rooms/<room_id>/` lacks database locking across concurrent editing tabs, has no user authentication/multi-tenancy, and has no cross-room full-text search.
- **Retrieval & Judge bounds:** Paywalled papers remain `abstract_only`; local PDF upload rejects scanned image-only PDFs (no OCR); JS-rendered SPAs cannot be scraped; default `judgeRuns = 2` + `claimCheck` triggers 3–4 AI calls per synthesis while truncating source excerpts to `6,000` / `4,000` chars.

### Frontend / UX Summary
- **Split persistence:** Rooms persist on server disk (`data/`), whereas UI settings (`maxConcurrency`, `judgeModel`, `judgeRuns`, `claimCheck`, `detailMode`), custom presets, theme, and language live in browser `localStorage`.
- **Two `+` buttons cause confusion:** Top-bar `+ Thêm AI / gán acc` opens **Settings** (providers/accounts), whereas adding room `@roles` lives inside **Left Drawer (`[`) → Perspectives tab**.
- **Partial dynamic Vietnamese strings:** Live SSE status strings (`formatLivePhaseText`) and the default `Phòng mới · …` title prefix remain Vietnamese even in non-VI locales.
- **Plain-text tail live preview & sequential Chat blocking:** Active cards preview a rolling plain-text tail (`<= 420` chars) until completion (full Markdown renders at turn end), and Chat mode (`concurrency = 1`) queues AI #2 behind AI #1's latency.
- **Missing conveniences:** Role removal still uses native `window.confirm`; there is no conversation branching/forking, mid-thread prompt editing, or drag-and-drop PDF upload onto the composer.

---

## Step-by-Step User Guide

### Step 1 — Connect AI Accounts & Providers (`⚙️ Settings`)
1. Open `http://127.0.0.1:3000`.
2. Click **Settings (gear icon)** to inspect DSH Bridge lanes (`acc1..accN`) or click **Add AI** to configure a **Gemini API Key** / **OpenAI-compatible** endpoint.
3. For Bridge accounts, use **One-Click Login** → complete Google sign-in → click **Done & Sync** (or headless **Background Sync** / **Sync All** afterwards). Guest sessions without selectable models fall back automatically to Gemini Web's default model.
4. Keep **maxConcurrency** aligned with your healthy worker count for Research mode; press `Esc` or click the backdrop to close Settings.

### Step 2 — Rooms & Perspectives (`[`)
1. Open the left drawer (`[`) to switch/rename/delete rooms or create a preset draft room (lazy drafts stay off-disk until you send a message or add a source).
2. Add/toggle `@handles` or `#tags`, remove unused agents via `×`, choose per-role models (`gemini-neon`, `gemini-carbon`, or external API models), and pick the **Judge** model/lane on the right of the top bar.

### Step 3 — Sources & PDF Ingestion (`]`)
Open **Sources (`]`)** to populate `[S1]..[Sk]` via **Deep Research** (arXiv + OpenAlex + Wikipedia + OA full-text PDFs) or **URL / Document** (local `.pdf` up to `15 MB`, public URLs, or text excerpts), and verify **`Full Text`** vs. **`Abstract Only`** badges.

### Step 4 — Research vs. Chat & Running Turns
1. Switch between **Research** (parallel, strict `[S#]` rules, judged) and **Chat** (sequential `concurrency = 1`, natural conversation, excluded from Judge).
2. Type `@` in the composer and navigate suggestions with arrow keys + `Enter`/`Tab`.
3. Click **Run Full Pipeline** or run step-by-step (**Send** → **Auto-Debate Next Round** → **Blind Judge Synthesize**), monitoring live preview cards or aborting anytime via **Stop**.

### Step 5 — Verify & Observe (`/flow`)
- Click any `[S#]` badge to highlight its source, inspect deterministic numeric audit boxes (`Matched numbers: X/Y`) and Claim-Check status in **Report**, or open **Flow Map** (`/flow`) for DAG and Gantt swimlane views.

---

## Repository Structure (`ban-main/webchat`)

```text
research_ai_web/
├── app/                         # Python FastAPI Backend (:3000) — 11 single-responsibility modules
│   ├── main.py                  # FastAPI factory, /api/* mounting & dist/ SPA serving
│   ├── config.py                # Typed Settings loaded from .env (DEFAULT_MODEL=gemini-neon)
│   ├── bridge.py                # BridgeClient SSE Liveness (X-DSH-Ephemeral: 1, X-DSH-Research-Mode: 1), Neon normalization, retry & JSON repair
│   ├── providers.py             # ProviderStore (Bridge / Gemini API / OpenAI-compat), Guest fallback & LaneNameStore
│   ├── research.py              # Concurrent arXiv/OpenAlex/Wikipedia search, OA full-text PDF upgrade & 5-hop SSRF shield
│   ├── verifier.py              # Pure-Python verifier for [S#] vs [Suy luận từ S#] and quantitative numeric claims
│   ├── claim_check.py           # ALCE-style claim verification with deterministic verbatim quote guard
│   ├── prompts.py               # Context budget compaction (60,000-char deep budget) & Research vs Chat prompt compilation
│   ├── judge.py                 # Multi-run Blind Judge alias masking, 3-axis Rubric, X-Exclude-Lanes & same-family bias check
│   ├── routes.py                # Thin REST/SSE router (/api/*, /api/research/upload-pdf, 2.5s liveness heartbeats)
│   └── storage.py               # Atomic disk storage (meta.json, sources.json, events.jsonl) & SSE pub/sub
├── src/                         # React 19 + TypeScript + Tailwind v4 Frontend
│   ├── App.tsx                  # Dual-surface router (/ and /flow) + cross-tab theme sync
│   ├── lab/                     # Research Lab UI (ResearchLabApp, GroupFeed, MarkdownText, Composer, Drawers, SecondaryViews)
│   ├── flow/                    # Independent Flow Map UI (FlowMapApp, FlowCanvasSvg, SwimlaneView)
│   ├── utils/                   # api.ts (90s SSE watchdog), citations.ts, i18n.tsx, localesCjk.ts, researchLabels.ts, themeAndExport.ts
│   ├── presets.ts               # Starter 1-AI and 2-AI room templates (default gemini-neon)
│   └── types.ts                 # Shared TypeScript interfaces
├── tests/                       # 5 Python pytest suites (74 tests)
│   ├── test_backend.py          # 30 tests: Bridge, SSE Liveness, Profile Vault, PDF/SSRF, Judge & Storage
│   ├── test_chat_mode.py        # 8 tests: Sequential Chat mode & Judge exclusion
│   ├── test_model_alias.py      # 2 tests: Neon canonical normalization & clean non-fallback reporting
│   ├── test_multilingual_regression.py  # 18 tests: VI/ZH/JA/KO verifier & structured warnings regression
│   └── test_research_rigor.py   # 16 tests: Citation groups, rounding tolerance, claim-check, Judge permutation & model family
├── tests_fe/
│   └── citations.test.mts       # 2 frontend citation tokenizer unit tests (node --test)
├── docs/
│   ├── ARCHITECTURE.md / .ko.md / .vi.md
│   ├── ALGORITHMS_AND_RESEARCH.md / .ko.md / .vi.md
│   └── LIMITATIONS_AND_KNOWN_ISSUES.md / .ko.md / .vi.md
├── requirements.txt             # Python dependencies (including pypdf)
├── package.json                 # React + Vite + TypeScript dependencies
├── .env.example                 # Environment template (DEFAULT_MODEL=gemini-neon)
├── README.md / README.ko.md / README.vi.md
```

---

## Quick Start

### Prerequisites
- **Python 3.12+**
- **Node.js 22+** (required by Vite 8)
- **AI Backend (either or both):** Local **DSH Gemini Bridge** ([Khai-1711/dsh-gemini-bridge](https://github.com/Khai-1711/dsh-gemini-bridge)) on `http://127.0.0.1:10000`, **and/or** any **Gemini API Key** / **OpenAI-compatible** endpoint added in **Settings**.

### 1. Install Dependencies & Build Frontend (inside `webchat/`)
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

### 2. Configure Environment & Run
```bash
cp .env.example .env
python -m app.main
```
Open in your browser:
- **Research Lab:** `http://127.0.0.1:3000`
- **Visual AI Flow Map:** `http://127.0.0.1:3000/flow`

### 3. Run Automated Tests & Build Verification
```bash
pytest tests/ -q
node --test tests_fe/citations.test.mts
npx tsc --noEmit
npm run build
```

---

## Verified Test Coverage

- **`pytest tests/ -q` — 74/74 passed** across `test_backend.py` (30), `test_chat_mode.py` (8), `test_model_alias.py` (2), `test_multilingual_regression.py` (18), and `test_research_rigor.py` (16).
- **`node --test tests_fe/citations.test.mts` — 2/2 passed** (citation range expansion & multilingual inline tokenization).
- **`npx tsc --noEmit` & `npm run build`** — zero TypeScript errors and clean Vite production bundle.
