# Unsupported dialect | INVALID
Question: An XML viewer shows zero failures. Does the report fit this checker?
Trigger: unreadable XML, contradictory suite totals, an unknown result marker, a repeated identity in a file, or an embedded retry history. A missing failure element alone is insufficient to classify unfamiliar formats.
Decision: HOLD. Validate individual testcase outcomes against any recorded totals. Surefire can embed flakyFailure or flakyError for recovered tests and rerunFailure or rerunError for repeated failures. Removing those children would erase history.
Repair: use a producer-specific exporter to preserve attempts in separate reports and supply an independent selection plan. Keep raw logs out of shared evidence. Never convert an unreadable or empty file into zero failures.
Counterexample: ordinary system-out text is not a failure marker. Outcome decisions use structured fields.
