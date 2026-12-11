# TODO Flow

**할 일을 고르면, 에이전트가 이어서 진행합니다.**

선택한 TODO를 병렬 워크트리 실행, 독립 exact-HEAD 리뷰, 검증된 반영으로 연결합니다. 대화 세션이 끝나도 파일에 정본 상태가 남고, 루프백 대시보드에서 누가 무엇을 하는지 확인할 수 있습니다.

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-CN.md)

[설치](AGENT_INSTALL.ko.md) · [운영](OPERATIONS.ko.md) · [업데이트](UPDATES.ko.md) · [데모](DEMO.ko.md)

[2.0의 변화](#whats-new-in-20) · [시작하기](#quick-start) · [스킬 사용법](#use-skills) · [작동 화면](#see-it-in-action) · [에이전트 안내](#for-agents)

[![MIT 라이선스](https://img.shields.io/badge/license-MIT-257854)](LICENSE) [![릴리스: v2.0.1](https://img.shields.io/badge/release-v2.0.1-257854)](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) [![Python: 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab)](pyproject.toml)

<!-- translation-source: README.md; source-sha256: c2773bfebd444f3c07a2b6501f0f377ebd2b1f17d99ffd2b50b6075797bab444; status: translated -->

## 15초로 보는 TODO Flow

<!-- gitreels:start -->
<p align="center">
  <a href="https://gitreels.com/JakeB-5/todo-flow"><img src="https://gitreels.com/JakeB-5/todo-flow.webp" alt="15초로 보는 TODO Flow" width="100%"></a>
  <br>
  <a href="https://gitreels.com"><img src="https://gitreels.com/badge.svg" alt="GitReels로 제작" height="24"></a>
  <a href="https://gitreels.com/JakeB-5/todo-flow"><img src="https://gitreels.com/api/badges/rotw/JakeB-5/todo-flow.svg" alt="Reel of the Week #1 on GitReels" height="24"></a>
</p>
<!-- gitreels:end -->

*GitReels가 README를 바탕으로 생성한 15초 소개입니다.*

<a id="whats-new-in-20"></a>

## 2.0에서 달라진 점 (v2 vs. v1)

**TODO Flow 2.0.0**은 현대 코딩 에이전트의 실제 동작 방식에 맞춰 구조를 근본적으로 다시 설계한 메이저 릴리스입니다.

이전 v1(`0.0.1`–`0.1.2`)에서는 코딩 에이전트가 읽기 전용 샌드박스 안에서 JSON 파일 내용 제안을 반환하면, 약 18,000줄(약 80개 모듈)의 호스트 엔진이 파일을 패치하고 검증을 돌리며 트랜스크립트를 수집하고 다단계 복구 작업을 조율했습니다. 이 간접 구조 때문에 여러 파일에 걸친 리팩터링, 로컬 테스트 반복, 파일 삭제, 새 에이전트 CLI 추가가 느리고 취약했습니다.

**v2(`2.0.0`)**에서는 코딩 에이전트가 **각 트랙의 독립 워크트리 안에서 직접 작업**합니다—파일을 편집·삭제·이름 변경하고, 집중 테스트를 바로 실행하며, 트랙 브랜치에 커밋합니다. 반면 약 5,000줄(19개 모듈)의 간결한 결정론적 CLI 코어가 워크플로우, 검증 근거, 독립 리뷰, 합입(landing), 트리아지, 로컬 동기화, 정리 경계를 일관되게 강제합니다.

| 영역 | v1 (`0.0.1`–`0.1.2`) | v2 (`2.0.0`) |
|---|---|---|
| **워커 실행 방식** | 읽기 전용 에이전트가 JSON 파일 내용 제안을 반환하고 호스트가 패치를 적용. 파일 삭제·바이너리 수정 불가, 작은 수정마다 호스트 왕복 필요. | **직접 실행 워커**가 각 트랙의 독립 워크트리 안에서 직접 편집·삭제·집중 테스트 실행·트랙 브랜치 커밋 수행. |
| **오케스트레이션 엔진** | 약 80개 모듈(약 18k LOC)의 별도 작업권·제안·작업 큐·복구 엔진과 SQLite 캐시. | 약 19개 모듈(약 5k LOC)의 **단일 공유 결정론적 상태 머신**(`todo-flow next --track ID`)이 단건 스킬 세션과 병렬 `trackrun`을 함께 구동. 순수 JSON / HTML / Markdown 파일만 사용하며 SQLite·`ripgrep` 불필요. |
| **지원 코딩 에이전트** | 전용 App Server / 트랜스크립트 래퍼를 통한 Claude Code(`claude`), Codex(`codex`). | **Claude Code(`claude`)**, **Codex(`codex`)**, **Gemini Antigravity CLI(`agy`)** 1급 지원 + 커스텀 `--provider command`. 역할별 혼합 실행 가능(예: `agy`로 구현, `claude`로 독립 리뷰). |
| **워크트리·터미널** | Codex App Server와 Claude 트랜스크립트 수집에 강하게 결합된 복잡한 터미널 래퍼. | **Orca 우선, 일반 `git worktree` 기본 보장.** Orca가 실행 중이면 관리되는 Orca 워크트리에서 보이는 대화형 세션을 자동 실행하고, 없으면 일반 `git worktree`(필요 시 명시적 헤드리스 모드)로 깔끔하게 폴백. |
| **리뷰 루프·합입** | `allow_land`를 사전 설정하지 않으면 리뷰에서 정지. 로컬 체크아웃 동기화는 수동, 병합 충돌은 다단계 통합 복구 작업 필요. | 명시적 `--endpoint review\|land\|done`(기본 `done`), 상한 있는 `max_review_rounds`(기본 `3`) 초과 시 `awaiting-decision` 에스컬레이션, 합입 충돌 시 자동 `git merge --abort` 보호, 필수 원자적 트리아지, `done` 전 안전한 `git pull --ff-only` 로컬 동기화. |
| **상태·CLI 호환성** | `state_format: 1` (`.catalog.json` + SQLite 인덱스 + `--verify-preflight`, `--verify-related`, `--verify-concurrency`, `--worker-attempt-limit` 등 레거시 옵션). | **호환되지 않는 `state_format: 2`** (`config_format: 2`, `worker_protocol: 3`, `skill_protocol: 2`). v2는 기존 v1 상태 디렉터리를 감지하고 조용한 덮어쓰기를 거부. |

### 그대로 유지된 핵심 원칙

v2는 엔진을 크게 단순화하면서도 **전달 품질과 안전 불변 조건은 하나도 약화하지 않았습니다**.

- **파일이 정본(source of truth):** 다이어그램·이미지·스크립트·시뮬레이션을 포함한 HTML/Markdown 트랙 계획과 JSON 영수증이 세션 종료 후에도 그대로 남습니다.
- **명확한 사람 중심 통제 경계:** 등록(`todo`), 읽기 전용 선정(`picks` / 대시보드), 명시적 실행(`trackrun IDs`)의 분리를 유지합니다.
- **exact-HEAD 검증:** `todo-flow verify`는 명령 결과와 로그를 정확한 Git HEAD·트리 다이제스트에 결속하고, 트리가 바뀌지 않았으면 통과 영수증을 재사용하며, 실행 검사가 불필요한 변경에는 `--skip-reason`으로 생략 사유를 정직하게 기록합니다.
- **독립 exact-HEAD 리뷰:** 리뷰는 정확한 후보 HEAD를 대상으로 새로 열린 읽기 전용 세션에서 수행되며 모순 방지 가드를 적용합니다(`verdict: met`은 P0/P1 발견 사항이나 미충족 조건과 공존할 수 없음).
- **원자적 사후 트리아지 및 검증된 정리:** 합입이 확인되어도 모든 발견 사항과 겹치는 Watch가 원자적으로 트리아지되고(범위 내 결함은 후속 TODO나 Watch로 빠져나갈 수 없음), 로컬 `base`가 안전하게 fast-forward 동기화되며, 소유 워크트리가 Git과 Orca 모두에서 제거 확인되기 전에는 `done`으로 완료할 수 없습니다.
- **4개 언어 대시보드 및 보호된 업그레이드:** 실시간 결정 답변, 다크/라이트 테마, 완료 아카이브를 지원하는 4개 언어(`en`, `ko`, `ja`, `zh-CN`) 루프백 대시보드와 롤백 가능한 `uv tool` 업그레이드를 유지합니다.

<a id="migrating-from-01x-to-200"></a>

### `0.1.x`에서 `2.0.0`으로 마이그레이션

v2는 `state_format: 2`를 사용하며 `0.1.x`(`state_format: 1`) 상태 디렉터리를 제자리에서 변환하지 않습니다.

1. **`v2.0.1` 설치:** [v2.0.1 GitHub Release](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) wheel 또는 소스(`uv tool install --reinstall .`)로 설치합니다.
2. **기존 v1 상태 보존:** 기존 `todo/` 디렉터리를 보관하거나 아카이브한 뒤, 새 v2 상태 디렉터리에서 `todo-flow init`을 실행합니다(또는 `--state todo-v2` 지정).
3. **v2 스킬 설치:** `todo-flow install-skills --agent all`로 Claude Code(`.claude/skills`)와 Codex·Gemini `agy`(`.agents/skills`) 스킬을 설치합니다.

<a id="quick-start"></a>

## 시작하기

프로젝트 설정 시 **English(`en`), 한국어(`ko`), 日本語(`ja`), 简体中文(`zh-CN`)** 중 선택합니다. 프로젝트의 대시보드 기본 표시와 에이전트에게 요청하는 새 트랙 문서·보고 언어를 정합니다. 스킬 지침 자체는 영어입니다. 대시보드의 English / 한국어 / 日本語 / 简体中文 전환은 개인 표시 설정으로 따로 저장됩니다.

### 에이전트에게 설치 맡기기

프로젝트 경로를 바꿔 코딩 에이전트의 대화창에 붙여 넣으세요.

```text
https://github.com/JakeB-5/todo-flow/blob/main/AGENT_INSTALL.ko.md에 따라
/absolute/my-project에 TODO Flow를 설치해줘.
언어를 지정하지 않았다면 en, ko, ja, zh-CN 중 선택하도록 물어봐.
지금 사용하는 에이전트에 맞게 스킬을 설치하고 CLI, 대시보드와
스킬 인식을 확인해줘. 결과를 알려주면 이어서 첫 TODO를 등록할게.
```

[에이전트 안내](#for-agents)에 설치 계약을 설명합니다.

<details>
<summary>직접 설치하기</summary>

### 직접 설치하기

**Python 3.11+, uv, Git과 인증된 Claude Code(`claude`), Codex(`codex`), 또는 Gemini Antigravity(`agy`) CLI**가 필요합니다. GitHub PR 연동에는 인증된 `gh`도 필요합니다. Orca CLI는 선택 사항입니다(실행 중이면 자동 우선 사용, 없으면 일반 `git worktree`로 어디서나 동작). [v2.0.1 릴리스](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) wheel 또는 로컬 소스로 설치합니다.

```sh
uv tool install .
todo-flow --version
```

**대상 프로젝트**에서 V2 상태 디렉터리를 초기화하고, 사용할 코딩 에이전트의 스킬을 설치하고 환경을 점검한 뒤 루프백 대시보드를 엽니다.

```sh
cd /absolute/my-project
todo-flow init --repo . --base main --provider auto \
  --language ko \
  --verify '["python3","-m","unittest","discover","-v"]'

# Claude Code(.claude/skills)와 Codex · Gemini agy(.agents/skills)에 설치
todo-flow install-skills --agent all
todo-flow doctor
todo-flow serve --port 8765
```

다른 언어에는 `--language en`, `--language ja`, `--language zh-CN`을, 기본 코딩 에이전트에는 `--provider auto|claude|codex|agy`를, 기본 완료 경계에는 `--endpoint review|land|done`(기본값: `done`)을 지정합니다. GitHub PR 연동에는 `init`에 `--github OWNER/REPOSITORY`를 추가합니다.

대시보드 서버를 실행해 둔 채 **http://127.0.0.1:8765**를 열고 아래 스킬 예시를 따라 진행하세요. [상세 설치·복구 안내](AGENT_INSTALL.ko.md)를 참고하세요.

</details>

<a id="use-skills"></a>

### 첫 TODO에서 결과까지

설치 후 코딩 에이전트에서 **대상 프로젝트**를 열고 아래 예시를 **에이전트 대화 입력창**에 입력하세요. [Codex](https://developers.openai.com/plugins/build/skills)는 `$스킬이름`, [Claude Code](https://code.claude.com/docs/en/skills)는 `/스킬이름`으로 호출하며, **Gemini Antigravity(`agy`)**는 `.agents/skills/`의 스킬을 자동 인식합니다.

| 목적 | Codex | Claude Code | Gemini (`agy`) |
|---|---|---|---|
| 요구 조사와 계획 등록. 실행은 하지 않음 | `$todo 요구사항` | `/todo 요구사항` | `todo 스킬로 요구사항 등록` |
| 선택할 트랙과 병렬 웨이브 추천. 읽기 전용 | `$track-picks` | `/track-picks` | `track-picks 실행` |
| 직접 선정한 트랙 ID 실행 | `$trackrun TRACK_ID` | `/trackrun TRACK_ID` | `trackrun TRACK_ID 실행` |
| 조건부 관찰 항목 재검토 | `$watchlist` | `/watchlist` | `watchlist 재검토` |

1. **등록:** `todo` 스킬로 요구사항을 조사하고 트랙 ID와 검토 가능한 HTML 계획을 등록합니다([계획 예시](examples/retry-backoff.html)).
2. **검토·선정:** **http://127.0.0.1:8765** 대시보드나 `todo-flow picks` / `track-picks`로 착수 가능 트랙, 대기 결정, 차단 항목과 충돌 없는 병렬 웨이브를 확인합니다.
3. **실행:** 에이전트 대화창이나 **대상 프로젝트 터미널**에서 선정한 트랙 ID를 실행합니다.

```sh
trackrun TRACK_ID_1 TRACK_ID_2 --provider auto
```

단건 스킬 세션과 비-LLM 병렬 드라이버 모두 하나의 결정론적 평가기(`todo-flow next --track ID`)를 공유합니다.

```text
prepare-worktree → implement → verify → [open-pr] → review ↔ fix-loop → land → triage → sync-local → cleanup → complete → done
```

스킬이 보이지 않으면 `.agents/skills`(Codex · Gemini `agy`) 또는 `.claude/skills`(Claude Code)에 설치됐는지 확인한 뒤 세션을 다시 여세요. 별칭(`--alias`)으로 설치했다면 그 이름을 사용합니다(예: `$flow-todo` / `/flow-todo`).

`--endpoint review`는 독립 exact-HEAD 리뷰 후 멈추고, `--endpoint land`는 합입·트리아지 후 멈추며, 기본값 `--endpoint done`은 로컬 `base` fast-forward 동기화(`git pull --ff-only`)와 소유 워크트리 제거(Git + Orca 부재 확인)까지 완료합니다.

## 개발 활동, 최대 33배.

![TODO에서 결과까지 — 일평균 커밋 활동 33배](assets/metrics/workflow-impact.png)

**등록하고, 고르고, 실행하세요.** 사람은 방향을 정하고, 교체 가능한 에이전트는 조사·구현·검증·독립 리뷰와 승인된 합입·트리아지·로컬 동기화·정리를 이어갑니다.

<sub>익명 선행 운영 사례에서 2026년 1월 대비 9월 일평균 커밋은 9.3 → 316.3건입니다. 9월은 1~23일 관측이며, 커밋 활동 기준입니다. 노동 생산성 배수나 현재 패키지의 벤치마크를 뜻하지 않습니다.</sub>

<details>
<summary>1~9월 성장 기록과 측정 근거</summary>

![1~9월 일평균 활동 추이](assets/metrics/workflow-growth.png)

6월 대비 9월 보정 소스 변화량/일은 **4.52배**, 7월 대비 완료 전환/일은 **2.30배**입니다. 지표마다 나타내는 결과가 다릅니다. 1월 대비 소스 변화량은 1.09배이며, 9월 완료 전환은 8월보다 낮았습니다.

![소스 추가·삭제와 제외량](assets/metrics/source-changes.png)

[측정 방법과 월별 수치](assets/metrics/README.md) · [JSON](assets/metrics/measurements.json) · [CSV](assets/metrics/monthly.csv). 조건을 통제한 인과 실험이 아닌 선행 운영 기록입니다. 식별 가능한 원자료는 공개하지 않습니다.

</details>

## 워크플로우 사이클

![todo 등록 → trackpicks 후보 추천과 사용자 선정 → trackrun 실행 → watchlist 조건부 관찰 재평가 → 후속 TODO 등록으로 이어지는 사이클](assets/workflow/cycle-ko.svg)

**`todo` → `track-picks` → `trackrun` → `watchlist` → `todo`.** 검토 가능한 계획을 등록하고, 실행할 트랙을 고르고, 병렬 워크트리에서 해당 트랙 ID를 실행한 뒤, 코드베이스 변화에 따라 조건부 관찰을 재평가합니다.

- **읽기 전용 선정:** `todo-flow picks` / `track-picks`와 대시보드는 스스로 워커를 실행하지 않습니다. 대시보드에서 계획을 검토하고 웨이브를 필터링하며, 선택한 ID의 정확한 `trackrun` 명령을 복사하고 열린 결정에 답변할 수 있습니다.
- **완료 경계 선택:** `trackrun`은 기본적으로 `--endpoint done`(또는 `init`에서 지정한 `endpoint`)까지 진행합니다. 독립 리뷰 후 멈추려면 `--endpoint review`, 합입과 원자적 트리아지 후 멈추려면 `--endpoint land`를 전달하세요.
- **명시적인 사람 제어:** 언제든 `todo-flow pause|resume|cancel TRACK_ID`로 트랙을 일시정지·재개·취소할 수 있습니다. 워커나 리뷰 라운드 상한이 질문을 올리면 `todo-flow answer DECISION_ID --text '...'` 또는 대시보드 실행 현황 탭에서 바로 답변하세요.
- **조건부 관찰:** 합입이 끝나면 리뷰 발견 사항과 겹치는 Watch를 함께 트리아지합니다. 별도 재평가가 필요할 때는 `watchlist`(`todo-flow watches` / `watch-add` / `watch-dispose`)를 사용하며, 실행이 필요한 항목은 기존 또는 새 TODO로 승격되어 사용자의 선정을 기다립니다.

<a id="see-it-in-action"></a>

## 작동 화면

**이 저장소 자체에도 TODO Flow를 적용하고 있습니다.** [실제 설정·대시보드 화면·재현 방법](examples/self-hosting/README.md)을 참고하세요.

![실제 대시보드의 TODO 선정·실행 현황·문서·완료 검색](assets/demo/dashboard-tour.gif)

*실제 대시보드에 명시적으로 표시된 합성 데이터를 넣어 촬영한 UI 데모입니다. 실제 모델 실행 영상은 아닙니다.*

[한국어 화면](assets/demo/dashboard-ko.png) · [영어 화면](assets/demo/dashboard-en.png) · [데모 재현](DEMO.ko.md) · [계획 미리보기](assets/demo/track-example.png) · [트랙 HTML 예제](examples/retry-backoff.html) · [실제 이슈 → 병합된 PR](DEMO.ko.md#이전-공개-인수-테스트-살펴보기)

데모에서는 연속 TODO 목록, `trackrun`용 웨이브 선정, 현재 워커와 결정 대기, 풍부한 HTML 트랙 계획, 검증·리뷰 근거, 별도의 완료 아카이브를 확인할 수 있습니다. 전체 실행 흐름은 [두 트랙 실행 안내](DEMO.ko.md#전체-워크플로-실행)를 따라가세요.

## 세션이 끝나도 이어지는 작업 구조

| 필요한 것 | TODO Flow 2.0이 제공하는 구조 |
|---|---|
| 여러 작업을 병렬로 진행 | 선정한 트랙을 독립 Orca 또는 Git 워크트리에서 실행하며, 코딩 에이전트가 트랙 브랜치에서 직접 편집·테스트·커밋 |
| 역할별로 코딩 에이전트 혼합 | Claude Code(`claude`), Codex(`codex`), Gemini Antigravity(`agy`)를 함께 사용 — 예: 한 모델로 구현하고 다른 모델로 독립 리뷰 |
| 중단 후 깔끔한 복구 | 계획·영수증·리뷰 판정·트리아지·결정이 원자적 JSON / HTML / Markdown 파일에 저장되며, `todo-flow next --track ID`가 관측된 상태에서 정확히 이어감 |
| 구현 전에 계획 검토 | HTML 트랙 문서가 다이어그램·이미지·스크립트·인터랙티브 시뮬레이션을 보존하며 Markdown도 자동으로 HTML 렌더링 |
| 검증 가능한 근거로 전달 | exact-HEAD 검증 영수증, 새 읽기 전용 세션의 독립 리뷰, 충돌 보호가 포함된 단일 작성자 합입, 원자적 트리아지, 로컬 동기화, 검증된 워크트리 정리 |

## 설정과 워크플로우

### 다른 워크플로우와 공존 설치

이름 충돌이 없으면 번들된 9개 V2 스킬(`todo`, `track-picks`, `trackrun`, `track-run`, `track-work`, `track-review`, `track-land`, `track-triage`, `watchlist`)이 정식 이름을 그대로 유지합니다. `install-skills --agent all`은 `.claude/skills`(Claude Code)와 `.agents/skills`(Codex · Gemini `agy`)에 설치합니다.

다른 워크플로우가 이미 점유한 진입점에만 `--alias ROLE=NAME`을 지정하세요.

```sh
FLOW_STATE=/absolute/my-project/todo-flow-state
FLOW_SKILLS=/absolute/my-project/.claude/skills
todo-flow --state "$FLOW_STATE" install-skills --target "$FLOW_SKILLS" \
  --alias todo=flow-todo --alias track-picks=flow-track-picks \
  --alias track-run=flow-track-run --alias watchlist=flow-watchlist
```

다른 도구가 `todo/`를 소유하고 있다면 `init` 전에 별도의 `--state` 경로를 지정하세요. 지정한 별칭이 이미 점유되어 있으면 기존 파일이나 링크를 덮어쓰지 않고 전체 설치를 중단합니다. 이후 스킬 업데이트는 저장된 매핑을 자동으로 재사용합니다.

```sh
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS" --dry-run
# 계획을 검토하고 충돌을 해결한 뒤 적용합니다:
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS"
```

배포본이 바뀌지 않은 파일의 로컬 수정은 보존되며, 3-way 충돌이 발생하면 파일을 변경하기 전에 중단합니다. `--rollback BACKUP_ID`로 이전 스냅샷을 복원할 수 있습니다. [공존 설치·복구·롤백 안내](AGENT_INSTALL.ko.md#coexist-with-occupied-skill-names)를 참고하세요.

### 코딩 에이전트 혼합과 역할별 라우팅

실행 시 `--provider auto|claude|codex|agy|command`와 선택 옵션 `--model`, `--effort`, `--mode`(예: `agy --mode accept-edits`), `--command-template`(`"{prompt}"`를 포함한 JSON argv 배열)으로 프로바이더를 지정합니다.

트랙 문서에 선택적으로 `workerPlan`을 기록해 `work`와 `review` 역할마다 서로 다른 프로바이더·모델·추론 강도를 권장할 수도 있습니다(예: `agy` 구현 + `claude` 독립 리뷰). 실행 시 `trackrun`에 명시한 CLI 플래그가 항상 우선합니다. 자세한 형식은 [V2 워커 라우팅 가이드](skills/todo/worker-routing.md)를 참고하고, 언제든 `todo-flow doctor`로 설치된 에이전트 CLI 상태를 확인하세요.

### 워크트리 백엔드와 런처 모드

`--launcher auto|orca|git|headless`로 트랙 워크트리와 에이전트 세션 실행 방식을 제어합니다.

- **`auto`(기본값):** Orca가 실행 중이면 관리되는 Orca 워크트리와 보이는 대화형 에이전트 세션(`claude`, `codex`, `agy -i`)을 우선 사용하고, Orca를 쓸 수 없으면 구체적인 폴백 사유를 기록한 뒤 일반 `git worktree`로 실행합니다.
- **`orca`:** 관리되는 Orca 워크트리와 보이는 Orca 터미널을 명시적으로 요구합니다.
- **`git`:** Orca 없이 일반 `git worktree`를 사용합니다.
- **`headless`:** 트랙 워크트리 안에서 비대화형 프로바이더 CLI(`claude -p`, `codex exec`, `agy -p --mode auto --add-dir <state>`)를 실행합니다. 독립 워크트리에서 무인 헤드리스 구현 워커의 도구 권한을 자동 승인하려면 `--auto-approve`를 명시적으로 추가하세요. 독립 리뷰 세션은 항상 엄격한 읽기 전용(`claude`의 `--disallowedTools Edit Write`, `todo-flow record-review --stdin`으로 JSON 판정 제출)을 유지합니다.

실행 영수증과 정리 보장은 [워커 맥락과 터미널 런처](OPERATIONS.ko.md#worker-context-and-terminal-launchers)를 참고하세요.

### exact-HEAD 검증

`init --verify '[...]'`(반복 가능)로 기본 검증 명령을 설정하거나, 실행마다 `todo-flow verify TRACK_ID --cmd '[...]'`로 지정합니다.

- 검증은 깨끗한 워크트리 체크아웃을 요구하며, 종료 코드·명령 목록·로그·정확한 Git `HEAD` 및 트리 다이제스트를 영속 영수증에 기록합니다.
- 변경이 없는 후보에서는 `--force`를 주지 않는 한 일치하는 통과 영수증을 자동 재사용합니다.
- 문서 수정처럼 직접 검토만으로 충분한 변경에서는 불필요한 전체 테스트를 돌리거나 통과를 꾸미는 대신 `todo-flow verify TRACK_ID --skip-reason "Docs-only change reviewed directly"`로 생략 사유를 정직하게 기록합니다.

<a id="necessity-based-verification-for-this-repository"></a>

#### 이 저장소의 필요성 기반 검증

이 저장소 자체의 로컬 워크플로우에서는 `scripts/verify_selected.py --plans /absolute/path/plans.json`을 사용해 실행 전에 필요하다고 판단한 검사만 수행합니다. 코디네이터가 변경과 기존 근거를 직접 평가하며 파일 이름으로 자동 추정하지 않습니다. 계획 파일은 `version: 1`과 `git rev-parse HEAD^{tree}`를 키로 하는 `plans` 객체를 사용하며, `reason`과 비어 있지 않은 `checks` 배열을 포함합니다.

```json
{
  "name": "focused behavior check",
  "decision": "necessary",
  "reason": "The changed selector must not launch omitted commands",
  "evidence_gap": "Source inspection alone does not demonstrate the launch boundary",
  "argv": ["uv", "run", "--frozen", "python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_verify_selected.py"]
}
```

생략한 검사는 `decision: "unnecessary"` 또는 `"undetermined"`와 `name`, `reason`을 기록하며 실행하지 않습니다. 계획이 없거나 후보가 바뀌었거나 형식이 잘못되면 아무 검사도 실행하지 않으며, 판단 불명은 전체 테스트로 대체하지 않고 `inconclusive`로 보고합니다. 독립 리뷰가 이 선정과 생략 근거를 변경과 함께 검토합니다.

<a id="for-agents"></a>

## 에이전트 안내

**[AGENT_INSTALL.ko.md](AGENT_INSTALL.ko.md)**를 읽고 요청된 설치와 첫 실행 범위를 수행하세요. 기존 설정과 승인을 재사용하세요. **기본 언어가 지정되지 않았다면 물어보고, `init --language en|ko|ja|zh-CN`으로 저장한 뒤 새 문서와 보고에 사용하세요.** 영어 README만 보고 언어를 추정하지 마세요.

완료 조건은 선정된 결과 또는 해당 변경의 영향을 받는 기존 불변 조건에 근거해야 합니다. 선택적 기능과 무관한 결함은 분리하고, 기록된 사용자 절충을 작업과 리뷰에 반영합니다. 개선점을 발견했다는 이유만으로 현재 트랙에 추가하지 않습니다.

[에이전트 설치 안내](AGENT_INSTALL.ko.md)는 프로젝트 조사, 인증, 언어 선택, 스킬 설치, 문서 검토, 실행과 근거 기반 인계를 다룹니다. [스킬](skills/)에는 작업별 지침이 있습니다.

## 구조와 지원 범위

```text
사용자 선정 (picks / 대시보드)
        │
        ▼
   trackrun  ── 공유 결정론적 평가기 (todo-flow next --track ID)
        │
        ├── 직접 실행 코딩 에이전트 (claude / codex / agy)
        │     독립 Orca 또는 Git 워크트리에서 작업
        │
        ├── 영속 프로젝트 파일 (todo/: 계획·영수증·리뷰·트리아지)
        │
        └── verify → [open-pr] → 독립 리뷰 ↔ fix-loop
                → land → 원자적 트리아지 → sync-local → cleanup → done

루프백 대시보드는 전 과정에서 같은 파일을 읽습니다.
```

설치된 CLI 하나로 여러 프로젝트를 다룹니다. 각 프로젝트는 고유한 `todo/`(또는 `--state`) 디렉터리, 워크트리, 설치된 스킬, 루프백 대시보드를 소유합니다. 공용 서버, DB 데몬, 상주 감독 LLM은 필요하지 않습니다.

| 구성 요소 | 지원 |
|---|---|
| 코딩 에이전트 | Claude Code(`claude`), Codex(`codex`), Gemini Antigravity(`agy`), 커스텀 `--provider command` |
| 워크트리·세션 | Orca 관리 워크트리 및 보이는 대화형 터미널(최우선), 일반 `git worktree` 및 헤드리스 폴백 어디서나 지원 |
| 반영(Delivery) | 로컬 Git 브랜치·병합, 선택적으로 `gh`를 통한 GitHub PR |
| 프로젝트 상태 | 순수 HTML / Markdown / JSON 파일(`state_format: 2`), 원자적 쓰기·POSIX 파일 잠금. SQLite·`ripgrep` 불필요 |
| 언어 | 영어·한국어·일본어·중국어 간체 프로젝트 설정, 대시보드 UI, 핵심 안내서 5종 |
| 환경 | macOS 및 Linux CI 검증. 현재 POSIX 파일 잠금 구현은 Windows 미지원 |

## 업데이트

```sh
todo-flow --version
todo-flow --state /absolute/project/todo compatibility --target /absolute/project/.agents/skills
todo-flow diagnose-versions --wheel /absolute/todo_flow-X.Y.Z-py3-none-any.whl
```

`uv` tool로 설치했다면 `todo-flow upgrade --wheel /absolute/new-release.whl --dry-run`으로 엔진 업데이트를 계획하고, 대시보드와 드라이버를 중지한 상태에서 `--dry-run` 없이 적용합니다. 업데이터는 프로젝트 호환성을 검사하고 도구 환경을 백업하며 설치·검증 실패 시 자동으로 롤백합니다.

이어서 프로젝트마다 `todo-flow --state STATE update-skills --target PATH --dry-run`으로 스킬 변경을 확인하고 `--dry-run` 없이 적용하세요. 로컬 수정과 별칭·상태 바인딩을 보존하며 충돌 시 파일 변경 전에 중단합니다.

릴리스 출처 증명 확인(`gh attestation verify`), 중단된 업데이트 복구, 롤백 명령은 [업데이트·롤백·복구 안내](UPDATES.ko.md)를 참고하세요. (`0.1.x`에서 `2.0.0`으로 전환할 때는 새 `state_format: 2` 디렉터리를 초기화해야 합니다. [`0.1.x`에서 `2.0.0`으로 마이그레이션](#migrating-from-01x-to-200)을 참고하세요.)

## 자주 묻는 질문

**코딩 에이전트를 대체하나요?** 아닙니다. 인증된 `claude`, `codex`, `agy` CLI(또는 커스텀 명령)로 선정한 트랙을 조율합니다. 기존 모델, 구독, 프로젝트 설정을 그대로 사용합니다.

**데이터는 어디 있나요? 공용 DB가 있나요?** 각 프로젝트가 순수 HTML, Markdown, JSON 파일이 담긴 `todo/`(또는 `--state`) 디렉터리를 소유합니다. 공용 서버, SQLite DB, 별도 검색 데몬이 필요하지 않습니다.

**세션이나 드라이버가 멈추면요?** `trackrun TRACK_ID`를 다시 실행하거나 `todo-flow next --track TRACK_ID`를 확인하세요. `next`가 영속 파일과 Git 상태에서 다음 단계를 순수하게 계산하므로 작업을 중복하거나 잘못된 완료로 보고하지 않고 깔끔하게 이어갑니다.

**자동으로 병합하나요?** v2는 기본적으로 `--endpoint done`을 목표로 하여 exact-HEAD 검증과 독립 리뷰 후 합입하고 원자적 트리아지, 로컬 `git pull --ff-only` 동기화, 검증된 워크트리 정리까지 수행합니다. 독립 리뷰에서 멈추고 싶다면 `--endpoint review`(또는 `init --endpoint review`)를 지정하세요. GitHub 브랜치 보호 규칙은 그대로 적용됩니다.

**트랙을 몇 개까지 병렬로 돌릴 수 있나요?** 함께 실행할 트랙 ID를 원하는 만큼 `trackrun`에 전달하면 됩니다. 기본적으로 고정 개수 제한 없이 선택한 모든 트랙을 동시에 병렬 실행하며, 동시 실행 상한이 필요할 때만 선택적으로 `--jobs N`을 지정합니다. 실행 전에 `todo-flow picks`로 충돌 없는 병렬 웨이브를 미리 확인할 수 있습니다.

**비용은요?** TODO Flow는 MIT 라이선스입니다. 모델 사용량과 GitHub 동작은 기존 프로바이더 계정과 요금 정책을 따릅니다. 여러 트랙을 병렬 실행하면 모델 사용량이 늘어날 수 있습니다.

**프로젝트 설정을 바꾸지 않고 대시보드 언어만 바꿀 수 있나요?** 네. 대시보드 언어 전환은 이 브라우저에서 해당 프로젝트의 표시 선호만 저장하며, 작성된 트랙 문서를 번역하거나 에이전트 기본 언어를 바꾸지 않습니다.

**Orca나 Jev가 필수인가요?** 둘 다 필수가 아닙니다. Orca는 실행 중일 때 보이는 관리 워크트리 터미널로 자동 우선 사용되며 없어도 일반 `git worktree`로 어디서나 동작합니다. Jev는 `todo`·`watchlist` 스킬의 선택적 권장 도구일 뿐 의존성이 아닙니다.

<a id="current-scope"></a>

## 현재 범위

최신 릴리스: **[v2.0.1](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1)** (`2.0.x` 전체 변경 내역과 과거 `0.0.1`–`0.1.2` 기록은 [CHANGELOG.md](CHANGELOG.md) 참고).

- **엔드투엔드 검증 완료:** 실제 Gemini `agy` + Claude Code 혼합 병렬 트랙(실제 병합 충돌 복구, 교차 프로바이더 독립 리뷰, 원자적 트리아지, 검증된 정리, 실제 Chromium 대시보드 QA 포함)과 단위·로컬 Git 통합·대시보드 i18n·번역 검사·격리된 `uv tool` 업그레이드/롤백 스모크 테스트를 모두 검증했습니다.
- **상태당 단일 저장소:** 상태 디렉터리 하나당 Git 저장소 하나를 다룹니다. Forgejo, 서브모듈, 복수 저장소 결합 합입은 아직 구현하지 않았습니다.
- **직접 워크트리 실행 및 읽기 전용 리뷰:** 구현 워커는 독립 트랙 워크트리 안에서 전체 Git·파일 작업을 직접 수행하고, 독립 리뷰 세션은 엄격한 읽기 전용을 유지합니다.
- **유한 리뷰 루프:** 반복된 리뷰 실패는 `max_review_rounds`(기본 `3`)에서 멈추고 무한 루프 대신 명시적인 사람 결정 대기(`awaiting-decision`)로 에스컬레이션합니다.
- **검증된 자동 정리:** 완료된 트랙은 문서·영수증·로그·Git 이력을 보존하면서 소유 워크트리를 자동 제거하고 Git과 Orca 모두에서 부재를 확인합니다. 미병합 사용자 변경이 있는 리소스는 사유를 기록하고 보존합니다. [정리와 복구](OPERATIONS.ko.md#cleanup-migration-and-hooks)를 참고하세요.
- **플랫폼과 상태 형식:** macOS와 Linux(POSIX 잠금)에서 검증되었으며 분산 파일시스템과 Windows는 검증하지 않았습니다. 기존 `0.1.x`(`state_format: 1`) 디렉터리는 제자리 업그레이드 대신 조용한 덮어쓰기로부터 명시적으로 보호됩니다.

## 문서와 기여

[업데이트·롤백](UPDATES.ko.md) · [운영·복구](OPERATIONS.ko.md) · [데모·인수 테스트](DEMO.ko.md) · [기여](CONTRIBUTING.md) · [변경 기록](CHANGELOG.md) · [에이전트 저장소 규칙](AGENTS.md) · [CI 설정](.github/workflows/ci.yml)

버그 제보나 개선 제안은 저장소 Issues로 등록해 주세요. 공개 가능한 최소 재현을 함께 적어 주세요. 기여 절차와 로컬 검증 명령은 [CONTRIBUTING.md](CONTRIBUTING.md)에 있습니다. `docs/`의 로컬 설계 노트는 Git에서 무시되며 사용이나 빌드에 필요하지 않습니다.

확정된 피드백 재사용 규칙은 [확정된 피드백 재사용](AGENTS.md#reusing-confirmed-feedback)을 참고하세요. 출처·적용 범위·공개 가능한 반례·검사 방법을 기존 규칙 옆에 남깁니다. 구현자의 제안은 사용자 승인이 아니며, 규칙을 기록하는 것만으로 미충족 조건이나 발견 사항의 처리를 대체할 수 없습니다.

**[MIT 라이선스](LICENSE)** · Copyright © 2026 TODO Flow contributors.
