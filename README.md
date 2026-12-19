# JUnit Greencheck

**One passing XML file. Two scheduled shards. Is the run green?**

This project combines a small Python gate with an offline Knolo Knowledge Image. The gate compares a partition plan to real JUnit XML files. Each finding selects a guide to the failure mode, a repair and a counterexample. Only fixed guide titles go to the local MCP server. No test names or logs are needed for those queries.

## Reproduce in a minute

Python 3.10+ with the standard library is enough for the gate and its tests.

```sh
python3 -m unittest -q
python3 demo.py
```

| View | What the local files show | Matched | Decision | Exit |
|---|---|---:|---|---:|
| flattened | West's pass overwrote East's report at the same path | 1/2 | HOLD | 2 |
| restored | Separate paths recover a failure in Cart.remove | 2/2 | FAIL | 1 |
| retried | East passes on its second attempt, preserving the first failure | 3/3 | REVIEW | 3 |
| new-run | Both pass on first attempts in a separate run | 2/2 | PASS | 0 |

The demo deliberately controls write order. A surviving file in a real merge cannot tell you what the lost file contained. In the first view, the correct answer is “incomplete.” The failure becomes observable only after restoring the original files.

To inspect the CLI's JSON, use a **new** folder. The final command below intentionally returns 2.

```sh
python3 demo.py --write sample
python3 gate.py sample/new-run.json sample
python3 gate.py sample/flattened.json sample
```

## Replay the knowledge behind a decision

Use Node.js 22+ and npm for this section. Installation uses the public npm registry. All checks after installation are local.

```sh
npm ci --ignore-scripts --no-audit --no-fund
python3 verify.py --rebuild
```

The flattened view selects [shard collision](skills/artifact-collision/SKILL.md), [coverage gap](skills/coverage-gap/SKILL.md) and [final outcome](skills/terminal-result/SKILL.md). The other topics cover [identity](skills/duplicate-name/SKILL.md), [retries](skills/explicit-retry/SKILL.md) and [unsupported XML](skills/unreadable-report/SKILL.md).

`verify.py` mounts [skills.v5](proof/skills.v5) by pin with `@knolo/mcp@0.2.4` over stdio. It checks all six search hits against their full Markdown sources, exports a fresh portable receipt for each query and runs verify and cite with `@knolo/cli@6.2.11`. It also replays the saved collision receipt, compares both CLI outputs with the checked-in JSON, and confirms the same hit as the new search. With `--rebuild` it then uses `@knolo/box@0.1.2` in a fresh temporary home and repeats the six searches on a separate export. New builds may have different pins. Check the saved receipt against the shipped image.

| [Image pin](proof/pin.json) | Value |
|---|---|
| sha256 | `d491dce929ee5b53500d14f229ca7f8a63c467bb165e31e65c833166c8b32b99` |
| stateRoot | `sha256-75d7e506681a4ed68a0ccbc04a8213085c4941fc53864b5a19fe88f2a0e013e7` |

To inspect just the [portable receipt](proof/collision.receipt.json), compare the [verify output](proof/verify.json) and [citation](proof/cite.json) with these commands from the repository root.

```sh
node node_modules/@knolo/cli/bin/knolo.mjs receipt verify proof/collision.receipt.json --pack proof/skills.v5
node node_modules/@knolo/cli/bin/knolo.mjs receipt cite proof/collision.receipt.json --pack proof/skills.v5
```

The receipt establishes which knowledge was returned under the pinned policy. The separate Python tests exercise the decision logic. Neither establishes that a real upstream test plan was complete.

## Bring a partition plan

1. Record the selected `[classname, name]` pairs before execution. Each pair has one owner within a run. Use separate plans for independent platform matrices.
2. Capture each report's SHA-256 at the producer before any merge. Fill the selected row with that digest and the relative destination. Never derive the expected set from surviving files. Keep a row for a missing producer. An unfilled digest makes the plan invalid and blocks a pass.
3. Supply a dedicated, local artifact directory to `python3 gate.py PLAN.json DIRECTORY`. Keep the output local when using private test identifiers. No XML logs or failure bodies go into the result.

```json
{
  "run": "example",
  "reports": [{
    "shard": "east",
    "attempt": 1,
    "path": "east/junit.xml",
    "sha256": "REPLACE_WITH_64_LOWERCASE_HEX_DIGITS",
    "cases": [["Cart", "remove"]]
  }]
}
```

**Contract.** One report per (shard, attempt). A retry can include only previously failing cases and must immediately follow the prior attempt for each case. A skip after a failure keeps that failure unresolved. A missing file, wrong digest, invalid plan, ambiguous identity or mismatched coverage takes precedence over the other decisions. Check `failed` even on HOLD. Only the expected cases of valid, byte-matched reports contribute observations. Report counts reflect exact file matches, not independent executions.

**Limits.** Use small, trusted local fixtures. Plans and individual XML files are capped at 4 MiB each, with at most 1,024 reports. Paths use slash-separated lowercase ASCII names with digits, underscores, hyphens and interior dots, ending in `.xml`. Unlisted files are ignored. The reader accepts UTF-8, one suite or a flat list of suites, nonempty class and case names, and ordinary failure, error and skipped markers. Unknown attributes, embedded retries, duplicate identities, nested suites or contradictory totals hold the run for review. The checker does not evaluate process exit status or authorize releases.

## Related behavior

- [GitHub Actions artifact migration](https://github.com/actions/upload-artifact/blob/main/docs/MIGRATION.md#multiple-uploads-to-the-same-named-artifact) describes combining artifacts.
- [GitLab JUnit reports](https://docs.gitlab.com/ci/testing/unit_test_reports/) document duplicate-name handling. Greencheck uses a class/name pair, so a name-only viewer may collapse more cases.
- [Maven Surefire reruns](https://maven.apache.org/surefire/maven-surefire-plugin/examples/rerun-failing-tests.html) show embedded histories outside this strict subset.

## License and provenance

[Apache-2.0](LICENSE). Created and tested with OpenAI Codex for [Knolo Challenge #294, Lane 3](https://github.com/HiveForensics-AI/knolo-core/issues/294). The original guides and synthetic Cart fixtures use no production logs, private transcripts or hosted model calls at runtime.
