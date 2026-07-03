# OpenCross

A Claude Code plugin for building iOS and Android **both fully native**, yet **from a single structure**.

Read in other languages: [한국어](README.ko.md)

When you request a feature, OpenCross implements it on iOS (SwiftUI) first and treats the resulting **parity manifest** as a contract to mirror the feature on Android (Jetpack Compose) down to file structure, symbols, and behavior (tests). Equivalence is guaranteed not by the agents' diligence but by **mechanical verification** (a Python verifier + a Stop hook).

## Install

```
/plugin marketplace add younkyumjin/OpenCross
/plugin install opencross@opencross
```

To install directly from a local checkout, a path also works: `claude plugin marketplace add <path to this repo>`

## Usage

| Command | Description |
|---|---|
| `/opencross:init` | Scaffold an iOS+Android monorepo when the folder is empty (greenfield), or analyze an existing app pair and reverse-generate `.opencross.json` (adopt) |
| `/opencross:feature <name>` | The full feature pipeline: spec → iOS implementation → gate A → Android mirror → gate B → parity gate C → semantic audit → optional design gate D → atomic commit |
| `/opencross:verify [feature]` | Manual parity check and report (all features by default; level from config) |
| `/opencross:debt` | View and resolve parity debt (managing items left out of sync, e.g. by staggered releases) |

## Architecture

```
feature request
  └─ specs/<feature>.md          platform-neutral spec (source of truth)
       └─ ios-developer          SwiftUI+MVVM implementation + XCTest
            └─ parity/<feature>.json    ← iOS's output and Android's contract
                 └─ android-developer   Compose+MVVM mirror (no files outside the manifest)
                      └─ check_parity   L1 files / L2 symbols / L3 test execution
                           └─ parity-auditor  semantic audit (behavioral differences machines miss)
```

### Verification levels

| Level | What it checks | When it runs |
|---|---|---|
| L1 | Files declared in the manifest exist on both sides + undeclared-file detection | Always |
| L2 | L1 + type/function symbols exist in both files (word-boundary matching) | Stop hook (milliseconds) |
| L3 | L2 + matching-scenario test names exist + `xcodebuild test` / `gradlew test` actually pass | `/opencross:feature` gate |

### File classification — "asymmetry is allowed, but only undeclared asymmetry is caught"

| manifest bucket | Meaning | Check |
|---|---|---|
| `files[]` | Fully symmetric (structure + symbols + tests) | Both exist + symbols + tests |
| `platform_specific[]` | Structure corresponds, contents are platform-specific (haptics ↔ haptics) | Both exist only |
| `platform_only[]` | Legitimately exists on one platform only (WidgetKit, Live Activities, etc.) | That side exists + **reason required** |
| A file in neither | Accidental drift | `undeclared_file` violation |

The validity of a `platform_only` reason ("is it genuinely platform-specific, or is it dodging parity?") is audited by parity-auditor. The undeclared-file scan covers source files under the feature directories (iOS `Features/`, Android `features/`); scaffolding (App.swift, MainActivity.kt, etc.) is out of scope.

## Design parity (v0.3)

The same philosophy as code parity, applied to design: **design values cannot live outside tokens, UI cannot be assembled outside components, and assembly order is compared by machine.** Pixel-identity is not the goal (platform idioms are respected) — the pixel domain is judged by the `visual-auditor` (a multimodal audit).

Design parity is **opt-in**: it activates only when `.opencross.json` has a `design` key. Projects without it skip all design checks entirely (backward compatible / adopt-friendly). Add `design/tokens.json` and the `design` block later to enable it.

### Three layers

| Layer | What it guarantees | How | Violation types |
|---|---|---|---|
| D1 tokens | Color/spacing/radius/typography derive from a single source | tokens.json → **generate** both platforms' code + regeneration diff + hardcoded-value lint | `token_drift`, `hardcoded_design_value` |
| D2 components | UI is composed only from design-system components | DS components are declared in a parity manifest (`parity/_design_system.json`) + a lint that forbids raw primitives | `restricted_primitive` (plus existing L1/L2/undeclared extended to the DS directory) |
| D3 composition | Screens stack components in the same order | Extract the DS-component call sequence from each View/Screen → compare both sides | `composition_mismatch` |
| D3+ visual | Equivalence of brand/hierarchy/spacing intent | Screenshot pairs (iOS snapshot-testing, Android Roborazzi) → visual-auditor | audit verdict (gate D) |

### Token generation

`design/tokens.json` is the single source of truth. `gen_tokens.py` (stdlib only, deterministic output) generates:
- iOS → `<ios.source_dir>/DesignSystem/DesignTokens.swift`
- Android → `<android.source_dir>/designsystem/DesignTokens.kt`

Each generated file starts with the header line `// GENERATED by opencross gen_tokens — DO NOT EDIT`, which also serves as the lint-exclusion marker. When you change tokens, regenerate:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/gen_tokens.py" --project-dir .
```

`check_parity` re-imports `gen_tokens` and compares the regenerated string against the disk file — any mismatch is a `token_drift`.

### Design gate D (screenshots + visual audit)

Runs between step 7 and step 8 of `/opencross:feature`, only for features that declare `screens[]` in their manifest:
- iOS: SnapshotTesting (SwiftUI) → PNGs under `__Snapshots__/`
- Android: Roborazzi + Robolectric (JVM rendering, no emulator) → PNGs under `app/build/outputs/roborazzi/`
- `check_parity --design-screens` confirms both platforms' PNGs exist (`missing_screenshot`)
- The pipeline hands the PNG pair to the **visual-auditor** agent (multimodal Read), which returns `VERDICT: PASS | FAIL` with per-item findings. Legitimate platform idioms (nav bars, system fonts, back affordance) pass.

Features without `screens[]` skip gate D. Static design violations (`_design`) surface at gate C.

### Design violation types

`token_drift`, `hardcoded_design_value`, `restricted_primitive`, `composition_mismatch`, `missing_screenshot` — all reported under the `_design` group in the verifier's JSON output.

### Hybrid enforcement

- **During the pipeline** (`.opencross/state.json` active): on a parity violation the Stop hook **blocks** the session from ending and directs a fix.
- **Otherwise**: violations are recorded in `.opencross/parity-debt.json` and only warned about — allowing an intentional staggered release (iOS first). Resolve via `/opencross:debt`.
- **Other projects**: with no `.opencross.json`, the hook passes silently (no-op).
- **Recovery**: if a session ends abnormally and leaves state behind, it is auto-marked stale after 2 hours. To release immediately, delete `.opencross/state.json`.

### Project files

| File | Owner | Role |
|---|---|---|
| `.opencross.json` | Project | Config: source roots, scheme/module, verification level, optional `design` block (`init` creates it) |
| `design/tokens.json` | Project | Single source of truth for design tokens (optional; enables design parity) |
| `parity/<feature>.json` | Pipeline | Per-feature file/symbol/test correspondence contract |
| `parity/_design_system.json` | Pipeline | DS-component declarations (a regular manifest named `_design_system`) |
| `specs/<feature>.md` | Pipeline | Platform-neutral feature spec |
| `.opencross/` | Runtime | state.json (pipeline state), parity-debt.json (debt) — not committed |

## Requirements

- macOS + Xcode (at least one simulator), [XcodeGen](https://github.com/yonaskolb/XcodeGen) (`brew install xcodegen`)
- Android SDK (default path `~/Library/Android/sdk` auto-detected); Java auto-falls-back to Android Studio's bundled JBR
- Python 3.9+ (macOS's built-in python3 is enough — no external packages)

## Living example

`demo/` is an artifact this plugin produced itself: a DemoApp monorepo scaffolded by `init`, with a counter feature committed exactly as it passed the whole pipeline (L3 + semantic audit). `demo/parity/counter.json` is a real example of the manifest contract. (The demo predates design parity and carries no `design` key, so it exercises the code-parity path.)

## Limitations

- Fixed stack: SwiftUI + Jetpack Compose, MVVM on both sides. UIKit/XML legacy is unsupported.
- Symbol checks are word-boundary grep — an identical word inside a comment can be mistaken for a symbol (the semantic audit compensates).
- No CI integration — verification runs locally.
- Design parity spacing/padding lint is intentionally excluded (too noisy) — spacing intent is the visual-auditor's domain.
