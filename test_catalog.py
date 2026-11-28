import unittest
from catalog import parse_csv, analyze, summarize, proposals, ai_payload, validate_order, prioritize
from types import SimpleNamespace
from unittest.mock import Mock

HEADER = "name,owner,description,classification\n"

class CatalogTests(unittest.TestCase):
    def test_score(self):
        rows = parse_csv(HEADER + "sales,Finance,Daily sales by region,internal\nstock,,Daily stock by location,internal\n")
        s = summarize(analyze(rows))
        self.assertEqual(s["score"], 87.5)
        self.assertEqual(s["fields"]["owner"], 50)
        self.assertEqual(s["needs_review"], 1)

    def test_empty(self):
        self.assertIsNone(summarize(analyze(parse_csv(HEADER)))["score"])

    def test_bad_schema(self):
        for raw in ["name,owner\na,b", HEADER + "a,b,c", HEADER + "a,b,c,d,e"]:
            with self.assertRaises(ValueError):
                parse_csv(raw)

    def test_duplicate(self):
        rows = parse_csv(HEADER + "Sales,a,Daily sales by region,public\nsales,b,Daily sales by region,public\n")
        self.assertTrue(all(x["duplicate"] for x in analyze(rows)))

    def test_privacy(self):
        items = proposals(analyze(parse_csv(HEADER + "secret_dataset,private_owner,,restricted\n")))
        self.assertEqual(ai_payload(items), [{"id": "1:description", "field": "description"}])

    def test_invalid_model_output(self):
        items = [{"id": "1:owner"}, {"id": "2:name"}]
        for raw in ['{"order":["1:owner","1:owner"]}', '{"order":["unknown","2:name"]}',
                    '{"order":["1:owner"]}', '{"order":[{},1]}', 'not json']:
            with self.assertRaises(ValueError):
                validate_order(raw, items)

    def test_valid_model_output(self):
        items = [{"id": "1:owner"}, {"id": "2:name"}]
        self.assertEqual(validate_order('{"order":["2:name","1:owner"]}', items), items[::-1])

    def test_mocked_api(self):
        items = [{"id": "1:owner", "field": "owner"}, {"id": "2:classification", "field": "classification"}]
        client = Mock()
        client.responses.create.return_value = SimpleNamespace(output_text='{"order":["2:classification","1:owner"]}')
        self.assertEqual(prioritize(items, client, "test"), items[::-1])
        self.assertEqual(client.responses.create.call_count, 1)

if __name__ == "__main__":
    unittest.main()
