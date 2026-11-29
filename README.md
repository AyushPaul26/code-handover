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

플러그인 버전 **0.1.0** · [릴리스 노트](https://github.com/dakcoh/code-handover/releases/tag/v0.1.0)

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

Java·Node.js·React·Nuxt·정적 웹 등 실행 구성을 로컬 코드에서 확인합니다. 전체 인수인계는 메뉴·라우트와 주요 화면 동작을 문서에서 찾을 수 있는지 대조합니다. 동작과 버전에는 소스 경로·심볼이나 설정 근거를 붙이고, 실제 운영 환경에서 확인할 사항은 문서에 표시합니다.

## 더 알아보기

- [코드 탐색 도구](plugins/code-handover/skills/code-handover/references/probe.md) · [문서 갱신과 검증](plugins/code-handover/skills/code-handover/references/workflow.md)
- [기여 안내](CONTRIBUTING.md) · [MIT 라이선스](LICENSE) · [아이콘 크레딧](docs/assets/LOBE-ICONS-LICENSE.txt)
