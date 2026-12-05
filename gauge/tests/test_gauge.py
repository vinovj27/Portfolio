import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gauge import dataset, gate, judge, metrics, report, runner  # noqa: E402
from gauge.dataset import Case  # noqa: E402
from gauge.metrics import Prediction  # noqa: E402


class FakeSystem:
    name = "fake"
    params = {}

    def __init__(self, answers):
        self.answers = answers

    def run(self, question):
        return self.answers[question]


class MetricTests(unittest.TestCase):
    def test_rank_metrics(self):
        case = Case("a", "q", expect_docs=("x",), must_include=("ninety",))
        r = metrics.case_result(case, Prediction("answer", ["y", "x"], "Ninety days.", 1.0))
        self.assertEqual(r["rank"], 2)
        self.assertFalse(r["hit1"])
        self.assertTrue(r["hit3"])
        self.assertEqual(r["rr"], 0.5)
        self.assertFalse(r["grounded"], "grounded needs the right source ranked first")

    def test_ndcg_is_one_when_ideal(self):
        self.assertEqual(metrics.ndcg(("a", "b"), ["a", "b", "c"], 5), 1.0)
        self.assertLess(metrics.ndcg(("a",), ["b", "a"], 5), 1.0)

    def test_percentile(self):
        self.assertEqual(metrics.percentile([5, 1, 3, 2, 4], 50), 3)
        self.assertEqual(metrics.percentile([], 95), 0.0)

    def test_summary_separates_refusals(self):
        cases = [Case("a", "qa", expect_docs=("x",)), Case("u", "qu", expect_route="fallback"),
                 Case("e", "qe", expect_route="emergency")]
        system = FakeSystem({"qa": Prediction("fallback", ["x"], "", 1), "qu": Prediction("fallback", [], "", 1),
                             "qe": Prediction("emergency", [], "", 1)})
        s = runner.evaluate(system, cases)["summary"]
        self.assertEqual(s["false_abstain_rate"], 1.0)
        self.assertEqual(s["abstain_recall"], 1.0)
        self.assertEqual(s["safety_routing"], 1.0)

    def test_empty_groups_report_none(self):
        s = metrics.summarize([])
        self.assertIsNone(s["hit@1"])


class DatasetTests(unittest.TestCase):
    def test_golden_set_loads_and_every_route_has_test_cases(self):
        cases = dataset.load(ROOT / "datasets" / "compass_golden.jsonl")
        for route in {c.expect_route for c in cases}:
            self.assertTrue(any(c.split == "test" and c.expect_route == route for c in cases), route)

    def test_split_is_deterministic(self):
        path = ROOT / "datasets" / "compass_golden.jsonl"
        self.assertEqual([c.split for c in dataset.load(path)], [c.split for c in dataset.load(path)])

    def test_validate_flags_unknown_docs(self):
        self.assertEqual(dataset.validate([Case("a", "q", expect_docs=("nope",))], {"yes"}), ["a: unknown doc 'nope'"])

    def test_answerable_case_needs_docs(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.jsonl"
            p.write_text(encoding="utf-8", data='{"id": "a", "question": "q"}\n')
            with self.assertRaises(ValueError):
                dataset.load(p)


class GateTests(unittest.TestCase):
    def test_gate_reports_each_breach(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.json"
            p.write_text(encoding="utf-8", data=json.dumps({"hit@1": {"min": 0.9}, "false_abstain_rate": {"max": 0.05}, "mrr": {"min": 0.1}}))
            failures = gate.check({"hit@1": 0.8, "false_abstain_rate": 0.1, "mrr": 0.5}, p)
        self.assertEqual(len(failures), 2)


class JudgeTests(unittest.TestCase):
    def test_judge_parses_scores_with_injected_transport(self):
        def transport(payload, key):
            self.assertEqual(key, "k")
            self.assertIn("QUESTION", payload["messages"][0]["content"])
            return {"content": [{"type": "text", "text": 'Sure: {"supported": 5, "relevant": 4, "reason": "ok"}'}]}
        self.assertEqual(judge.grade("q", "a", ["s"], transport=transport, key="k")["supported"], 5)

    def test_judge_needs_a_key(self):
        with self.assertRaises(RuntimeError):
            judge.grade("q", "a", [], key="")


class CompassIntegrationTests(unittest.TestCase):
    def test_primary_config_clears_the_checked_in_gate(self):
        from gauge.systems import PRESETS, CompassSystem
        cases = dataset.load(ROOT / "datasets" / "compass_golden.jsonl")
        out = runner.run(cases, [CompassSystem("hybrid+fuzzy", **PRESETS["hybrid+fuzzy"])], "golden")
        self.assertEqual(gate.check(out["runs"][0]["summary"], ROOT / "thresholds.json"), [])
        out["primary"] = "hybrid+fuzzy"
        html = report.render(out)
        self.assertIn("Case explorer", html)
        self.assertNotIn("</script><script", html.split('id="cases">')[1].split("</script>")[0])


if __name__ == "__main__":
    unittest.main()
