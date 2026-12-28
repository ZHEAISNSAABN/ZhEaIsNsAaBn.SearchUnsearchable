import pathlib
import sys
import unittest
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "search-unsearchable" / "scripts"))
from query_intake import intake, is_stuffed, main, validate

STUFFED = "female hairline shape aesthetics age 40 trichology natural hairline design women"


class IntakeTest(unittest.TestCase):
    def test_detects_stuffed(self) -> None:
        self.assertTrue(intake(STUFFED)["stuffed"])

    def test_short_query_not_stuffed(self) -> None:
        result = intake("hairline types chart")
        self.assertFalse(result["stuffed"])
        self.assertEqual(result["status"], "ok")

    def test_token_coverage_complete(self) -> None:
        result = intake(STUFFED)
        self.assertEqual(result["token_coverage"], 1.0)

    def test_dropped_tokens_have_reasons(self) -> None:
        result = intake("what is the best hairline shape for women over 40 years old today")
        self.assertTrue(result["dropped"])
        self.assertTrue(all(d["reason"] for d in result["dropped"]))
        self.assertEqual(result["token_coverage"], 1.0)

    def test_ambiguous_routes_to_model(self) -> None:
        result = intake(STUFFED, topic="authentic face")
        self.assertEqual(result["status"], "needs_model")
        self.assertIn("model_packet", result)
        self.assertIn("schema", result["model_packet"])

    def test_axes_matching(self) -> None:
        result = intake(
            "instamat licence download requirements linux windows gpu ram free",
            axes=["licence", "download", "requirements"],
        )
        matched = {p["axis"] for p in result["parts"] if p["axis"]}
        self.assertTrue(matched)

    def test_short_queries_for_axis_part(self) -> None:
        result = intake("hairline shape")
        queries = result["parts"][0]["short_queries"]
        self.assertIn("hairline shape types chart", queries)


class OneRuleTest(unittest.TestCase):
    def test_arabic_query_is_not_invisible(self) -> None:
        self.assertTrue(is_stuffed("شكل خط الشعر الطبيعي للنساء عمر اربعين تصميم كثافة"))
        self.assertFalse(is_stuffed("انواع خط الشعر"))

    def test_short_queries_are_never_stuffed(self) -> None:
        for part in intake(STUFFED)["parts"]:
            for query in part["short_queries"]:
                self.assertFalse(is_stuffed(query), query)
        self.assertEqual(intake("hairline types chart")["parts"][0]["short_queries"],
                         ["hairline types chart"])

    def test_validate_rejects_whole_query_as_one_part(self) -> None:
        tokens = STUFFED.split()
        result = validate({"original": STUFFED, "dropped": [],
                           "parts": [{"text": STUFFED, "axis": None, "tokens": tokens}]})
        self.assertFalse(result["valid"])
        split = validate({"original": STUFFED, "dropped": [], "parts": [
            {"text": "female", "axis": None, "tokens": tokens[:1]},
            {"text": "rest", "axis": None, "tokens": tokens[1:]}]})
        self.assertTrue(any("still stuffed" in e for e in split["errors"]))


class ValidateTest(unittest.TestCase):
    def good(self) -> Any:
        return {
            "original": STUFFED,
            "topic": "authentic face",
            "parts": [
                {"text": "female hairline shape", "axis": "shape",
                 "tokens": ["female", "hairline", "shape"]},
                {"text": "age 40 trichology", "axis": "age",
                 "tokens": ["aesthetics", "age", "40", "trichology"]},
                {"text": "natural hairline design women", "axis": "design",
                 "tokens": ["natural", "hairline", "design", "women"]},
            ],
            "dropped": [],
        }

    def test_accepts_good(self) -> None:
        self.assertTrue(validate(self.good())["valid"])

    def test_rejects_token_loss(self) -> None:
        payload = self.good()
        payload["parts"][0]["tokens"] = ["female", "hairline"]
        result = validate(payload)
        self.assertFalse(result["valid"])
        self.assertTrue(any("lost" in e for e in result["errors"]))

    def test_rejects_too_many_parts(self) -> None:
        payload = self.good()
        payload["parts"] = payload["parts"] * 2
        self.assertFalse(validate(payload)["valid"])

    def test_rejects_invented_tokens(self) -> None:
        payload = self.good()
        payload["parts"][0]["text"] = "female hairline quantum"
        result = validate(payload)
        self.assertFalse(result["valid"])
        self.assertTrue(any("invents" in e for e in result["errors"]))


if __name__ == "__main__":
    unittest.main()


class GateTest(unittest.TestCase):
    def test_gate_exit_2_stuffed_0_short(self) -> None:
        self.assertEqual(main([STUFFED, "--gate"]), 2)
        self.assertEqual(main(["hairline types chart", "--gate"]), 0)
