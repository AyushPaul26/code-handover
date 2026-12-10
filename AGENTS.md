# 개발 안내

실행 지침은 `plugins/code-handover/skills/`에 둔다. `.agents/skills/code-handover-local/`은 개발 체크아웃에서 `$code-handover-local`로 호출하는 진입점이다. Codex와 Claude Code는 같은 플러그인 디렉터리를 설치한다.

동작을 바꿀 때는 `tests/`의 단위 테스트를 실행한다. 테스트는 합성 입력만 사용하고 Git에 포함한다.

```sh
py -m unittest discover -s tests
```

실제 서비스의 소스와 그로부터 만든 문서, 실행 로그는 저장소에 두지 않는다. 자세한 기준은 [CONTRIBUTING.md](CONTRIBUTING.md)를 따른다.
