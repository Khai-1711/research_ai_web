# 한계점, 단점 및 사용 중 겪는 어려움 — Research AI Web

> 🌐 **언어:** [English](LIMITATIONS_AND_KNOWN_ISSUES.md) | **한국어** | [Tiếng Việt](LIMITATIONS_AND_KNOWN_ISSUES.vi.md)
>
> 📚 **관련 문서:** [README](../README.ko.md) · [시스템 아키텍처](ARCHITECTURE.ko.md) · [알고리즘 및 참고 연구 논문](ALGORITHMS_AND_RESEARCH.ko.md)

이 문서는 `ban-main/webchat` 소스 코드와 DSH Gemini Bridge 연동 경계를 기준으로 검증된 **백엔드·프론트엔드 구조적 한계, 단점 및 실제 사용상의 어려움**과 현실적인 우회 방법을 솔직하게 정리합니다.

---

## 제1부 — 백엔드 및 Bridge 연동 한계

### 1. 무상태 `X-DSH-Ephemeral: 1` 구조로 인한 Gemini Web 채팅 목록 누적 및 장기 맥락 압축 손실
- **현재 동작 (`app/bridge.py`, `app/prompts.py`):** 모든 관점 응답(`perspective`), 심판(`judge`), 문장 검증(`claim_check`) 호출은 고정 `cid`를 이어 쓰지 않고 `X-DSH-Ephemeral: 1` 임시 턴을 시작합니다. 대화 이력은 WebChat 로컬 디스크(`data/rooms/<room_id>/`)에 저장된 뒤 매 호출마다 `format_conversation_history`로 재주입됩니다.
- **단점:**
  - 다중 AI 토론을 반복하면 연결된 Gemini Web 계정의 대화 목록에 개별 채팅이 많이 쌓입니다.
  - 긴 스레드에서는 오래된 비고정 라운드가 1줄 요약(`summary1Line`, 사용자 메시지는 연구 문서 보존 영역 `MAX_PRESERVED_RESEARCH_CHARS = 16000` 밖에서 `240`자 절단)으로 압축되며, 전체 이력도 `MAX_HISTORY_CHARS = 8000`(표준) 또는 `MAX_DEEP_HISTORY_CHARS = 60000`(심층) 상한을 받습니다. 따라서 반복 입력 토큰/문자량이 늘고 아주 긴 대화의 미세한 뉘앙스가 흐려질 수 있습니다.

### 2. 비공식 Gemini Web 쿠키 의존성, Chrome DBSC 및 데스크톱 로그인 제약
- **현재 동작 (`app/bridge.py`, 외부 DSH Bridge):** 무료 Bridge 연동은 공식 유료 API가 아니라 Google 브라우저 세션 쿠키에 의존합니다.
- **실사용 어려움:**
  - 쿠키 만료, **Chrome DBSC** 하드웨어 세션 바인딩, 로그인 리다이렉트(`boq_identityfrontendauthuiserver`), 스트림 도중 끊김(`1213`)이 발생할 수 있습니다.
  - **`Đăng nhập 1 lần`** 원클릭 로그인은 실제 데스크톱 GUI 세션(`start_web.bat` / `python start.py`)이 있어야 브라우저 창을 띄울 수 있으며, 헤드리스/샌드박스 환경에서는 동작하지 않습니다.

### 3. 고정 180초 제한은 제거되었으나 90초 무응답 워치독 및 새로고침 시 재접속 불가 존재
- **현재 동작 (`app/bridge.py:165-169`, `app/routes.py:375-430`, `src/utils/api.ts:20`):**
  - SSE Liveness(`stream=True`, `X-DSH-Ephemeral: 1`, `X-DSH-Research-Mode: 1`, 약 `2.5초` 간격 백엔드 하트비트) 도입으로 180초 고정 타임아웃 제한은 제거되었습니다.
  - 하지만 Bridge/상위 스트림에서 어떤 바이트나 하트비트도 없이 `idle_timeout_s`(`90초`) 이상 완전 정적 상태가 지속되면(`STREAM_IDLE_TIMEOUT_MS = 90_000`) 턴이 중단됩니다.
- **한계:** 실행 중 **브라우저를 새로고침(`F5`)하거나 탭을 닫으면** 진행 중인 SSE 요청이 즉시 끊기며, 서버의 미완료 턴에 **다시 붙는(re-attach) 기능이 없습니다**.

### 4. 단일 JSON 파일 저장소 — 동시 다중 탭 쓰기 잠금·인증·전역 검색 부재
- **현재 동작 (`app/storage.py`):** 각 방은 `data/rooms/<room_id>/` 아래 평문 파일(`meta.json`, `sources.json`, `events.jsonl`)로 저장됩니다. `meta.json`은 `os.replace` 원자적 쓰기를 사용하지만:
  - 같은 방을 **두 개 이상의 Lab 탭에서 동시에 수정**할 때 충돌을 막는 DB 트랜잭션 잠금이 없습니다.
  - 사용자 인증·권한 분리·멀티테넌시가 없는 개인 `127.0.0.1` 로컬 전용 설계입니다.
  - 모든 방을 가로지르는 전체 텍스트 검색 인덱스가 없습니다.

### 5. 공개 학술 API, PDF 추출 및 JS 웹페이지 수집 한계
- **현재 동작 (`app/research.py`):**
  - **arXiv**, **OpenAlex**, **Wikipedia**는 무료이지만 유료 저널 논문은 **`Chỉ Tóm tắt`**(`abstract_only`)만 확보되는 경우가 많습니다.
  - 오픈 액세스 PDF 전문 자동 업그레이드는 상위 **3건**, **20페이지 / 16,000자**(`MAX_FULLTEXT_EXCERPT_LEN`)로 제한됩니다.
  - 로컬 `.pdf` 업로드는 **15MB / 25페이지** 상한이며 OCR이 없어 **스캔 이미지 PDF는 거부**됩니다.
  - 공개 URL 파서는 JS를 실행하지 않는 SSRF 방어 HTTP 클라이언트(`follow_redirects=False`, 최대 5홉)이므로 SPA 페이지나 봇 차단(Cloudflare 등) 사이트는 제대로 읽지 못합니다.

### 6. 검증기(`verifier.py`), Claim-Check(`claim_check.py`), 블라인드 심판(`judge.py`)의 트레이드오프
- **정규식 기반 수치 대조(`app/verifier.py`):** 빠르고 결정론적이지만 한글/영문 서술형 숫자, 단위 환산, 의역된 통계는 놓치거나 보수적으로 경고할 수 있습니다.
- **지연 시간 및 호출량 증가(`app/judge.py`, `app/claim_check.py`):** 기본 `DEFAULT_JUDGE_RUNS = 2`(최대 `3`) 순서 순열 심판에 `claimCheck` 1회가 더해져 **Trọng tài chốt** 1회마다 최대 **3~4회의 추가 LLM 호출**이 발생합니다.
- **심판·문장 검증 시 출처 절단:** 심판은 출처당 최대 `6,000자`(`MAX_JUDGE_SOURCE_EXCERPT`), `claim_check.py`는 `4,000자`까지만 읽으므로 `16,000자` PDF 후반부 근거는 검증 창 밖으로 빠질 수 있습니다.
- **동일 계열 편향(`sameFamilyAsDebaters`):** 토론자와 심판이 모두 Gemini 계열이면 `same_family` 경고를 띄우지만, 실제 편향을 줄이려면 외부 공급자(OpenAI, DeepSeek, Groq, Ollama 등)를 추가해야 합니다.

### 7. Bridge 모델 정책 및 Guest 계정 품질 편차
- **현재 동작 (`app/bridge.py:73`, `app/providers.py`):** `hydrogen` 계열 별칭은 모두 `gemini-neon`으로 매핑됩니다(`canonical_bridge_model`). 선택 가능한 모델이 없는 Guest 계정은 Gemini Web 기본 모델(`gemini-auto`/`unspecified`)로 폴백하므로 계정 등급(Guest/Free/Pro)에 따라 추론 깊이 편차가 큽니다.

---

## 제2부 — 프론트엔드 및 UX 한계 (`src/`)

### 1. 서버 `data/`와 브라우저 `localStorage` 간의 상태 이원화
- **현황 (`src/utils/themeAndExport.ts`, `src/utils/i18n.tsx`):** 방과 출처는 서버 `data/rooms/`에 저장되지만, 설정(`maxConcurrency`, `judgeModel`, `judgeRuns`, `claimCheck`, `detailMode` — `research_lab_settings_v2`), 커스텀 프리셋(`research_lab_presets_v3`), UI 언어(`research_lab_lang_v1`), 테마(`research_lab_theme_v2`)는 **브라우저 `localStorage`**에 저장됩니다. 다른 브라우저나 시크릿 창으로 열면 설정과 프리셋이 초기화됩니다.

### 2. 두 개의 `+` 버튼으로 인한 첫 사용자 혼동
- **현황 (`src/lab/ResearchLabApp.tsx:1564`, `src/lab/LeftDrawer.tsx`):** 상단 역할 바의 **`+ Thêm AI / gán acc`** 버튼은 **설정 Drawer(공급자·Bridge 계정)**를 열고, 실제 방의 **AI 관점(`@역할`) 추가·수정**은 **왼쪽 서랍(`[`) → 관점 탭**에 있어 처음 쓰는 사용자가 헷갈리기 쉽습니다.

### 3. 동적 스트리밍 상태 및 기본 방 제목의 부분적 베트남어 잔존
- **현황 (`src/lab/GroupFeed.tsx:48-67`, `src/lab/ResearchLabApp.tsx:297`):** 정적 UI는 5개 언어(`VI / EN / ZH / JA / KO`)를 지원하지만, `formatLivePhaseText`의 실시간 SSE 문구, 새 방 기본 접두사 `Phòng mới · …`, 일부 백엔드 오류 문자열은 베트남어로 남아 있습니다.

### 4. 진행 중 전체 Markdown 스트리밍 대신 말미 420자 평문 미리보기 제공
- **현황 (`app/bridge.py:706`, `src/lab/GroupFeed.tsx:752-812`):** AI가 생성 중일 때는 생존 여부와 진행 감각을 보여주기 위해 생각/답변 말미 최대 **420자** 평문만 표시되며, 완전한 GFM Markdown/표 렌더링은 턴 완료 시점에 표시됩니다.

### 5. 채팅 모드(`Chat mode`)의 순차 대기 병목
- **현황 (`src/lab/ResearchLabApp.tsx:798-801`):** **Trò chuyện(채팅)** 모드에서는 AI #2가 AI #1의 답변을 보고 이어 말하도록 의도적으로 `concurrency = 1`을 강제합니다. 따라서 첫 AI가 느리거나 지연되면 뒤이은 AI들이 모두 앞에서 대기하게 됩니다.

### 6. 브라우저 기본 `window.confirm` 사용 및 선형 대화 구조
- **현황 (`src/lab/ResearchLabApp.tsx:403`):** 역할 삭제(`×`) 시 커스텀 모달 대신 브라우저 기본 `window.confirm`을 사용하며, 이전 턴에서 대화 분기(branch/fork)·메시지 편집 재실행이나 입력창으로 PDF 드래그 앤 드롭 업로드는 지원하지 않습니다.

### 7. 다중 로컬 서비스 실행 부담
- DSH Bridge와 함께 사용할 때 WebChat(`:3000`/`:3100`), Gateway(`:10000`/`:11000`), 워커(`acc1..N`) 포트와 쿠키 동기화, `maxConcurrency` 설정을 함께 관리해야 하며, 별도 Bridge 대시보드에서 로그인 버튼을 연속 클릭하면 오류 토스트가 겹쳐 뜰 수 있습니다.

---

## 제3부 — 심각도 및 실용적 우회 방법 요약

| 항목 | 계층 | 심각도 | 현재 가장 효과적인 우회 방법 |
| :--- | :--- | :---: | :--- |
| 쿠키 만료 / DBSC / `1213` 끊김 | Backend / Bridge | **높음** | 실제 데스크톱에서 `start_web.bat` / `python start.py`로 실행, `Sync ngầm` 사용, 보조 **Gemini API** 또는 **OpenAI 호환** 공급자 등록. |
| 새로고침 시 SSE 중단 / 90초 무응답 타임아웃 | Backend & Frontend | **높음** | 녹색 점멸 상태가 살아 있는 동안 탭 새로고침 금지; `maxConcurrency <= 정상 acc 수` 유지. |
| 긴 대화 압축 및 Gemini 사이드바 누적 (`X-DSH-Ephemeral`) | Backend | **중간** | 긴 주제는 **Tài liệu Chuyên sâu** 유지, 핵심 근거를 보고서 핀 또는 `[S#]` 출처로 저장. |
| 다중 심판 + Claim-Check 지연 및 6k/4k 출처 절단 | Backend | **중간** | 빠른 반복 시 설정에서 `judgeRuns = 1` 또는 `claimCheck` 해제; 대형 PDF는 핵심 장으로 분할 업로드. |
| 다중 탭 동시 편집 잠금 부재 | Backend | **중간** | 같은 방 편집은 한 탭에서만 진행하고 `/flow` 모니터링만 별도 탭에서 열기. |
| `localStorage` 설정 분리, `+` 버튼 혼동, 동적 문구 미번역 | Frontend / UX | **낮음** | 주 사용 브라우저 프로필 고정; 상단 **`+`** = 계정/API 설정, **왼쪽 서랍(`[`)** = 방 `@역할` 추가. |
| 채팅 모드 순차 실행 지연 (`concurrency = 1`) | Frontend | **낮음** | 병렬 속도가 필요할 때는 **Nghiên cứu** 모드 사용, 채팅 모드에서는 `@역할`로 1~2개만 호출. |
