import unittest
from pathlib import Path
from audit import audit, read_catalog


class AuditTests(unittest.TestCase):
    def test_sample(self):
        rows = read_catalog(Path(__file__).with_name('sample_catalog.csv'))
        self.assertEqual(len(rows), 5)
        self.assertEqual([x['row'] for x in audit(rows)], [3, 4, 5])

    def test_valid(self):
        self.assertEqual(audit([dict(name='sales', owner='Finance',
            description='Daily revenue by region', classification='Internal')]), [])

    def test_blank_fields(self):
        findings = audit([dict(name='', owner=' ', description='', classification='unknown')])
        self.assertEqual(len(findings[0]['issues']), 4)

    def test_empty_catalog(self):
        self.assertEqual(audit([]), [])


if __name__ == '__main__':
    unittest.main()
