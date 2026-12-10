"""Route registrations in Python, NestJS and Go are listed by the feature inventory."""

from pathlib import Path
import unittest

from support import WRITER, WorkspaceTestCase, make_files, run_cli
from decorator_routes import registrations

SOURCES = {
    "api/main.py": (
        'from fastapi import FastAPI\napp = FastAPI()\n\n'
        '@app.get("/items/{item_id}")\ndef read(item_id): ...\n\n'
        '# @app.get("/commented")\n'
        '@router.post("/items")\ndef create(): ...\n\n'
        '@app.route("/health", methods=["GET", "HEAD"])\ndef health(): ...\n\n'
        '@app.route("/login")\ndef login(): ...\n'),
    "shop/urls.py": 'urlpatterns = [\n    path("orders/<int:pk>/", views.order),\n    path("", views.home),\n]\n',
    "svc/orders.controller.ts": (
        "@Controller('orders')\nexport class OrdersController {\n  @Get()\n  list() {}\n\n"
        "  @Post(':id/cancel')\n  cancel() {}\n  // @Delete(':id')\n}\n"),
    "svc/main.go": 'r.GET("/ping", ping)\n// r.POST("/hidden", h)\nhttp.HandleFunc("POST /orders", create)\nhttp.HandleFunc("/static/", files)\n',
}


class DecoratorRouteTests(unittest.TestCase):
    def entries(self, name):
        return [entry for _, entry in registrations(Path(name), SOURCES[name].splitlines())]

    def test_python_decorators_list_methods_and_skip_comments(self):
        self.assertEqual(self.entries("api/main.py"),
                         ["GET /items/{item_id}", "POST /items", "GET /health", "HEAD /health", "GET /login"])

    def test_django_paths_only_in_urls_files(self):
        self.assertEqual(self.entries("shop/urls.py"), ["ANY /orders/<int:pk>", "ANY /"])
        self.assertEqual(list(registrations(Path("shop/views.py"), SOURCES["shop/urls.py"].splitlines())), [])

    def test_nest_controller_prefix_is_applied(self):
        self.assertEqual(self.entries("svc/orders.controller.ts"), ["GET /orders", "POST /orders/:id/cancel"])

    def test_go_router_calls_and_handlers(self):
        self.assertEqual(self.entries("svc/main.go"), ["GET /ping", "POST /orders", "ANY /static/"])


class InventoryTests(WorkspaceTestCase):
    def test_features_command_lists_them_as_routes_with_source_lines(self):
        for name, text in SOURCES.items():
            make_files(self.root, [name], text.encode())
        code, report, error = run_cli(WRITER, "features", "--root", str(self.root), ".")
        self.assertEqual(code, 0, error)
        routes = {(f["path"], f["line"], f["entry"]) for f in report["features"] if f["kind"] == "route"}
        self.assertIn(("api/main.py", 4, "GET /items/{item_id}"), routes)
        self.assertIn(("svc/orders.controller.ts", 6, "POST /orders/:id/cancel"), routes)
        self.assertIn(("svc/main.go", 1, "GET /ping"), routes)
        self.assertEqual(report["summary"]["by_kind"]["route"], len(routes))


if __name__ == "__main__":
    unittest.main()
