# Code Handover

![소스코드를 읽어 업무 지도를 만들고, 선택한 업무를 인수인계 문서로 정리하는 흐름](docs/assets/handover-flow.svg)

**갑자기 서비스를 맡았을 때, 첫 파일을 어디서 열어야 할지 알려줍니다.**

Code Handover는 문서가 부족한 서비스를 인수인계받은 개발자를 위한 **Codex·Claude Code 플러그인**입니다. 로컬 저장소의 소스에서 서비스가 맡은 업무를 파악하고, 사용자가 고른 흐름을 진입점부터 데이터 변경과 후속 이벤트까지 추적합니다. 결과를 Markdown으로 남겨 다음 담당자도 같은 파일과 심볼에서 확인할 수 있습니다.

[설치](#설치) · [바로 사용하기](#바로-사용하기) · [인수인계 문서 예시](examples/java-order-cancellation.md) · [MIT 라이선스](LICENSE)

## 언제 쓰나요?

| 상황 | Code Handover가 정리하는 것 |
|---|---|
| 설명 없이 서비스를 넘겨받았다 | 주요 업무와 담당 모듈, 먼저 확인할 진입점으로 구성한 업무 지도 |
| 화면의 버튼이 어떤 데이터를 바꾸는지 알고 싶다 | 브라우저 요청과 서버 처리기, 상태 변경 조건, 저장 코드, 이벤트 발행·소비의 근거 |
| 기존 인수인계 문서가 지금도 맞는지 확인하고 싶다 | 현재 코드와 어긋나는 주장, 문서가 빠진 업무, 추가 확인이 필요한 지점 |

정적 HTML·JSP, React·Nuxt 화면, Node.js API, Java 서버가 함께 있거나 따로 있는 웹 프로젝트를 조사합니다. Java에서는 Servlet·Spring 진입점부터 MyBatis·JPA·JDBC, 배치·리스너까지 추적하는 전용 도구가 있습니다. 다른 기술은 실행 선언과 소스의 호출 관계를 직접 대조합니다. [Java 탐색 가이드](plugins/code-handover/skills/code-handover/references/java.md)

## 설치

이 저장소를 내려받고 **저장소 루트 폴더**에서 시작합니다. 코드 탐색 보조 도구에는 Python 3.9 이상, 세션 시작 훅에는 PATH에서 실행할 수 있는 Node.js가 필요합니다.

```sh
git clone https://github.com/dakcoh/code-handover.git
cd code-handover
```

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
$code-handover:code-handover C:/work/shop 전체 프로젝트의 인수인계 문서를 작성해줘.
첫 장에 주요 업무와 담당 구성 요소, 기술과 버전을 정리해줘.
결과는 C:/work/handover에 저장해줘.
```

```text
$code-handover:code-handover C:/work/shop에서 주문 취소 버튼부터 DB 변경까지 추적해줘.
결과는 채팅으로만 정리해줘.
```

파일 출력에서 저장 위치가 빠지면 먼저 위치를 묻습니다. “프로젝트를 검토해줘”처럼 범위가 열려 있으면 첫 지도를 보여준 뒤 조사 범위를 묻습니다. 위 예시처럼 전체 인수인계나 특정 흐름을 지정하면 바로 그 범위를 분석합니다. 개발 저장소를 Codex에서 직접 연 경우에는 `$code-handover`로도 호출할 수 있습니다.

미사용 코드를 점검할 때는 감사 스킬에 범위를 지정합니다. Java에서는 선언 파일 안에 참조가 보이지 않는 비공개 메서드를 찾고, Spring 등록이나 설정에서 호출될 가능성을 확인합니다. [미사용 코드 검토 가이드](plugins/code-handover/skills/code-handover/references/unused.md)

## 어떤 파일을 받나요?

첫 장에서 **맡은 업무 → 사용자가 얻는 결과 → 담당 구성 요소 → 처음 열 문서**를 따라갈 수 있습니다. 기술 표는 모듈별 빌드·실행 환경과 주요 라이브러리의 버전 근거를 요약합니다. Java라면 CI의 JDK, 컴파일 toolchain과 대상 버전, 배포 이미지, Gradle·Maven Wrapper, MyBatis·JPA 사용 위치를 확인합니다. 숫자가 상속되거나 환경마다 다르면 해당 기준을 표시합니다. 정적 웹과 다른 서버도 그 프로젝트에서 확인한 기술을 같은 형식으로 기록합니다.

전체 인수인계에서는 `index.md`, `architecture.md`, 실행 단위별 문서를 고정 템플릿으로 작성합니다. 정적 HTML, React, Node.js, Java는 실제 실행 구성에 맞춰 흐름을 따라갑니다. 구성도와 데이터 흐름도는 결과 안에서 열리고, 소스 근거는 상대 경로와 심볼로 표시합니다. [인수인계 문서 규격](plugins/code-handover/skills/code-handover/references/document-standard.md)

상위 폴더만 지정하면 그 아래에 `<프로젝트명>_code-handover/`를 사용합니다. 일반 갱신은 같은 문서를 유지합니다. 독립 검증은 `shop_20261126215443/`처럼 프로젝트명과 일시를 붙인 하위 폴더에 첫 장과 상세 문서를 함께 저장합니다. [출력 경로 규칙](plugins/code-handover/skills/code-handover/references/workflow.md#choose-a-document-directory)

| 선택한 범위 | 산출물 |
|---|---|
| 전체 프로젝트 인수인계 | `index.md`, `architecture.md`, 구성 요소별 상세 문서와 구조·흐름 그림 |
| 아키텍처 개요·업무 대분류 | `index.md`에 업무 후보, 대표 진입점, 탐색 범위 |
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

`survey`는 주요 폴더와 실행·빌드 단서를 함께 조사해 패키지 선언이 없는 화면도 후보에 넣습니다. 업무를 선택하면 실제 진입점, 결과를 결정하는 분기, 저장·반환 지점을 따라갑니다. 주요 버전과 분기는 `verify --strict`로 검토 당시의 전체 줄과 대조합니다. 배포 설정이나 외부 소비자가 필요한 판단에는 마지막으로 확인한 지점과 남은 질문을 적습니다. [탐색 도구 사용법](plugins/code-handover/skills/code-handover/references/probe.md)

예를 들어 Nuxt 화면의 `$fetch('items', { baseURL: '/api' })`는 Spring의 `GET /api/items`와 대조합니다. 서버 렌더링과 브라우저가 서로 다른 기준 주소를 쓰면, 요청을 발견한 줄과 어느 설정을 더 읽어야 하는지 표시합니다.

문서 폴더에는 읽을 수 있는 Markdown을 저장합니다. 파일 수정 감지와 근거 변경 검사에 필요한 정보는 사용자별 로컬 상태에 보관합니다. 수동 편집을 발견하면 파일과 충돌 이유를 알려주고, 등록·분기·쿼리의 근거가 바뀌면 다시 읽을 설명을 표시합니다. [저장·재검토 사용법](plugins/code-handover/skills/code-handover/references/workflow.md)

## 검증 현황

로컬 회귀 시험 52건을 통과했습니다. 아래는 합성 프로젝트의 인수인계와 실제 Java·Nuxt 서비스 점검에서 확인한 사례입니다.

| 검증한 상황 | 관찰한 결과 |
|---|---|
| 정적 웹·Flask·서로 다른 두 Java 모듈이 있는 합성 프로젝트 | 업무 4개를 담당 문서로 연결했습니다. Gradle·Maven, 컴파일러 JDK·컴파일 대상·배포 이미지, MyBatis 코어·JPA API의 버전을 구분했습니다. |
| README와 코드가 다른 합성 Node 서비스 | 문서의 Node 18, 패키지 요구 범위, 로컬 선택값, CI 버전을 대조했습니다. 공개 항목만 반환하는 실제 분기도 확인했습니다. |
| 수동 인덱스와 충돌하거나 같은 입력으로 다시 저장 | 두 경우 모두 변경된 파일이 0개였습니다. |
| 서비스 사본에서 기간 검사 조건 하나를 변경 | 추적 중인 업무 설명 5개 중 해당 설명 1개가 재검토 대상으로 나왔고, 갱신한 파일은 API 상세 문서 1개였습니다. |
| 기존 형식의 인수인계 문서를 재검토 | 소스 근거가 아직 등록되지 않은 문서를 식별했습니다. |
| 이전 문서 없이 비교 화면 인수인계를 요청 | 공개·회원 조회 기간, 일부·전체 조회 실패 시 화면, 데이터 종료일, 배포 설정에서 추가 확인할 값을 문서에 담았습니다. |
| 호출부를 그대로 두고 소스 사본의 공개 기간 상수만 변경 | 독립 실행에서 작성한 설명 14개 중 회원 권한 설명 1개가 재검토 대상으로 나왔습니다. |

양쪽 클라이언트의 설치·훅 통합 시험과 저장소 규모에 따른 탐색 비용 비교는 남아 있습니다. [벤치마크 방법](benchmarks/methodology.md) · [기획과 배포 기준](docs/PLANNING_MEMORY.md)

문서·그림·제목 링크와 첫 장 복귀 경로는 결과 폴더만으로 검사할 수 있습니다. 등록한 소스 근거의 변경을 확인할 때는 원본 저장소도 지정합니다. 저장소 루트에서 다음과 같이 실행합니다.

```sh
python plugins/code-handover/skills/code-handover/scripts/handover.py --output <문서폴더> validate
python plugins/code-handover/skills/code-handover/scripts/handover.py --output <문서폴더> check --root <소스폴더>
```

## 기여와 라이선스

분석 누락이나 부정확한 설명을 발견했다면 최소 재현 방법과 기대한 결과를 이슈에 남겨주세요. [기여 안내](CONTRIBUTING.md)

프로젝트는 [MIT 라이선스](LICENSE)로 배포합니다. README의 Codex·Claude Code 아이콘에는 별도의 [출처와 라이선스 안내](docs/assets/LOBE-ICONS-LICENSE.txt)가 있습니다.
