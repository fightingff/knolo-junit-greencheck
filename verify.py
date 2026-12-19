"""Verify the portable bundle, then replay six source-bound MCP lookups."""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

from demo import run_demo
from gate import TOPICS

ROOT = Path(__file__).resolve().parent
PROOF = ROOT / "proof"
PACKAGES = ROOT / "node_modules" / "@knolo"
GUIDES = {
    "COLLISION": "artifact-collision",
    "COVERAGE": "coverage-gap",
    "AMBIGUOUS": "duplicate-name",
    "FLAKY": "explicit-retry",
    "RESULT": "terminal-result",
    "INVALID": "unreadable-report",
}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def load(file):
    return json.loads(file.read_text(encoding="utf8"))


def save(file, obj):
    with file.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(json.dumps(obj, indent=2) + "\n")


def command(tmp, package, binary, *args):
    return ["node", str(PACKAGES / package / "bin" / binary), *map(str, args)], dict(
        cwd=tmp, env={"PATH": os.environ["PATH"], "HOME": str(tmp), "USERPROFILE": str(tmp),
                      **{k: os.environ[k] for k in ["SystemRoot", "SYSTEMROOT"] if k in os.environ}},
        text=True, encoding="utf8",
    )


def run(invocation):
    cmd, options = invocation
    return json.loads(subprocess.check_output(cmd, timeout=35, **options))


def rebuild(tmp):
    """Build from the six Markdown files, in an empty temporary home."""
    target = tmp / "fresh"
    target.mkdir()
    (tmp / "empty").mkdir()
    cfg = tmp / "box.json"

    def box(action, *args):
        return run(command(tmp, "box", "knolo-box.mjs", action, "--config", cfg, *args))

    box("init", "--skills", ROOT / "skills", "--managed-skills", tmp / "empty", "--agent", "publisher")
    box("build")
    report = box("export", "--out", target, "--license", "Apache-2.0")
    require(report["ok"] and not report["findings"] and not report["overrides"], "unclean export")
    image, = report["images"]
    require(image["scope"] == "skills" and image["chunks"] == len(GUIDES), "unexpected scope")
    save(target / "pin.json", {k: image[k] for k in ["sha256", "stateRoot"]})
    save(target / "policy.json", load(tmp / ".knolo" / "box" / "policy.json"))
    return target


def search(tmp, config):
    """Use the published stdio server, with no model, network or user home."""
    cmd, opts = command(tmp, "mcp", "knolo-mcp.mjs", "--config", config)
    with subprocess.Popen(cmd, stdin=-1, stdout=-1, **opts) as proc:
        def rpc(seq, method, fields):
            msg = dict(jsonrpc="2.0", method=method, params=fields)
            if seq:
                msg["id"] = seq
            proc.stdin.write(json.dumps(msg) + "\n")
            proc.stdin.flush()
            if seq:
                response = json.loads(proc.stdout.readline())
                require(response["id"] == seq and "result" in response, "RPC failed")
                return response["result"]

        try:
            rpc(1, "initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                      clientInfo=dict(name="greencheck", version="1.0.0")))
            rpc(None, "notifications/initialized", {})
            for i, (code, name) in enumerate(GUIDES.items(), 2):
                query = '"' + TOPICS[code] + '"'
                reply = rpc(i, "tools/call", dict(name="knolo_search", arguments=dict(query=query, limit=1)))
                require(not reply.get("isError"), "tool failed")
                value = json.loads(reply["content"][0]["text"])
                hit, = value["hits"]
                receipt, = value["receipts"]
                src = Path("skills") / name / "SKILL.md"
                excerpt = hit["excerpt"]
                require(excerpt.startswith("source: " + src.as_posix() + "\n"), "wrong source file")
                require(excerpt.split("\n\n", 1)[1].strip() == (ROOT / src).read_text(encoding="utf8").strip(),
                        "source text differs from image")
                yield code, query, receipt["receiptId"], hit["objectId"]
        finally:
            proc.stdin.close()
            if proc.poll() is None:
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def check(tmp, base):
    pin = load(base / "pin.json")
    image = base / "skills.v5"
    config = tmp / "mcp.json"
    save(config, dict(agentId="reader", auditDir=str(tmp / "audit"), mounts=[dict(
        id="skills", path=str(image), policyPath=str(base / "policy.json"),
        agents=["reader"], principal="box:reader", **pin)]))

    def receipt(*args):
        return run(command(tmp, "cli", "knolo.mjs", "receipt", *args))

    def validate(bundle, query, object_id):
        record = load(bundle)["receipt"]
        require(record["query"] == query and record["hitCount"] == 1, "query changed")
        require(record["returned"][0]["objectId"] == object_id, "object changed")
        verify = receipt("verify", bundle, "--pack", image)
        cite = receipt("cite", bundle, "--pack", image)
        require(verify["ok"] and verify["decision"] == "allow", "receipt rejected")
        require(verify["byteSha256"] == pin["sha256"] and verify["stateRoot"] == pin["stateRoot"],
                "pin mismatch")
        require(cite["pack"]["byteSha256"] == pin["sha256"] and cite["pack"]["stateRoot"] == pin["stateRoot"],
                "citation mismatch")
        return verify, cite

    for code, query, receipt_id, object_id in search(tmp, config):
        fresh = tmp / (code + ".json")
        receipt("export", receipt_id, "--config", config, "--out", fresh)
        verify, cite = validate(fresh, query, object_id)
        if base == PROOF and code == "COLLISION":
            frozen = base / "collision.receipt.json"
            original = validate(frozen, query, object_id)
            require(original == (load(base / "verify.json"), load(base / "cite.json")),
                    "portable outputs changed")
            print("PASS  saved receipt verify + cite")
        print("PASS ", query, "->", GUIDES[code])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="also build in a disposable home")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        runs = run_demo(tmp)
        require(runs[0]["queries"][0] == TOPICS["COLLISION"], "demo and query disagree")
        print("PASS  four artifact views")
        check(tmp, PROOF)
    if args.rebuild:
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            check(tmp, rebuild(tmp))


if __name__ == "__main__":
    main()
