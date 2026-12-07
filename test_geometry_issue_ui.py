import json
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


@unittest.skipUnless(shutil.which("osascript"), "JavaScriptCore is unavailable")
class GeometryIssueUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "geometry-issue-ui.js").read_text(encoding="utf-8")

    def run_javascript(self, harness):
        completed = subprocess.run(
            ["osascript", "-l", "JavaScript", "-e", f"{self.source}\n{harness}"],
            check=True,
            capture_output=True,
            text=True,
        )
        return json.loads(completed.stdout.strip())

    def test_groups_transition_issues_under_the_arriving_formation(self):
        result = self.run_javascript(
            r"""
const issues = [
  {kind: "spacing", formationIndex: 0, id: "spacing-a"},
  {kind: "spacing", formationIndex: 1, id: "spacing-b"},
  {kind: "sprint", fromFormationIndex: 0, toFormationIndex: 1, id: "travel-a"},
  {kind: "data", fromFormationIndex: 1, id: "travel-b"},
];
const groups = GeometryIssueUI.groupByFormation(
  issues,
  [{name: "Formation 1"}, {name: "Formation 2"}],
);
JSON.stringify(groups.map((group) => ({
  name: group.name,
  kinds: group.issues.map((issue) => issue.kind),
})));
"""
        )
        self.assertEqual(
            result,
            [
                {"name": "Formation 1", "kinds": ["spacing"]},
                {"name": "Formation 2", "kinds": ["spacing", "sprint", "data"]},
            ],
        )

    def test_dismissal_survives_refresh_until_issue_geometry_changes(self):
        result = self.run_javascript(
            r"""
const state = {
  stage: {widthFt: 40, depthFt: 30},
  formations: [{positions: {
    d01: {x: 0.2, y: 0.2},
    d02: {x: 0.25, y: 0.2},
  }}],
};
const issue = {
  kind: "spacing",
  formationIndex: 0,
  dancerIds: ["d01", "d02"],
  limitFt: 3,
};
const dismissed = new Set([
  GeometryIssueUI.spacingKey(issue, state, "performance-1"),
]);
const hidden = GeometryIssueUI.withoutDismissed(
  [issue], state, "performance-1", dismissed,
).length;
GeometryIssueUI.pruneDismissed(
  dismissed,
  [{issues: [issue], state}],
  "performance-1",
);
const stillHidden = GeometryIssueUI.withoutDismissed(
  [issue], state, "performance-1", dismissed,
).length;
state.formations[0].positions.d02.x = 0.3;
GeometryIssueUI.pruneDismissed(
  dismissed,
  [{issues: [issue], state}],
  "performance-1",
);
const shownAfterChange = GeometryIssueUI.withoutDismissed(
  [issue], state, "performance-1", dismissed,
).length;
JSON.stringify({hidden, stillHidden, shownAfterChange, remainingDismissals: dismissed.size});
"""
        )
        self.assertEqual(
            result,
            {"hidden": 0, "stillHidden": 0, "shownAfterChange": 1, "remainingDismissals": 0},
        )

