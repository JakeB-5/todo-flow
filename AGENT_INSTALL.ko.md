# TODO Flow — 에이전트 설치와 첫 실행

[English](AGENT_INSTALL.md) · [한국어](AGENT_INSTALL.ko.md) · [日本語](AGENT_INSTALL.ja.md) · [简体中文](AGENT_INSTALL.zh-CN.md)

[README](README.ko.md) · [운영](OPERATIONS.ko.md) · [업데이트](UPDATES.ko.md) · [데모](DEMO.ko.md)

<!-- translation-source: AGENT_INSTALL.md; source-sha256: 258cc8a94ca48c3413ed428f54c8eb04e355a0016b7b51bf501f91fa6525a18c; status: translated -->

사용자가 요청한 범위를 따르세요. 기존 설치, 설정과 권한을 재사용하세요. 이 문서 자체는 작업 실행이나 변경 사항의 랜딩을 허가하지 않습니다. 승인된 되돌릴 수 있는 준비를 완료하고, 빠진 결정이나 사용자가 직접 해야 하는 인증만 요청하세요.

## 1. 대상과 언어 확인

TODO Flow 체크아웃과 사용자의 대상 프로젝트를 구분하세요. 대상의 `AGENTS.md`, 개발 지침, 검증 명령, Git 원격, 기준 브랜치, 기존 스킬과 상태 설정을 읽으세요.

**주 언어는 사용자가 선택합니다. 영어(`en`), 한국어(`ko`), 일본어(`ja`), 중국어 간체(`zh-CN`)를 지원합니다.** 기존 프로젝트 언어나 이번 요청의 명시적인 선호를 재사용하세요. 없다면 사용할 언어를 사용자에게 물으세요. 답을 기다리는 동안 독립적인 환경 조사는 계속하되, 이 README의 언어만 보고 조용히 결정하지 마세요. 스킬 지침은 영어로 유지됩니다. 보고, 질문과 새 문서는 명시적으로 달리 요청하지 않는 한 선택한 언어를 사용합니다.

```sh
FLOW_SOURCE='/absolute/todo-flow'
FLOW_PROJECT='/absolute/my-project'
FLOW_STATE="$FLOW_PROJECT/todo"
FLOW_SKILLS="$FLOW_PROJECT/.agents/skills"

git -C "$FLOW_PROJECT" rev-parse --show-toplevel
git -C "$FLOW_PROJECT" status --short
git -C "$FLOW_PROJECT" rev-parse --verify HEAD
```

Claude 세션은 `.claude/skills`를 사용하세요. 별도 셸 호출 사이에는 변수가 유지되지 않을 수 있으므로 다시 선언하거나 절대 경로를 사용하세요. `todo/`를 다른 도구가 사용한다면 덮어쓰지 말고 별도 상태 디렉터리를 선택하세요. 기존 변경 사항, Git 이력과 스킬 설치를 보존하세요.

## 2. 도구와 인증 준비

Python 3.11+, uv, Git과 인증된 코딩 에이전트 CLI(**Claude Code(`claude`)**, **Codex(`codex`)**, 또는 **Gemini Antigravity(`agy`)**)를 확인합니다. GitHub PR 연동에는 인증된 `gh`가 필요합니다. Orca CLI는 선택 사항입니다(실행 중이면 자동 우선 사용, 없으면 일반 `git worktree`로 어디서나 동작). `todo-flow doctor`로 환경을 점검합니다. 자격 증명은 문서·설정·출력에 남기지 마세요.

소스 또는 공개 릴리스 휠로 설치합니다:

```sh
cd "$FLOW_SOURCE"
uv sync --frozen
uv tool install .
export PATH="$(uv tool dir --bin):$PATH"
todo-flow --version
trackrun --version
todo-flow doctor
```

공식 저장소는 [https://github.com/JakeB-5/todo-flow](https://github.com/JakeB-5/todo-flow)이며 배포 파일과 체크섬은 [GitHub Releases](https://github.com/JakeB-5/todo-flow/releases)에 있습니다.

버전 `2.0.0`(V2)은 v1의 읽기 전용 JSON 파일 제안 호스트 엔진을 각 트랙의 독립 워크트리에서 직접 편집·검증·커밋하는 직접 실행 워커와 공유 결정론적 상태 머신(`todo-flow next`)으로 교체하고, Claude Code·Codex와 함께 **Gemini Antigravity(`agy`)**를 1급 지원합니다. 기존 `format: 1` 상태 디렉터리는 손대지 않고 감지해 보호하므로 v1에서 올라올 때는 새 V2 상태 디렉터리를 초기화하세요. [업데이트 안내](UPDATES.ko.md), [워커 실행](OPERATIONS.ko.md#worker-context-and-terminal-launchers), [랜딩·복구 동작](OPERATIONS.ko.md#review-landing-and-completion)을 참고하세요.

## 3. 프로젝트 설정

이미 초기화되어 있다면 `STATE/config.json`을 읽고 재사용합니다. 실행 중에는 `init`을 다시 돌리지 마세요.

새 프로젝트는 실제 저장소 값으로 초기화합니다:

| 설정 | 출처 |
|---|---|
| `--repo`, `--state` | 대상 Git 루트와 별도 V2 상태 디렉터리 |
| `--language en\|ko\|ja\|zh-CN` | 사용자가 선택한 기본 언어 |
| `--base`, 선택 `--github` | 기준 브랜치와 선택 GitHub `OWNER/REPO` |
| `--provider auto\|claude\|codex\|agy\|command` | 기본 코딩 에이전트 CLI |
| `--launcher auto\|orca\|git\|headless` | 워크트리·세션 백엔드 (`auto`는 Orca 우선, 없으면 `git worktree`) |
| `--verify` | exact-HEAD 검증용 JSON argv 배열(반복 가능) |
| `--endpoint review\|land\|done` | 목표 완료 경계 (기본값 `done`) |

Python 프로젝트 예시:

```sh
todo-flow --state "$FLOW_STATE" init \
  --repo "$FLOW_PROJECT" --base main --provider auto --language ko \
  --verify '["python3","-m","unittest","discover","-v"]'
```

## 4. 스킬 설치와 대시보드 열기

```sh
# Claude Code(.claude/skills) 및 Codex · Gemini agy(.agents/skills) 일괄 설치
todo-flow --state "$FLOW_STATE" install-skills --agent all
# 또는 특정 프로바이더만 지정:
todo-flow --state "$FLOW_STATE" install-skills --agent agy
todo-flow --state "$FLOW_STATE" serve --port 8765
```

설치기는 기존 디렉터리를 보존하고, `--alias ROLE=NAME` 없이는 비관리 동명 스킬을 덮어쓰지 않으며, 각 스킬의 `project.json`에 상태 경로와 언어를 기록합니다. 업데이트 시에는 `todo-flow update-skills --target PATH --dry-run`으로 먼저 충돌을 확인하세요. 백업과 롤백은 [UPDATES.ko.md](UPDATES.ko.md)를 참고하세요.

<a id="coexist-with-occupied-skill-names"></a>

### 이미 사용 중인 스킬 이름과 공존

충돌이 없으면 V2 기본 스킬 이름(`todo`, `track-picks`, `trackrun`, `track-run`, `watchlist`, `track-work`, `track-review`, `track-land`, `track-triage`)을 유지하고, 이미 점유된 이름에만 `--alias ROLE=NAME`을 지정합니다:

```sh
FLOW_SKILLS="$FLOW_PROJECT/.agents/skills"
FLOW_STATE="$FLOW_PROJECT/todo-flow-state"
todo-flow --state "$FLOW_STATE" install-skills --target "$FLOW_SKILLS" \
  --alias todo=flow-todo \
  --alias track-picks=flow-track-picks \
  --alias track-run=flow-track-run \
  --alias watchlist=flow-watchlist
```

## 5. 첫 실제 요구 등록

설정만 요청받았다면 대시보드 URL과 `todo [requirement]` 요청 예시를 제공하세요. 작업 중인 프로젝트에 임의의 샘플 트랙을 만들지 마세요. 첫 실행을 요청받았지만 요구가 없다면 원하는 변경을 물으세요.

설치된 todo 스킬을 읽으세요. 실제 요구를 조사하고 기존 트랙과 Watch를 검색한 뒤 설치된 템플릿으로 검토 가능한 HTML 문서를 정본 상태 밖에 작성하세요. 화면에 보이는 문서와 구조화된 설명에는 선택한 언어를 사용하고, `language`와 HTML `lang`은 `en`, `ko`, `ja` 또는 `zh-CN`으로 설정하세요. ID와 스키마 키는 유지하세요.

```sh
todo-flow --state "$FLOW_STATE" register /absolute/scratch/first-track.html
```

필요하면 `--assets`를 포함하세요. `http://127.0.0.1:PORT/documents/ID/REVISION/index.html`에는 실제 반환된 ID와 리비전을 사용하세요. 등록된 문서의 브라우저 렌더링과 대표적인 상호작용을 확인하고 링크를 제공하세요. 수행하지 않은 시각적 검증을 했다고 주장하지 마세요.

todo와 watchlist 스킬은 선택적인 Jev 지원을 권장합니다. 사용할 수 있는 도구로 요청된 작업을 시작하고 마치세요. Jev가 없어도 설정이 막히지 않습니다. 요청하지 않은 선행 조건으로 설치하거나 자격 증명을 요구하지 마세요.

## 6. 선택, 실행과 인계

track-picks로 현재 상태, 의존성과 실행 가능한 범위를 살펴보세요. 사용자가 이미 이 첫 요구의 선택과 실행을 요청했다면 해당 범위에서 진행하세요. 등록이나 추천만으로 실행이 승인되지는 않습니다.

trackrun을 읽고 실제 등록된 ID를 실행하세요.

```sh
trackrun --state "$FLOW_STATE" ACTUAL_TRACK_ID
```

`--jobs`는 선택 사항입니다. `--request-only`를 사용한다면 별도 드라이버가 실행 중인지 확인하세요. 요청을 저장한 것만으로 첫 실행이 완료된 것은 아닙니다.

`state.json`, `tasks`, `attempt-records`, `results`, `decisions`, `effects`를 확인하세요. GitHub에서는 실제 Issue/PR 상태와 영수증을 비교하세요. `review` 엔드포인트는 리뷰된 후보를 만듭니다. `land` 엔드포인트는 랜딩된 SHA, 현재 유효한 분류 완료 기록, 완료된 트랙과 Issue가 있는 경우 그 종료를 요구합니다.

중단되었다면 증거를 확인하고 같은 상태에서 재개하세요. 다시 초기화하지 마세요. 실제 사용자 답변을 `answer`로 기록한 뒤 필요하면 드라이버를 실행하세요. 기술적 오류를 가상의 사용자 결정으로 만들지 마세요. 실패를 보존하고 개입을 거친 복구와 문제없이 진행된 실행을 구분하세요. 새로운 후속 TODO는 선택을 기다립니다.

선택한 언어로 **설치 및 상태 경로, 언어, 대시보드/문서 링크, 실제 결과와 Issue/PR 링크, 남은 결정과 다음 명령**을 인계하세요. 실행 중인 채로 남겨 둔 터미널/프로세스를 명시하세요.

## 기존 설치 업데이트

[UPDATES.ko.md](UPDATES.ko.md)를 읽으세요. 먼저 설치된 버전과 프로젝트 호환성을 확인하세요. 현재 주 언어, 상태 연결, 사용자 수정과 기존 실행 권한을 보존하세요. 업데이트만으로 새 트랙이나 랜딩이 승인되지는 않습니다.

uv tool 설치에서는 신뢰하는 릴리스를 명시적으로 선택하고 보호 장치가 있는 `upgrade --wheel` 경로를 사용하세요. 교체 전에 사용자/드라이버가 진행 중인 작업을 마치거나 일시 중지하게 하고 대시보드를 중지하세요. 패키지 관리자로 직접 교체하여 유지관리 충돌을 우회하지 마세요. 출력된 복구 명령과 반환된 백업 ID를 보관하세요. 설치된 프로젝트 스킬은 먼저 dry run으로 확인한 뒤 업데이트하세요. 충돌은 조정해야 하며 디렉터리 삭제나 강제 교체로 해결하지 마세요. 새 엔진, 스킬과 기존 문서를 검증한 뒤 사용자 요청에 포함된 프로세스만 다시 시작하세요.

네트워크를 통한 자동 버전 검색은 현재 제공하지 않습니다. 소스 체크아웃은 실행 중인 작업이 없을 때 기존 업데이트/설치 절차를 사용한 뒤 같은 호환성 및 스킬 검사를 수행해야 합니다. 업데이트 중단 후 CLI가 사라졌다면 교체된 환경 밖에 저장된 기본 Python 복구 실행기를 사용하세요.
