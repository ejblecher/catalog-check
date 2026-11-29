import sqlite3
import unittest
from sql_audit import CHECKS, EXPECTED, build_database, run_demo


class SQLAuditTests(unittest.TestCase):
    def test_seeded_exceptions_exactly_match_reference(self):
        findings, counts = run_demo()
        self.assertEqual(findings, EXPECTED)
        self.assertEqual(counts["source_datasets"], 5000)
        self.assertEqual(counts["source_columns"], 100000)
        self.assertEqual(counts["warehouse"], 5000)  # count alone misses replaced IDs
        self.assertEqual(counts["warehouse_columns"], 99981)

    def test_clean_pipeline_has_no_exceptions(self):
        findings, counts = run_demo(False)
        self.assertEqual(findings, {name: [] for name in CHECKS})
        self.assertEqual(counts["source_columns"], counts["warehouse_columns"])
        self.assertEqual(counts["source_datasets"], counts["report"])

    def test_dataset_without_columns_detects_new_defect(self):
        conn = sqlite3.connect(":memory:")
        try:
            build_database(conn, inject=False)
            query = CHECKS["Dataset without columns"]
            self.assertEqual(conn.execute(query).fetchall(), [])
            conn.execute("DELETE FROM warehouse_columns WHERE dataset_id = 12")
            self.assertEqual(conn.execute(query).fetchall(), [(12,)])
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
