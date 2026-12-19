# Shard collision | COLLISION
Question: Two workers uploaded junit.xml. Did the green report erase a failure?
Trigger: at least two planned reports map to one exact destination in a shared directory. A duplicate target is unsafe even when all input bytes match. A label on an artifact does not separate files after flattening.
Decision: HOLD. Compare the surviving file to each pre-merge digest. One match identifies compatible bytes only. Two matches do not establish two independent observations. No matches suggest the file changed. A surviving pass says nothing about the missing result. Do not infer which worker finished last.
Repair: keep a directory per run, shard and attempt. Re-download the original artifacts into those directories. If an original is gone, preserve the old record and rerun the lost shard as a new observation. Recheck the independent plan before reporting.
Counterexample: two files named junit.xml under separate shard directories are not a path collision. Check test identity separately.
