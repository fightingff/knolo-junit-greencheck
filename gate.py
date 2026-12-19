"""Check a planned JUnit partition against a local artifact directory."""

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

from junit_reader import read_report

LIMIT = 4 * 1024 * 1024
TOPICS = {
    "COLLISION": "shard collision",
    "COVERAGE": "coverage gap",
    "AMBIGUOUS": "duplicate identity",
    "FLAKY": "recovered failure",
    "RESULT": "final outcome",
    "INVALID": "unsupported dialect",
}


def require(condition):
    if not condition:
        raise ValueError("Invalid plan")


def label(s):
    return isinstance(s, str) and bool(s.strip())


def normalize(plan):
    require(type(plan) is dict and set(plan) == {"run", "reports"} and label(plan["run"]))
    raw = plan["reports"]
    require(type(raw) is list and 1 <= len(raw) <= 1024)
    rows = {}
    for r in raw:
        require(type(r) is dict and set(r) == {"shard", "attempt", "path", "sha256", "cases"})
        shard, n, path = r["shard"], r["attempt"], r["path"]
        require(label(shard) and type(n) is int and 1 <= n <= 1024)
        require((shard, n) not in rows)
        require(label(path) and path.endswith(".xml") and len(path) <= 512)
        for part in path.split("/"):
            require(re.fullmatch(r"[a-z0-9_-][a-z0-9_.-]*", part) and not part.endswith("."))
        require(label(r["sha256"]) and re.fullmatch(r"[0-9a-f]{64}", r["sha256"]))
        require(type(r["cases"]) is list and r["cases"])
        cases = set()
        for pair in r["cases"]:
            require(type(pair) is list and len(pair) == 2 and all(map(label, pair)))
            require(tuple(pair) not in cases)
            cases.add(tuple(pair))
        rows[shard, n] = (path, r["sha256"], cases)
    return sorted(rows.items())


def report_bytes(root, relative):
    file = root
    for part in relative.split("/"):
        file /= part
        if file.is_symlink():
            raise OSError("Use a regular artifact tree")
    if not file.is_file():
        raise OSError("Missing report")
    with file.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Report exceeds size limit")
    return data


def audit(plan, root):
    rows = normalize(plan)
    paths, owners, histories = defaultdict(list), defaultdict(set), defaultdict(list)
    findings, failed, recovered, skipped = [], [], [], []
    for key, (path, _, cases) in rows:
        paths[path].append(key)
        for case in cases:
            owners[case].add(key[0])
    for path, targets in paths.items():
        if len(targets) > 1:
            findings.append(dict(code="COLLISION", path=path, targets=targets))
    for case, shards in sorted(owners.items()):
        if len(shards) > 1:
            findings.append(dict(code="AMBIGUOUS", case=case, shards=sorted(shards)))

    matched = 0
    for (shard, n), (path, digest, expected) in rows:
        tag = dict(shard=shard, attempt=n, path=path)
        try:
            data = report_bytes(root, path)
            if hashlib.sha256(data).hexdigest() != digest:
                findings.append(dict(code="COVERAGE", reason="byte mismatch", **tag))
                continue
            actual = read_report(data)
        except OSError:
            findings.append(dict(code="COVERAGE", reason="unavailable file", **tag))
            continue
        except ValueError as exc:
            findings.append(dict(code="INVALID", reason=str(exc), **tag))
            continue
        missing, extra = expected - actual.keys(), actual.keys() - expected
        if missing or extra:
            findings.append(dict(code="COVERAGE", missing=sorted(missing), extra=sorted(extra), **tag))
        else:
            matched += 1
        for case in sorted(expected & actual.keys()):
            histories[shard, case].append((n, actual[case]))

    for (shard, case), history in sorted(histories.items()):
        info = dict(shard=shard, case=case, history=history)
        ordered = all(n == index for index, (n, _) in enumerate(history, 1))
        valid = ordered and all(s == "fail" for _, s in history[:-1])
        if not valid:
            findings.append(dict(code="AMBIGUOUS", reason="invalid retry sequence", **info))
        final = history[-1][1]
        if final == "skip":
            skipped.append(info)
        if any(s == "fail" for _, s in history):
            if valid and final == "pass":
                recovered.append(info)
            else:
                failed.append(info)
    decision = ("HOLD" if findings else "FAIL" if failed else
                "REVIEW" if recovered or skipped else "PASS")
    topics = list(dict.fromkeys(f["code"] for f in findings))
    if recovered:
        topics.append("FLAKY")
    topics.append("RESULT")
    return dict(run=plan["run"], decision=decision, reports=len(rows),
                matched_reports=matched, planned_cases=len(owners),
                observations=sum(map(len, histories.values())), findings=findings,
                failed=failed, recovered=recovered, skipped=skipped,
                queries=[TOPICS[topic] for topic in topics])


def unique_object(pairs):
    values = dict(pairs)
    require(len(values) == len(pairs))
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("artifacts", type=Path)
    args = parser.parse_args()
    try:
        with args.plan.open("rb") as stream:
            raw = stream.read(LIMIT + 1)
        require(len(raw) <= LIMIT)
        report = audit(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object), args.artifacts)
    except (OSError, ValueError, RecursionError):
        report = dict(decision="HOLD", reason="Invalid or unreadable plan")
    print(json.dumps(report, indent=2))
    return {"PASS": 0, "FAIL": 1, "HOLD": 2, "REVIEW": 3}[report["decision"]]


if __name__ == "__main__":
    raise SystemExit(main())
