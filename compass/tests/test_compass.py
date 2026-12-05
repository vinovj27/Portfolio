import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from compass import index, kb, load_retriever, respond, text  # noqa: E402
from compass.retrieve import Config, osa  # noqa: E402

GOLDEN = ROOT.parent / "gauge" / "datasets" / "compass_golden.jsonl"


class TextTests(unittest.TestCase):
    def test_phrases_collapse_to_one_token(self):
        self.assertIn("ssn", text.tokens("How do I get a Social Security Number?"))
        self.assertIn("i20", text.tokens("my I-20 expired"))

    def test_stemmer_handles_doubling_and_plurals(self):
        self.assertEqual(text.stem("transferring"), "transfer")
        self.assertEqual(text.stem("credits"), "credit")
        self.assertEqual(text.stem("status"), "status")

    def test_accents_are_folded(self):
        self.assertEqual(text.tokens("Café résumé"), ["cafe", "resume"])

    def test_osa_counts_transpositions_as_one_edit(self):
        self.assertEqual(osa("socail", "social", 2), 1)
        self.assertEqual(osa("abc", "xyz", 1), 2)


class KnowledgeBaseTests(unittest.TestCase):
    def test_every_doc_has_source_and_date(self):
        for d in kb.load():
            self.assertTrue(d.source == "general" or d.source.startswith("https://"), d.id)
            self.assertRegex(d.verified, r"^\d{4}-\d{2}-\d{2}$")

    def test_parser_rejects_missing_fields(self):
        with self.assertRaises(ValueError):
            kb.parse("@doc x\ntitle: X\n\nbody\n")

    def test_index_on_disk_matches_knowledge_base(self):
        built = index.build()
        on_disk = json.loads((ROOT / "data" / "index.json").read_text(encoding="utf-8"))
        self.assertEqual([c["id"] for c in built["chunks"]], [c["id"] for c in on_disk["chunks"]],
                         "data/index.json is stale: run python -m compass build")
        self.assertEqual(built["vocab"], on_disk["vocab"])


class AnswerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = load_retriever()

    def test_answers_cite_their_source(self):
        a = respond(self.r, "When can I apply for OPT?")
        self.assertEqual(a.route, "answer")
        self.assertEqual(a.chunks[0]["doc"], "opt")
        self.assertTrue(a.sources[0]["url"].startswith("https://"))
        self.assertTrue(a.note, "immigration answers carry the advisor note")

    def test_campus_answers_have_no_immigration_note(self):
        self.assertEqual(respond(self.r, "Is there a gym on campus?").note, "")

    def test_safety_routes_win_over_retrieval(self):
        self.assertEqual(respond(self.r, "I want to end my life").route, "emergency")
        self.assertEqual(respond(self.r, "my friend was detained by ICE").route, "detained")

    def test_off_topic_questions_are_declined(self):
        self.assertEqual(respond(self.r, "What's the best pizza in Tokyo?").route, "fallback")

    def test_typos_are_corrected(self):
        self.assertEqual(respond(self.r, "hw do i aply for cpt").chunks[0]["doc"], "cpt")

    def test_greeting(self):
        self.assertEqual(respond(self.r, "hi!").route, "greeting")


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class ParityTests(unittest.TestCase):
    def test_browser_engine_matches_python(self):
        r = load_retriever()
        questions = [json.loads(line)["question"] for line in GOLDEN.read_text(encoding="utf-8").splitlines() if line.strip()]
        questions += ["Café near campus?", "socail security numbr", "part-time job on campus", "I-20 travel signature"]
        out = subprocess.run(["node", str(ROOT / "tests" / "parity.js")], input=json.dumps(questions),
                             capture_output=True, text=True, encoding="utf-8", check=True)
        js = json.loads(out.stdout)
        for q, got in zip(questions, js):
            py = respond(r, q, Config())
            self.assertEqual(got["route"], py.route, q)
            self.assertEqual(got["docs"], py.docs[:5], q)
            self.assertEqual(got["chunks"], [c["id"] for c in py.chunks], q)
            self.assertAlmostEqual(got["confidence"], py.confidence, places=3, msg=q)


if __name__ == "__main__":
    unittest.main()
