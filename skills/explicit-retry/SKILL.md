# Recovered failure | FLAKY
Question: The retry passed. Was the run clean?
Trigger: one case has consecutive numbered attempts in the same shard. Every retry follows a failure. Its final observation passes. The evidence for every relevant report is present.
Decision: REVIEW. State both the first failing attempt and the final passing attempt. Report one logical case and the actual number of executions separately. A retry pass records recovery, not the reason for the failure or a probability of recurrence.
Repair: retain the first diagnostic locally and reproduce under the same conditions. If policy permits a flaky pass, record that decision outside this conservative gate.
Counterexample: a skip after a failure does not establish recovery. A test with the same name on a different worker is not evidence of a retry.
