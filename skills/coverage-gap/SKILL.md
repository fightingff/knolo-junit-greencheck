# Coverage gap | COVERAGE
Question: All recorded checks passed. Can this run be called complete?
Trigger: an expected file is absent, bytes differ from the producer digest, or expected and observed test identities differ. A report can contain exactly the expected count with one missing test and a replacement.
Decision: HOLD. Compare sets of (classname, name) within each shard attempt. Preserve parameter suffixes, casing and whitespace. The plan must come from test selection before execution. Generating it from the surviving reports hides omissions.
Repair: recover the exact producer artifact and compare its selection with the independent inventory. If only that shard is rerun, keep its original history. Without an inventory, report that coverage is unknown.
Counterexample: a deliberately filtered retry is complete if its own planned subset matches. Do not demand that every retry repeats every test.
