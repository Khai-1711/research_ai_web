# Research AI Web — 멀티 에이전트 연구실 & 비주얼 AI 플로우 맵

> 🌐 **언어:** [English](README.md) | **한국어** | [Tiếng Việt](README.vi.md)
>
> 📚 **문서:** [시스템 아키텍처](docs/ARCHITECTURE.ko.md) · [알고리즘 및 참고 연구 논문](docs/ALGORITHMS_AND_RESEARCH.ko.md) · [한계점 및 사용 중 어려움](docs/LIMITATIONS_AND_KNOWN_ISSUES.ko.md)
>
> 🔗 **저장소:** https://github.com/Khai-1711/research_ai_web · **연동 Bridge:** https://github.com/Khai-1711/dsh-gemini-bridge

**Research AI Web**은 로컬 우선(Local-first) 방식의 다중 관점 AI 연구·대화 워크스페이스이자 실시간 데이터 흐름 시각화 도구입니다. 적응형 **1 → N AI 리서치 랩**(`http://127.0.0.1:3000`), 독립형 **비주얼 AI 플로우 맵**(`http://127.0.0.1:3000/flow`), **5개 국어 UI (`VI / EN / ZH / JA / KO`)** 및 질문 언어 자동 추적, **Nghiên cứu(연구)** vs **Trò chuyện(채팅)** 이중 모드, **SSE Liveness + 실시간 미리보기**(기존 `180초` 고정 제한 제거), API 키 없는 공개 학술 검색(**arXiv**, **OpenAlex**, **Wikipedia**, OA PDF 전문 자동 업그레이드, 5단계 SSRF 방어, 최대 `15MB` 로컬 `.pdf` 업로드), 2단계 검증(**`verifier.py`** 정량 대조 + ALCE 방식 **`claim_check.py`**), 다중 순열 블라인드 심판, 다중 AI 공급자(**DSH Gemini Bridge**, **Gemini 공식 API**, **OpenAI 호환 API**)를 통합 제공합니다.

---

## 핵심 기능

### 1. 적응형 멀티 에이전트 연구·채팅 랩 (`/`)
- **한 방에서 전환하는 이중 모드 — 연구 (`Nghiên cứu`) vs. 채팅 (`Trò chuyện`):**
  - **연구 모드:** `maxConcurrency` 한도 내 병렬 실행, 엄격한 `[S#]` vs `[Suy luận từ S#]` 인용 규칙 적용, 수치 검증 및 블라인드 심판 평가 대상 포함.
  - **채팅 모드:** AI #2가 AI #1의 답변을 보고 이어 말하도록 **순차 실행(`concurrency = 1`)**, `"Kết luận:"` 강제 없는 자연스러운 대화 프롬프트 사용, 블라인드 심판 입력에서 자동 제외(`is_chat_mode_message`).
- **1 → N AI 관점 운용 및 개선된 UX:**
  - `Thẻ gọn` ↔ `Mở tất cả` 밀도 전환, 개별/그룹(`#tag`) 토글, 상단 칩 및 카드의 `×` 삭제 버튼(확인 대화상자 포함), `@` 멘션 키보드 탐색(`ArrowUp`/`ArrowDown`/`Enter`/`Tab`/`Escape`, IME 조합 입력 호환), 첫 메시지·출처 추가 전까지 디스크에 쓰지 않는 **지연 드래프트 방(Lazy Drafts)**, `Esc` 또는 배경 클릭으로 설정 Drawer 닫기를 지원합니다.
- **SSE Liveness & 실시간 생각/답변 미리보기 (180초 고정 타임아웃 제거):**
  - WebChat이 Bridge에 `stream=True`, `X-DSH-Ephemeral: 1`, `X-DSH-Research-Mode: 1`로 연결하고 약 `2.5초` 간격 하트비트와 `90초` 무응답 워치독을 유지합니다. 진행 중 카드에는 녹색 점멸 점과 함께 최대 `420자`의 생각/응답 말미가 실시간 미리보기로 표시됩니다.
- **Neon 기본 모델 정책 & Guest 폴백 (`app/bridge.py`, `app/providers.py`):**
  - Bridge 기본 모델은 **`gemini-neon`**으로 통일되었으며(Hydrogen 제거 및 기존 `hydrogen` 별칭은 `gemini-neon`으로 매핑), 선택 가능한 모델이 없는 **Guest** 세션은 Gemini Web 기본 모델(`gemini-auto`/`unspecified`)로 자동 폴백합니다. **Gemini API Key**와 **OpenAI 호환 API**(OpenAI, DeepSeek, Groq, Ollama 등)도 함께 연결할 수 있습니다.
- **무상태 격리 & 다회 순열 블라인드 심판 (`X-DSH-Ephemeral` + `X-Exclude-Lanes`):**
  - 모든 턴에 `X-DSH-Ephemeral: 1`을 전송해 Bridge 워커의 세션·원장 오염을 방지합니다.
  - 심판은 기본 `judgeRuns = 2`회(최대 `3`회) 후보 순서를 뒤섞어 평가해 위치 편향을 줄이고, `X-Exclude-Lanes`로 토론 계정을 우선 회피하며, 동일 모델 계열 편향 경고(`sameFamilyAsDebaters`) 및 **`claim_check.py`** 원문 대조를 함께 제공합니다.
- **Deep Research 전문 PDF 추출 & 로컬 PDF 업로드:**
  - arXiv·OpenAlex·Wikipedia 병렬 검색 후 상위 3개 오픈 액세스 논문의 **PDF 전문**(`pypdf`, 최대 20페이지 / `16,000자`)을 추출하고, 로컬 `.pdf`(**15MB / 25페이지**) 및 5단계 SSRF 검증 공개 URL을 지원합니다.
- **5개 언어 UI & 응답 언어 자동 일치:**
  - **Tiếng Việt / English / 中文 / 日本語 / 한국어** UI 전환 및 탭 간 동기화를 지원하며 AI와 심판은 질문 언어로 자동 응답합니다.

### 2. 독립형 비주얼 AI 플로우 맵 (`/flow`)
- **제로 커플링(Zero-Coupling) 실시간 시각화:** 채팅 화면과 DOM·React 상태를 공유하지 않고 백엔드 `events.jsonl` 기반 SSE(`/api/rooms/{id}/events`)만 구독합니다.
- **단계별 DAG & 수렴 버스(Convergence Bus):** `입력 → N개 AI → 심판 → 출력` 흐름을 표시하고 5개 이상 AI에서 수직 수렴 버스와 상·하류 경로 강조를 제공합니다.
- **스윔레인 타임라인 & 단계별 리플레이:** 워커(`acc1..accN`)별 실행 타임라인을 간트 차트로 확인하고 원문 프롬프트를 검사합니다.

---

## 한계점 및 사용 중 어려움 (Backend & Frontend)

> 📄 파일 경로·상수·심각도·우회 방법까지 포함한 전체 정리는 **[한계점 및 사용 중 어려움](docs/LIMITATIONS_AND_KNOWN_ISSUES.ko.md)** 문서를 참고하세요.

### 백엔드 및 Bridge 연동 요약
- **반복 맥락 전송 & Gemini Web 사이드바 누적 (`X-DSH-Ephemeral: 1`):** 원격 `cid`를 이어 쓰지 않으므로 매 턴 로컬 방 이력을 재전송합니다. 긴 대화는 `60,000자`(심층) / `8,000자`(표준) 예산 내에서 과거 턴이 1줄 요약(`summary1Line`, 사용자 발화 `240자` 절단)으로 압축되어 미세한 맥락 손실이 생길 수 있고 Gemini Web 목록에 단일 대화가 쌓입니다.
- **비공식 Gemini Web 쿠키 의존성:** 무료 Bridge 경로는 쿠키 만료, Chrome DBSC 하드웨어 잠금, 로그인 리다이렉트, 스트림 중단(`1213`) 위험이 있으며 `Đăng nhập 1 lần`은 실제 데스크톱 GUI 세션이 필요합니다.
- **90초 무응답 워치독 & 새로고침 시 재접속 불가:** 180초 고정 제한은 없앴으나 상위 스트림이 `90초` 이상 완전 정적이면 중단되며, 진행 중 `F5` 새로고침 시 SSE 연결이 끊어지고 복구되지 않습니다.
- **평문 파일 저장소 한계:** `data/rooms/<room_id>/`는 다중 탭 동시 쓰기 잠금, 사용자 인증, 전역 방 검색을 제공하지 않습니다.
- **검색·심판 트레이드오프:** 유료 논문은 `abstract_only`로 제한되고, 이미지 스캔 PDF(OCR 없음)와 JS 기반 SPA 페이지는 읽지 못합니다. 또한 `judgeRuns=2` + `claimCheck`는 종합 1회당 3–4회의 LLM 호출과 `6,000` / `4,000자` 출처 절단을 수반합니다.

### 프론트엔드 / UX 요약
- **저장소 이원화:** 방·출처는 서버 디스크(`data/`)에, UI 설정(`maxConcurrency`, `judgeModel`, `judgeRuns`, `claimCheck`, `detailMode`), 프리셋, 언어·테마는 브라우저 `localStorage`에 저장됩니다.
- **두 개의 `+` 버튼 혼동:** 상단 칩 바의 `+ Thêm AI / gán acc`는 **설정(계정/API)**을 열고, 방의 `@역할` 추가는 **왼쪽 서랍(`[`)** 안에 있어 초보자가 헷갈리기 쉽습니다.
- **일부 동적 문구 베트남어 잔존:** 실시간 SSE 상태 문구(`formatLivePhaseText`) 및 새 방 기본 제목(`Phòng mới · …`)은 다른 언어를 선택해도 베트남어로 표시됩니다.
- **실시간 미리보기는 평문 420자 & 채팅 모드 순차 대기:** 생성 중에는 마지막 `420자` 평문만 표시되며(완료 후 Markdown 렌더링), 채팅 모드(`concurrency = 1`)에서는 앞선 AI가 느리면 뒤 AI가 대기합니다.
- **부가 UX 미구현 항목:** 역할 삭제 시 브라우저 기본 `window.confirm` 사용, 대화 분기(fork) 및 이전 메시지 편집 재실행 미지원, 입력창 직접 PDF 드래그 앤 드롭 미지원.

---

## 단계별 사용 요약

1. **계정 및 API 연결 (`⚙️ Cài đặt`):** `http://127.0.0.1:3000` 접속 → 설정에서 Bridge 계정(`Đăng nhập 1 lần` → `Xong & Sync` 또는 `Sync ngầm`)이나 **Gemini API / OpenAI 호환 API** 추가 → `maxConcurrency`를 정상 워커 수에 맞춤(`Esc` 또는 배경 클릭으로 닫기).
2. **방 및 AI 역할 배치 (`[`):** 왼쪽 서랍에서 방·`@역할` 관리, `×` 버튼으로 불필요한 AI 제거, 상단 우측에서 심판 모델 선택.
3. **출처 적재 (`]`):** **Deep Research** 또는 **URL / Tài liệu**(로컬 `.pdf` `15MB`, 공개 URL, 직접 텍스트)로 `[S1]..[Sk]` 추가 및 `Toàn văn` / `Chỉ Tóm tắt` 확인.
4. **모드 선택 및 실행:** **Nghiên cứu**(병렬·인용 규칙) 또는 **Trò chuyện**(순차 대화·심판 제외) 선택 → `@` 키보드 자동완성 → **Chạy trọn quy trình** 또는 수동 실행 → 진행 중 실시간 미리보기 확인 및 **Dừng** 취소.
5. **검증 및 플로우 맵 (`/flow`):** `[S#]` 배지 클릭 검증, **Kiểm chứng tự động** 및 보고서 내 Claim-Check 확인, **Flow Map**(`/flow`)에서 DAG 및 스윔레인 확인.

---

## 디렉터리 구조 (`ban-main/webchat`)

```text
research_ai_web/
├── app/                         # Python FastAPI 백엔드 (:3000) — 단일 책임 11개 모듈
│   ├── main.py                  # FastAPI 앱 팩토리, API 마운트 및 dist/ SPA 서빙
│   ├── config.py                # .env 기반 Settings 설정 (DEFAULT_MODEL=gemini-neon)
│   ├── bridge.py                # BridgeClient SSE Liveness (X-DSH-Ephemeral: 1, X-DSH-Research-Mode: 1), Neon 정규화, 재시도 & JSON 복구
│   ├── providers.py             # ProviderStore (Bridge / Gemini API / OpenAI 호환), Guest 폴백 & LaneNameStore
│   ├── research.py              # arXiv/OpenAlex/Wikipedia 병렬 검색, OA PDF 전문 업그레이드 & 5단계 SSRF 방어
│   ├── verifier.py              # [S#] vs [Suy luận từ S#] 구분 및 수치 정합성 결정론적 검증기
│   ├── claim_check.py           # ALCE 스타일 문장별 근거 인용·원문 발췌 검증기
│   ├── prompts.py               # 컨텍스트 압축 (60,000자 심층 예산) & 연구 vs 채팅 프롬프트 생성기
│   ├── judge.py                 # 다회 순열 블라인드 심판, 3축 루브릭, X-Exclude-Lanes & 동일 계열 편향 경고
│   ├── routes.py                # 얇은 HTTP/SSE 라우터 (/api/*, /api/research/upload-pdf, 2.5s 하트비트)
│   └── storage.py               # 원자적 디스크 저장소 (meta.json, sources.json, events.jsonl) & SSE
├── src/                         # React 19 + TypeScript + Tailwind v4 프론트엔드
│   ├── App.tsx                  # 이중 인터페이스 라우터 (/ 및 /flow) + 탭 간 테마 동기화
│   ├── lab/                     # Research Lab UI (ResearchLabApp, GroupFeed, MarkdownText, Composer, Drawers, SecondaryViews)
│   ├── flow/                    # 독립형 Flow Map UI (FlowMapApp, FlowCanvasSvg, SwimlaneView)
│   ├── utils/                   # api.ts (90s SSE 워치독), citations.ts, i18n.tsx, localesCjk.ts, researchLabels.ts, themeAndExport.ts
│   ├── presets.ts               # 기본 1 AI / 2 AI 방 생성 템플릿 (기본 gemini-neon)
│   └── types.ts                 # 공용 TypeScript 인터페이스
├── tests/                       # 5개 Python pytest 스위트 (74개 테스트)
│   ├── test_backend.py          # 30개: Bridge, SSE Liveness, Profile Vault, PDF/SSRF, Judge & Storage
│   ├── test_chat_mode.py        # 8개: 순차 채팅 모드 및 심판 제외 검증
│   ├── test_model_alias.py      # 2개: Neon 별칭 정규화 및 오탐 폴백 방지
│   ├── test_multilingual_regression.py  # 18개: VI/ZH/JA/KO 검증기 및 구조화 경고 회귀 테스트
│   └── test_research_rigor.py   # 16개: 다중 인용, 반올림 허용 오차, claim-check, 심판 순열 & 모델 계열
├── tests_fe/
│   └── citations.test.mts       # 프론트엔드 인용 파서 단위 테스트 2개 (node --test)
├── docs/
│   ├── ARCHITECTURE.md / .ko.md / .vi.md
│   ├── ALGORITHMS_AND_RESEARCH.md / .ko.md / .vi.md
│   └── LIMITATIONS_AND_KNOWN_ISSUES.md / .ko.md / .vi.md
├── requirements.txt             # Python 의존성 (pypdf 포함)
├── package.json                 # React + Vite + TypeScript 의존성
├── .env.example                 # 환경 변수 예시 (DEFAULT_MODEL=gemini-neon)
├── README.md / README.ko.md / README.vi.md
```

---

## 빠른 시작

### 사전 요구 사항
- **Python 3.12+**, **Node.js 22+** (Vite 8 빌드 필수)
- 로컬 **DSH Gemini Bridge** ([Khai-1711/dsh-gemini-bridge](https://github.com/Khai-1711/dsh-gemini-bridge)) (`http://127.0.0.1:10000`) **및/또는** **Gemini API 키** / **OpenAI 호환 엔드포인트**

```bash
# 1. 의존성 설치 및 프론트엔드 빌드 (webchat/ 내부)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
npm install
npm run build

# 2. 환경 설정 및 실행
cp .env.example .env
python -m app.main
```

```bash
# 3. 자동 테스트 및 빌드 검증
pytest tests/ -q
node --test tests_fe/citations.test.mts
npx tsc --noEmit
npm run build
```

---

## 검증된 테스트 현황

- **`pytest tests/ -q` — 74/74 통과** (`test_backend.py` 30 · `test_chat_mode.py` 8 · `test_model_alias.py` 2 · `test_multilingual_regression.py` 18 · `test_research_rigor.py` 16)
- **`node --test tests_fe/citations.test.mts` — 2/2 통과**
- **`npx tsc --noEmit` & `npm run build`** — 오류 없이 빌드 완료
