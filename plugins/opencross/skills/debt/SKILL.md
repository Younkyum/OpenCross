---
name: debt
description: View and resolve OpenCross parity debt — features whose parity was left violated and recorded in .opencross/parity-debt.json. Use when the user runs /opencross:debt, asks "what parity debt do we have", "show parity backlog", or "resolve the debt for <feature>".
---

# OpenCross: Parity Debt

You report and, on request, resolve recorded parity debt. Debt lives in
`.opencross/parity-debt.json`, keyed by feature; each entry is
`{ "feature", "violations", "recorded_at" }`.

Write your reasoning in English. Address the **user** in the user's own language.

Reference:
- Verifier: `${CLAUDE_PLUGIN_ROOT}/scripts/check_parity.py`

## Step 0 — Preconditions

Confirm `./.opencross.json` exists. If not, tell the user to run **`/opencross:init`** first and
**stop**.

## Step 1 — Read the debt file

Read `.opencross/parity-debt.json`. If the file is absent or an empty object, report **"부채 없음 / no
parity debt"** (in the user's language) and stop.

## Step 2 — Report the debt

Present a table, one row per feature key:

| Feature | Violations | Recorded at |
|---|---|---|
| counter | 3 (2 missing_symbol, 1 missing_test) | 2026-07-02T09:40:00+00:00 |

Summarize each feature's `violations` by type/platform and show `recorded_at`.

## Step 3 — Resolve on request

If the user asks to resolve/clear a feature's debt (e.g. "resolve counter"):

1. Read the manifest `parity/<feature>.json` to see how far it got (`status`) and which side the
   violations are on.
2. Re-enter the **`/opencross:feature`** pipeline procedure for that feature at the appropriate step —
   **do not restart from step 0/1** (spec already exists):
   - If the debt is on the **Android** side (most common — iOS was done, Android mirror incomplete),
     resume at **step 4** (delegate to `opencross:android-developer`) and continue through gates B (5),
     C (6), and the audit (7).
   - If the debt is on the **iOS** side, resume at **step 2/3** (`opencross:ios-developer` + gate A),
     then continue to Android (4) and gates.
   - Honor the same caps as the feature pipeline (3 per gate; combined 6-7 loop max 6; auditor max 2).
3. After the fix, run the mechanical check at the configured level:
   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check_parity.py" --project-dir . --feature <feature> --level <verification_level> --json
   ```
   Only when it exits `0` (pass) proceed to step 4.

## Step 4 — Clear the resolved entry

Once `check_parity` passes for the feature, remove **that feature's key** from
`.opencross/parity-debt.json` (preserve all other keys). If that leaves the file empty, write `{}`.
Then commit the resolved feature per the pipeline's completion rule (one atomic commit) and report the
outcome to the user.

If `check_parity` still fails after the caps, do not clear the key — update the entry's `recorded_at`
and violations, report the remaining cause to the user, and leave the debt in place.
