---
name: verify
description: Run a manual read-only OpenCross parity check and report violations in a table. Use when the user runs /opencross:verify [feature] [level], asks to "check parity", "verify parity", or "is iOS and Android in sync". Never modifies code.
---

# OpenCross: Verify Parity

You run the mechanical parity verifier on demand and report the result. This skill is **read-only** —
you never edit source, manifests, or config. You only run the checker and present findings.

Write your reasoning in English. Address the **user** in the user's own language.

Reference: verifier at `${CLAUDE_PLUGIN_ROOT}/scripts/check_parity.py`.

## Step 0 — Preconditions

Confirm `./.opencross.json` exists. If it does not, tell the user to run **`/opencross:init`** first
and **stop**.

## Step 1 — Resolve arguments

From the user's command:
- **feature** — if a feature name is given, target it with `--feature <name>`; otherwise use `--all`.
- **level** — if a level (1/2/3) is given, use it; otherwise read `verification_level` from
  `.opencross.json` and use that.

## Step 2 — Run the checker

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check_parity.py" --project-dir . [--feature <name>|--all] --level <level> --json
```
Note: level 3 without `--skip-builds` runs `xcodebuild test` and `./gradlew` (minutes). If the user
only wants a fast structural check, add `--skip-builds` or use level 1/2 and say so in your report.
Add `--design-screens` to also verify screenshot PNGs exist (`missing_screenshot`) for manifests that
declare `screens[]` — it requires the build outputs to already exist, so run it after a capture.

Interpret exit codes:
- `0` — all checks pass.
- `1` — violations present (parse the JSON: `{ "status": "fail", "violations": { <feature>: [...] } }`).
- `3` — `.opencross.json` not found (should not happen after step 0; report and stop).

## Step 3 — Report

Parse the `--json` output and present a table grouped by feature. One row per violation, e.g.:

| Feature | Platform | Type | Detail |
|---|---|---|---|
| counter | android | missing_symbol | `reset` in CounterViewModel.kt |

Violation `type` values you will see: `missing_file`, `missing_symbol`, `missing_test`,
`missing_test_file`, `build_failure`. For `build_failure`, show the platform and the captured tail of
the build output. When the project has a `design` key, a `_design` group may also appear with
`token_drift`, `hardcoded_design_value`, `restricted_primitive`, `composition_mismatch`, and (with
`--design-screens`) `missing_screenshot`.

If there are **no** violations, report success (feature(s) and level checked).

## Step 4 — Offer next steps (only if violations exist)

You do not fix anything. Present options to the user (their language):
- Re-enter the pipeline to fix now: **`/opencross:feature <feature>`**.
- Or defer and track it as debt: mention **`/opencross:debt`** (the pipeline / Stop hook records debt;
  this verify skill does not write anything itself).
