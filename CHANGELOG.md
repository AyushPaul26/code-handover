# 변경 이력

형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/)를 따르고, 버전은 [유의적 버전](https://semver.org/lang/ko/)을 사용합니다.

## 0.2.0 · 2026-12-09

### 추가

- Nuxt 호출부에서 서버 처리기까지 브라우저와 서버 렌더링을 나눠 추적하는 `web-links --trace-routes`. Compose와 Nginx 선언을 함께 주면 전달 경로 후보를 대조합니다.
- 등록된 기능과 인수인계 문서의 설명을 대조하는 `handover.py features`와 기능 검증 절차.
- 선택한 범위의 진입 파일을 빠짐없이 나열하고 검토 여부를 확인하는 `probe.py feature-inventory`.
- 단위 테스트 공개(`tests/`)와 GitHub Actions 실행(Ubuntu·Windows, Python 3.9·3.13).
- 패키지 정합성 테스트: manifest 버전 일치, 마켓플레이스·훅 경로, 문서 링크, 문서에 적힌 명령과 CLI의 일치.
- README의 스택별 지원 범위 표와 기여 안내의 테스트 실행법.
- 이슈·PR 템플릿.
- 합성 주문 취소 소스(`benchmarks/web-orders`)와 채점기 `benchmarks/score_web_orders.py`. 필수 연결 8개와 하면 안 되는 결론 4개를 모델 없이 판정하고 단위 테스트가 이를 지킵니다.
- `probe.py feature-inventory`가 기본으로 Java 파일을 열어 파일 이름만으로는 보이지 않는 `@Scheduled`·`@EventListener`·메시지 리스너 클래스를 `background_entry`로, 매핑 어노테이션이 있는 클래스를 `server_handler`로 나열하고, 이름만 보고 분류한 인터페이스·엔티티에는 `declaration`을 표시합니다.
- `probe.py verify --anchors <json>`: 셸이 따옴표를 바꾸는 리터럴을 파일로 전달합니다.
- `handover.py features`가 `@RestController` 등 매핑이 있는 모든 Java 파일, JSX `onClick` 계열 처리기, 표현식이 든 JSP 폼 경로를 찾고 `summary`(종류별 개수, 항목이 많은 파일)를 제공합니다.
- 증거 상한으로 탐색이 중단되면 처리기를 찾지 못한 `web-links --trace-routes` 항목에 `search_stopped_at`을 표시합니다. 처리기가 없다는 결론과 탐색이 끝나지 않았다는 사실을 구분하기 위해서입니다.

### 변경

- `probe.py feature-inventory`는 기본으로 Java 파일을 열어 어노테이션을 읽고, `--names-only`로 이름만 보는 이전 동작을 고를 수 있습니다.
- `probe.py survey`가 `compose.prod.yml` 같은 Compose 변형과 `*.conf` 게이트웨이 설정을 배포 후보로 분류합니다.
- 기능 검토 결과가 25개를 넘는 목록은 총계와 사유별 개수로 줄여 보여 줍니다.
- 두 명령줄 도구의 JSON 출력을 들여쓰기 없이 레코드 한 줄씩 내고, 100개를 넘는 읽은 파일 목록은 디렉터리별 개수로 줄입니다. 대형 프로젝트의 `features` 출력이 약 30% 줄었습니다.
- `web-links --status`로 연결 상태별 출력을, `features --kind`로 종류별 출력을 고를 수 있습니다. 둘 다 생략된 개수를 결과에 남깁니다.
- 기능 검토 JSON에서 `*`가 든 키로 `unverified` 상태를 한 번에 지정할 수 있습니다. 근거가 필요한 상태는 항목마다 적어야 합니다.
- 환경 파일 읽기 거부와 인용 불일치 오류가 이유와 실제 줄 내용을 알려 줍니다.
- 작성 지침에 템플릿별 섹션 키 표, `--output` 위치, 이미지 직접 작성, 정확한 출력 폴더를 받았을 때 `destination`을 건너뛰는 방법, UI 액션이 많을 때의 검토 방법을 추가했습니다.
- 시작 훅이 클라이언트가 알려 주는 세션 작업 폴더를 우선 사용합니다. 입력이 없거나 깨졌거나 닫히지 않아도 멈추지 않고 훅이 실행된 폴더로 돌아갑니다.
- `probe.py`와 `handover.py`에서 경로 선택(`source_scope.py`), 경로 역할 분류(`path_roles.py`), 노트 상태(`note_state.py`), Markdown 링크 검사(`markdown_links.py`), 문서 렌더링(`document_render.py`)을 별도 모듈로 분리했습니다. 실제 서비스(TubeTen)에서 열여섯 개 명령의 출력이 분리 전과 같음을 확인했습니다.
- 두 manifest에 작성자·저장소·라이선스·키워드를 추가했습니다.
- `skills.sh`가 배포용 스킬을 찾도록 개발용 진입점 이름을 `code-handover-local`로 바꿨습니다.

## 0.1.0 · 2026-11-27

첫 공개 릴리스. 로컬 소스 분석과 Markdown 출력, Codex·Claude Code용 플러그인 구성, 인수인계·리뷰·감사 스킬, 세션 시작 훅, 근거 검증과 변경 감지를 포함합니다.
