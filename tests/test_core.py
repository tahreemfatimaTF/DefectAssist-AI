import copy
import json
import unittest
import unittest.mock
from pathlib import Path

from defectassist import core, ollama

NOTES = ("Demo shop build 4.2, Firefox on Windows 11. Opened the cart, then double clicked Place Order. "
         "Got two orders. Should only create one order. Happened 4 out of 5 tries.")
RAW = {
    "title": "Double clicked Place Order creates two orders",
    "steps_to_reproduce": ["Opened the cart", "Double clicked Place Order"],
    "expected_result": "Should only create one order", "actual_result": "Got two orders",
    "environment": "Firefox on Windows 11", "version": "build 4.2", "frequency": "4 out of 5 tries",
    "severity": "High", "severity_reason": "Duplicate orders are created.",
    "priority": "P1", "priority_reason": "Ordering is a main function.", "ambiguities": [],
}


def build(notes=NOTES, **changes):
    return core.build_report({**copy.deepcopy(RAW), **changes}, notes)


class ReportTests(unittest.TestCase):
    def test_grounded_report_is_complete(self):
        report = build()
        self.assertEqual(report["completeness"], {"passed": 10, "total": 10})
        self.assertEqual(report["removed_by_guardrail"], [])
        self.assertEqual(report["missing_information"], [])

    def test_invented_number_is_removed(self):
        report = build(version="build 9.9")
        self.assertEqual(report["version"], core.CLARIFY)
        self.assertIn("version", [m["field"] for m in report["missing_information"]])
        self.assertEqual(report["removed_by_guardrail"][0]["text"], "build 9.9")

    def test_number_must_match_whole_token(self):
        self.assertEqual(build(version="build 2")["version"], core.CLARIFY)

    def test_invented_environment_is_removed(self):
        self.assertEqual(build(environment="Safari on macOS laptop")["environment"], core.CLARIFY)

    def test_invented_step_is_removed_but_real_step_kept(self):
        report = build(steps_to_reproduce=["Opened the cart", "Logged in with administrator credentials"])
        self.assertEqual(report["steps_to_reproduce"], ["Opened the cart"])

    def test_expected_result_needs_stated_expectation(self):
        notes = "Opened the cart. Double clicked Place Order. Got two orders."
        self.assertEqual(build(notes, expected_result="One order placed")["expected_result"], core.CLARIFY)

    def test_unknown_is_missing_not_removed(self):
        report = build(environment="UNKNOWN")
        self.assertEqual(report["environment"], core.CLARIFY)
        self.assertEqual(report["removed_by_guardrail"], [])

    def test_frequency_is_quoted_from_notes_when_model_misses_it(self):
        report = build(frequency="UNKNOWN")
        self.assertEqual(report["frequency"], "4 out of 5 tries")
        self.assertEqual(report["filled_by_rule"], ["frequency"])

    def test_hedged_version_still_needs_clarification(self):
        report = build(NOTES + " Could be build 77 or 78.", version="77 or 78")
        self.assertEqual(report["version"], "77 or 78")
        self.assertEqual([m["field"] for m in report["missing_information"]], ["version"])

    def test_unknown_is_not_an_ambiguity(self):
        self.assertEqual(build(ambiguities=["UNKNOWN"])["ambiguities"], [])

    def test_malformed_model_output_is_safe(self):
        for raw in ({}, {k: None for k in RAW}, {k: 7 for k in RAW}, {k: [{}] for k in RAW}):
            report = core.build_report(raw, NOTES)
            self.assertEqual(report["severity"], core.CLARIFY)
            self.assertEqual(report["steps_to_reproduce"], [core.CLARIFY])
            core.to_markdown(report)

    def test_vague_terms_become_ambiguities(self):
        report = build(NOTES + " Sometimes it is slow.")
        self.assertEqual(len(report["ambiguities"]), 2)
        self.assertFalse(report["checklist"][-1]["passed"])

    def test_markdown_escapes_markup(self):
        text = core.to_markdown(build(title="Order <script> ![x](y) cart"))
        self.assertNotIn(" <script>", text)
        self.assertNotIn("![x]", text)

    def test_generate_validates_notes_and_warns(self):
        for bad in (None, "short", "x" * 5001):
            with self.assertRaises(ValueError):
                core.generate(bad, chat=lambda *a: self.fail("model called"))
        address = "qa" + "@" + "example.com"
        report, _ = core.generate(NOTES + " Sent by " + address, chat=lambda *a: (RAW, {}))
        self.assertIn("email address", report["privacy_warnings"][0])

    def test_scenarios_are_consistent(self):
        path = Path(__file__).parent.parent / "samples" / "scenarios.json"
        scenarios = json.loads(path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(scenarios), 3)
        for s in scenarios:
            self.assertFalse(set(s["present"]) & set(s["absent"]))
            for terms in s["present"].values():
                for term in terms:
                    self.assertIn(term, s["notes"].lower())


class OllamaTests(unittest.TestCase):
    def test_remote_host_is_refused(self):
        with unittest.mock.patch.dict("os.environ", {"DEFECTASSIST_OLLAMA_URL": "http://192.0.2.1:11434"}):
            with self.assertRaises(ollama.ModelError):
                ollama.base_url()

    def test_bad_answers_raise(self):
        for answer in ({"done_reason": "length"}, {}, {"message": {"content": "nope"}}, {"message": {"content": "[]"}}):
            with unittest.mock.patch.object(ollama, "_call", return_value=answer):
                with self.assertRaises(ollama.ModelError):
                    ollama.chat_json("s", "u", {})


if __name__ == "__main__":
    unittest.main()
