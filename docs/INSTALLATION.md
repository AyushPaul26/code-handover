# Code Handover 설치

이 저장소의 `plugins/code-handover/`가 두 클라이언트에서 설치하는 패키지다. Python 3.9 이상이면 코드 탐색 보조 도구를 쓸 수 있다. 세션 시작 훅을 실행하는 환경에는 `node`가 PATH에 있어야 한다.

## 스킬 설치

사용할 프로젝트에서 설치 명령을 실행하고 Codex 또는 Claude Code를 선택한다. 리뷰와 감사에 공용 탐색 도구를 사용하려면 세 스킬을 함께 설치한다.

```sh
npx skills add dakcoh/code-handover --skill code-handover --skill handover-review --skill handover-audit
```

새 세션에서 Codex는 `$code-handover`, `$handover-review`, `$handover-audit`로 호출한다. Claude Code는 각 이름 앞에 `/`를 붙인다. 시작 훅까지 사용하려면 아래 플러그인 설치 절차를 따른다.

## Codex

저장소를 내려받고 루트 폴더에서 로컬 마켓플레이스를 등록한다.

```sh
codex plugin marketplace add .
```

CLI에서 설치와 활성 상태를 확인할 수도 있다.

```sh
codex plugin add code-handover@code-handover
codex plugin list --marketplace code-handover --json
```

Codex 데스크톱의 Plugins에서 **Code Handover** 소스를 선택해 플러그인을 설치한 뒤 새 채팅을 연다. 설치된 스킬은 아래 표의 이름으로 호출한다. 설치된 플러그인의 시작 훅을 쓰려면 `/hooks`에서 Code Handover의 `SessionStart` 정의를 검토하고 신뢰한다. [OpenAI 설치·패키징 문서](https://developers.openai.com/plugins/build/plugins) · [Codex 훅 문서](https://learn.chatgpt.com/docs/hooks)

## Claude Code

같은 저장소 루트에서 실행한다.

```sh
claude plugin marketplace add .
claude plugin install code-handover@code-handover
```

새 세션에서 아래 표의 명령을 사용한다. 플러그인을 수정하면서 한 세션에서 확인하려면 저장소 루트에서 `claude --plugin-dir ./plugins/code-handover`로 바로 열 수 있다. [Anthropic 마켓플레이스 문서](https://code.claude.com/docs/en/plugins/create-marketplace) · [Claude Code 플러그인 개요](https://code.claude.com/docs/en/plugins/overview)

## 스킬 호출

| 작업 | Codex | Claude Code |
|---|---|---|
| 업무 지도와 흐름 문서 | `$code-handover:code-handover` | `/code-handover:code-handover` |
| 변경 또는 기존 인수인계 문서 검토 | `$code-handover:handover-review` | `/code-handover:handover-review` |
| 인수인계 누락·미확인 경계·미사용 코드 후보 점검 | `$code-handover:handover-audit` | `/code-handover:handover-audit` |

스킬 뒤에 분석할 로컬 경로와 요청을 함께 적는다. 세션 시작 훅은 클라이언트가 알려 주는 세션 작업 폴더(없으면 훅이 실행된 폴더)의 `docs/<프로젝트명>_code-handover/` 안에서 `index.md`가 있는 최신 회차를 안내한다. 기존 형식은 프로젝트 폴더 바로 아래의 인덱스와 `docs/code-handover/index.md` 순서로 찾는다. 인덱스 본문 확인과 소스 분석은 실제 작업 요청에서 진행한다.

개발 저장소를 Codex에서 직접 열면 `$code-handover-local`로 플러그인 본체의 스킬을 호출한다.
