# Code Handover

![소스코드를 읽어 업무 지도를 만들고, 선택한 업무를 인수인계 문서로 정리하는 흐름](docs/assets/handover-flow.svg)

**갑자기 서비스를 맡았을 때, 첫 파일을 어디서 열어야 할지 알려줍니다.**

Code Handover는 문서가 부족한 서비스를 인수인계받은 개발자를 위한 **Codex·Claude Code 플러그인**입니다. 로컬 저장소의 소스에서 서비스가 맡은 업무를 파악하고, 사용자가 고른 흐름을 진입점부터 데이터 변경과 후속 이벤트까지 추적합니다. 결과를 Markdown으로 남겨 다음 담당자도 같은 파일과 심볼에서 확인할 수 있습니다.

[설치](#설치) · [바로 사용하기](#바로-사용하기) · [인수인계 문서 예시](examples/java-order-cancellation.md)

## 언제 쓰나요?

| 상황 | Code Handover가 정리하는 것 |
|---|---|
| 설명 없이 서비스를 넘겨받았다 | 주요 업무와 담당 모듈, 먼저 확인할 진입점으로 구성한 업무 지도 |
| 화면의 버튼이 어떤 데이터를 바꾸는지 알고 싶다 | 브라우저 요청과 서버 처리기, 상태 변경 조건, 저장 코드, 이벤트 발행·소비의 근거 |
| 기존 인수인계 문서가 지금도 맞는지 확인하고 싶다 | 현재 코드와 어긋나는 주장, 문서가 빠진 업무, 추가 확인이 필요한 지점 |

우선 지원 범위는 **Java 백엔드 웹서비스**입니다. React·HTML·JSP에서 시작한 요청을 Spring MVC나 Servlet으로 따라가고, 요청 경로에 Node 중계 서버가 있으면 그 연결도 살핍니다. 저장은 MyBatis·JPA·JDBC의 근거를 확인하고, 선택한 업무에 연결된 리스너와 배치까지 범위에 포함합니다. [Java 탐색 가이드](plugins/code-handover/skills/code-handover/references/java.md)

## 설치

이 저장소를 내려받고 **저장소 루트 폴더**에서 시작합니다. 코드 탐색 보조 도구에는 Python 3.9 이상, 세션 시작 훅에는 PATH에서 실행할 수 있는 Node.js가 필요합니다.

### <img src="docs/assets/codex-color.svg" width="26" height="26" alt=""> Codex 데스크톱

1. 터미널에서 이 저장소의 로컬 마켓플레이스를 등록합니다.

   ```sh
   codex plugin marketplace add .
   ```

2. Codex 앱을 다시 열고 **플러그인 탭 → 소스 선택 → Code Handover**에서 플러그인을 설치합니다.
3. 새 채팅에서 `$code-handover:code-handover`를 사용합니다. 기존 인수인계 인덱스 안내를 받고 싶으면 `/hooks`에서 `SessionStart` 훅을 확인하고 신뢰합니다.

이 저장소는 **Code Handover 로컬 소스**를 제공합니다. Codex의 기본 공개 목록에 게시하려면 별도 제출과 심사 절차가 필요합니다. [OpenAI 설치·배포 문서](https://developers.openai.com/plugins/build/plugins)

### <img src="docs/assets/claudecode-color.svg" width="26" height="26" alt=""> Claude Code

저장소 루트의 터미널에서 다음 명령으로 등록하고 설치합니다.

```sh
claude plugin marketplace add .
claude plugin install code-handover@code-handover
```

새 세션에서 `/code-handover:code-handover`를 사용합니다. 개발 중에는 `claude --plugin-dir ./plugins/code-handover`로 이 패키지를 한 세션에 바로 불러올 수 있습니다. [상세 설치 가이드](docs/INSTALLATION.md)

## 바로 사용하기

| 하고 싶은 일 | Codex | Claude Code |
|---|---|---|
| 업무 지도·흐름 작성 | `$code-handover:code-handover` | `/code-handover:code-handover` |
| 변경·기존 문서 리뷰 | `$code-handover:handover-review` | `/code-handover:handover-review` |
| 인수인계 공백·미사용 코드 후보 감사 | `$code-handover:handover-audit` | `/code-handover:handover-audit` |

Codex에서 저장소 경로와 질문을 함께 지정하는 예입니다.

```text
$code-handover:code-handover C:/work/shop의 업무 지도를 먼저 보여줘.
결과는 C:/work/handover에 저장해줘.
```

```text
$code-handover:code-handover C:/work/shop에서 주문 취소 버튼부터 DB 변경까지 추적해줘.
결과는 채팅으로만 정리해줘.
```

파일 저장 위치가 생략되면 소스를 열기 전에 위치를 묻습니다. 요청이 넓으면 대표 근거가 붙은 업무 후보를 보여주고 선택을 기다립니다. 개발 저장소를 Codex에서 직접 연 경우에는 `$code-handover`로도 본체 스킬을 호출할 수 있습니다.

미사용 코드를 점검할 때는 감사 스킬에 범위를 지정합니다. Java에서는 선언 파일 안에 참조가 보이지 않는 비공개 메서드를 찾고, Spring 등록이나 설정에서 호출될 가능성을 확인합니다. [미사용 코드 검토 가이드](plugins/code-handover/skills/code-handover/references/unused.md)

## 어떤 파일을 받나요?

| 선택한 범위 | 산출물 |
|---|---|
| 아키텍처·업무 대분류 | `index.md`에 업무 후보, 대표 진입점, 탐색 범위 |
| 특정 도메인의 중·소분류 | 인덱스와 도메인 문서. 소분류에서는 조건과 상태 변경까지 기록 |
| 하나의 업무 흐름 | 인덱스와 `flows/<업무>.md`에 호출 순서, 코드 경로·심볼, 미확인 구간 |

예를 들어 주문 취소를 아래 방식 중 하나로 구현한 **가상 저장소**라면, 문서는 이 중 소스에서 확인한 연결을 근거와 함께 보여줍니다. [Java 주문 취소 문서 예시](examples/java-order-cancellation.md)

```mermaid
flowchart LR
    A["JSP · HTML 폼"] --> C["Servlet · Spring MVC"]
    B["React · 브라우저 요청"] --> N["Node BFF"] --> C
    B --> C
    C --> D["주문 취소 서비스"]
    D --> E["MyBatis 매퍼 → SQL"]
    D --> F["JPA 엔티티 → 매핑"]
    D --> G["이벤트 발행 → 구독 등록"]
```

## 근거를 확인하는 방법

`survey`는 파일 경로로 후보 지도를 만듭니다. 범위가 정해지면 `java-trace`와 `web-links`로 화면·Java·XML·SQL의 관련 줄과 연결 후보를 찾습니다. 스킬은 양쪽 코드를 열어 HTTP 메서드, 전달 값과 호출을 대조하고, `verify`로 인용한 코드의 위치를 재확인합니다. 주석과 API 설명은 탐색 단서로 쓰고, 실제 등록·호출·분기로 설명을 뒷받침합니다. 배포 설정이나 외부 소비자가 주어지지 않으면 문서에 마지막으로 확인한 지점을 남깁니다. [탐색 도구 사용법](plugins/code-handover/skills/code-handover/references/probe.md)

예를 들어 Nuxt 화면의 `$fetch('items', { baseURL: '/api' })`는 Spring의 `GET /api/items`와 대조합니다. 서버 렌더링과 브라우저가 서로 다른 기준 주소를 쓰면, 요청을 발견한 줄과 어느 설정을 더 읽어야 하는지 표시합니다.

문서를 다시 저장할 때는 선택한 파일과 인덱스 전체의 충돌을 먼저 확인합니다. 수동 편집을 발견하면 해당 파일과 충돌 이유를 알려줍니다. 업무 설명에 등록·분기·쿼리의 근거 구간을 기록해 두면, 다음 인수인계 때 어떤 설명부터 다시 읽어야 하는지도 확인할 수 있습니다. [저장·재검토 사용법](plugins/code-handover/skills/code-handover/references/workflow.md)

## 검증 현황

첫 배포를 준비하고 있습니다. 로컬 회귀 시험 35건을 통과했고, 실제 Java·Nuxt 서비스로 다음 동작을 확인했습니다.

| 검증한 상황 | 관찰한 결과 |
|---|---|
| 수동 인덱스와 충돌하거나 같은 입력으로 다시 저장 | 두 경우 모두 변경된 파일이 0개였습니다. |
| 서비스 사본에서 기간 검사 조건 하나를 변경 | 추적 중인 업무 설명 5개 중 해당 설명 1개가 재검토 대상으로 나왔고, 갱신한 파일은 API 상세 문서 1개였습니다. |
| 기존 형식의 인수인계 문서를 재검토 | 소스 근거가 아직 등록되지 않은 문서를 식별했습니다. |
| 이전 문서 없이 비교 화면 인수인계를 요청 | 공개·회원 조회 기간, 일부·전체 조회 실패 시 화면, 데이터 종료일, 배포 설정에서 추가 확인할 값을 문서에 담았습니다. |
| 호출부를 그대로 두고 소스 사본의 공개 기간 상수만 변경 | 독립 실행에서 작성한 설명 14개 중 회원 권한 설명 1개가 재검토 대상으로 나왔습니다. |

양쪽 클라이언트의 설치·훅 통합 시험과 저장소 규모에 따른 탐색 비용 비교는 남아 있습니다. [벤치마크 방법](benchmarks/methodology.md) · [기획과 배포 기준](docs/PLANNING_MEMORY.md)
