<h1 align="center">
  <img src="docs/assets/code-handover-mark.svg" width="368" alt="Code Handover">
</h1>

<p align="center">소스코드에서 프로젝트의 구조와 업무 흐름을 읽고 인수인계 문서를 만듭니다.</p>

<p align="center">
  <img src="docs/assets/supported-clients.svg" width="230" height="74" alt="지원 도구 두 가지, Codex와 Claude Code">
</p>

<p align="center">
  <a href="#결과-미리보기">결과 미리보기</a>
  &nbsp;·&nbsp;
  <a href="#폴더-구조">폴더 구조</a>
  &nbsp;·&nbsp;
  <a href="#설치">설치</a>
  &nbsp;·&nbsp;
  <a href="#첫-요청">첫 요청</a>
</p>

<p align="center">
  <img src="docs/assets/handover-flow.svg" width="840" alt="소스코드에서 업무 지도를 만들고, 코드 근거가 있는 인수인계 문서로 정리하는 과정">
</p>

## 결과 미리보기

가상의 상품 서비스로 구성한 첫 장 예시입니다. 업무마다 담당 구성과 처음 읽을 문서를 연결합니다.

<p align="center">
  <img src="docs/assets/handover-preview.svg" width="840" alt="상품 검색과 등록의 담당 구성, 처음 읽을 문서, 컴파일러 JDK 21, 컴파일 대상 Java 17, Gradle 8.7을 보여주는 첫 장 예시">
</p>

## 폴더 구조

<p align="center">
  <img src="docs/assets/handover-folder.svg" width="840" alt="프로젝트 폴더 안의 날짜별 회차 폴더에 index.md와 details가 있습니다. details에는 아키텍처와 구성별 문서, 업무 흐름과 그림이 있습니다.">
</p>

새 실행마다 `{프로젝트명}_code-handover/{프로젝트명}_YYYYMMDDHHmmss/`에 결과를 모읍니다. 해당 회차의 `index.md`를 열고 맡은 업무를 고르면 상세 문서로 이동합니다. 구조를 먼저 보려면 `details/architecture.md`, 처리 조건이나 실패 대응을 보려면 `details/flows/`를 엽니다. 회차 폴더를 통째로 공유하면 문서 링크와 그림을 함께 열 수 있습니다.

[업무 흐름 문서 예시](examples/java-order-cancellation.md) · [산출물 규격](plugins/code-handover/skills/code-handover/references/document-standard.md)

## 설치

프로젝트에서 스킬을 바로 설치하려면 아래 명령을 실행합니다.

```sh
npx skills add dakcoh/code-handover --skill code-handover
```

### 시작 훅을 포함한 설치

플러그인 버전 **0.2.0** · [변경 이력](CHANGELOG.md)

```sh
git clone https://github.com/dakcoh/code-handover.git
cd code-handover
```

**Codex** · `codex plugin marketplace add .` 실행 후 앱의 **플러그인 → Code Handover**에서 설치합니다.

**Claude Code** · 같은 폴더에서 아래 명령을 실행합니다.

```sh
claude plugin marketplace add .
claude plugin install code-handover@code-handover
```

코드 탐색 도구에는 Python 3.9 이상이 필요합니다. 시작 훅을 사용하려면 Node.js가 필요합니다.

- [상세 설치와 스킬 호출 방법](docs/INSTALLATION.md)

## 첫 요청

> 이 프로젝트 전체를 인수인계 문서로 정리해줘. 첫 장에 주요 업무, 기술과 버전을 보여주고 결과는 `docs/` 아래에 저장해줘.

스킬을 바로 설치했다면 새 채팅에서 Codex의 `$code-handover` 또는 Claude Code의 `/code-handover`와 함께 요청을 입력합니다. 플러그인 설치 시에는 `$code-handover:code-handover` 또는 `/code-handover:code-handover`를 사용합니다. 상위 폴더를 지정하면 그 아래 프로젝트 폴더와 날짜별 회차 폴더를 만듭니다. 결과 폴더를 직접 지정하거나 채팅으로만 받을 수도 있습니다.

| 알고 싶은 것 | 이렇게 요청하세요 |
|---|---|
| 프로젝트 전체의 구조와 역할 | “웹, API, 배치가 각각 무엇을 맡는지 정리해줘.” |
| 특정 동작의 결과와 실패 조건 | “주문 취소 버튼에서 저장과 후속 이벤트까지 따라가줘.” |
| 브라우저와 서버 렌더링의 요청 경로 | “화면에서 호출한 API가 실행 위치에 따라 어디로 가는지 정리해줘.” |
| 기존 문서가 최신 코드와 맞는지 | `handover-review`에 “이 인수인계 문서를 현재 코드와 대조해줘.” |

## 지원 범위

| 수준 | 대상 | 제공하는 것 |
|---|---|---|
| 전용 추적 | Java Spring MVC·Servlet/JSP, MyBatis·JPA | 요청에서 처리기, 저장소와 이벤트 발행까지 연결하고 미사용 비공개 메서드 후보를 찾습니다. 처리기와 스케줄러는 클래스 이름이 아니라 매핑·`@Scheduled` 같은 어노테이션으로도 찾습니다. |
| 전용 추적 | Nuxt·Vue | 호출부에서 서버 처리기까지 브라우저와 서버 렌더링을 나눠 추적하고 Compose·Nginx 전달 경로 후보를 대조합니다. |
| 부분 지원 | React·Express·정적 HTML·JSP 폼 | 소스에 적힌 요청 경로와 라우트를 대조하고, 화면 진입점과 `onClick` 같은 이벤트 처리기, 폼 전송 경로를 목록으로 만듭니다. |
| 공통 탐색 | Python·Go·.NET·Ruby·PHP·Rust 등 그 밖의 스택 | 빌드·잠금 파일에서 구성과 버전 단서를 찾고, 검색·발췌·근거 검증을 제공합니다. 호출 연결은 소스를 직접 읽어 확인합니다. |

전용 추적이 없는 스택도 같은 문서 형식과 근거 검증을 사용하지만, 요청과 처리기의 자동 연결 후보는 제공하지 않습니다.

실행 구성은 로컬 코드에서 확인합니다. 전체 인수인계는 메뉴·라우트와 주요 화면 동작을 문서에서 찾을 수 있는지 대조합니다. 동작과 버전에는 소스 경로·심볼이나 설정 근거를 붙이고, 실제 운영 환경에서 확인할 사항은 문서에 표시합니다.

## 검증 상태

- **단위 테스트**: `py -m unittest discover -s tests`로 실행합니다. Python 3.13과 3.14에서 통과했고, CI는 Ubuntu·Windows에서 3.9와 3.13으로 실행합니다.
- **도구 단독 측정**: 합성 주문 취소 소스에서 `python benchmarks/score_web_orders.py`가 필수 연결 8개를 찾고 잘못된 결론 4개를 내지 않는지 판정합니다. 측정 방법은 [성능 비교](benchmarks/methodology.md)에 있습니다.
- **문서 갱신 감지**: 820개 파일 규모의 공개 프로젝트에서 인수인계 문서가 인용한 줄 하나를 바꾸면 영향받은 설명을 찾았고(변이 68회, 누락·오탐 0), 인용 구간 밖의 변경은 표시하지 않았습니다. 파일 위쪽에 줄이 추가돼 위치만 밀린 경우는 `moved`로 알려 주고, 같은 줄이 여럿이면 `ambiguous`로 남깁니다.
- **문서 정확도**: 같은 프로젝트에서 사실 40개를 표본으로 대조했을 때 스킬 없이 작성한 문서는 38개, 스킬로 작성한 문서는 38개와 36개가 정확했습니다. 정확도에서 스킬의 우위는 확인하지 못했습니다. 스킬의 이점은 소스가 바뀌었을 때 고칠 설명을 알려 주는 근거 기록(추적 근거를 적게 남기면 감지 범위도 좁아집니다)과 스케줄러 같은 놓치기 쉬운 진입점 확인입니다.
- **작성 비용**: 같은 프로젝트에서 스킬 작성은 도구 호출 67회·토큰 약 29만·10분이 들었고, 스킬 없는 작성은 133회·약 27만·13분이 들었습니다. 큰 프로젝트에서는 `web-links --status`, `features --kind`와 일괄 `unverified` 지정으로 출력과 입력을 줄일 수 있습니다.

이 수치는 조건마다 1~2회 실행한 결과이므로 경향으로만 보세요. 전체 화면 동작을 하나씩 검증하는 일은 하지 않으며, 검토하지 못한 항목은 문서의 확인 범위에 남깁니다.

## 더 알아보기

- [코드 탐색 도구](plugins/code-handover/skills/code-handover/references/probe.md) · [문서 갱신과 검증](plugins/code-handover/skills/code-handover/references/workflow.md)
- [기여 안내](CONTRIBUTING.md) · [MIT 라이선스](LICENSE) · [아이콘 크레딧](docs/assets/LOBE-ICONS-LICENSE.txt)
