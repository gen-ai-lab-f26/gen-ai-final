import json
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


@unittest.skipUnless(shutil.which("osascript"), "JavaScriptCore is unavailable")
class PerformanceLibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "performance-library.js").read_text(encoding="utf-8")

    def run_javascript(self, harness):
        completed = subprocess.run(
            [
                "osascript",
                "-l",
                "JavaScript",
                "-e",
                f"{self.source}\n{make_storage_helper()}\n{harness}",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return json.loads(completed.stdout.strip())

    def test_migrates_existing_show_before_removing_legacy_key(self):
        result = self.run_javascript(
            r"""
const storage = {
  values: {"blockr-current-show-v1": JSON.stringify({
    state: {performanceName: "Legacy show", dancers: [{id: "d01"}], formations: [{}]},
    selectedFormationIndex: 2,
  })},
  get length() { return Object.keys(this.values).length; },
  key(index) { return Object.keys(this.values)[index] ?? null; },
  getItem(key) { return this.values[key] ?? null; },
  setItem(key, value) { this.values[key] = String(value); },
  removeItem(key) { delete this.values[key]; },
};
const index = PerformanceLibrary.initialize(storage, {state: {}}, {
  now: () => "2026-01-02T03:04:05.000Z",
  idFactory: () => "legacy-id",
});
const saved = PerformanceLibrary.load(storage, "legacy-id");
JSON.stringify({
  current: index.currentPerformanceId,
  name: saved.performanceName,
  selectedFormationIndex: saved.selectedFormationIndex,
  legacyRemoved: storage.getItem(PerformanceLibrary.LEGACY_KEY) === null,
});
"""
        )
        self.assertEqual(
            result,
            {
                "current": "legacy-id",
                "name": "Legacy show",
                "selectedFormationIndex": 2,
                "legacyRemoved": True,
            },
        )

    def test_failed_migration_keeps_legacy_key(self):
        result = self.run_javascript(
            r"""
const storage = {
  values: {"blockr-current-show-v1": JSON.stringify({state: {performanceName: "Legacy"}})},
  get length() { return Object.keys(this.values).length; },
  key(index) { return Object.keys(this.values)[index] ?? null; },
  getItem(key) { return this.values[key] ?? null; },
  setItem(key, value) {
    if (key.startsWith("blockr-performance-v1-")) throw new Error("quota exceeded");
    this.values[key] = String(value);
  },
  removeItem(key) { delete this.values[key]; },
};
let failed = false;
try {
  PerformanceLibrary.initialize(storage, {state: {}}, {idFactory: () => "failed"});
} catch {
  failed = true;
}
JSON.stringify({
  failed,
  legacyPreserved: storage.getItem(PerformanceLibrary.LEGACY_KEY) !== null,
  indexMissing: storage.getItem(PerformanceLibrary.INDEX_KEY) === null,
});
"""
        )
        self.assertEqual(
            result,
            {"failed": True, "legacyPreserved": True, "indexMissing": True},
        )

    def test_creates_performance_with_metadata_and_full_state(self):
        result = self.run_javascript(
            r"""
const storage = makeStorage();
const emptyIndex = {version: 1, performances: [], currentPerformanceId: null};
const state = {performanceName: "Rehearsal", stage: {widthFt: 40}, dancers: [{id: "d01"}], formations: [{}]};
const created = PerformanceLibrary.create(storage, emptyIndex, {state}, {
  now: () => "2026-01-02T03:04:05.000Z",
  idFactory: () => "created-id",
});
const loaded = PerformanceLibrary.load(storage, "created-id");
JSON.stringify({
  indexCount: created.index.performances.length,
  indexedDancers: created.index.performances[0].dancerCount,
  savedStage: loaded.state.stage.widthFt,
  savedForms: loaded.state.formations.length,
});
"""
        )
        self.assertEqual(
            result,
            {"indexCount": 1, "indexedDancers": 1, "savedStage": 40, "savedForms": 1},
        )

    def test_blank_state_has_no_dancers_and_one_formation(self):
        result = self.run_javascript(
            r"""
const source = {
  performanceName: "Untitled performance",
  stage: {widthFt: 40, depthFt: 30},
  dancers: [{id: "d01"}, {id: "d02"}],
  formations: [
    {name: "Formation 1", startSec: 0, holdSec: 4, transitionSec: 2, positions: {d01: {x: 0.2, y: 0.2}}},
    {name: "Formation 2", startSec: 6, holdSec: 4, transitionSec: 2, positions: {d01: {x: 0.3, y: 0.2}}},
  ],
};
const blank = PerformanceLibrary.createBlankState(source);
JSON.stringify({
  dancerCount: blank.dancers.length,
  formationCount: blank.formations.length,
  firstFormation: blank.formations[0],
  originalDancers: source.dancers.length,
  originalFormations: source.formations.length,
});
"""
        )
        self.assertEqual(
            result,
            {
                "dancerCount": 0,
                "formationCount": 1,
                "firstFormation": {
                    "name": "Formation 1",
                    "startSec": 0,
                    "holdSec": 4,
                    "transitionSec": 2,
                    "positions": {},
                },
                "originalDancers": 2,
                "originalFormations": 2,
            },
        )

    def test_duplicates_full_show_under_new_id(self):
        result = self.run_javascript(
            r"""
const storage = makeStorage();
const emptyIndex = {version: 1, performances: [], currentPerformanceId: null};
const first = PerformanceLibrary.create(storage, emptyIndex, {
  state: {performanceName: "Original", dancers: [{id: "d01"}], formations: [{name: "A"}]},
  selectedFormationIndex: 0,
}, {now: () => "t1", idFactory: () => "original"});
const copy = PerformanceLibrary.duplicate(storage, first.index, "original", {
  now: () => "t2",
  idFactory: () => "copy",
});
const loaded = PerformanceLibrary.load(storage, "copy");
JSON.stringify({
  count: copy.index.performances.length,
  distinctIds: loaded.id !== "original",
  copyName: loaded.performanceName,
  dancerCount: loaded.state.dancers.length,
  formationName: loaded.state.formations[0].name,
});
"""
        )
        self.assertEqual(
            result,
            {
                "count": 2,
                "distinctIds": True,
                "copyName": "Original copy",
                "dancerCount": 1,
                "formationName": "A",
            },
        )

    def test_deletes_record_and_updates_current_performance(self):
        result = self.run_javascript(
            r"""
const storage = makeStorage();
const emptyIndex = {version: 1, performances: [], currentPerformanceId: null};
const first = PerformanceLibrary.create(storage, emptyIndex, {state: {performanceName: "One"}}, {
  now: () => "t1", idFactory: () => "one",
});
const second = PerformanceLibrary.create(storage, first.index, {state: {performanceName: "Two"}}, {
  now: () => "t2", idFactory: () => "two",
});
const index = PerformanceLibrary.remove(storage, second.index, "two");
JSON.stringify({
  count: index.performances.length,
  current: index.currentPerformanceId,
  removed: storage.getItem(PerformanceLibrary.performanceKey("two")) === null,
});
"""
        )
        self.assertEqual(result, {"count": 1, "current": "one", "removed": True})

    def test_renaming_another_performance_keeps_the_current_one(self):
        result = self.run_javascript(
            r"""
const storage = makeStorage();
const emptyIndex = {version: 1, performances: [], currentPerformanceId: null};
const first = PerformanceLibrary.create(storage, emptyIndex, {state: {performanceName: "One"}}, {
  now: () => "t1", idFactory: () => "one",
});
const second = PerformanceLibrary.create(storage, first.index, {state: {performanceName: "Two"}}, {
  now: () => "t2", idFactory: () => "two",
});
const renamed = PerformanceLibrary.rename(storage, second.index, "one", "Renamed", {
  now: () => "t3",
});
JSON.stringify({
  current: renamed.index.currentPerformanceId,
  name: PerformanceLibrary.load(storage, "one").performanceName,
});
"""
        )
        self.assertEqual(result, {"current": "two", "name": "Renamed"})

    def test_corrupt_record_fails_without_corrupting_index(self):
        result = self.run_javascript(
            r"""
const storage = makeStorage();
const emptyIndex = {version: 1, performances: [], currentPerformanceId: null};
const created = PerformanceLibrary.create(storage, emptyIndex, {state: {performanceName: "Good"}}, {
  now: () => "t1", idFactory: () => "bad",
});
storage.setItem(PerformanceLibrary.performanceKey("bad"), "{");
let error = "";
try { PerformanceLibrary.load(storage, "bad"); } catch (caught) { error = caught.message; }
JSON.stringify({
  errorContainsCorrupt: error.includes("corrupt"),
  otherRecordsAvailable: PerformanceLibrary.readIndex(storage).performances.length === 1,
});
"""
        )
        self.assertEqual(
            result,
            {"errorContainsCorrupt": True, "otherRecordsAvailable": True},
        )

    def test_size_check_rejects_an_oversized_performance_before_writing(self):
        result = self.run_javascript(
            r"""
const storage = makeStorage();
let failed = false;
try {
  PerformanceLibrary.create(
    storage,
    {version: 1, performances: [], currentPerformanceId: null},
    {state: {performanceName: "Large", payload: "x".repeat(PerformanceLibrary.MAX_STORAGE_BYTES)}},
    {idFactory: () => "large"},
  );
} catch (error) {
  failed = error.message.includes("storage limit");
}
JSON.stringify({
  failed,
  noIndex: storage.getItem(PerformanceLibrary.INDEX_KEY) === null,
  noPerformance: storage.getItem(PerformanceLibrary.performanceKey("large")) === null,
});
"""
        )
        self.assertEqual(
            result,
            {"failed": True, "noIndex": True, "noPerformance": True},
        )


def make_storage_helper():
    return r"""
function makeStorage() {
  return {
    values: {},
    get length() { return Object.keys(this.values).length; },
    key(index) { return Object.keys(this.values)[index] ?? null; },
    getItem(key) { return this.values[key] ?? null; },
    setItem(key, value) { this.values[key] = String(value); },
    removeItem(key) { delete this.values[key]; },
  };
}
"""
