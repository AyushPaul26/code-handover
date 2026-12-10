"""`web-trace` on XML and markup: MyBatis mappers, deployment descriptors, ORM files, templates, entity safety."""

import unittest

from support import PROBE, WorkspaceTestCase, make_files, run_cli

MAPPER = ('<mapper namespace="shop.OrderMapper">\n  <select id="find">select 1</select>\n'
          '  <update id="cancel">update orders set status = 1</update>\n</mapper>\n')
WEB_XML = ('<web-app>\n  <servlet>\n    <servlet-name>orders</servlet-name>\n'
           '    <servlet-class>shop.OrderServlet</servlet-class>\n  </servlet>\n'
           '  <servlet-mapping>\n    <servlet-name>orders</servlet-name>\n'
           '    <url-pattern>/orders/*</url-pattern>\n  </servlet-mapping>\n</web-app>\n')
ORM = ('<entity-mappings>\n  <entity class="shop.Order"/>\n'
       '  <named-query name="Order.open"/>\n</entity-mappings>\n')
TEMPLATE = ('<form th:action="@{/orders/cancel}" method="post"><button>x</button></form>\n'
            '<!-- <form action="/commented"> -->\n<button hx-post="/orders/htmx">y</button>\n')
ENTITY = '<!DOCTYPE m [<!ENTITY x "y">]>\n<mapper namespace="a.B"><select id="s">&x;</select></mapper>\n'


class WebTraceMarkupTests(WorkspaceTestCase):
    def trace(self, name, text):
        make_files(self.root, [name], text.encode())
        _, report, _ = run_cli(PROBE, "--root", str(self.root), "web-trace", name)
        return report

    def rows(self, report):
        return {(row["line"], row["kind"], row["anchor"]) for row in report["hints"]}

    def test_a_mybatis_mapper_lists_each_statement_with_its_namespace(self):
        rows = self.rows(self.trace("m/OrderMapper.xml", MAPPER))
        self.assertLessEqual({(2, "mapper_xml", "shop.OrderMapper.find (select)"),
                              (3, "mapper_xml", "shop.OrderMapper.cancel (update)")}, rows)

    def test_a_deployment_descriptor_lists_servlet_names_classes_and_url_patterns(self):
        texts = {text for _, kind, text in self.rows(self.trace("web/web.xml", WEB_XML)) if kind == "web_xml"}
        self.assertEqual(texts, {"servlet/servlet-name=orders", "servlet/servlet-class=shop.OrderServlet",
                                 "servlet-mapping/servlet-name=orders", "servlet-mapping/url-pattern=/orders/*"})

    def test_orm_mapping_files_list_entities_and_named_queries(self):
        rows = self.rows(self.trace("meta/orm.xml", ORM))
        self.assertLessEqual({(2, "orm_xml", "shop.Order"), (3, "orm_xml", "Order.open")}, rows)

    def test_template_actions_are_listed_and_commented_markup_is_ignored(self):
        texts = {text for _, kind, text in self.rows(self.trace("t/cancel.html", TEMPLATE)) if kind == "view"}
        self.assertIn("form th:action=@{/orders/cancel}", texts)
        self.assertIn("form method=post", texts)
        self.assertIn("button hx-post=/orders/htmx", texts)
        self.assertFalse([text for text in texts if "commented" in text])

    def test_xml_entity_declarations_are_refused_and_the_file_is_reported_as_skipped(self):
        report = self.trace("m/Evil.xml", ENTITY)
        self.assertEqual(report["hints"], [])
        self.assertIn("m/Evil.xml", str(report["coverage"]["skipped"]))

    def test_malformed_xml_is_skipped_with_its_line_number(self):
        report = self.trace("m/Broken.xml", "<mapper>\n<select>\n")
        self.assertEqual(report["hints"], [])
        self.assertIn("XML line", str(report["coverage"]["skipped"]))


if __name__ == "__main__":
    unittest.main()
