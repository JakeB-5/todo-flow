# Changelog

User-visible behavior, compatibility, important fixes and repository changes. The first public release is `0.0.1`, distributed through GitHub Releases.

## Unreleased

## 2.0.1 — 2026-12-11

- **Unlimited default parallel tracks (`--jobs 0`)**: Removed the default 2-track concurrency cap in `trackrun` / `driver.run_tracks()` so all explicitly selected tracks run in parallel by default; pass optional `--jobs N` (`N >= 1`) only when throttling is desired.
- **V2 dashboard alignment & visual redesign**:
  - Integrated `picks.evaluate_picks()` into dashboard `overview()`, `tracks()`, and `/api/picks`: tracks with unmet dependencies or open decisions are marked `blocked` / non-selectable (`control=blocked` filter added), and ready tracks surface in an interactive **Parallel Waves** bar with one-click wave selection and shared-area overlap warnings.
  - Added an 8-stage **V2 Pipeline Stepper** (`Worktree → Verify → Review → Land → Triage → Local sync → Cleanup → Done`), live `nextAction` command hint copy, branch/review-round metadata, and an inspectable **Cleanup receipt** (`/api/tracks/<id>/evidence/cleanup`) in Track Detail.
  - Added a V2 `trackrun` command builder (`--provider` / `--endpoint` live preview) in the floating selection dock and clickable option chips on open decision cards.
  - Fixed V2 boolean `verificationOk` (`true`/`false` and `outcome: "omitted"`) display in Activity, removed spurious `"Landing evidence is missing."` noise on unstarted tracks, localized all V2 event types/steps across all four languages (`en`, `ko`, `ja`, `zh-CN`), and guarded `null` track links in the event timeline.
  - Rebuilt `style.css` into a cohesive light/dark design system preserving full WCAG contrast compliance (`>= 4.5:1` text, `>= 3.0:1` boundaries).
- **Updated documentation**: Added a dedicated `What changed in 2.0 (v2 vs. v1)` comparison & migration section across all four README guides (`en`, `ko`, `ja`, `zh-CN`) and synchronized `OPERATIONS` concurrency docs.

## 2.0.0 — 2026-12-11

- **Architectural reset (Option A)**: Replaced the v1 read-only JSON file-proposal host engine (~18k LOC across 80 modules) with a lean deterministic workflow spine (~5k LOC across 19 modules). Coding agents now work directly inside their isolated track worktrees—editing files, running focused tests locally, iterating quickly, and committing on track branches.
- **Shared deterministic state machine (`todo-flow next --track ID`)**: One read-only evaluator powers both single-track skill sessions and the non-LLM parallel driver (`prepare-worktree → implement → verify → [open-pr] → review ↔ fix-loop → land → triage → sync-local → cleanup → complete → done`), with bounded `max_review_rounds` escalation to `awaiting-decision` and automatic `git merge --abort` protection on landing conflicts.
- **First-class Gemini Antigravity CLI (`agy`) support** alongside Claude Code (`claude`) and Codex (`codex`), plus custom `--provider command`:
  - `install-skills --agent agy|claude|codex|all` installs to `.agents/skills` (shared by `agy` and `codex`) and `.claude/skills` (`claude`), preserving coexistence aliases (`--alias ROLE=NAME`).
  - Interactive launch via `agy -i` (`--model`, `--effort`, `--mode`) in Orca terminals, with explicit headless fallback (`agy -p --mode auto --add-dir ...`, plus opt-in `--auto-approve` for unattended headless worktrees).
  - Strictly read-only headless review sessions (`--disallowedTools Edit Write` for Claude, `--stdin` review submission without temporary files).
- **Orca-first, plain `git worktree` baseline**: Automatically uses managed Orca worktrees and visible interactive agent sessions when Orca is running, and cleanly falls back to plain `git worktree` anywhere Orca is absent, with verified removal in both Git and Orca inventories.
- **Preserved quality and safety invariants**: Exact-HEAD verification receipts (with reuse on unchanged trees and honest `--skip-reason` omission), independent exact-HEAD review with contradiction guards, single-writer landing, atomic post-landing triage (in-scope defects cannot escape to follow-up tracks or watches), safe `git pull --ff-only` primary checkout sync, 4-language loopback dashboard (`en`, `ko`, `ja`, `zh-CN`), rich HTML/Markdown track documents, and guarded `uv tool` upgrades with standalone rollback (`upgrade.py`).
- **Breaking state format (`format: 2`)**: V2 detects legacy v1 `.catalog.json` (`format: 1`) state directories and refuses silent corruption, instructing users to preserve/archive v1 state and initialize a fresh v2 state directory.

## 0.1.2 — 2026-10-07

- Show delivery and cleanup progress separately, including deferred or missing cleanup evidence. Add visible track IDs and expandable planning summaries with work estimates and worker recommendations.
- Notify users when action is required, with localized dashboard notifications.
- Prefer interactive Claude workers in owned Orca worktrees, preserving read-only tools, session-bound transcript collection and explicit fallback evidence.
- Add optional verification concurrency limits shared by drivers using the same state, with durable queue and process-cleanup evidence.
- Add read-only version diagnostics for the engine, PATH commands, project skills, dashboards and a selected release wheel.
- Compare recorded worker quality and timing only within compatible evidence groups; include synthetic examples without claiming model rankings.
- Require primary local checkout synchronization before reporting an authorized track run complete.
- Keep state/configuration formats and worker/skill protocols unchanged.

- Add a tag-only release workflow (`.github/workflows/release.yml`) for future releases. It refuses an existing release, checks that the checked-out commit is the tag commit and that the tag matches the package version, builds into `dist/release`, keeps the source-archive, clean-installation and `SHA256SUMS` checks, attests exactly the wheel and source archive with SLSA build provenance and publishes those same files. Write permissions exist only in the release job; existing releases and files are never replaced.
- Document consumer verification with `gh attestation verify` pinned to this repository, the release workflow and the release tag ref, plus the approved source commit when specified. `v0.1.1` and earlier releases are unchanged and have no attestations.
- Add text contract tests for the release workflow triggers, permissions, action pin, attested and uploaded files, immutability and the documented verification policy. Signing and live verification have not yet been exercised on a published release or fixture.

## 0.1.1 — 2026-10-04

- Distinguish a newly prepared merge from a completed no-op proposal receipt, preserving both merge parents and idempotent retries after restart.
- Retire superseded owned clean integration checkouts only when their contents and original parents are included in the confirmed landing. Preserve a recoverable commit reference, ownership evidence and interrupted-removal receipts; retain changed or uncertain resources.
- Isolate test runtime homes, registration, locks and child processes from the real installation, including interrupted tests and failed fixture setup. Preserve real update exclusion checks.
- Keep state/configuration formats and worker/skill protocols unchanged. No data migration is required.

## 0.1.0 — 2026-10-04

- Provide English, Korean, Japanese and Simplified Chinese dashboard labels and core guides, with project-isolated language preferences and preserved navigation, drafts and authored content.
- Add persistent light/dark theme selection and readable dashboard surfaces without rewriting authored documents.
- Show each worker attempt's selected and confirmed model/reasoning effort, distinguishing delegation, missing records and unreadable evidence.
- Support role-based worker profiles and mixed, Codex-only and Claude-only routing with durable selection provenance.
- Separate inconclusive verification from declared implementation failure so environment/check failures do not automatically request speculative code changes.
- Give independent reviewers explicit source provenance and distinguish confirmed facts from implementer claims. Add public examples and offline quality cases based on independently specified expectations and counterexamples.
- Preserve existing Claude/Codex skill installations, project bindings and local edits during coexistence-aware installation and updates.
- Defer follow-up claims until the previous execution releases its track lock; retain execution ownership checks and deterministic handoff/cancellation regressions.
- Document how to reuse confirmed feedback with its source, scope, counterexample and regression evidence without expanding authorized work.
- Keep state/configuration formats and worker/skill protocols unchanged. No data migration is required.

Known recovery limits: historical identical no-op proposal journals and superseded synthetic integration commits outside the landed ancestry can still require evidence-preserving manual recovery.

## 0.0.9 — 2026-10-01

- Run explicitly configured preflight checks before the full verifier, stopping on the first failure and retaining each command's original logs.
- Support related checks for intermediate changes while requiring full verification for publication, independent review, landing and completion. Bind verification scope and the ordered policy to candidate identity and cache eligibility.
- Validate supplied machine evidence against the condition ID, document revision, candidate HEAD, verification execution and original artifact digest. Preserve prose-only evidence and keep artifact integrity separate from semantic condition satisfaction.
- Record worker termination and proposal parsing/validation separately, retain original failure evidence and expose read-only inspection through `todo-flow worker-stop`.
- Support explicit request-scoped worker attempt limits with durable usage, decision waits and authorized increments; restarting a driver does not reset the limit.
- Reclaim obsolete failed integration checkouts after confirmed repair, preserving original evidence, ownership checks and later user changes. Require cleanup of run-owned resources before reporting trackrun completion.
- Clarify disabled dashboard selection states and resuming paused work in the English and Korean guides.
- Keep state/configuration formats and worker/skill protocols unchanged.

## 0.0.8 — 2026-09-30

- Group Activity by track with current work, assignment and decision waits, recent verification results, and bounded task details. Preserve full instructions, evidence links and selection across Korean/English switching and reloads; mark stale or disconnected observations as needing confirmation.
- Merge clearly identical pending assess/work obligations only for the same track, candidate, document revision, task kind and exact purpose. Preserve each parent request atomically, including interrupted writes and cache reconstruction; completed tasks are not reused as new fulfillment evidence.
- Support bounded `replace-v1` text proposals with exact base/file checks and durable application recovery, while preserving unrelated edits and legacy whole-file proposals.
- Retain original verification stdout/stderr as separate artifacts with bounded reads and explicit missing, partial and completed states. Keep log evidence available through recovery and dashboard detail views.
- Keep state/configuration formats and worker/skill protocols unchanged.

## 0.0.7 — 2026-09-28

- Remove the default 600-second worker deadline across native and compatibility workers and their supervisors. Explicit project limits remain supported; JSON `null` selects unlimited execution.
- Register native worker activity in the owning Orca worktree's sidebar through a host-side status bridge. Verify the actual pane projection and retain its receipt without enabling model hooks or treating UI state as completion evidence.
- Check native worker claims while waiting, retire unchanged viewers after confirmed cancellation cleanup, and expose concrete native failure diagnostics.
- Avoid filesystem and Git checks for each streamed output fragment; fence complete native proposals before adoption. Periodically reconcile full history on the same connection so a missing completion notification cannot leave a finished worker waiting indefinitely. Preserve partial WebSocket frames across idle polls.
- Cancel active native, headless and verification work through owned process supervision, preserving cancellation evidence across recovery.
- Reclaim unchanged verifier-generated artifacts and remove confirmed landed, owned Git/Orca worktrees. Consume native viewer retirement and attributed supervisor exit evidence, while preserving uncertain or reused resources.
- Keep agent work within the user-requested scope, report additional work separately, reuse sufficient verification evidence and retain automatic cleanup unless the user explicitly requests resource preservation.

## 0.0.6 — 2026-09-28

### Fixed

- Remove the exact Codex CLI version gate and credential-file restrictions from native worker selection. Reuse the existing Codex login without copying credentials, while retaining read-only execution and disabling inherited MCP tools for the worker.
- Remove terminal-count limits, capacity ledgers and project-wide historical terminal admission checks. Old launch records and ledger files no longer block new workers and remain preserved as historical evidence.
- Preserve completed native proposals when terminal viewer cleanup is deferred. Keep process termination, exact session/HEAD checks and protection of user-owned terminals.

### Changed

- Remove the unused intermediate headless supervisor and tests for retired capacity restrictions. Continue cleaning each owned terminal after its worker exits.
- Run one Linux/Python 3.11 job for normal code changes. Version-only releases run lint, package build and clean installation checks without repeating the runtime suite; dependency and updater changes retain relevant checks. The four-environment Linux/macOS × Python matrix remains available through manual dispatch.
- Keep state/configuration formats and worker/skill protocols unchanged. Old terminal concurrency/idle settings no longer impose an additional admission limit; `--jobs` still controls driver task concurrency.

## 0.0.5 — 2026-09-27

### Added

- Declare verification inputs with `init --verify-identity`: track selected files, environment digests and a nonce alongside exact-candidate evidence. Changed or unavailable inputs invalidate cached success; legacy evidence requires fresh verification.
- Support native Orca-managed Codex worker sessions for the verified Codex CLI 0.157.1 protocol, with owned workspaces, isolated App Server sessions, exact thread/turn associations and fresh review provenance. Launch status and the dashboard expose the recorded mode and compatibility reason.
- Add bounded worker-terminal capacity, durable retirement evidence and synthetic terminal/native-session measurement scripts.

### Fixed

- Preserve process ownership and cleanup evidence across worker/verification exit, interruption and recovery. Unknown process or terminal cleanup blocks replacement instead of allowing uncertain duplicate launches.
- Retire owned idle Orca/tmux worker terminals with checked identity and activity, retain uncertain resources for inspection, and account for existing terminals before dispatch.

### Changed

- Ground planning, work, review and starter-template acceptance conditions in the selected outcome and affected invariants; preserve user tradeoffs and keep optional improvements outside required scope.
- Document verification-input limits, native-session compatibility and this repository's initial self-hosting setup. State/configuration formats and worker/skill protocols remain unchanged.

### Validation

- Published `0.0.4` to `0.0.5` engine upgrade, skill update/rollback and engine rollback passed in an isolated installation; canonical state, pending work and language bindings remained unchanged.
- Synthetic future-version update checks passed, including active-dashboard exclusion, failed-update rollback and recovery with the CLI missing. Synthetic wheels are test fixtures only.
- Native-session coverage uses local synthetic server/CLI/process fixtures; real-model/external live acceptance for the new native route has not been performed.

## 0.0.4 — 2026-09-25

### Fixed

- Commit only proposed paths during ordinary work, preserving unrelated staged/unstaged changes and refusing to overwrite existing edits on proposed paths. Integration repairs validate a durable checkout/index checkpoint and record the adopted merge tree before committing.
- Check clean checkout and exact HEAD before verification cache reuse, before/after review, and at review recording, publication and landing gates. Verification that changes HEAD cannot be recorded as successful; an identical tree at a new HEAD needs current evidence.
- Run verification commands in a separate process group. On timeout, terminate and confirm the group, including children surviving their parent or ignoring termination; successful parents cannot leave background writers. Unconfirmed cleanup requires attention instead of scheduling more work.

### Validation

- 123 Python tests passed locally, including 11 execution-boundary tests and 11 integration-repair tests. The boundaries were reproduced against `0.0.3` using local Git repositories and real subprocesses without model calls or remote publication.

- Published `0.0.3` to `0.0.4` engine upgrade, skill manifest update/rollback and engine rollback passed in an isolated installation; canonical state, pending work and language bindings remained unchanged.

## 0.0.3 — 2026-09-25

### Fixed

- Connect failed integration to the repair checkout: fetch and pin the current base, merge it into the candidate branch, and provide conflict markers plus readable ancestor/candidate/base files through evidence paths. Resume interrupted repairs without discarding the merge, including after a decision answer or a commit before state persistence.
- Require renewed verification, publication and independent review of the repaired candidate before landing. Preserve both merge parents even when resolution keeps the candidate tree. Distinguish Git execution errors from actual unresolved conflicts, and repair combined-verification failures on the merged tree.

### Validation

- 111 Python tests passed for the repair implementation, including 10 local Git conflict/recovery regressions. Repair tests use deterministic workers reading real checkout and evidence files; no new live-model acceptance is claimed.
- Published `0.0.2` to `0.0.3` engine upgrade, skill manifest update/rollback and engine rollback passed in an isolated installation; canonical state and language bindings remained unchanged.

## 0.0.2 — 2026-09-24

### Fixed

- Complete the resource lifecycle after delivery: clean owned implementation/integration/triage worktrees and confirmed idle worker terminals, retain evidence and branches, and journal deferred or interrupted cleanup for retry without reopening the track.
- Commit task completion and track completion atomically so reconciliation cannot reopen finished work in between. Preserve the candidate SHA separately from the triage checkout SHA.

### Validation

- Upgraded an isolated installation from the published `0.0.1` wheel to `0.0.2`, updated and rolled back project skills, then rolled back the engine. Canonical state and project language bindings remained unchanged.
- Real Codex workers in 14 Orca terminals completed three parallel tracks through independent reviews, GitHub PR merges, triage and issue closure in a fresh public fixture, without decisions or runtime errors. Follow-up documentation was registered/linked and left unselected. See the [run artifacts](https://github.com/JakeB-5/todo-flow-terminal-e2e-20260924).

### Changed

- Path-based worker protocol 2: run in the assigned checkout with read-only search/read tools; pass document, diff and evidence paths instead of source snapshots. Remove the aggregate 150 KB source cap and diff truncation. Legacy custom adapters must adopt protocol 2 explicitly.
- Prefer visible Orca terminals, configured terminal launchers or an existing tmux session; use headless when unavailable or explicitly selected. Preserve streamed logs, terminal handles, worker PIDs and completion receipts, and stop uncertain launches without spawning duplicates.
- Skip the CI matrix for root Markdown guides and presentation assets alone. Check `main` pushes and pull requests, avoid duplicate tag/feature-branch push runs, cancel superseded runs and allow manual full checks.

## 0.0.1 — 2026-09-24

### Added

- English and Korean workflow-cycle diagrams covering todo, trackpicks, trackrun, watchlist and follow-up selection.
- Installed version reporting for both CLI entrypoints, explicit release compatibility contracts and rejection of unknown state/config/worker/skill formats.
- Guarded uv-tool engine upgrades from a supplied newer wheel, environment/entrypoint backups, rollback, and an independent runner for recovery when an update interrupts the CLI.
- Per-project skill installation manifests, dry-run updates, user-edit/conflict handling, legacy baseline adoption, retired-resource handling and recoverable rollback.
- Cooperative runtime/update locks, known-project compatibility preflight, and blocking for unresolved running work or recorded live workers.
- Update operations guide, a prioritized future release checklist and isolated real uv-tool update/rollback/failure acceptance tests.

- English-first README with a Korean companion, product demonstration, first-run walkthrough, support matrix and FAQ.
- Dedicated agent installation, operations and demo guides that work without ignored local design notes.
- MIT license and package license metadata.
- Project language choice during initialization and standalone skill installation: English or Korean. Interactive CLI prompts; unattended CLI defaults to English; installation agents ask when no preference is available.
- English/Korean dashboard messages, accessible labels, localized dates/counts and a project-specific browser display preference.
- Project language in installed skill context, built-in worker instructions, custom-adapter input and generated follow-up documents.
- Optional, nonblocking Jev recommendations for todo investigation/overlap screening and watchlist changed-source review.
- Public-safe HTML track examples and reproducible dashboard captures.
- CI configuration for local tests, Python lint/format, dashboard localization and package builds on Linux and macOS.
- `todo-flow` CLI and `trackrun` entrypoint for selected durable work requests.
- Project-installed todo, track-picks, work, review, landing, triage and Watch skills.
- HTML/Markdown/JSON registration with preserved SVG, images, JavaScript assets and document revisions.
- Searchable file authority, rebuildable query cache and migration from legacy SQL state.
- Parallel tracks in separate worktrees; ownership, durable handoffs, questions, pause/resume/cancel and recovery.
- Independent Claude/Codex workers and exact-candidate review.
- GitHub issues, PRs and reviews; verified integration commits, effect receipts and reconciliation.
- Post-landing triage for original-scope repairs, existing/new TODOs, conditional watches and evidence-based closure.
- Continuous active TODO lists, separate completed search, activity and evidence views.
- Local tests, disposable public acceptance scripts and synthetic large-list fixtures.
- A 33× daily commit activity visual with collapsible measurement notes and anonymous January–September aggregates.

### Changed

- Prepare package metadata and public version references for the first `0.0.1` release.

- Public skill instructions and starter templates now use English. New user-facing content follows the selected project language; existing documents are preserved.
- README prioritizes product outcomes, actual UI, quick start and an agent installation prompt; detailed operation has moved to shared root guides.
- Tracks and runtime records use files as authority; SQLite is disposable.
- Follow-up registration remains separate from selection; completion and issue closure require current cleared triage.
- `docs/` remains local-only and excluded from Git and distributions. Shared usage and contribution guidance does not depend on it.
- Public documents, examples and metric assets omit identifying source-project metadata.

### Fixed

- Install ripgrep explicitly in CI instead of relying on runner images; use current action releases and a validated uv version.

- Triage duplicate search no longer mistakes historical `revisions/` documents for current track IDs.
- Post-landing repair reopens the issue and distinguishes closure receipts for the new delivery cycle.

### Validation of update support

- 81 Python tests and six dashboard localization tests passed; the update cases include conflicts, exact rollback, interrupted recovery, retired skills, protected context, unsupported formats and maintenance exclusion.
- Isolated real uv tool acceptance exercised `0.0.1` to a synthetic `0.0.2`, active-dashboard blocking, skill update/rollback, engine rollback and automatic rollback of a deliberately broken synthetic `0.0.3`.
- The external recovery runner restored an interrupted installation after its CLI disappeared, without the original update environment variables.
- Every canonical project state file remained byte-for-byte unchanged, and queued work remained queued. No models or remote effects were used by this update acceptance test.
- Release build, Python lint/format, JavaScript checks and package contents verified locally. The hosted CI update matrix is configured but has not been run here.

### Validation of language and documentation changes

- 65 Python tests and six dashboard localization tests passed, including language persistence, project isolation, adapter input, document preservation and focused decision drafts.
- Both languages checked in the real browser at desktop and narrow widths. Selection, unsent answers, expanded details, archive search and reload preferences were preserved.
- Interactive terminal language selection, isolated wheel installation, bundled templates/translations and source distribution contents verified.
- Python lint/format, JavaScript syntax and all nine skill metadata checks passed. Hosted CI is configured but has not been run as part of this change.

### Prior validation

- 2026-09-24: the prior runtime suite passed 57 tests.
- A real terminal exercise covered agent-authored HTML TODOs, selection, parallel implementation, review, landing, triage and issue closure. Two initial tracks recovered in new sessions after the duplicate-search fix; a fresh track then completed without further intervention.
- That disposable public fixture had three merged PRs, three closed issues and 13 passing tests on the final remote main. This does not establish large-codebase, Forgejo or multi-repository support.
