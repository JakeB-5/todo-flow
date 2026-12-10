---
name: todo
description: Investigate a requirement, search existing filesystem tracks and watches for overlap, and register or revise a TODO Flow track document. Registration is separate from execution.
---

# todo — investigate, check overlap, register a track document

Read `project.json` beside this skill when installed, then read `STATE/config.json` for the project language (`en`, `ko`, `ja`, or `zh-CN`). Write human-facing reports and new track documents in that language unless the user specifies another. Preserve protocol keys, IDs, commands, and source quotations.

## 1. Investigate existing work first

- Separate distinct symptoms or requests; merge them only when they share a single root cause. Pure questions and umbrella placeholders with no executable work do not need tracks.
- Search active and completed tracks and watches before creating anything:
  ```sh
  todo-flow --state STATE query list
  todo-flow --state STATE watches --status open
  rg -n -i 'keyword|symbol|symptom' STATE/tracks
  ```
- Revise an existing active track (`--update`) when the requirement matches. For a regression or follow-up after completion, register a new track with `derivedFrom` / `links` rather than overwriting history.
- Inspect the relevant code with `file:line` evidence. Separate observed facts from hypotheses. If a related open watch has manifested, absorb or promote it into the track.

## 2. Author a human-reviewable track document

Write an HTML (recommended, starter: [assets/track.html](assets/track.html)) or Markdown (starter: [assets/track.md](assets/track.md)) document outside `STATE/`, or JSON.

- HTML documents keep the structured contract inside `<script type="application/json" id="todo-flow-track">` and present diagrams, tables, SVG/Canvas visuals, and evidence in the visible body.
- Markdown documents use JSON frontmatter (`---`) and render to HTML automatically.
- Required fields: `id`, `title`, `goal`, `scope`, `evidence`, `conditions[{id, text, method}]`.
- Useful optional fields: `language`, `priority` (`HIGH|MEDIUM|LOW`), `group`, `area[]`, `dependencies[]`, `worktreeGroup`, `trigger`, `effort`, `workerPlan`, `links[]`, `derivedFrom[]`, `history[]`.
- Keep every required condition tied to the user's requested outcome or an affected invariant. Do not inflate scope with unrelated refactors or hypothetical prerequisites. For behavior changes, state concrete input, independently justified expected result, and distinguishing counterexample.
- Use [worker-routing.md](worker-routing.md) to suggest `workerPlan.roles` across `claude`, `codex`, and `agy` when helpful.

## 3. Register and verify

```sh
todo-flow --state STATE register /path/to/track.html [--assets /path/to/assets] [--update]
```

- Registration never starts workers, creates branches, or pushes to remotes.
- Confirm the registered track with `todo-flow --state STATE query get TRACK_ID`. For HTML documents with diagrams or visuals, inspect the rendered document via the dashboard when running.
- Report track IDs, overlap decisions, related watch handling, and the next selection step (`track-picks` or dashboard, then `trackrun ID…`).

## Optional Jev assistance

Proceed directly with codebase inspection and `rg`. You may recommend Jev as an optional aid for scope comparison or screening larger overlap lists if helpful, without pausing to install or require it.
