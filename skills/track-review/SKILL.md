---
name: track-review
description: Independently assess an exact TODO Flow candidate HEAD against every registered condition ID and verification receipt.
---

# track-review — independent exact-HEAD review (V2)

Read `project.json` beside this skill and `STATE/config.json` for the primary language.

Run in a **fresh, read-only session** independent of the implementer. Never edit repository files, push commits, or mutate the track worktree.

## Procedure

1. Read:
   - Track specification: `STATE/tracks/TRACK_ID/document.json`
   - Verification receipt & log: `STATE/tracks/TRACK_ID/verification.json`
   - Prior reviews (if any): `STATE/tracks/TRACK_ID/reviews.json`
   - Exact diff in the worktree (`git diff BASE...HEAD`) and current HEAD (`git rev-parse HEAD`).
2. Evaluate **every registered condition ID** independently against actual code and verification evidence.
   - Reuse current passing exact-HEAD verification rather than demanding duplicate reruns when inputs have not changed.
   - Tie every blocking issue (`p0`/`p1`) or `unmet` condition to a concrete defect or missing evidence within the track's scope and affected invariants.
   - Put useful out-of-scope observations or minor suggestions in `findings[]` (`p2`/`p3`), not as blocking rejections.
3. Write a JSON review object and record it via the CLI:
   ```json
   {
     "head": "<exact 40-char HEAD SHA>",
     "documentRevision": 1,
     "verdict": "met",
     "summary": "Concise independent assessment",
     "counts": {"p0": 0, "p1": 0, "p2": 0, "p3": 0},
     "conditions": [
       {"id": "condition-1", "verdict": "met", "evidence": "Observed file:line and check result"}
     ],
     "findings": [],
     "reviewer": {"provider": "claude", "model": null, "independent": true}
   }
   ```
   ```sh
   todo-flow --state STATE record-review TRACK_ID --file /path/to/review.json
   ```

The CLI rejects mismatched HEADs and automatically forces contradictory approvals (`met` with unmet conditions or `p0`/`p1` > 0) to `cannot-assess`.
