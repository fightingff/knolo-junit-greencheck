"""Synthetic JUnit fixtures for the offline reader."""

import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from junit_reader import read_report


CASE = '<testcase classname="A" name="x"/>'
SUITE = f"<testsuite>{CASE}</testsuite>"


class ReaderTests(unittest.TestCase):
    def reject(self, *reports):
        for index, report in enumerate(reports):
            data = report.encode() if isinstance(report, str) else report
            with self.subTest(index=index), self.assertRaises(ValueError):
                read_report(data)

    def test_single_suite_utf8_and_logs(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <testsuite name="sample" tests="1" failures="0" time="0.07">
          <properties><property name="os" value="linux"/></properties>
          <testcase classname="A" name="π &amp; x" file="x.py" line="7">
            <system-out><![CDATA[<failure/>]]></system-out>
          </testcase>
          <system-err>sample log</system-err>
        </testsuite>"""
        self.assertEqual(read_report(xml.encode("utf-8-sig")), {("A", "π & x"): "pass"})

    def test_two_suites_and_all_outcomes(self):
        xml = f"""<testsuites tests="4" errors="1" failures="1" skipped="1">
          <testsuite tests="2" disabled="0" errors="1" failures="0">
            {CASE}
            <testcase classname="B" name="x"><error>trace</error></testcase>
          </testsuite>
          <testsuite tests="2" failures="1" skipped="1">
            <testcase classname="B" name="y"><failure message="x"/></testcase>
            <testcase classname="B" name="z"><skipped/></testcase>
          </testsuite>
        </testsuites>"""
        self.assertEqual(read_report(xml.encode()), {
            ("A", "x"): "pass", ("B", "x"): "fail",
            ("B", "y"): "fail", ("B", "z"): "skip",
        })

    def test_invalid_xml_encoding_and_doctype(self):
        self.reject(
            b"", b"\xff", b"<testsuite>", SUITE.encode("utf-16-le"),
            '<?xml version="1.0" encoding="ISO-8859-1"?>' + SUITE,
            "<!DOCTYPE testsuite>" + SUITE, SUITE + SUITE,
        )

    def test_empty_missing_and_duplicate_identities(self):
        self.reject(
            "<testsuites/>", "<testsuite/>", CASE,
            f"<testsuites>{SUITE}{SUITE}</testsuites>",
            f"<testsuite>{CASE}{CASE}</testsuite>",
            '<testsuite><testcase name="x"/></testsuite>',
            '<testsuite><testcase classname="A" name=" "/></testsuite>',
        )

    def test_check_each_counter_locally_and_globally(self):
        for field in ("tests", "failures", "errors", "skipped", "disabled"):
            for value in ("", "-1", "1.0", "2"):
                attr = f'{field}="{value}"'
                self.reject(
                    f"<testsuite {attr}>{CASE}</testsuite>",
                    f"<testsuites {attr}>{SUITE}</testsuites>",
                )

    def test_reject_status_dialects_and_retries(self):
        for body in (
            "<failure/><skipped/>", "<error/><error/>", "<rerunFailure/>",
            "<flakyError/>", "<failure><retry/></failure>", "<pending/>",
            "<system-out><error/></system-out>", "<properties><error/></properties>",
            "failed", "<system-out/>failed",
        ):
            self.reject(f'<testsuite><testcase classname="A" name="x">{body}'
                        '</testcase></testsuite>')
        self.reject(
            SUITE.replace("testcase ", 'testcase status="failed" '),
            SUITE.replace("testcase ", 'testcase retries="2" '),
            f"<testsuites>{CASE}</testsuites>", f"<testsuite>{SUITE}</testsuite>",
        )

    def test_diagnostics_do_not_echo_xml(self):
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            with self.assertRaises(ValueError) as exc:
                read_report(b"<testsuite><private_fixture_name/></testsuite>")
        self.assertNotIn("private_fixture_name", str(exc.exception))
        self.assertEqual(output.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
