"""Read a strict subset of UTF-8 JUnit XML without printing report contents."""

import re
from collections import Counter
from xml.etree import ElementTree as ET


_COUNTS = {"tests", "errors", "failures", "skipped", "disabled"}
_COMMON = {"id", "name", "time", "timestamp", "file", "assertions"}
_SUITE = _COMMON | _COUNTS | {"package", "hostname"}
_CASE = _COMMON | {"classname", "line"}
_RESULTS = {"failure": "fail", "error": "fail", "skipped": "skip"}


class _Builder(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("DTD declarations are unsupported")


def _check_container(node, attributes):
    if not node.attrib.keys() <= attributes:
        raise ValueError("Unsupported JUnit attributes")
    if (node.text or "").strip() or any((c.tail or "").strip() for c in node):
        raise ValueError("Unexpected text in a JUnit container")


def _metadata(node):
    if node.tag == "properties" and all(
        p.tag == "property" and not len(p) for p in node
    ):
        _check_container(node, set())
        return
    if node.tag in ("system-out", "system-err") and not len(node):
        return
    raise ValueError("Unsupported JUnit element or retry")


def _check_counts(node, counts):
    for field in _COUNTS.intersection(node.attrib):
        value = node.attrib[field]
        if not value or (value.lstrip("0") or "0") != str(counts[field]):
            raise ValueError("Inconsistent JUnit " + field + " count")


def read_report(data: bytes) -> dict[tuple[str, str], str]:
    """Return unique (classname, name) outcomes, or raise ValueError on ambiguity."""
    if not isinstance(data, bytes):
        raise ValueError("Expected UTF-8 bytes")
    try:
        text = data.decode("utf-8-sig")
        declaration = re.match(r"""<\?xml\s[^?]*?encoding\s*=\s*["']([^"']+)""", text)
        if "\x00" in text or (declaration and declaration[1].lower() != "utf-8"):
            raise ValueError("Expected UTF-8 XML")
        root = ET.fromstring(text, parser=ET.XMLParser(target=_Builder()))
    except (UnicodeError, ET.ParseError, LookupError):
        raise ValueError("Invalid UTF-8 XML") from None

    if root.tag == "testsuites":
        _check_container(root, _SUITE)
        suites = root
    elif root.tag == "testsuite":
        suites = [root]
    else:
        raise ValueError("Expected testsuite or testsuites")

    outcomes = {}
    total = Counter()
    for suite in suites:
        if suite.tag != "testsuite":
            raise ValueError("Expected a testsuite under testsuites")
        _check_container(suite, _SUITE)
        counts = Counter()
        for case in suite:
            if case.tag != "testcase":
                _metadata(case)
                continue
            _check_container(case, _CASE)
            key = (case.get("classname", ""), case.get("name", ""))
            if not all(part.strip() for part in key) or key in outcomes:
                raise ValueError("Missing or duplicate testcase identity")
            status = "pass"
            for child in case:
                if child.tag not in _RESULTS:
                    _metadata(child)
                elif status != "pass" or len(child):
                    raise ValueError("Ambiguous or nested testcase result")
                else:
                    status = _RESULTS[child.tag]
                    counts["skipped" if status == "skip" else child.tag + "s"] += 1
            outcomes[key] = status
            counts["tests"] += 1
        if not counts["tests"]:
            raise ValueError("Empty testsuite")
        _check_counts(suite, counts)
        total.update(counts)
    if not outcomes:
        raise ValueError("Empty JUnit report")
    if root.tag == "testsuites":
        _check_counts(root, total)
    return outcomes
