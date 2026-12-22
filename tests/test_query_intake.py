import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "search-unsearchable" / "scripts"))
from query_intake import intake, validate

STUFFED = "female hairline shape aesthetics age 40 trichology natural hairline design women"


class IntakeTest(unittest.TestCase):
    def test_detects_stuffed(self):
        self.assertTrue(intake(STUFFED)["stuffed"])

    def test_short_query_not_stuffed(self):
        result = intake("hairline types chart")
        self.assertFalse(result["stuffed"])
        self.assertEqual(result["status"], "ok")

    def test_token_coverage_complete(self):
        result = intake(STUFFED)
        self.assertEqual(result["token_coverage"], 1.0)

    def test_dropped_tokens_have_reasons(self):
        result = intake("what is the best hairline shape for women over 40 years old today")
        self.assertTrue(result["dropped"])
        self.assertTrue(all(d["reason"] for d in result["dropped"]))
        self.assertEqual(result["token_coverage"], 1.0)

    def test_ambiguous_routes_to_model(self):
        result = intake(STUFFED, topic="authentic face")
        self.assertEqual(result["status"], "needs_model")
        self.assertIn("model_packet", result)
        self.assertIn("schema", result["model_packet"])

    def test_axes_matching(self):
        result = intake(
            "instamat licence download requirements linux windows gpu ram free",
            axes=["licence", "download", "requirements"],
        )
        matched = {p["axis"] for p in result["parts"] if p["axis"]}
        self.assertTrue(matched)

    def test_short_queries_for_axis_part(self):
        result = intake("hairline shape")
        queries = result["parts"][0]["short_queries"]
        self.assertIn("hairline shape types chart", queries)


class ValidateTest(unittest.TestCase):
    def good(self):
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

    def test_accepts_good(self):
        self.assertTrue(validate(self.good())["valid"])

    def test_rejects_token_loss(self):
        payload = self.good()
        payload["parts"][0]["tokens"] = ["female", "hairline"]
        result = validate(payload)
        self.assertFalse(result["valid"])
        self.assertTrue(any("lost" in e for e in result["errors"]))

    def test_rejects_too_many_parts(self):
        payload = self.good()
        payload["parts"] = payload["parts"] * 2
        self.assertFalse(validate(payload)["valid"])

    def test_rejects_invented_tokens(self):
        payload = self.good()
        payload["parts"][0]["text"] = "female hairline quantum"
        result = validate(payload)
        self.assertFalse(result["valid"])
        self.assertTrue(any("invents" in e for e in result["errors"]))


if __name__ == "__main__":
    unittest.main()
