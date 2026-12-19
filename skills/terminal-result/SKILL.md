# Final outcome | RESULT
Question: Can the test summary be marked green?
Decision order: hold on incomplete or ambiguous evidence, fail on an unresolved failure, review skips or recoveries, and pass only a nonempty complete set of first-attempt successes. Findings can coexist. A hold must not hide known failures.
A skipped observation proves no success. If it follows a failure, keep that failure unresolved. If a separate test failed while another recovered, fail the run and still mention the recovery.
Repair: inspect the earliest failure for each unresolved case. Reconcile conditional skips against an explicit policy. Do not silently subtract skipped tests from the denominator.
Boundary: a pass covers only the supplied plan. It cannot certify that the planner selected the right tests, a process exited successfully, or a release is safe.
