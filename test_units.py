import json
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


@unittest.skipUnless(shutil.which("osascript"), "JavaScriptCore is unavailable")
class GeometryUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / "units.js").read_text(encoding="utf-8")
        harness = r"""
JSON.stringify({
  boxesAtFiveFeet: GeometryUnits.feetToBoxes(7.5, 5),
  feetAtFiveFeet: GeometryUnits.boxesToFeet(1.5, 5),
  boxesAtFourFeet: GeometryUnits.feetToBoxes(7.5, 4),
  feetAtFourFeet: GeometryUnits.boxesToFeet(1.875, 4),
  oldSettings: GeometryUnits.normalizeSettings({
    minSpacingFt: 3,
    maxSpeedFtPerSec: 6,
  }),
})
"""
        completed = subprocess.run(
            ["osascript", "-l", "JavaScript", "-e", f"{source}\n{harness}"],
            check=True,
            capture_output=True,
            text=True,
        )
        cls.results = json.loads(completed.stdout.strip())

    def test_feet_and_boxes_convert_with_five_foot_boxes(self):
        self.assertAlmostEqual(self.results["boxesAtFiveFeet"], 1.5)
        self.assertAlmostEqual(self.results["feetAtFiveFeet"], 7.5)

    def test_feet_and_boxes_convert_with_four_foot_boxes(self):
        self.assertAlmostEqual(self.results["boxesAtFourFeet"], 1.875)
        self.assertAlmostEqual(self.results["feetAtFourFeet"], 7.5)

    def test_old_settings_default_to_feet_and_five_foot_boxes(self):
        self.assertEqual(self.results["oldSettings"], {"unit": "ft", "boxFt": 5})
