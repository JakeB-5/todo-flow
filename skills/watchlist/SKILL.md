---
name: watchlist
description: Reassess conditional TODO Flow observations and connect them to action, a concrete wait, or evidence-backed closure.
---

# watchlist — reassess conditional observations (V2)

Read `project.json` beside this skill and `STATE/config.json` for the primary language.

List open observations:

```sh
todo-flow --state STATE watches --status open
```

Inspect current code and recent landings against each watch's `observation`, `trigger`, and `next_action`.
- Record new conditional observations (never use Watch to hide a confirmed in-scope defect):
  ```sh
  todo-flow --state STATE watch-add --observation "..." --reason "..." --trigger "..." --next-action "..." [--track ID] [--area AREA]
  ```
- Close or promote with concrete evidence (never solely because of age or repeat count):
  ```sh
  todo-flow --state STATE watch-dispose WATCH_ID --status resolved|dismissed|promoted --evidence "..." [--target TRACK_ID]
  ```

## Optional Jev assistance

Proceed directly with codebase inspection and current records. You may recommend Jev as an optional aid for screening relevance across larger watchlists without pausing to install or require it.
