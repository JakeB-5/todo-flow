---
name: track-work
description: Implement or fix one TODO Flow track directly inside its isolated worktree by following the deterministic `todo-flow next` contract.
---

# track-work — direct worktree worker contract (V2)

Read `project.json` beside this skill and `STATE/config.json` for the primary language.

## Loop

1. Ask the deterministic state machine what to do next:
   ```sh
   todo-flow --state STATE next --track TRACK_ID
   ```
2. Read the track specification at `STATE/tracks/TRACK_ID/document.json` (and `reviews.json` when in `fix-loop`).
3. Work **directly inside your isolated track worktree**:
   - Edit files with your normal coding tools.
   - Run focused checks locally and iterate quickly until the selected behavior works cleanly.
   - Commit your changes on the track branch with a clear imperative commit message.
4. Once committed and clean, record exact-HEAD verification (assessing which checks are actually necessary for your change):
   ```sh
   todo-flow --state STATE verify TRACK_ID [--cmd '["..."]']
   ```
   For wording/doc-only changes that need no executable test, use `--skip-reason "..."` honestly instead of running unrelated suites.
5. Re-run `todo-flow --state STATE next --track TRACK_ID`.
   - If `open-pr`: push your track branch and open/update the PR.
   - If `review` or `done`: report the exact HEAD SHA, verification result, and stop cleanly.

## Boundaries

- **Stay inside your track worktree**: never edit the primary checkout, ledger state files, or other tracks' branches.
- **Stay strictly in scope**: tie every change to a selected condition or affected invariant. Report optional discoveries separately without implementing them.
- **Do not self-approve or land**: independent review (`track-review`) and single-writer landing (`track-land`) run outside the implementation session.
- **If blocked on a product/scope choice**: open a concrete decision with `todo-flow --state STATE decide TRACK_ID --question "..."` and stop.
