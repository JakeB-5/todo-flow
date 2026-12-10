---
name: track-triage
description: Atomically triage review findings and overlapping watches after a confirmed landing before completing a track.
---

# track-triage — atomic post-landing triage (V2)

Read `project.json` beside this skill and `STATE/config.json` for the primary language.

Inspect pending sources using `todo-flow --state STATE next --track TRACK_ID`:
- If `pendingSources` is empty, clear triage explicitly:
  ```sh
  todo-flow --state STATE triage TRACK_ID --empty --summary "No findings or overlapping open watches."
  ```
- Otherwise, assess every source ID once against the landed commit and submit a single atomic JSON batch:
  ```sh
  todo-flow --state STATE triage TRACK_ID --file /path/to/triage.json
  ```

Each disposition in `dispositions[]` requires `{source, action, scope, reason, evidence}`:
- `action`: `repair` | `existing` | `new-track` | `watch` | `resolved` | `dismissed`
- `scope`: `in-scope` | `out-of-scope` | `uncertain`

## Hard invariants

- **In-scope obligations cannot escape**: the CLI rejects `scope: "in-scope"` paired with `new-track` or `watch`. Unresolved in-scope defects must use `repair` (returning the track for fresh fix, verification, and review).
- **Atomic batch**: all dispositions, new follow-up track registrations (`new-track` with `registration` document), and watch updates are validated completely before any write commits.
- **No auto-execution**: newly registered follow-up tracks start in `planned` and await explicit user selection.
