# Code Handover 기여 안내

## 문제 제보

실행한 스킬, 요청 문장, 예상 결과와 실제 결과를 적어주세요. 예를 들어 구성 요소를 빠뜨린 경우 어떤 선언과 진입점에서 그 구성 요소를 확인할 수 있는지 알려주세요. 재현이 필요하면 공개 예제나 작은 합성 저장소를 사용하고, 비공개 코드와 계정 정보는 제외해 주세요.

## 변경 제안

스킬 지침, 분석 도구, 문서 템플릿은 `plugins/code-handover/skills/`에 있습니다. 문서 형식을 바꾼다면 [문서 규격](plugins/code-handover/skills/code-handover/references/document-standard.md)과 사용 예시도 확인해 주세요.

PR에는 재현 방법, 확인한 결과, 실행 환경에서 더 확인할 항목을 적어주세요. 분석 정확도 변경은 입력 소스와 문서의 결과를 함께 제시하면 검토하기 쉽습니다.

## 테스트

단위 테스트는 `tests/`에 있고 합성 입력만 사용합니다. Python 3.9 이상이면 외부 패키지 없이 실행할 수 있으며, 시작 훅 테스트는 Node.js가 PATH에 있을 때만 실행됩니다.

```sh
python -m unittest discover -s tests
```

테스트는 대상 모듈별로 묶여 있습니다. 공통 준비 코드는 `tests/support.py`에 있습니다.

| 파일 | 다루는 범위 |
|---|---|
| `test_probe.py` | 프로젝트 탐색, 인용 검증, 진입점 목록, 미사용 Java 후보 |
| `test_web_links.py` | HTTP·Nuxt 요청 추적, 정책 상수, 배포 경로 |
| `test_handover.py` | 문서 저장·갱신, 실행 폴더, 근거 변경 감지, 기능 검증 |
| `test_benchmark.py` | 합성 주문 취소 소스에 대한 필수 연결·금지 결론 채점(`benchmarks/score_web_orders.py`) |
| `test_jsonout.py` | 한 줄당 레코드 출력과 많은 파일 목록의 디렉터리별 요약 |
| `test_hook.py` | 세션 시작 훅 안내와 작업 폴더 처리 |
| `test_package.py` | manifest 버전 일치, 마켓플레이스·훅 경로, 문서 링크, 문서에 적힌 명령과 CLI의 일치 |

동작을 바꾸면 해당 모듈에 회귀 사례를 추가해 주세요. 비공개 코드와 실제 서비스 경로는 테스트에 넣지 않습니다.

## 분석 도구 구조

`plugins/code-handover/skills/code-handover/scripts/`의 진입점은 `probe.py`(소스 탐색)와 `handover.py`(문서 저장·검증)입니다. 나머지 모듈은 아래 역할로 나뉩니다.

| 모듈 | 역할 |
|---|---|
| `source_scope.py`, `path_roles.py` | 분석할 파일 선택과 제외, 경로 역할 분류 |
| `web_links.py`, `nuxt_requests.py`, `route_traces.py`, `deployment_routes.py`, `spring_routes.py` | HTTP 요청과 처리기 연결, Nuxt 추적, Compose·Nginx 전달 경로 |
| `java_evidence.py`, `source_lex.py`, `unused_java.py` | Java·웹 소스의 근거 줄, 주석 구분, 미사용 후보 |
| `jsonout.py` | 들여쓰기 없이 레코드를 한 줄씩 내는 JSON 출력 |
| `note_state.py`, `markdown_links.py`, `document_render.py` | 노트 상태 추적, 링크 검사와 전달 검사, 고정 템플릿 렌더링 |
| `evidence_changes.py`, `feature_coverage.py` | 근거 변경 감지, 등록된 기능과 문서 설명의 대조 |
