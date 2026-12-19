"""Replay one synthetic run through four views of the artifacts."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from gate import audit

EAST = b'<testsuite tests="1"><testcase classname="Cart" name="remove"><failure/></testcase></testsuite>'
WEST = b'<testsuite tests="1"><testcase classname="Cart" name="add"/></testsuite>'
RETRY = b'<testsuite tests="1"><testcase classname="Cart" name="remove"/></testsuite>'


def replay(root):
    def write(shard, case, attempt, path, data):
        file = root / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(data)
        return dict(shard=shard, attempt=attempt, path=path,
                    cases=[["Cart", case]], sha256=sha256(data).hexdigest())

    def check(run, *reports):
        plan = dict(run=run, reports=list(reports))
        (root / (run + ".json")).write_text(json.dumps(plan, indent=2) + "\n", encoding="utf8")
        return audit(plan, root)

    east = write("east", "remove", 1, "flat/junit.xml", EAST)
    west = write("west", "add", 1, "flat/junit.xml", WEST)
    yield check("flattened", east, west)
    east = write("east", "remove", 1, "east/junit.xml", EAST)
    west = write("west", "add", 1, "west/junit.xml", WEST)
    yield check("restored", east, west)
    retry = write("east", "remove", 2, "east/retry.xml", RETRY)
    yield check("retried", east, west, retry)
    fresh = write("east", "remove", 1, "fresh/east.xml", RETRY)
    other = write("west", "add", 1, "fresh/west.xml", WEST)
    yield check("new-run", fresh, other)


def run_demo(folder):
    sequence = list(replay(folder))
    if [r["decision"] for r in sequence] != ["HOLD", "FAIL", "REVIEW", "PASS"]:
        raise RuntimeError("Unexpected gate decisions")
    return sequence


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path, help="save the example to a new directory")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        folder = args.write or Path(tmp)
        if args.write:
            folder.mkdir()
        for r in run_demo(folder):
            print(f'{r["run"]:10} {r["decision"]:7} {r["matched_reports"]}/{r["reports"]} '
                  f'matched   failed={len(r["failed"])} recovered={len(r["recovered"])}'
                  f'   | {", ".join(r["queries"])}')
