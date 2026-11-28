import unittest
from evaluation import baseline, case_items, evaluate, pairwise_accuracy

class EvaluationTests(unittest.TestCase):
    def test_baseline(self):
        self.assertEqual([r["Rules"] for r in evaluate()], [1, 1, 1])

    def test_reverse_order(self):
        items = case_items(["owner", "description"])
        relevance = {"owner": 2, "description": 1}
        self.assertEqual(pairwise_accuracy(items, relevance), 1)
        self.assertEqual(pairwise_accuracy(items[::-1], relevance), 0)

    def test_ties(self):
        self.assertIsNone(pairwise_accuracy(case_items(["owner", "name"]), {"owner": 1, "name": 1}))
