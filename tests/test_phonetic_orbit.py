import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "search-unsearchable" / "scripts"))
from phonetic_orbit import normalize, orbit, soundex


class OrbitTest(unittest.TestCase):
    def variants(self, name):
        return {e["variant"] for e in orbit(name, limit=60)}

    def test_erraseal_orbit_reaches_occupied_spellings(self):
        v = self.variants("Erraseal")
        self.assertIn("eraseal", v)
        self.assertIn("aeraseal", v)

    def test_exact_excluded_and_rules_logged(self):
        entries = orbit("erraseal")
        self.assertNotIn("erraseal", {e["variant"] for e in entries})
        self.assertTrue(all(e["rules"] for e in entries))

    def test_limit_respected(self):
        self.assertLessEqual(len(orbit("threshold", limit=10)), 10)

    def test_soundex_homophones_match(self):
        self.assertEqual(soundex("erraseal"), soundex("eraseal"))

    def test_normalize_strips_non_letters(self):
        self.assertEqual(normalize("Slop-Threshold!"), "slopthreshold")


if __name__ == "__main__":
    unittest.main()
