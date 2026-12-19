# Duplicate identity | AMBIGUOUS
Question: Should two reports of one named test be treated as a rerun?
Trigger: two planned shards share a (classname, name) pair, or a report repeats that pair. A viewer grouping by name alone can collapse even more cases. Display order is not an attempt number.
Decision: HOLD under the single-owner partition contract. Do not keep just the first entry, last entry or best outcome. A pass and failure on two platforms are independent results. A failed retry is not established by filenames or timestamps.
Repair: separate platform matrices into independent plans, or encode the platform and parameter in stable test names. Within a shard record retry order explicitly and preserve the first result.
Counterexample: an explicit attempt 2 for a case in attempt 1 of the same shard is not another partition owner.
