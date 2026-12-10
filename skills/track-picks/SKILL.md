---
name: track-picks
description: Read filesystem TODO tracks and current execution facts to propose work that can start now, needs a decision, or is blocked. Read-only; never starts workers.
---

# track-picks — read-only candidate selection and wave planning

Read `project.json` beside this skill and `STATE/config.json` for the primary language. Report in that language while preserving track IDs and CLI commands.

Run the deterministic read-only picker:

```sh
todo-flow --state STATE picks [--group GROUP]
```

Present results with track IDs first, grouped clearly into:
1. **Ready now** — priority, area, effort, and recommended parallel waves (`waves[]`). Note any soft `areaOverlaps` as merge-order hints (shared areas do not prohibit parallel work; only shared `worktreeGroup` separates waves).
2. **Needs decision** — open decision IDs and exact questions blocking the track.
3. **Blocked** — unmet track dependencies (`dependencies[]`) or explicit external prerequisites.
4. **Already in progress** — active tracks shown as current activity, not new candidates.

End with the concrete command to execute the chosen wave (for example `trackrun ID1 ID2`). Never mutate tracks, answer decisions, or launch workers during `track-picks`.
