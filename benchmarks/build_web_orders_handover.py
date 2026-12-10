"""Build a small tracked handover for the synthetic web-orders service.

    python benchmarks/build_web_orders_handover.py <destination folder>

Copies the fixture to ``<destination>/src`` and saves a handover with four tracked claims under
``<destination>/src/docs/...``. Prints the handover folder. Used by the tests and by CI to exercise
`check`, the scorer, the mutation test and the GitHub Action on a known-good document.
"""

from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "plugins/code-handover/skills/code-handover/scripts"))

from handover import save  # noqa: E402

FIXTURE = HERE / "web-orders"
RUN = "docs/orders_code-handover/orders_20261210090000"

INDEX = "# 주문 취소 인수인계\n\n주문 취소는 [취소 흐름](details/flows/cancel.md)에서 따라간다.\n"
FLOW = (
    "# 주문 취소\n\n"
    "`ui/CancelButton.jsx:3`의 버튼이 `/web/orders/{id}/cancel`을 POST하면 "
    "`bff/server.mjs:6`의 Node 중계가 `/api/orders/{id}/cancel`로 넘긴다. "
    "`mvc/OrderController.java:15`가 요청을 받아 실패하면 409를 돌려준다.\n\n"
    "서비스 구현은 `mybatis/SqlCancellation.java`와 `jpa/JpaCancellation.java:12`이며 "
    "`@Profile`(프로필)로 갈린다. JPA 구현은 저장 뒤 `OrderCanceled`를 발행하고 "
    "`listener/StockListener.java`가 재고를 복원한다.\n\n"
    "[인수인계 첫 장으로](../../index.md)\n")


def span(root, path, first, last):
    lines = (root / path).read_text(encoding="utf-8").split("\n")
    return {"path": path, "line": first, "text": "\n".join(lines[first - 1:last])}


def build(destination):
    source = Path(destination).resolve() / "src"
    shutil.copytree(FIXTURE, source)
    out = source / RUN
    save(out, source, {"documents": {
        "index.md": {"body": INDEX},
        "details/flows/cancel.md": {"body": FLOW, "claims": {
            "버튼이 중계 경로를 호출한다": [span(source, "ui/CancelButton.jsx", 3, 3)],
            "중계가 Spring으로 전달한다": [span(source, "bff/server.mjs", 6, 9)],
            "실패하면 409": [span(source, "mvc/OrderController.java", 15, 18)],
            "JPA 구현이 이벤트를 발행한다": [span(source, "jpa/JpaCancellation.java", 12, 15)],
        }},
    }})
    return source, out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(build(sys.argv[1])[1])
