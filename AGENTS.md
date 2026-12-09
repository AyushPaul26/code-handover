# 개발 세션 인수인계

작업을 시작할 때 로컬 `.local/PLANNING_MEMORY.md`가 있으면 현재 단계와 결정 사항을 확인한다. 동작을 바꿀 때는 `tests/`의 단위 테스트를 실행하고, 로컬 `.local/tests/acceptance.md`의 해당 사례를 이전 결과와 대조한다.

실행 지침은 `plugins/code-handover/skills/`에 둔다. `.agents/skills/code-handover-local/`은 개발 체크아웃에서 `$code-handover-local`로 호출하는 진입점이다. Codex와 Claude Code는 같은 플러그인 디렉터리를 설치한다. 합성 입력만 쓰는 단위 테스트는 `tests/`에 두고 Git에 포함한다(`py -m unittest discover -s tests`). 인수 시험 기록, 정답표, 합성 서비스 소스와 실제 서비스를 다루는 스크립트는 로컬 `.local/tests/`에 보관하며 Git은 `.local/`을 제외한다. 실제 서비스의 소스, 시험에서 생성한 문서와 실행 로그는 프로젝트 밖에 둔다.

개발 계획과 기획 메모리는 Git에서 제외하는 `.local/`에 보관한다. 커밋에는 기능 구현, 플러그인 구성, 사용에 필요한 공개 문서를 포함한다. 시험을 수행할 때는 `.local/TEST_OUTPUT.md`가 있으면 출력 위치를 먼저 확인하고, 요청·관찰 결과·남은 확인 항목은 로컬 인수 시험 기록에 남긴다.
