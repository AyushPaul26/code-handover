# Code Handover 설치

이 저장소의 `plugins/code-handover/`가 두 클라이언트에서 설치하는 패키지다. Python 3.9 이상이면 코드 탐색 보조 도구를 쓸 수 있다. 세션 시작 훅을 실행하는 환경에는 `node`가 PATH에 있어야 한다.

## Codex

저장소를 내려받고 루트 폴더에서 로컬 마켓플레이스를 등록한다.

```sh
codex plugin marketplace add .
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

스킬 뒤에 분석할 로컬 경로와 요청을 함께 적는다. 세션 시작 훅은 현재 작업 폴더의 `docs/<프로젝트명>_code-handover/index.md`를 찾고, 해당 인덱스가 없으면 기존 `docs/code-handover/index.md`를 찾는다. 인덱스가 있으면 관련 요청에 참고할 위치를 안내한다. 인덱스 본문 확인과 소스 분석은 실제 작업 요청에서 진행한다.

개발 저장소를 Codex에서 직접 열면 기존 `$code-handover`도 플러그인 본체의 스킬에 연결된다.
