---
name: init
description: Initialize an OpenCross dual-native (iOS + Android) parity project. Use when the user runs /opencross:init, asks to "set up OpenCross", scaffold a new cross-platform app, or adopt OpenCross into an existing iOS/Android repo. Detects greenfield vs adopt mode automatically.
---

# OpenCross: Initialize Project

You set up an OpenCross project: the on-disk contract (`.opencross.json`), the scaffolding
(`ios/`, `android/`, `parity/`, `specs/`), and verify that the mechanical parity engine can run.

Write your reasoning and any files in English. Address the **user** in the user's own language.

Reference paths (never hardcode plugin locations — always use the variable):
- Verifier: `${CLAUDE_PLUGIN_ROOT}/scripts/check_parity.py`
- Env fallbacks: `${CLAUDE_PLUGIN_ROOT}/scripts/env.sh`
- Templates: `${CLAUDE_PLUGIN_ROOT}/templates/{ios,android,project}/`

This is the **only** skill that does NOT require `.opencross.json` to already exist — it creates it.
If `.opencross.json` already exists in the cwd, stop and tell the user the project is already
initialized (point them at `/opencross:feature`).

## Step 0 — Detect mode

Inspect the current working directory:
- **iOS present** if any of: `*.xcodeproj`, `*.xcworkspace`, or a `project.yml` exists.
- **Android present** if any of: `settings.gradle`, `settings.gradle.kts`.

Decide:
- **greenfield** — neither iOS nor Android project detected.
- **adopt** — at least one is detected. Never overwrite or modify existing source in adopt mode.

---

## Greenfield mode

### 1. Gather names
Ask the user for:
- **App name** (e.g. `DemoApp`) — used for `__APP_NAME__`.
- **Package** — default to `com.<lowercased app name with non-alphanumerics stripped>`
  (e.g. `DemoApp` -> `com.demoapp`). Used for `__PACKAGE__`.

Derive `__PACKAGE_PATH__` = the package with `.` replaced by `/` (e.g. `com.demoapp` -> `com/demoapp`).

Confirm all three values with the user before writing anything.

### 2. Copy templates
Copy the template trees into place:
- `${CLAUDE_PLUGIN_ROOT}/templates/ios/`     -> `./ios/`
- `${CLAUDE_PLUGIN_ROOT}/templates/android/` -> `./android/`
- `${CLAUDE_PLUGIN_ROOT}/templates/project/` -> repo root (this brings `opencross.json.template`,
  `parity/.gitkeep`, `specs/README.md`, and `design/tokens.json`).

The templates already carry the design-parity scaffolding, so nothing extra is needed to enable it:
- `design/tokens.json` — the single source of truth for design tokens (from the project template).
- iOS design-system directory `ios/<App>/Sources/DesignSystem/` with `DesignTokens.swift` (generated)
  and example DS components (e.g. `OXButton.swift`), plus `Tests/SnapshotSmokeTests.swift`.
- Android design-system directory `android/app/src/main/java/<pkg>/designsystem/` with `DesignTokens.kt`
  (generated) and mirrored DS components (e.g. `OXButton.kt`), plus a `ScreenshotSmokeTest.kt` (Roborazzi).
- The `opencross.json.template` already includes a `design` block (tokens path, DS dirs,
  `component_prefix`, `restricted_primitives`).

### 3. Substitute placeholders
Across every copied file, replace:
- `__APP_NAME__`     -> app name
- `__PACKAGE__`      -> package (dotted, e.g. `com.demoapp`)
- `__PACKAGE_PATH__` -> package path (slashed, e.g. `com/demoapp`)

Then **rename directories** that contain the placeholder in their path. The Android template ships
directories literally named `__PACKAGE_PATH__` (e.g.
`android/app/src/main/java/__PACKAGE_PATH__/`); the iOS template ships `__APP_NAME__/`. Move each to
its substituted path (create intermediate directories as needed). Verify no `__APP_NAME__` /
`__PACKAGE__` / `__PACKAGE_PATH__` token remains in any filename or file content when you finish.

### 4. Generate the iOS project
From the iOS root:
```
cd ios && xcodegen generate
```
If `xcodegen` is not installed, tell the user to run `brew install xcodegen`, then **stop** (do not
proceed — the rest depends on a generated `.xcodeproj`).

### 5. Generate the Gradle wrapper
From the Android root:
```
cd android && gradle wrapper --gradle-version 8.14.2
```
If this fails because `JAVA_HOME` is unset, source the env fallbacks first and retry:
```
cd android && source "${CLAUDE_PLUGIN_ROOT}/scripts/env.sh" && gradle wrapper --gradle-version 8.14.2
```

### 6. Write android/local.properties
Determine the Android SDK path (`$ANDROID_HOME`, else the fallback `~/Library/Android/sdk` that
`env.sh` uses). Write `android/local.properties` with:
```
sdk.dir=<absolute path to the Android SDK>
```

### 7. Produce .opencross.json
Rename/convert the copied `opencross.json.template` into `.opencross.json` at the repo root, with all
placeholders already substituted (from step 3). Confirm the final JSON matches the real on-disk
layout: `ios.source_dir`, `ios.test_dir`, `android.source_dir`, `android.test_dir` must point at
directories that now exist. Remove the leftover `opencross.json.template` file.

### 8. Ensure working dirs exist
`parity/` and `specs/` should now exist from the project template. If either is missing, create it.

### 9. Regenerate design tokens
Because `.opencross.json` now carries a `design` block, the verifier enforces that the generated
`DesignTokens.swift` / `DesignTokens.kt` match `design/tokens.json` exactly (`token_drift`). Regenerate
them from the token source so the on-disk files are authoritative:
```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/gen_tokens.py" --project-dir .
```
This writes `<ios.source_dir>/DesignSystem/DesignTokens.swift` and
`<android.source_dir>/designsystem/DesignTokens.kt` (each with the `// GENERATED …` header). Never edit
those files by hand — whenever `design/tokens.json` changes, rerun this command to regenerate, and
`--check` (no writes, exit 1 on drift) verifies they are current.

### 10. Verify
Run the engine at L1 and confirm a clean baseline (no manifests yet -> zero violations):
```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check_parity.py" --project-dir . --all --level 1
```
This must exit `0`. If it exits `3`, `.opencross.json` is missing or malformed — fix and rerun. If it
exits `1`, a manifest already references files that do not exist, or a design check failed (e.g.
`token_drift` — rerun `gen_tokens.py`) — resolve before finishing.

---

## Adopt mode

Do **not** copy templates, generate projects, or touch existing source. Reverse-engineer
`.opencross.json` from the existing repo, asking the user whenever a value is ambiguous.

### 1. Discover the iOS side
Find and confirm with the user:
- `root` — the directory containing the Xcode project (e.g. `ios`).
- `app_name` — the app target name.
- `scheme` — run `xcodebuild -list` (or read the `.xcodeproj`/`project.yml`) to enumerate schemes; ask
  the user which scheme drives tests.
- `source_dir` / `test_dir` — the Swift sources and XCTest directories (relative to repo root).
- `simulator` — default `iPhone 17 Pro`; confirm with the user.

### 2. Discover the Android side
Find and confirm:
- `root` — directory with `settings.gradle{,.kts}` (e.g. `android`).
- `module` — the app module (default `app`; read `settings.gradle` `include(...)`).
- `package` — the app namespace (read `namespace`/`applicationId` from the module `build.gradle{,.kts}`).
- `source_dir` / `test_dir` — main sources and unit-test dirs (the `com/...` package path under
  `src/main/java` and `src/test/java`).

### 3. Write .opencross.json
Assemble the config from discovered + confirmed values, matching this exact shape:
```json
{
  "version": 1,
  "verification_level": 3,
  "ios":     { "root": "...", "app_name": "...", "scheme": "...",
               "source_dir": "...", "test_dir": "...", "simulator": "iPhone 17 Pro" },
  "android": { "root": "...", "module": "...", "package": "...",
               "source_dir": "...", "test_dir": "..." }
}
```
Ask the user which `verification_level` (1/2/3) they want; default 3.

**Design parity is optional in adopt mode.** Do **not** add a `design` block unless the user asks — a
config without it skips all design checks (fully backward compatible). To activate design parity later,
the user adds `design/tokens.json`, adds a `design` block to `.opencross.json` (tokens path, DS dirs,
`component_prefix`, `restricted_primitives`), and runs
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/gen_tokens.py" --project-dir .` to generate the token files.

### 4. Create working dirs
Create `parity/` and `specs/` at the repo root if they do not exist. Do not touch existing code.

---

## Finish (both modes)

Report to the user (in their language):
- which mode ran, the app name/package (greenfield) or the discovered config (adopt),
- the final `.opencross.json` values,
- the verification result.

Then point them at the next step: run **`/opencross:feature <name>`** to implement the first feature
through the dual-native parity pipeline.
