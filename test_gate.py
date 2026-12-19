"""Decision tests using synthetic, local JUnit reports."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from gate import audit


class GateTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def report(self, outcome="pass", *, shard="a", attempt=1, actual="save", path=None):
        marker = {"pass": "", "fail": "<failure/>", "skip": "<skipped/>"}[outcome]
        data = (
            f'<testsuite name="{shard}" tests="1">'
            f'<testcase classname="Store" name="{actual}">{marker}</testcase>'
            "</testsuite>"
        ).encode()
        path = path or f"{shard}/attempt-{attempt}.xml"
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        return {
            "shard": shard,
            "attempt": attempt,
            "path": path,
            "sha256": hashlib.sha256(data).hexdigest(),
            "cases": [["Store", "save"]],
        }

    def check(self, expected, *reports):
        result = audit({"run": "r1", "reports": list(reports)}, self.root)
        self.assertEqual(result["decision"], expected)

    def test_single_attempt(self):
        for outcome, expected in (("pass", "PASS"), ("fail", "FAIL"), ("skip", "REVIEW")):
            with self.subTest(outcome=outcome):
                self.check(expected, self.report(outcome))

    def test_retry_decisions(self):
        for first, second, expected in (
            ("fail", "pass", "REVIEW"),
            ("fail", "skip", "FAIL"),
            ("fail", "fail", "FAIL"),
            ("pass", "pass", "HOLD"),
        ):
            with self.subTest(first=first, second=second):
                self.check(expected, self.report(first), self.report(second, attempt=2))

    def test_reused_path_even_with_matching_digests(self):
        first = self.report("fail")
        second = self.report("fail", attempt=2, path=first["path"])
        self.check("HOLD", first, second)

    def test_digest_mismatch(self):
        record = self.report()
        record["sha256"] = "0" * 64
        self.check("HOLD", record)

    def test_same_case_in_two_shards(self):
        self.check("HOLD", self.report(shard="a"), self.report(shard="b"))

    def test_replaced_case_preserves_count_but_breaks_inventory(self):
        self.check("HOLD", self.report(actual="load"))

    def test_missing_file(self):
        record = self.report()
        (self.root / record["path"]).unlink()
        self.check("HOLD", record)

    def test_missing_first_attempt(self):
        self.check("HOLD", self.report(attempt=2))

    def test_invalid_plans(self):
        valid = self.report()
        for reason, reports in (
            ("empty", []),
            ("parent path", [dict(valid, path="../junit.xml")]),
            ("absolute path", [dict(valid, path="/junit.xml")]),
            ("boolean attempt", [dict(valid, attempt=True)]),
            ("duplicate attempt", [valid, self.report(path="a/other.xml")]),
        ):
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                audit({"run": "r1", "reports": reports}, self.root)


if __name__ == "__main__":
    unittest.main()
