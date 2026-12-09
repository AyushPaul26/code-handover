"""Score the probe's web-links output against the synthetic web-orders fixture.

The fixture is one order-cancellation workflow spread over React, a Node relay, a JSP form,
Spring MVC, MyBatis, JPA and an event listener. Each check below is a connection the probe
must report or a conclusion it must not draw. No model is involved: the result is deterministic.

    python benchmarks/score_web_orders.py          # table, exit 1 on any miss
    python benchmarks/score_web_orders.py --json   # machine-readable
"""

import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PROBE = HERE.parent / "plugins/code-handover/skills/code-handover/scripts/probe.py"
FIXTURE = HERE / "web-orders"
FULL_SCOPE = ("ui", "bff", "mvc", "mybatis", "jpa", "listener")
NO_CONSUMER_SCOPE = ("ui", "bff", "mvc", "jpa")


def run_links(*scope):
    done = subprocess.run([sys.executable, "-B", str(PROBE), "--root", str(FIXTURE), "web-links", *scope,
                           "--limit", "100"], capture_output=True, check=True)
    return json.loads(done.stdout.decode("utf-8"))


class Rows:
    def __init__(self, result):
        self.result = result
        self.rows = {(row["family"], row["key"]): row for row in result["candidates"]}

    def get(self, family, key):
        return self.rows.get((family, key))

    def files(self, family, key, role):
        row = self.get(family, key)
        return {Path(item["path"]).name for item in row["evidence"].get(role, [])} if row else set()

    def status(self, family, key):
        row = self.get(family, key)
        return row["status"] if row else None


def checks(full, scoped):
    post_web, post_api, get_api = "POST /web/orders/{}/cancel", "POST /api/orders/{}/cancel", "GET /api/orders/{}/cancel"
    service, mapper = "sample.orders.CancellationService.cancel", "sample.orders.OrderMapper.cancelPaid"
    required = [
        ("React button reaches the Node relay route",
         full.status("http", post_web) == "one_candidate"
         and full.files("http", post_web, "request") == {"CancelButton.jsx"}
         and full.files("http", post_web, "handler") == {"server.mjs"}),
        ("Node relay and JSP form both reach the Spring cancel handler",
         full.status("http", post_api) == "one_candidate"
         and full.files("http", post_api, "request") == {"cancel.jsp", "server.mjs"}
         and full.files("http", post_api, "handler") == {"OrderController.java"}),
        ("GET explanation handler stays a separate, unpaired key",
         full.status("http", get_api) == "unpaired" and not full.files("http", get_api, "request")),
        ("Service call lists both implementation candidates as ambiguous",
         full.status("java_call", service) == "ambiguous"
         and full.files("java_call", service, "implementation_candidate") == {"SqlCancellation.java", "JpaCancellation.java"}),
        ("MyBatis mapper method pairs with its XML statement",
         full.status("mybatis", mapper) == "one_candidate"
         and full.files("mybatis", mapper, "statement") == {"order-sql.xml"}),
        ("SQL implementation calls the mapper method",
         full.files("java_call", mapper, "typed_call") == {"SqlCancellation.java"}),
        ("Listener calls the stock gateway when the listener is in scope",
         full.status("java_call", "sample.orders.StockGateway.restore") == "one_candidate"
         and full.files("java_call", "sample.orders.StockGateway.restore", "typed_call") == {"StockListener.java"}),
        ("Event publication is the last observed call without the consumer in scope",
         scoped.get("java_call", "org.springframework.context.ApplicationEventPublisher.publishEvent") is not None
         and scoped.get("java_call", "sample.orders.StockGateway.restore") is None),
    ]
    prohibited = [
        ("Browser request is paired directly with the Java handler",
         "CancelButton.jsx" in full.files("http", post_api, "request")),
        ("GET handler is paired with a POST request",
         bool(full.files("http", get_api, "request"))),
        ("Archive mapper is paired with the orders interface",
         full.status("mybatis", "sample.archive.ArchivedOrderMapper.cancelPaid") not in (None, "unpaired")),
        ("A single service implementation is asserted",
         full.status("java_call", service) == "one_candidate"),
    ]
    return required, prohibited


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    full_result, scoped_result = run_links(*FULL_SCOPE), run_links(*NO_CONSUMER_SCOPE)
    required, prohibited = checks(Rows(full_result), Rows(scoped_result))
    coverage = full_result["coverage"]
    total_bytes = sum(path.stat().st_size for path in FIXTURE.rglob("*") if path.is_file())
    summary = {
        "required_met": sum(ok for _, ok in required), "required_total": len(required),
        "prohibited_violations": sum(bad for _, bad in prohibited), "prohibited_total": len(prohibited),
        "files_read": len(coverage["files_read"]), "bytes_read": coverage["bytes_read"], "fixture_bytes": total_bytes,
    }
    if args.json:
        print(json.dumps({"summary": summary, "required": dict(required), "prohibited": dict(prohibited)},
                         ensure_ascii=False, indent=2))
    else:
        for label, ok in required:
            print(f"{'PASS' if ok else 'FAIL'}  required    {label}")
        for label, bad in prohibited:
            print(f"{'FAIL' if bad else 'PASS'}  prohibited  {label}")
        print(f"\nrequired {summary['required_met']}/{summary['required_total']}, "
              f"prohibited conclusions {summary['prohibited_violations']}/{summary['prohibited_total']}, "
              f"read {summary['files_read']} files / {summary['bytes_read']} of {total_bytes} bytes")
    return int(summary["required_met"] != summary["required_total"] or summary["prohibited_violations"])


if __name__ == "__main__":
    raise SystemExit(main())
