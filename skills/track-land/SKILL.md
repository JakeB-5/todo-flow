---
name: track-land
description: Single-writer landing of a verified and independently reviewed TODO Flow track, followed by local synchronization, triage, and verified worktree cleanup.
---

# track-land — single-writer landing, sync, and cleanup (V2)

Read `project.json` beside this skill and `STATE/config.json` for the primary language.

## Sequence

1. Check readiness via `todo-flow --state STATE next --track TRACK_ID` (must be `land`).
2. Land under the single-writer boundary (checks clean worktree, exact-HEAD verification, and `met` independent review):
   ```sh
   todo-flow --state STATE land TRACK_ID [--method merge|squash|rebase]
   ```
3. Perform mandatory post-landing triage via [track-triage](../track-triage/SKILL.md).
4. Synchronize the primary checkout's base branch safely (`git pull --ff-only`, never forcing branch switches, resets, or stashes):
   ```sh
   todo-flow --state STATE sync-local TRACK_ID
   ```
5. Remove the owned track worktree and confirm absence in both Git and Orca inventories:
   ```sh
   todo-flow --state STATE cleanup TRACK_ID
   ```
   Never disable automatic cleanup unless the user explicitly asks to retain the worktree. If uncommitted user changes or a live terminal block removal, report the run as incomplete with the exact blocker.
6. Finalize completion:
   ```sh
   todo-flow --state STATE complete TRACK_ID
   ```
