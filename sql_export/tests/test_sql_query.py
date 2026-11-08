# Copyright (C) 2015 Akretion (<http://www.akretion.com>)
# @author: Florian da Costa
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

import base64

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestExportSqlQuery(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sql_export_obj = cls.env["sql.export"]
        cls.wizard_obj = cls.env["sql.file.wizard"]
        cls.category = cls.env["res.partner.category"].create({"name": "SQL Test"})
        cls.partner = cls.env["res.partner"].create(
            {"name": "SQL Export Test", "category_id": [(4, cls.category.id)]}
        )
        cls.sql_report_demo = cls.sql_export_obj.create(
            {"name": "Export Partners", "query": "SELECT name, street FROM res_partner;"}
        )
        cls.sql_report_demo.button_validate_sql_expression()
        cls.query_with_params = cls.sql_export_obj.create(
            {
                "name": "Export Partners With Variables",
                "query": """SELECT p.id FROM res_partner p
                    JOIN res_partner_res_partner_category_rel rel ON rel.partner_id = p.id
                    WHERE p.create_date > %(Date)s AND p.id = %(ID)s
                    AND rel.category_id in %(Categories)s""",
                "query_properties_definition": [
                    {"name": "630eca383bc142e6", "type": "date", "string": "Date"},
                    {"name": "907ac618eccbab74", "type": "integer", "string": "ID"},
                    {"name": "ec0556e22932334b", "type": "many2many",
                     "string": "Categories", "comodel": "res.partner.category"},
                ],
            }
        )

    def test_sql_query(self):
        wizard = self.wizard_obj.create(
            {
                "sql_export_id": self.sql_report_demo.id,
            }
        )
        wizard.export_sql()
        export = base64.b64decode(wizard.binary_file).decode("utf-8")
        self.assertEqual(export.split(";")[0], "name")
        self.assertIn("SQL Export Test", export)

    def test_prohibited_queries(self):
        prohibited_queries = [
            "upDaTe res_partner SET name = 'test' WHERE id = 1",
            "DELETE FROM sql_export WHERE name = 'test';",
            "  DELETE FROM sql_export WHERE name = 'test'   ;",
            """DELETE
            FROM
            sql_export
            WHERE name = 'test'
            """,
        ]
        for query in prohibited_queries:
            with self.assertRaises(UserError):
                sql_export = self.sql_export_obj.create(
                    {"name": "test_prohibited", "query": query}
                )
                sql_export.button_validate_sql_expression()

    def test_authorized_queries(self):
        authorized_queries = [
            "SELECT create_date FROM res_partner",
        ]

        for query in authorized_queries:
            sql_export = self.sql_export_obj.create(
                {"name": "test_authorized", "query": query}
            )
            sql_export.button_validate_sql_expression()
            self.assertEqual(
                sql_export.state, "sql_valid", "%s is a valid request" % query
            )

    def test_sql_query_with_params(self):
        query = self.query_with_params
        query.write({"state": "sql_valid"})
        categ_id = self.category.id
        wizard = self.wizard_obj.create(
            {
                "sql_export_id": query.id,
            }
        )
        wizard.write(
            {
                "query_properties": [
                    {
                        "name": "630eca383bc142e6",
                        "string": "Date",
                        "type": "date",
                        "default": "",
                        "value": "2023-02-03",
                    },
                    {
                        "name": "ec0556e22932334b",
                        "string": "Categories",
                        "type": "many2many",
                        "default": False,
                        "comodel": "res.partner.category",
                        "domain": False,
                        "value": [[categ_id, self.category.name]],
                    },
                    {
                        "name": "907ac618eccbab74",
                        "string": "ID",
                        "type": "integer",
                        "default": False,
                        "value": self.partner.id,
                    },
                ]
            }
        )
        wizard.export_sql()
        export = base64.b64decode(wizard.binary_file)
        self.assertIn(str(self.partner.id).encode(), export)
