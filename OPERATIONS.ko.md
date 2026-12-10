# TODO Flow 운영

[English](OPERATIONS.md) · [한국어](OPERATIONS.ko.md) · [日本語](OPERATIONS.ja.md) · [简体中文](OPERATIONS.zh-CN.md)

[시작하기](README.ko.md#quick-start) · [에이전트 설치](AGENT_INSTALL.ko.md) · [업데이트](UPDATES.ko.md) · [데모](DEMO.ko.md)

<!-- translation-source: OPERATIONS.md; source-sha256: 65d370e83e1c3697060c527341004cafc6c87ac88bc26ec8cb4c9ea41357a2d1; status: translated -->

<a id="project-state-and-language"></a>

## V2 직접 실행 모델 및 Gemini (`agy`) 지원

TODO Flow V2에서는 코딩 에이전트(`claude`, `codex`, Gemini Antigravity `agy`)가 **각 트랙의 독립 워크트리 안에서 직접 코드를 편집하고, 집중 테스트를 돌리고, 트랙 브랜치에 커밋**합니다(읽기 전용 JSON 파일 제안 계약 폐기). 대화형 세션과 비-LLM 병렬 드라이버 모두 하나의 결정론적 상태 판정기(`todo-flow next`)를 공유합니다:

```sh
todo-flow next --track TRACK_ID
todo-flow verify TRACK_ID [--cmd '["..."]' | --skip-reason "..."]
todo-flow record-review TRACK_ID --file review.json
todo-flow land TRACK_ID
todo-flow triage TRACK_ID --file triage.json
todo-flow sync-local TRACK_ID
todo-flow cleanup TRACK_ID
todo-flow complete TRACK_ID
```

**Gemini Antigravity (`agy`)**는 스킬을 `.agents/skills`에 설치하며, Orca 세션에서는 `agy -i` (`--model`, `--effort`, `--mode`)로 대화형 실행하고, Orca가 없거나 `--launcher headless` 지정 시에는 명시적 폴백 사유와 함께 `agy -p`를 사용합니다.

## 프로젝트 상태와 언어

엔진은 한 번 설치합니다. 각 대상 저장소는 별도로 초기화하며, 자체 상태·스킬 설치·워크트리·대시보드/드라이버 프로세스를 사용합니다. 여러 프로젝트를 동시에 열 때는 대시보드 포트를 다르게 지정하세요.

```sh
# 대상 저장소에서 실행하며, 기본 상태 경로는 ./todo입니다.
trackrun TRACK_ID_1 TRACK_ID_2
todo-flow serve --port 8765

# 작업 디렉터리와 관계없이 상태 경로를 명시합니다.
trackrun --state /absolute/project/todo TRACK_ID_1
```

`init --language en|ko|ja|zh-CN`은 주 언어를 `config/1.json`에 저장합니다. 대화형 설정에서 플래그를 생략하면 언어를 묻고, 무인 설정은 영어를 기본값으로 사용합니다. 에이전트가 설치를 돕는 경우 선호나 기존 설정이 없으면 사용자에게 묻습니다. 이 필드가 없는 이전 설정은 영어를 기본값으로 사용합니다.

스킬 지침은 영어로 작성되며, 새 문서와 사용자에게 보여 주는 설명에는 주 언어를 사용합니다. 설치된 `project.json`은 해당 프로젝트의 상태 경로와 언어를 식별합니다. 내장 워커 어댑터도 같은 언어 지침을 받으며, 사용자 정의 어댑터는 입력의 `language`와 `output_language_instruction`을 받습니다. 스키마 키, ID, 명령, 코드 관례와 원문 인용은 바꾸지 않습니다.

대시보드 언어 전환은 프로젝트별 키로 브라우저 로컬 선호를 저장합니다. 선택, 검색, 결정 답변 초안과 현재 화면을 보존합니다. 프로젝트 설정을 다시 쓰거나 작성된 문서·로그·과거 결과를 번역하지 않습니다. 기존 실행 설정은 불변이므로 실행 중에 편집하지 마세요.

<a id="documents-and-files"></a>

## 문서와 파일

[HTML 시작 템플릿](templates/track.html) · [Markdown 시작 템플릿](templates/track.md) · [JSON 시작 템플릿](templates/track.json)

```sh
todo-flow --state STATE register /absolute/scratch/track.html \
  --assets /absolute/scratch/track-assets

# 현재 리비전을 읽은 뒤 문서를 개정합니다.
todo-flow --state STATE register /absolute/scratch/revised.html --expected-revision 2
```

HTML은 전체 본문과 SVG, 이미지, CSS, JavaScript, Three.js 리소스를 보존합니다. Markdown은 전체 원문을 보존하고 HTML로 렌더링합니다. `assets/...` 경로를 사용하세요. 각 리비전은 자체 리소스 스냅샷을 저장합니다. HTML 실행 계약은 ID가 `todo-flow-track`인 `application/json` 블록입니다.

계약의 `language`와 HTML의 `lang`을 선택한 작성 언어로 지정하세요. JSON 등록 시 언어를 생략하면 프로젝트 언어를 기본값으로 사용합니다. Markdown 렌더링은 메타데이터의 언어를 사용하며 기본값은 영어입니다. 작성된 HTML은 다시 쓰지 않고 그대로 제공합니다. 필수 goal/scope/evidence/condition 필드는 화면에 보이는 문서와 일치해야 합니다.

```text
todo/
  config/1.json                    프로젝트 실행 계약과 언어
  tracks/<id>/track.html            사람이 검토할 수 있는 문서
  tracks/<id>/source.md             제공된 경우 원본 Markdown
  tracks/<id>/assets/               현재 문서 리소스
  tracks/<id>/state.json            상태, 요청과 실행 참조
  tracks/<id>/revisions/            과거 문서와 리소스
  tasks/ · attempt-records/         작업과 워커 시도
  results/ · decisions/ · events/   결과, 질문과 이벤트 이력
  effects/                         외부 작업 의도와 확인 영수증
  findings/ · triages/ · watches/   발견 사항과 처리 내역
  attempts/                        원시 워커 입력, 출력과 진단
  .cache/query.sqlite              삭제해도 되는 조회 캐시
```

파일시스템이 기준 데이터입니다. `rg`를 사용하면 되며 SQL은 필요하지 않습니다. 캐시를 삭제해도 기준 작업 데이터는 삭제되지 않습니다. 리비전을 우회하거나 오래된 근거를 재사용하기 위해 등록된 문서를 직접 덮어쓰지 마세요.

대시보드는 `/documents/ID/REVISION/index.html`을 엽니다. 로컬 JavaScript 모듈과 시뮬레이션에는 `file://` 대신 HTTP를 사용하세요. 문서는 대시보드와 별도의 샌드박스에서 실행됩니다. 시각적 검토를 했다고 보고하기 전에 실제 렌더링과 상호작용을 확인하세요.

<a id="selection-execution-and-concurrency"></a>

## 선택, 실행과 동시성

- todo 스킬/CLI로 등록하고 개정합니다. 대시보드에는 문서 작성 기능이 없습니다.
- 대시보드나 track-picks로 선택합니다. 대시보드는 `trackrun` 명령을 복사하며 실행 요청을 보내지 않습니다.
- trackrun으로 구체적인 ID를 실행합니다. 트랙마다 별도의 워크트리를 사용합니다. 워커는 지속적으로 저장된 맥락을 읽고 범위가 제한된 유용한 다음 작업을 선택합니다.
- 활성 TODO는 페이지 버튼 없는 연속 목록을 사용합니다. 완료된 트랙은 점진적으로 불러오는 별도의 검색 가능한 보관 목록에 있습니다.

`--jobs N`은 한 드라이버의 동시 작업 수를 제한하며 기본값은 2입니다. 선택한 트랙 수를 제한하지 않습니다. `--max-tasks N`은 한 실행에서 할당할 작업 수를 제한하며 기본값은 100입니다. 한도에 도달해도 대기 중인 작업은 파일에 남습니다. 터미널 수에는 별도의 제한이 없습니다. 이전의 `terminal_concurrency`, `terminal_idle_limit`과 용량 원장은 더 이상 실행 허용 여부에 관여하지 않습니다. 정리는 현재 실행만 검사하므로 오래되었거나 확인되지 않은 UI 탭이 다른 워커를 막지 않습니다.

```sh
# 선택 사항: 이미 실행 중인 드라이버에 제출합니다.
trackrun --state STATE TRACK_ID --request-only

# 선택 사항: 새 작업을 기다립니다. 작업 할당 한도는 계속 적용됩니다.
todo-flow --state STATE run --daemon
```

여러 드라이버가 전역 동시성 한도를 공유하지는 않습니다. 드라이버가 종료되거나 claim이 만료된 것은 완료가 아닙니다. 현재 활동을 판단하기 전에 소유자, lease, 시도와 결과를 검토하세요.

<a id="worker-context-and-terminal-launchers-unreleased"></a>
<a id="worker-context-and-terminal-launchers"></a>

## 워커 맥락과 터미널 런처

이 절은 `0.0.2`를 설명합니다. 공개된 `0.0.1` wheel은 스냅샷 워커를 유지합니다. 이제 워커는 할당된 구현/리뷰 체크아웃에서 시작하며, triage는 가져온 기준 커밋의 정확한 체크아웃에서 시작합니다. 입력에는 작업, workspace, head, 언어, 탐색 힌트, 쓰기 경계와 `paths` 맵이 들어 있습니다. 목표/조건, 풍부한 트랙 문서, 전체 diff, 검증, 결정, 이전 결과와 triage 근거는 경로로 읽습니다. 프로젝트 소스를 모아 stdin에 넣지 않으며, 소스 전체에 대한 150 KB 제한도 없습니다. 선택해서 읽는 내용에는 모델의 맥락 한도가 여전히 적용됩니다.

Codex는 `rg`를 포함한 읽기 전용 셸 도구를 사용하고, Claude는 Read, Glob, Grep을 제공합니다. `context_patterns` / `--context`는 탐색 힌트이며 읽기 접근 제어가 아닙니다. 프로젝트에 적합한 접근 권한으로 실행하세요. 워커는 JSON 제안을 반환합니다. 승인된 쓰기 적용, 검증 실행, 커밋과 원격 작업 처리는 여전히 엔진이 담당합니다. 지원되는 Orca 경로에서는 관리 워크트리에 연결된 화면 표시 세션을 사용합니다. 호환 명령 워커는 실시간 로그를 표시합니다. 두 경로 모두 호스트를 통해 제안을 반환하며, 터미널이 보인다고 해서 추가 쓰기나 프롬프트 전송이 허용되는 것은 아닙니다.

Claude의 Orca 경로는 실제 터미널, 새로운 `--session-id`, `--safe-mode`, `--restricted`와 Read/Glob/Grep 전용 도구로 CLI를 시작합니다. `-p`나 `--no-session-persistence`는 사용하지 않습니다. 기존 Claude 로그인을 재사용하며 자격 증명을 읽거나 복사하지 않습니다. 호스트는 활성 Claude 설정 디렉터리에서 해당 세션의 기록만 읽습니다. 정확한 최초 프롬프트, 세션·작업공간 식별자, 도구 결과와 턴 완료 기록이 일치해야 제안을 받아들입니다. `claude-session.json`과 복사된 `claude-transcript.jsonl`이 이 근거를 보존하며, `terminal-process.json`·`terminal-retirement.json`과는 별개입니다. 수집 후, 취소 시, 드라이버가 사라졌을 때 해당 프로세스 그룹을 종료합니다. 독립 리뷰는 공급자·모델이 같아도 별도의 새 세션을 사용합니다.

헤드리스는 명시적 재정의 또는 `launch.json`에 실행 전 사유가 기록된 fallback입니다. 관리 소유권이 없거나 Claude 격리 옵션을 지원하지 않는 경우는 호환 경로의 사유이며, 세션 시작 후의 오류는 해당하지 않습니다. 60초 동안 최초 프롬프트가 세션 기록에 나타나지 않으면 터미널의 신뢰·인증 요구를 확인할 수 있는 시작 진단을 남깁니다. 두 번째 실행은 하지 않습니다. 턴 수락 후에는 `worker_timeout` 외에 추가 실행 시간 제한이 없습니다. 알 수 없는 기록 형식, 후보 변경, 추가 프롬프트는 결과 채택을 중단합니다. 대화형 작업의 실행 의도를 보존하고 원래 attempt를 확인하세요. 재전송을 위해 그 기록을 삭제하지 마세요. 터미널 내용이나 사이드바 상태만으로 완료를 판단할 수 없습니다.

`init --launcher auto`가 기본값이며 `worker_launcher`가 없는 기존 설정에도 적용됩니다. 각 드라이버는 프로젝트 설정을 바꾸지 않고 이를 재정의할 수 있습니다.

```sh
trackrun TRACK_ID --launcher auto
trackrun TRACK_ID --launcher orca
todo-flow --state STATE run --launcher headless
```

`auto`는 먼저 프로젝트 저장소를 인식하는 실행 중인 Orca 런타임을 사용합니다. 해당 프로젝트 아래에 제목이 있는 터미널을 열고 할당된 체크아웃에서 워커를 시작합니다. 사용할 수 없으면 설정된 `terminal_command`, 기존 tmux 세션 안에서 호출된 경우 tmux, 마지막으로 headless 순서로 사용합니다. 명시적인 `orca`, `tmux`, `terminal` 모드는 해당 환경을 사용할 수 없으면 실패합니다. 원격 Orca PTY에는 해당 호스트의 드라이버가 필요하며 로컬 드라이버에서 실행하지 않습니다. 종료된 워커 터미널은 신원과 비활성 상태를 계속 확인할 수 있을 때 트랙 완료 후 닫으며, 로그는 시도 디렉터리에 남습니다. 완료된 실행 리소스를 점검용으로 열어 두려면 `--no-auto-cleanup`을 사용하세요.

다른 터미널 애플리케이션을 사용하려면 터미널을 연 뒤 반환하는 신뢰할 수 있는 런처의 argv 배열로 `terminal_command`를 설정하세요. `{command}`는 셸 인용 처리가 된 워커 브리지 명령이며, `{cwd}`와 `{title}`은 선택적 자리표시자입니다. 런처는 그 명령을 변경 없이 시작하고 10초 안에 반환해야 합니다. 인증은 터미널 환경에서 상속하며 자격 증명을 실행 기록에 복사하지 않습니다. 필요한 인증이 호출한 셸에만 있다면 headless를 사용하세요.

각 시도는 `launch.json`(백엔드와 Orca 터미널 핸들 또는 런처 영수증), `terminal-process.json`(실제 워커 PID와 종료 코드), `input.json`, `output.json`, `stderr.log`를 보존합니다. 터미널을 열었다고 워커의 시작이나 완료가 입증되지는 않습니다. 완료에는 기록된 종료와 유효한 결과가 필요합니다. 생성/시작 실패가 모호할 때 두 번째 headless 워커를 실행하지 않습니다. 해당 시도에는 지연된 시작을 취소하기 위한 기록이 남습니다. 시간 초과 시 워커 프로세스 그룹을 중지합니다. 재시도 전에 해당 시도를 검사하세요.

경로 기반 입력은 워커 프로토콜 **2**이며, 결과 제안은 기존 스키마를 유지합니다. 기존 내장 Claude/Codex 설정은 프로젝트 상태를 편집하지 않고 호환 처리됩니다. 이전 사용자 정의 명령 어댑터는 `workspace`와 `paths`를 읽도록 수정한 뒤 프로젝트를 중지한 상태에서 `worker_protocol: 2`를 명시적으로 설정해야 합니다. 이전과 다른 계약을 조용히 받는 대신, 마이그레이션 전에는 프로세스를 생성하기 전에 실패합니다.

<a id="questions-interruption-and-recovery"></a>

## 질문, 중단과 복구

```sh
todo-flow --state STATE status
todo-flow --state STATE pause TRACK_ID
todo-flow --state STATE resume TRACK_ID
todo-flow --state STATE cancel TRACK_ID
todo-flow --state STATE answer DECISION_ID --text 'The decision and its reasoning'
todo-flow --state STATE run
```

중단 후에는 같은 상태를 대상으로 다시 시작하세요. 대체된 claim의 늦은 응답은 거부됩니다. 응답 유실 후 원격 작업이 실수로 중복되지 않도록 지속적으로 저장된 영수증과 대조합니다. 실행 중인 드라이버가 없다면 `resume`이나 `answer` 이후 드라이버를 다시 시작해야 할 수 있습니다.

도구 실패는 시도 기록으로 진단하고, 임의로 만들어 낸 결정으로 대체하지 마세요. 포트가 사용 중이면 다른 포트를 사용하세요. 설치된 명령을 찾을 수 없다면 `uv tool dir --bin`과 PATH를 확인하세요. 현재 세션이 스킬을 발견하지 못한다면 설치된 파일을 직접 읽거나 새 세션을 시작하세요.

<a id="review-landing-and-completion"></a>

## 리뷰, 랜딩과 완료

**`0.0.4`의 실행 경계:** 일반 제안 커밋에는 제안된 경로만 포함됩니다. 무관한 staged/unstaged 파일은 건드리지 않으며, 제안된 경로에 기존 편집이 있으면 적용을 중지합니다. 체크아웃에 남은 변경 사항은 조용히 편입되지 않고 검증과 리뷰를 차단합니다. 병합 복구에는 체크아웃/인덱스 체크포인트가 기록됩니다. 준비 이후의 편집이나 체크포인트 없이 재개된 병합은 검사가 필요합니다. 복구는 부모 커밋과 기록된 트리가 일치할 때만 커밋된 수정 사항을 받아들입니다.

검증은 캐시를 사용하기 전에 체크아웃이 깨끗한지 확인하고, 명령 실행 후 HEAD와 청결 상태를 모두 확인합니다. 리뷰는 워커가 읽기 전후에 예상 HEAD와 깨끗한 체크아웃을 확인하며, 판정을 기록하기 전에 다시 확인합니다. 게시와 랜딩도 변경이 남아 있거나 일치하지 않는 후보를 거부합니다. 수동 복구 편집을 보존하고 재개 전에 결정을 해결하세요. 이를 reset하거나 자동으로 stage하지 마세요.

검증 명령은 자체 프로세스 그룹에서 실행됩니다. 시간 초과 정리는 그룹 전체에 신호를 보내고, 필요하면 강제 종료로 전환하며, 직접 실행한 프로세스를 회수하고 살아 있는 그룹 구성원이 없음을 확인한 뒤 검증 실패를 반환합니다. 부모가 성공했더라도 남은 자식 프로세스는 중지하며 검증은 실패합니다. 종료를 확인할 수 없으면 실행을 멈추고 확인을 요청합니다.

`verify_timeout`은 양의 유한한 초 단위 숫자 또는 실행 시간 제한이 없음을 뜻하는 JSON `null`을 받습니다. 생략하면 기본값 180초를 유지합니다. null 시간 제한은 검증 식별 정보에 보존되며 모든 숫자 시간 제한과 구별되므로, 둘 사이를 변경하면 캐시된 검증이 무효화됩니다. 실행 시간 제한이 없어도 claim 취소, 드라이버 연결 해제 시 정리, 제한된 정리 대기와 지속적으로 기록되는 종료 확인은 계속 작동합니다. `worker_timeout`은 워커 실행을 별도로 제어합니다.

리뷰는 구현과 독립된 새 에이전트 맥락에서 정확한 후보와 검증을 살펴봅니다. 같은 GitHub 계정이 PR을 소유한 경우 평가는 다른 사람의 APPROVE가 아니라 COMMENT 리뷰입니다.

기본 종료 지점은 `review`입니다. 명시적으로 승인된 `land` 종료 지점을 사용하려면 초기화 시 `--endpoint land`와 `--allow-land`를 모두 지정해야 합니다. 호스트는 격리된 체크아웃에서 현재 기준 브랜치와 후보를 결합하고, 결합된 트리를 검증한 뒤 정확히 그 검증된 병합을 게시합니다. 기준 브랜치가 전진하면 다시 비교하며 브랜치 보호를 우회하지 않습니다.

**`0.0.3`의 통합 복구:** 실제 병합 충돌이나 결합 검증 실패는 지속적인 복구 의도를 기록하고 기존 리뷰/검증을 무효화합니다. 작업 세션 전에 호스트가 현재 기준 브랜치를 가져와 고정한 뒤 소유한 후보 체크아웃에 병합합니다. `paths.integration_repair`는 고정된 커밋, 실패, base-diff 경로와 충돌 경로를 설명합니다. 각 충돌에는 읽을 수 있는 ancestor/candidate/base 버전이 포함되며 workspace 파일에는 병합 마커가 들어 있습니다. 내용은 프롬프트에 주입하지 않고 파일에 둡니다. 병합되지 않은 경로가 없는 Git 실패는 실행 오류로 보고합니다.

워커는 충돌을 해결한 UTF-8 파일 제안 또는 구체적인 질문을 반환합니다. 변경이 있는 체크아웃은 보존하며, 누락된 해결 내용과 남은 마커는 커밋을 차단합니다. 지원하지 않는 바이너리/삭제 해결은 별도 확인이 필요합니다. 호스트는 두 병합 부모를 기록하고, 수정된 후보를 검증·게시한 다음 랜딩 재시도 전에 새 독립 리뷰를 요청합니다. 결정 답변과 중단된 시도는 기록된 병합을 중단하지 않고 재개합니다. 이후 기준 브랜치의 추가 전진은 랜딩 시 다시 확인합니다.

랜딩이 확인되면 triage가 예약됩니다. 이슈를 닫고 완료하기 전에 현재 상태에 대해 처리가 끝났음을 나타내는 영수증이 필요합니다. 원래 의무를 후속 TODO나 Watch로 옮겨 원본 트랙을 통과시킬 수 없습니다. 수정에는 새 브랜치, 검증과 독립 리뷰를 사용합니다. 별도의 새 TODO는 등록되지만 사람의 검토와 선택을 기다립니다.

<a id="watch-and-optional-jev"></a>

## Watch와 선택적 Jev

```sh
todo-flow --state STATE watches
todo-flow --state STATE signal TRIGGER --version VERSION
todo-flow --state STATE watch-dispose WATCH_ID --status resolved --evidence 'Current evidence'
# 승격에는 --target TRACK_ID도 필요합니다.
```

비활성 트랙의 신호는 새 코드 실행을 시작하지 않습니다. 확인된 결함에는 작업이나 선택된 트랙이 필요합니다. Watch는 보류 이유, 트리거와 다음 행동이 있는 조건부 관찰을 나타냅니다. 종료에는 시간 경과가 아니라 근거가 필요합니다.

todo와 watchlist 스킬은 **Jev를 선택적인 검토 보조 도구로 권장합니다**. 등록 시에는 조사의 충분성과 중복 여부를, Watch 검토 시에는 변경된 소스의 관련성과 발견 사항의 우선순위를 살피는 데 사용합니다. 사용 가능한 파일과 도구부터 시작하세요. Jev 연동이 없거나 실패해도 현재 요청을 막지 않습니다. 설정된 연동의 문서화된 인터페이스를 사용하고 판단 근거를 남기며, 점수를 해결의 증거로 취급하지 마세요. TODO Flow는 Jev 클라이언트, 자격 증명이나 원격 호출을 설치하지 않습니다.

<a id="updates-and-compatibility"></a>

## 업데이트와 호환성

보호 절차가 있는 엔진 교체, 매니페스트 기반 스킬 업데이트, 롤백과 복구는 [UPDATES.ko.md](UPDATES.ko.md)를 참고하세요. 런타임은 지원하지 않는 상태/설정 형식을 사용하기 전에 거부합니다. 패키지 버전 변경이 프로젝트 데이터를 자동으로 다시 쓰지는 않습니다. 엔진 업데이트는 알려진 프로젝트 전반에서 협조적으로 동작하는 프로세스가 유휴 상태여야 하며, 스킬 업데이트는 관련 프로젝트만 유휴 상태이면 됩니다. 기존 요청과 문서는 그대로 남습니다.

<a id="cleanup-migration-and-hooks"></a>

## 정리, 마이그레이션과 훅

```sh
todo-flow --state STATE cleanup TRACK_ID --dry-run
todo-flow --state STATE cleanup TRACK_ID
todo-flow migrate-files --source OLD_SQL_STATE --target NEW_FILE_STATE
todo-flow --state STATE hooks
```

`0.0.2`에서는 완료 시 트랙의 구현 워크트리(이전 복구 시도 포함), 통합 체크아웃, triage 체크아웃과 종료된 워커 터미널의 자동 정리를 요청합니다. 공개된 `0.0.1` 릴리스에는 현재 구현 워크트리의 명시적 정리만 있습니다. `init --no-auto-cleanup`은 새 프로젝트의 자동 정리를 끄며, `trackrun ... --no-auto-cleanup`이나 `run --no-auto-cleanup`은 한 드라이버의 자동 정리를 끕니다. 수동 정리는 계속 사용할 수 있습니다.

정리는 주 체크아웃, 로컬 브랜치, 트랙 문서, 리비전, 결과, 검증/리뷰/triage 근거와 원시 시도 로그를 보존합니다. 기록된 후보 SHA만 보는 대신 실제 체크아웃 HEAD를 가져온 원격 기준 브랜치와 비교합니다. 랜딩되지 않은 후보, 미완료 작업, 변경되거나 추적되지 않은 파일, 알 수 없는 ignored 파일, 바뀐 터미널 신원과 더 최근 활동이 있는 터미널은 이유와 함께 보존합니다. ignored Python `__pycache__/*.pyc` 파일은 버려도 되지만 다른 ignored 파일은 검사가 필요합니다. 강제 워크트리 제거나 브랜치 삭제는 사용하지 않습니다.

Orca 터미널 종료는 기록된 PTY/incarnation과 새로 조회한 목록을 사용합니다. 재사용된 터미널은 보존합니다. tmux 창은 이름으로 식별된 단일 pane이 종료된 경우에만 닫습니다. 지원되는 닫기 인터페이스가 없는 사용자 정의 터미널 런처는 수동으로 닫아야 합니다. 해결되지 않은 터미널은 연결된 체크아웃도 보존하게 합니다.

정리 의도와 리소스별 결과는 `cleanup/TRACK/EXECUTION.json` 및 `cleanup.requested`, `cleanup.complete`, `cleanup.deferred` 이벤트에 저장됩니다. 중단된 정리는 `cleanup TRACK_ID`로 재시도할 수 있으며, 이후 드라이버도 대기 중인 정리 요청을 재시도합니다. 정리 문제가 전달된 작업을 다시 열거나 에이전트를 재실행하지는 않습니다. 제거 후에도 과거 workspace 경로는 근거에 남으며, 보존된 Git 브랜치/커밋이 소스를 유지합니다.

마이그레이션은 이전 SQL 저장소를 새 파일 상태로 복사합니다. 다른 도구의 원장을 가져오는 기능은 아닙니다.

내부 훅은 지속적으로 저장되는 이벤트이며 문서 등록, 실행 수락, 워커 claim, 작업 결과, 검증, 외부 작업 확인, 결정 답변, 제어, claim 복구, Watch 변경, triage와 완료를 포함합니다. 파일시스템 재실행 저널과 지속적으로 저장되는 작업 일정이 인계를 보존합니다. 외부 콜백 훅은 현재 제공하지 않습니다.

<a id="native-orca-worker-sessions"></a>

### Native Orca 워커 세션

워커는 프로세스 감독기와 native 제안 전송을 포함해 기본적으로 실제 경과 시간 제한 없이 실행됩니다. 프로젝트 설정에 명시한 `worker_timeout`은 계속 적용됩니다. 제한을 없애려면 JSON `null`을 사용하세요. 시작 핸드셰이크와 개별 CLI 호출에는 여전히 시간 제한이 있습니다. 런타임은 native 워커가 실행되는 동안 claim을 계속 확인하므로, 시간 제한이 없어도 취소 시 소유한 프로세스 그룹을 중지하고 변경되지 않은 뷰어를 정리합니다. 드라이버 연결 해제 시에도 기존 감독기의 정리 경계를 유지합니다.

화면에 보이는 클라이언트는 관리되는 워크트리의 전용 터미널에서 실행됩니다. 호스트 측 브리지는 Orca에 설치된 Codex 상태 훅과 해당 터미널 자체의 라우팅 환경을 사용해 같은 세션을 사이드바에 등록합니다. 모델의 훅은 계속 비활성화됩니다. task/generation, 후보 HEAD, workspace, thread와 turn이 일치하는 저널만 이 표시를 갱신할 수 있습니다. `native-sidebar.json`은 정확히 그 pane에 대한 새로운 공개 `worktree ps` 관측을 보존합니다. 훅 프로세스 성공이나 터미널 생성 응답만으로는 확인된 것이 아닙니다. `launch-status`는 확인된 사이드바 세션과 확인되지 않은 클라이언트를 구분합니다. 브리지는 셸을 남기지 않고 클라이언트와 함께 종료됩니다. 사이드바 상태는 워커의 활동을 나타내며 검증, 리뷰, 랜딩이나 트랙 완료를 뜻하지 않습니다.

Native 실패는 예외 유형과 메시지를 `native-session.json`에 기록하고 결정에 해당 경로를 보고합니다. 완료된 제안과 실패/중지된 워커는 변경되지 않은 뷰어를 정리하기 전에 turn 종료 이벤트를 표시합니다. 사이드바 전달 여부가 불명확하면 명시적인 미확인 영수증을 보존합니다. 이를 이유로 프로세스 정리나 제안 검증을 약화할 수 없습니다.

스트리밍 조각은 파일시스템 스캔이나 Git 하위 프로세스를 유발하지 않습니다. 완전한 제안이 준비되면 호스트가 현재 claim과 정확한 HEAD를 확인하며, 소유 드라이버는 취소 여부를 계속 확인합니다. 수집기는 5초마다 같은 연결에서 전체 turn 이력을 읽을 수 있으며 다른 turn을 시작하거나 재개하지 않습니다. 완료 알림이 누락된 경우 정확히 바인딩된 thread/turn의 유일한 완료 최종 답변으로 완료를 확인할 수 있습니다. 부분적이거나 모호하거나 실패했거나 일치하지 않는 이력으로는 확인할 수 없습니다. 1초 단위 수신 폴링은 부분 WebSocket 프레임을 보존하며 워커의 실행 기한을 만들지 않습니다. 기존 Python 워커 프로세스는 소스 업데이트 후에도 이미 로드한 코드를 유지합니다. 업데이트된 프로세스에 작업을 넘기기 전에 기존 결과를 보존하고 해당 프로세스가 소유한 정리 상태를 대조해 해결하세요.

새 Codex 트랙은 Orca 관리 workspace를 사용할 수 있으며, 등록 전에 지속적으로 저장되는 생성 의도와 독립적으로 확인한 Git/Orca 소유권을 갖춥니다. 기존 후보는 등록된 경로를 유지합니다. Native 어댑터는 기존 `CODEX_HOME`을 사용하며, 파일·키링·환경 자격 증명을 포함한 설정된 인증은 Codex가 처리하게 합니다. 자격 증명을 검사하거나 복사하지 않으며, Codex 버전 문자열로 실행을 허용하거나 차단하지 않습니다. 프로세스별 설정 재정의는 workspace를 신뢰하지 않는 상태로 유지하고, 외부 연동을 비활성화하며, 샌드박스를 읽기 전용/네트워크 없음으로, 승인 정책을 `never`로 유지합니다. Thread 시작 전에 어댑터는 메모리에서 유효 설정을 읽고 상속된 각 MCP 등록을 비활성화합니다. 설정 응답은 시도 근거에 기록하지 않습니다. 실제 시작·인증·프로토콜 실패는 근거가 보존된 실패로 남으며, 두 번째 워커 실행을 허가하지 않습니다. 로그인 저장소와 토큰 갱신의 소유권은 Codex에 남습니다.

호스트는 각 initialize/thread/turn 요청을 한 번만 보내며 전송 전에 기록합니다. 시작 응답이 불확실하면 해당 작업의 대체 시도를 차단하며 exec fallback으로 이를 덮지 않습니다. 알려진 turn의 연결이 끊어졌지만 원래 서버와 소켓 신원이 살아 있으면 어댑터는 한 번 재연결하고 정확히 그 thread/turn의 전체 이력을 읽습니다. thread/start나 turn/start를 반복하지 않으며, 알 수 없거나 추가되었거나 불완전한 이력은 계속 차단됩니다. 화면에 보이는 클라이언트는 정확한 원격 thread/socket만 받으며, 완전한 최종 제안은 순서가 보장된 App Server 알림에서 나옵니다. 터미널 수락은 워커 완료가 아닙니다. 호스트는 claim과 후보 HEAD를 검증하고 기존 감독기는 외부 작업 전에 프로세스 그룹 종료를 확인합니다. 뷰어를 정리하기 전에 신원, 활동, 종료와 전체 목록을 확인합니다. 검사부터 닫기 사이의 입력 경쟁은 기존에 승인된 정책을 사용합니다. 터미널 정리 상태가 불명확하면 완료된 제안을 무효화하지 않고 탭과 근거를 보존합니다. 실제 프로세스 그룹 종료와 정확한 세션/HEAD 확인은 계속 필수입니다.

리뷰는 새 서버/thread와 알려진 구현 세션 출처 정보를 사용합니다. 이전 구현 기록은 기존의 새 리뷰 경로를 유지합니다. `launch-status`와 작업 검사는 실행 엔드포인트를 열지 않고 실제 모드, 호환성 이유와 리소스 연결을 보여 줍니다. 실제 모델/외부 환경의 실시간 인수 테스트는 아직 수행하지 않았습니다. 로컬 합성 서버/CLI/프로세스 fixture와 기록된 로컬 프로토콜 점검은 별도의 근거입니다.
