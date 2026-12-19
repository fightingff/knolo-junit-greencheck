"""Exercise the real CLI, rather than only its internal decision function."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from demo import run_demo
from gate import audit


class Replay(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.views = run_demo(self.folder)

    def invoke(self, plan):
        script = Path(__file__).with_name("gate.py")
        result = subprocess.run(
            [sys.executable, "-B", script, plan, self.folder],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual("", result.stderr)
        return result.returncode, json.loads(result.stdout)

    def test_exit_codes(self):
        for expected, view in zip([2, 1, 3, 0], self.views):
            code, report = self.invoke(self.folder / (view["run"] + ".json"))
            self.assertEqual(code, expected)
            self.assertEqual(report, json.loads(json.dumps(view)))

    def test_coverage_caveat_survives_a_green_file(self):
        hold, fail, review, _ = self.views
        self.assertEqual(hold["matched_reports"], 1)
        self.assertEqual(hold["queries"], ["shard collision", "coverage gap", "final outcome"])
        self.assertEqual(fail["failed"][0]["case"], ("Cart", "remove"))
        self.assertEqual(review["recovered"][0]["history"], [(1, "fail"), (2, "pass")])
        self.assertEqual((review["planned_cases"], review["observations"]), (2, 3))

    def test_missing_sibling_retains_known_failure(self):
        plan = self.folder / "restored.json"
        (self.folder / "west/junit.xml").unlink()
        code, report = self.invoke(plan)
        self.assertEqual((code, report["failed"][0]["case"]), (2, ["Cart", "remove"]))

    def test_order_independent(self):
        for view in self.views:
            plan = json.loads((self.folder / (view["run"] + ".json")).read_bytes())
            plan["reports"].reverse()
            self.assertEqual(audit(plan, self.folder), view)

    def test_invalid_json_and_duplicate_fields(self):
        plan = self.folder / "new-run.json"
        content = plan.read_text()
        for broken in ("", "[]", '{"run":"other",' + content[1:]):
            plan.write_text(broken)
            code, report = self.invoke(plan)
            self.assertEqual((code, report["decision"]), (2, "HOLD"))
