# Worker Routing Guide (V2)

TODO Flow V2 supports three first-class coding agent CLIs plus custom commands:

| Provider | CLI | Workspace Skills Path | Interactive Launch | Headless Fallback |
| --- | --- | --- | --- | --- |
| `claude` | `claude` | `.claude/skills` | `claude [--model M] [--effort E] PROMPT` | `claude -p PROMPT ...` |
| `codex` | `codex` | `.agents/skills` | `codex [--model M] [-c model_reasoning_effort="E"] PROMPT` | `codex exec ...` |
| `agy` | `agy` (Gemini Antigravity CLI) | `.agents/skills` | `agy [--model M] [--effort E] [--mode M] -i PROMPT` | `agy -p PROMPT --output-format text ...` |
| `command` | user template | any | custom argv with `{prompt}` | custom argv with `{prompt}` |

## Recording `workerPlan` in a track document

During `todo` registration, you may optionally suggest per-role routing in `workerPlan`:

```json
{
  "workerPlan": {
    "version": 1,
    "roles": {
      "work": {
        "provider": "agy",
        "model": null,
        "effort": "medium",
        "basis": "Direct worktree implementation with focused tests."
      },
      "review": {
        "provider": "claude",
        "model": null,
        "effort": "high",
        "basis": "Fresh independent exact-HEAD review against acceptance conditions."
      }
    }
  }
}
```

Guidelines:
- Set `model` or `effort` to `null` when the provider default is sufficient.
- Prefer an independent fresh session for `review` (optionally a different installed provider).
- `workerPlan` is a recommendation: explicit `--provider`, `--model`, or `--effort` flags on `trackrun` take precedence at execution time.
- Check installed providers anytime with `todo-flow doctor`.
