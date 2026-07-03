---
name: feature
description: Run the OpenCross dual-native parity pipeline for one feature — spec, iOS implementation, Android mirror, three mechanical gates, and a semantic audit, ending in a single atomic commit. Use when the user runs /opencross:feature <name>, asks to "add a feature", or "implement <X> on both platforms with parity".
---

# OpenCross: Feature Pipeline

You orchestrate the full parity pipeline for a single feature. iOS is implemented first and authors
the binding `parity/<feature>.json` manifest (`files[]` fully symmetric, `platform_specific[]` structurally paired, `platform_only[]` one-sided with a mandatory reason — any feature source file outside these three buckets fails the gate as `undeclared_file`); Android mirrors it; three mechanical gates plus a
semantic audit enforce parity; the whole change lands as one atomic commit.

Write your own reasoning in English. Address the **user** in the user's own language.

Reference paths (always use the variable):
- Verifier: `${CLAUDE_PLUGIN_ROOT}/scripts/check_parity.py`
- Env fallbacks: `${CLAUDE_PLUGIN_ROOT}/scripts/env.sh`

Agents (invoke with the Task tool, `subagent_type` exactly as shown):
- `opencross:ios-developer`
- `opencross:android-developer`
- `opencross:parity-auditor`
- `opencross:visual-auditor` (design gate D only — multimodal screenshot audit)

The feature name comes from the user's argument (e.g. `/opencross:feature counter` -> `counter`). If
no name is given, ask for one. Use it verbatim as `<feature>` throughout.

---

## ABSOLUTE RULES — read before doing anything

- While `.opencross/state.json` exists with a live `active_feature`, the OpenCross **Stop hook blocks
  the session from ending** whenever L2 parity is violated. This is intentional. It keeps a
  half-implemented feature from being abandoned.
- **Never bypass the pipeline by deleting `state.json` to escape the hook.** `state.json` is deleted
  only by (a) successful completion (step 8) or (b) the documented cap-exceeded path (which also
  records debt and reports to the user). Any other deletion is forbidden.
- Do **not** commit partial state. A commit happens only after the whole pipeline completes (step 8).

---

## Step 0 — Load config and open the pipeline

1. Read `./.opencross.json`. If it is missing, tell the user to run **`/opencross:init`** first and
   **stop**.
2. Read `verification_level` from the config — this is the level used at gate C (step 6).
3. Write `.opencross/state.json` (create the `.opencross/` dir if needed):
   ```json
   { "active_feature": "<feature>", "started_at": "<now ISO8601 UTC>", "session_id": "<this session id>" }
   ```
   `started_at` must be current UTC time in ISO 8601 (e.g. `2026-07-02T09:15:00+00:00`).

## Step 1 — Write the spec

Author `specs/<feature>.md`, **platform-neutral** (no SwiftUI/Compose/API names). Include:
- **Overview** — one paragraph on what the feature does.
- **State** — the data the feature holds.
- **Actions** — the operations the user/system can trigger.
- **Screen composition** — the UI regions and what they show (neutral terms).
- **Test scenarios** — a list, each in given/when/then form, each with a unique `snake_case` name
  (e.g. `increment_increases_count`). These names become the contract for test symbols.

## Step 2 — iOS implementation

Delegate to `opencross:ios-developer` via the Task tool. Pass:
- the spec path `specs/<feature>.md`,
- the full contents of `.opencross.json`,
- the absolute project directory.

Expect back: SwiftUI+MVVM sources, XCTest tests, and `parity/<feature>.json` (status `ios-done`).

## Step 3 — Gate A (iOS build + test)

From the iOS root, run (prefer `run_in_background`; xcodebuild is slow):
```
xcodebuild build-for-testing test -scheme <ios.scheme> -destination 'platform=iOS Simulator,name=<ios.simulator>'
```
If it fails, re-delegate to `opencross:ios-developer` with the failure output and ask for a fix.
**Max 3 attempts** on gate A. If still failing after 3, go to the **Cap-exceeded** procedure.

## Step 4 — Android mirror

Delegate to `opencross:android-developer` via the Task tool. Pass:
- the spec path `specs/<feature>.md`,
- the manifest `parity/<feature>.json`,
- the iOS source paths (for behavioral reference only),
- the relevant `.opencross.json` fields (`android.source_dir`, `android.test_dir`).

Expect back: Compose+MVVM sources + JUnit tests, and the manifest `status` flipped to `complete`.

## Step 5 — Gate B (Android unit test)

From the Android root, run:
```
./gradlew :<android.module>:testDebugUnitTest
```
If `JAVA_HOME` is unset and it fails for that reason, retry after sourcing the fallbacks:
```
cd <android.root> && source "${CLAUDE_PLUGIN_ROOT}/scripts/env.sh" && ./gradlew :<android.module>:testDebugUnitTest
```
If tests fail, re-delegate to `opencross:android-developer` with the output. **Max 3 attempts** on
gate B. If still failing after 3, go to **Cap-exceeded**.

## Step 6 — Gate C (mechanical parity)

Run at the configured level:
```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check_parity.py" --project-dir . --feature <feature> --level <verification_level> --json
```
Interpret exit code: `0` = pass (advance to step 7); `1` = violations (parse the JSON); `3` =
`.opencross.json` missing (should not happen here — abort and report).

On violations, for **each** violation delegate the fix to the agent for the offending platform
(`ios` -> `opencross:ios-developer`, `android` -> `opencross:android-developer`), then rerun gate C.
**Max 3 attempts** on gate C on its own. See the shared cap below for the combined 6-7 limit.

**Static design violations surface here too.** If the project config has a `design` key, the JSON
carries a `_design` group with any `token_drift`, `hardcoded_design_value`, `restricted_primitive`, or
`composition_mismatch` violations. Route each to its platform agent (a `token_drift` means the
generated `DesignTokens.*` is stale — the fix is to rerun `gen_tokens.py`, not hand-editing).
`composition_mismatch` reports both call sequences — align the offending side to the other's order.

## Step 7 — Semantic audit

Delegate to `opencross:parity-auditor` (read-only) via the Task tool. Pass the spec, the manifest, and
both platforms' source paths. It reports PASS or FAIL with specific divergences.
- **PASS** -> advance to step 8.
- **FAIL** -> delegate the flagged fixes to the offending platform's agent, then **re-run step 6**
  (gate C) before re-auditing.

Caps for the 6-7 region:
- `parity-auditor` runs **at most 2 times**.
- The **combined 6-7 loop runs at most 6 times total**. **Do not reset this counter** on re-entry.
- If either cap is hit without a clean PASS, go to **Cap-exceeded**.

## Step 7.5 — Gate D (design screenshots + visual audit)

Runs **only** when the project config has a `design` key **and** the manifest declares a non-empty
`screens[]` array. If either is absent, **skip gate D entirely** and go to step 8.

Each `screens[]` entry is `{ "name": "<snake_case>", "ios": "<Tests test path>", "android": "<test name>" }`.
For the feature's declared screens:

1. **Generate the iOS screenshot(s).** From the iOS root, run the SnapshotTesting test(s) (prefer
   `run_in_background`):
   ```
   xcodebuild test -scheme <ios.scheme> -destination 'platform=iOS Simulator,name=<ios.simulator>' -only-testing:<screens[].ios>
   ```
   PNGs land under `__Snapshots__/`.
2. **Generate the Android screenshot(s).** From the Android root:
   ```
   ./gradlew :<android.module>:recordRoborazziDebug
   ```
   (Source `env.sh` first if `JAVA_HOME` is unset.) PNGs land under `app/build/outputs/roborazzi/`.
3. **Confirm both PNGs exist** with the design-screens check:
   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check_parity.py" --project-dir . --feature <feature> --level <verification_level> --design-screens --json
   ```
   A `missing_screenshot` violation means a capture did not run — fix the test and re-capture. Only
   proceed once both sides' PNGs are present.
4. **Visual audit.** For each screen, delegate to `opencross:visual-auditor` via the Task tool, passing
   the **iOS PNG path and the Android PNG path** (and the screen name; optionally `design/tokens.json`).
   It returns `VERDICT: PASS | FAIL` with per-item findings (`screen`, `issue`, `fix direction`).
   - **PASS** -> gate D passes; advance to step 8.
   - **FAIL** -> delegate each finding's fix to the offending platform's agent, re-capture the affected
     screenshot(s), then re-audit. **Max 2 attempts** on gate D. If still FAIL after 2, go to
     **Cap-exceeded** (record the visual findings as the failure summary).

## Step 8 — Complete

1. Confirm the manifest `status` is `"complete"`.
2. Delete `.opencross/state.json`.
3. Make **one atomic commit** of the entire change (spec, iOS, Android, manifest).
4. Report a summary to the user: what was built, which gates passed, the commit.

---

## Cap-exceeded procedure (any gate/loop cap hit)

1. Delete `.opencross/state.json` (releases the Stop-hook block; this is the sanctioned deletion).
2. Leave the manifest `status` at the current stage (e.g. `ios-done`) — do not fake `complete`.
3. Record the situation by appending directly to `.opencross/parity-debt.json` (do **not** use
   `--hook-mode` for this; write the JSON yourself). Upsert a `<feature>` key of the shape:
   ```json
   { "<feature>": { "feature": "<feature>",
                    "violations": [ ... current violations / failure summary ... ],
                    "recorded_at": "<now ISO8601 UTC>" } }
   ```
   Preserve any existing feature keys already in the file.
4. **Do not commit** the partial state.
5. Report to the user (their language): which stage stalled, the concrete cause (failing gate/output),
   and that the situation is tracked in parity-debt — resolve later via `/opencross:debt`.
