#!/usr/bin/env python3
"""OpenCross parity verification engine.

Python 3.9 compatible — no match-case (3.10+), no tomllib (3.11+).
CLI usage:
  python3 check_parity.py --project-dir <dir> [--feature <name>|--all]
                          --level {1|2|3} [--json] [--hook-mode] [--skip-builds]
"""

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# Config & manifest loading
# ---------------------------------------------------------------------------

def _read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def find_opencross_config(project_dir):
    """Return parsed .opencross.json or None if absent."""
    config_path = pathlib.Path(project_dir) / ".opencross.json"
    if not config_path.exists():
        return None
    return _read_json(config_path)


def load_manifests(project_dir, feature=None):
    """Return list of parsed parity/*.json manifests.

    If *feature* is given, load only that one manifest.
    Returns an empty list when the parity/ directory does not exist.
    """
    parity_dir = pathlib.Path(project_dir) / "parity"
    if not parity_dir.exists():
        return []
    if feature:
        path = parity_dir / f"{feature}.json"
        if path.exists():
            return [_read_json(path)]
        return []
    return [_read_json(p) for p in sorted(parity_dir.glob("*.json"))]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_join(base, untrusted_rel):
    """Join *untrusted_rel* under *base*, refusing escapes.

    .opencross.json and parity/*.json are repo-owned (potentially hostile)
    files; absolute paths or ../ sequences must not reach outside the
    project. pathlib drops the left operand entirely when the right side is
    absolute, so resolve and containment-check explicitly.
    Raises ValueError on escape.
    """
    base_resolved = pathlib.Path(base).resolve()
    resolved = (base_resolved / untrusted_rel).resolve()
    if resolved != base_resolved and base_resolved not in resolved.parents:
        raise ValueError(
            "unsafe path escapes project boundary: " + str(untrusted_rel)
        )
    return resolved


def _source_paths(project_dir, config):
    ios_src = _safe_join(project_dir, config["ios"]["source_dir"])
    android_src = _safe_join(project_dir, config["android"]["source_dir"])
    return ios_src, android_src


def _test_paths(project_dir, config):
    ios_test = _safe_join(project_dir, config["ios"]["test_dir"])
    android_test = _safe_join(project_dir, config["android"]["test_dir"])
    return ios_test, android_test


def _symbol_present(file_path, symbol):
    """Return True when *symbol* appears with word boundaries in *file_path*."""
    try:
        content = file_path.read_text(encoding="utf-8", errors="replace")
        return bool(re.search(r"\b" + re.escape(symbol) + r"\b", content))
    except OSError:
        return False


def _build_env():
    """Return os.environ copy with JAVA_HOME/ANDROID_HOME fallbacks."""
    env = dict(os.environ)
    if "JAVA_HOME" not in env:
        jbr = "/Applications/Android Studio.app/Contents/jbr/Contents/Home"
        if os.path.isdir(jbr):
            env["JAVA_HOME"] = jbr
    if "ANDROID_HOME" not in env:
        android_sdk = os.path.expanduser("~/Library/Android/sdk")
        if os.path.isdir(android_sdk):
            env["ANDROID_HOME"] = android_sdk
    return env


def _run_build(cmd, cwd, env):
    """Run *cmd* in *cwd*. Return (success: bool, last_30_lines: str)."""
    try:
        result = subprocess.run(
            cmd,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=env,
            timeout=600,
        )
        if result.returncode != 0:
            lines = result.stdout.splitlines()
            return False, "\n".join(lines[-30:])
        return True, ""
    except Exception as exc:
        return False, str(exc)


# ---------------------------------------------------------------------------
# Verification levels
# ---------------------------------------------------------------------------

def _join_pair(ios_base, android_base, entry, violations):
    """Safely join an ios/android manifest entry under its base dirs.

    Unsafe (escaping) paths append an unsafe_path violation and yield None
    for that side, so callers simply skip the corresponding check.
    """
    ios_path = None
    android_path = None
    try:
        ios_path = _safe_join(ios_base, entry["ios"])
    except ValueError as exc:
        violations.append({
            "type": "unsafe_path", "platform": "ios", "detail": str(exc),
        })
    try:
        android_path = _safe_join(android_base, entry["android"])
    except ValueError as exc:
        violations.append({
            "type": "unsafe_path", "platform": "android", "detail": str(exc),
        })
    return ios_path, android_path


def check_platform_only(project_dir, config, manifest):
    """platform_only[]: 한쪽 플랫폼에만 정당하게 존재하는 파일의 선언 검증.

    선언된 쪽에 파일이 실존해야 하고, reason이 비어 있으면 안 된다
    (기계는 존재만 확인하고, reason의 타당성은 parity-auditor가 감사한다).
    """
    violations = []
    ios_src, android_src = _source_paths(project_dir, config)
    bases = {"ios": ios_src, "android": android_src}

    for entry in manifest.get("platform_only", []):
        platform = entry.get("platform")
        rel = entry.get("path", "")
        if platform not in bases:
            violations.append({
                "type": "invalid_manifest",
                "detail": "platform_only.platform must be 'ios' or 'android', got: "
                          + repr(platform),
            })
            continue
        if not (entry.get("reason") or "").strip():
            violations.append({
                "type": "missing_reason",
                "platform": platform,
                "path": rel,
                "detail": "platform_only entry requires a non-empty reason",
            })
        try:
            resolved = _safe_join(bases[platform], rel)
        except ValueError as exc:
            violations.append({
                "type": "unsafe_path", "platform": platform, "detail": str(exc),
            })
            continue
        if not resolved.exists():
            violations.append({
                "type": "missing_file",
                "platform": platform,
                "path": str(resolved),
                "relative": rel,
            })
    return violations


def _declared_paths(manifests):
    """모든 manifest가 선언한 플랫폼별 소스 경로 집합."""
    declared = {"ios": set(), "android": set()}
    for manifest in manifests:
        entries = manifest.get("files", []) + manifest.get("platform_specific", [])
        for entry in entries:
            for platform in ("ios", "android"):
                if entry.get(platform):
                    declared[platform].add(entry[platform])
        for entry in manifest.get("platform_only", []):
            platform = entry.get("platform")
            if platform in declared and entry.get("path"):
                declared[platform].add(entry["path"])
    return declared


def check_undeclared(project_dir, config, manifests):
    """피처 디렉토리에서 어떤 manifest에도 선언되지 않은 소스 파일 검출.

    프로젝트 전역 검사 — 선언 집합은 항상 전체 manifest에서 모은다.
    스캔 범위는 피처 코드 컨벤션 디렉토리(iOS Features/, Android features/)의
    .swift/.kt 파일만이며, 스캐폴딩(App.swift, MainActivity.kt 등)은 그 밖에
    있으므로 대상이 아니다.
    """
    violations = []
    ios_src, android_src = _source_paths(project_dir, config)
    declared = _declared_paths(manifests)
    scan_specs = [
        ("ios", ios_src, config["ios"].get("features_dir", "Features"), ".swift"),
        ("android", android_src,
         config["android"].get("features_dir", "features"), ".kt"),
    ]
    for platform, src, features_dir, ext in scan_specs:
        try:
            features_root = _safe_join(src, features_dir)
        except ValueError as exc:
            violations.append({
                "type": "unsafe_path", "platform": platform, "detail": str(exc),
            })
            continue
        if not features_root.is_dir():
            continue
        for found in sorted(features_root.rglob("*" + ext)):
            rel = found.relative_to(src).as_posix()
            if rel not in declared[platform]:
                violations.append({
                    "type": "undeclared_file",
                    "platform": platform,
                    "relative": rel,
                    "detail": "not declared in any manifest "
                              "(files / platform_specific / platform_only)",
                })
    return violations


def check_l1(project_dir, config, manifest):
    """L1: verify file existence for files[], platform_specific[], platform_only[]."""
    violations = []
    ios_src, android_src = _source_paths(project_dir, config)

    violations += check_platform_only(project_dir, config, manifest)

    for entry in manifest.get("files", []) + manifest.get("platform_specific", []):
        ios_path, android_path = _join_pair(ios_src, android_src, entry, violations)
        if ios_path is not None and not ios_path.exists():
            violations.append({
                "type": "missing_file",
                "platform": "ios",
                "path": str(ios_path),
                "relative": entry["ios"],
            })
        if android_path is not None and not android_path.exists():
            violations.append({
                "type": "missing_file",
                "platform": "android",
                "path": str(android_path),
                "relative": entry["android"],
            })

    return violations


def check_l2(project_dir, config, manifest):
    """L2: L1 + symbol existence check (word-boundary regex) for files[]."""
    violations = check_l1(project_dir, config, manifest)
    ios_src, android_src = _source_paths(project_dir, config)

    for entry in manifest.get("files", []):
        # unsafe paths were already reported by check_l1 — discard here
        ios_path, android_path = _join_pair(ios_src, android_src, entry, [])
        symbols = entry.get("symbols", {})

        if ios_path is not None and ios_path.exists():
            for sym in symbols.get("ios", []):
                if not _symbol_present(ios_path, sym):
                    violations.append({
                        "type": "missing_symbol",
                        "platform": "ios",
                        "file": str(ios_path),
                        "symbol": sym,
                    })

        if android_path is not None and android_path.exists():
            for sym in symbols.get("android", []):
                if not _symbol_present(android_path, sym):
                    violations.append({
                        "type": "missing_symbol",
                        "platform": "android",
                        "file": str(android_path),
                        "symbol": sym,
                    })

    return violations


def check_l3_static(project_dir, config, manifest):
    """L3 static: L2 + test-name existence in test files (no builds)."""
    violations = check_l2(project_dir, config, manifest)
    ios_test_dir, android_test_dir = _test_paths(project_dir, config)

    for test_entry in manifest.get("tests", []):
        ios_t = test_entry.get("ios", {})
        android_t = test_entry.get("android", {})

        if ios_t:
            try:
                ios_file = _safe_join(ios_test_dir, ios_t["file"])
            except ValueError as exc:
                violations.append({
                    "type": "unsafe_path", "platform": "ios", "detail": str(exc),
                })
                ios_file = None
            if ios_file is not None and ios_file.exists():
                if not _symbol_present(ios_file, ios_t["name"]):
                    violations.append({
                        "type": "missing_test",
                        "platform": "ios",
                        "file": str(ios_file),
                        "test": ios_t["name"],
                    })
            elif ios_file is not None:
                violations.append({
                    "type": "missing_test_file",
                    "platform": "ios",
                    "path": str(ios_file),
                })

        if android_t:
            try:
                android_file = _safe_join(android_test_dir, android_t["file"])
            except ValueError as exc:
                violations.append({
                    "type": "unsafe_path", "platform": "android", "detail": str(exc),
                })
                android_file = None
            if android_file is not None and android_file.exists():
                if not _symbol_present(android_file, android_t["name"]):
                    violations.append({
                        "type": "missing_test",
                        "platform": "android",
                        "file": str(android_file),
                        "test": android_t["name"],
                    })
            elif android_file is not None:
                violations.append({
                    "type": "missing_test_file",
                    "platform": "android",
                    "path": str(android_file),
                })

    return violations


def run_l3_builds(project_dir, config):
    """Run xcodebuild test and ./gradlew :<module>:testDebugUnitTest.

    Returns a list of build_failure violations.
    """
    violations = []
    env = _build_env()

    # iOS: xcodebuild test
    try:
        ios_root = _safe_join(project_dir, config["ios"]["root"])
        android_root = _safe_join(project_dir, config["android"]["root"])
    except ValueError as exc:
        return [{"type": "unsafe_path", "detail": str(exc)}]
    scheme = config["ios"]["scheme"]
    simulator = config["ios"].get("simulator", "iPhone 17 Pro")
    if any(ch in simulator for ch in ",{}="):
        # 쉼표 등은 -destination 파라미터 주입이 되므로 거부
        return [{
            "type": "unsafe_config",
            "detail": "simulator name contains destination metacharacters: "
                      + simulator,
        }]
    xcode_cmd = [
        "xcodebuild", "test",
        "-scheme", scheme,
        "-destination", "platform=iOS Simulator,name=" + simulator,
    ]
    ok, output = _run_build(xcode_cmd, ios_root, env)
    if not ok:
        violations.append({
            "type": "build_failure",
            "platform": "ios",
            "message": output,
        })

    # Android: ./gradlew :<module>:testDebugUnitTest
    module = config["android"]["module"]
    gradle_cmd = ["./gradlew", ":" + module + ":testDebugUnitTest"]
    ok, output = _run_build(gradle_cmd, android_root, env)
    if not ok:
        violations.append({
            "type": "build_failure",
            "platform": "android",
            "message": output,
        })

    return violations


def check_feature(project_dir, config, manifest, level):
    """Return static violation list for a single manifest at *level*.

    L3 builds are project-wide, not per-manifest — the caller runs
    run_l3_builds() once after the static loop (never N times for N manifests).
    """
    if level >= 3:
        violations = check_l3_static(project_dir, config, manifest)
    elif level >= 2:
        violations = check_l2(project_dir, config, manifest)
    else:
        violations = check_l1(project_dir, config, manifest)
    return violations


# ---------------------------------------------------------------------------
# Hook mode helpers
# ---------------------------------------------------------------------------

_HOOK_TTL_SECONDS = 7200  # 2 hours


def load_state(project_dir):
    """Return parsed .opencross/state.json or None."""
    state_path = pathlib.Path(project_dir) / ".opencross" / "state.json"
    if not state_path.exists():
        return None
    try:
        return _read_json(state_path)
    except Exception:
        return None


def record_debt(project_dir, feature, violations):
    """Upsert *feature* entry into .opencross/parity-debt.json."""
    opencross_dir = pathlib.Path(project_dir) / ".opencross"
    opencross_dir.mkdir(parents=True, exist_ok=True)
    debt_path = opencross_dir / "parity-debt.json"
    debt = {}
    if debt_path.exists():
        try:
            debt = _read_json(debt_path)
        except Exception:
            debt = {}
    debt[feature] = {
        "feature": feature,
        "violations": violations,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    with open(debt_path, "w", encoding="utf-8") as fh:
        json.dump(debt, fh, indent=2, ensure_ascii=False)


def _parse_started_at(started_at_str):
    """Parse ISO 8601 string to timezone-aware datetime."""
    dt = datetime.fromisoformat(started_at_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def format_violations_text(violations_by_feature):
    """Render human-readable violation summary."""
    lines = []
    for feature, viols in violations_by_feature.items():
        lines.append("[" + feature + "]")
        for v in viols:
            vtype = v.get("type", "unknown")
            if vtype == "missing_file":
                lines.append(
                    "  - 파일 없음: [" + v.get("platform", "") + "] "
                    + v.get("relative", v.get("path", ""))
                )
            elif vtype == "missing_symbol":
                lines.append(
                    "  - 심볼 없음: [" + v.get("platform", "") + "] "
                    + v.get("symbol", "") + " in " + v.get("file", "")
                )
            elif vtype in ("missing_test", "missing_test_file"):
                lines.append(
                    "  - 테스트 없음: [" + v.get("platform", "") + "] "
                    + v.get("test", v.get("path", ""))
                )
            elif vtype == "undeclared_file":
                lines.append(
                    "  - 미신고 파일: [" + v.get("platform", "") + "] "
                    + v.get("relative", "")
                    + " (manifest의 files/platform_specific/platform_only에 선언 필요)"
                )
            elif vtype == "missing_reason":
                lines.append(
                    "  - reason 누락: [" + v.get("platform", "") + "] "
                    + v.get("path", "") + " (platform_only는 사유 필수)"
                )
            elif vtype == "build_failure":
                lines.append(
                    "  - 빌드 실패: [" + v.get("platform", "") + "]\n"
                    + v.get("message", "")
                )
            else:
                lines.append("  - " + vtype + ": " + str(v))
    return "\n".join(lines)


def run_hook_mode(project_dir):
    """Execute hook-mode logic: print one-line decision JSON, always exit 0.

    All exceptions are swallowed — the hook must never crash a user session.
    """
    try:
        config = find_opencross_config(project_dir)
        if config is None:
            print(json.dumps({"continue": True, "suppressOutput": True}))
            return

        # Always L2 in hook mode (builds are forbidden)
        manifests = load_manifests(project_dir)
        all_violations = {}
        for manifest in manifests:
            feature = manifest.get("feature", "unknown")
            try:
                viols = check_l2(project_dir, config, manifest)
            except ValueError as exc:
                # 악의적 config/manifest의 경로 탈출 — 위반으로 가시화
                viols = [{"type": "unsafe_path", "detail": str(exc)}]
            if viols:
                all_violations[feature] = viols

        try:
            undeclared = check_undeclared(project_dir, config, manifests)
        except ValueError as exc:
            undeclared = [{"type": "unsafe_path", "detail": str(exc)}]
        if undeclared:
            all_violations["_undeclared"] = undeclared

        if not all_violations:
            print(json.dumps({"continue": True, "suppressOutput": True}))
            return

        # Violations present — consult state.json
        state = load_state(project_dir)
        now = datetime.now(timezone.utc)

        if state and state.get("active_feature"):
            started_at_str = state.get("started_at", "")
            try:
                started_at = _parse_started_at(started_at_str)
                elapsed = (now - started_at).total_seconds()
                if elapsed <= _HOOK_TTL_SECONDS:
                    # Active pipeline — block the session
                    violation_text = format_violations_text(all_violations)
                    reason = violation_text + "\n\n패리티를 복구한 뒤 종료하라."
                    print(json.dumps({"decision": "block", "reason": reason}))
                    return
                # Stale state (TTL exceeded) — record debt, approve with warning
                for feature, viols in all_violations.items():
                    record_debt(project_dir, feature, viols)
                print(json.dumps({
                    "decision": "approve",
                    "systemMessage": (
                        "stale pipeline state 감지 — "
                        ".opencross/state.json 삭제로 복구 가능"
                    ),
                }))
                return
            except Exception:
                # Unparseable timestamp — treat as stale
                for feature, viols in all_violations.items():
                    record_debt(project_dir, feature, viols)
                print(json.dumps({
                    "decision": "approve",
                    "systemMessage": (
                        "stale pipeline state 감지 — "
                        ".opencross/state.json 삭제로 복구 가능"
                    ),
                }))
                return

        # No active pipeline — record debt, approve
        summary_parts = []
        for feature, viols in all_violations.items():
            record_debt(project_dir, feature, viols)
            summary_parts.append(feature + " (" + str(len(viols)) + "건)")
        summary = ", ".join(summary_parts)
        print(json.dumps({
            "decision": "approve",
            "systemMessage": "parity-debt 기록: " + summary,
        }))

    except Exception:
        # Swallow all errors — hook must not disturb the user session
        print(json.dumps({"continue": True, "suppressOutput": True}))


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="OpenCross parity verification engine (Python 3.9+)"
    )
    parser.add_argument(
        "--project-dir", default=None,
        help="Project directory (default: cwd)",
    )
    parser.add_argument(
        "--feature", default=None,
        help="Feature name to check (loads parity/<feature>.json)",
    )
    parser.add_argument(
        "--all", dest="check_all", action="store_true",
        help="Check all parity/*.json manifests",
    )
    parser.add_argument(
        "--level", type=int, choices=[1, 2, 3], default=2,
        help="Verification level: 1=files, 2=+symbols, 3=+tests+build",
    )
    parser.add_argument(
        "--json", dest="output_json", action="store_true",
        help="Output violations as JSON to stdout",
    )
    parser.add_argument(
        "--hook-mode", dest="hook_mode", action="store_true",
        help="Stop-hook mode: output decision JSON, always exit 0. "
             "Ignores --level/--feature/--all — always L2 on all manifests",
    )
    parser.add_argument(
        "--skip-builds", dest="skip_builds", action="store_true",
        help="L3: skip xcodebuild/gradlew, run static test-name check only",
    )
    args = parser.parse_args()

    project_dir = args.project_dir if args.project_dir else os.getcwd()

    if args.hook_mode:
        run_hook_mode(project_dir)
        sys.exit(0)

    # --- Normal mode ---
    config = find_opencross_config(project_dir)
    if config is None:
        if args.output_json:
            print(json.dumps({"error": ".opencross.json not found"}))
        else:
            print(
                "Error: .opencross.json not found in " + project_dir,
                file=sys.stderr,
            )
        sys.exit(3)

    if args.feature:
        manifests = load_manifests(project_dir, args.feature)
        if not manifests:
            # 존재하지 않는 피처가 조용히 PASS 되면 안 됨 (거짓 안심 방지)
            print(
                "Error: parity/" + args.feature + ".json not found",
                file=sys.stderr,
            )
            sys.exit(2)
    elif args.check_all:
        manifests = load_manifests(project_dir)
    else:
        parser.error("specify --feature <name> or --all")

    all_violations = {}
    for manifest in manifests:
        feature = manifest.get("feature", "unknown")
        try:
            viols = check_feature(project_dir, config, manifest, args.level)
        except ValueError as exc:
            viols = [{"type": "unsafe_path", "detail": str(exc)}]
        if viols:
            all_violations[feature] = viols

    # 미신고 파일 검사는 프로젝트 전역 — 선언 집합은 --feature와 무관하게
    # 전체 manifest에서 모은다 (한쪽에만 슬쩍 생긴 파일 = 드리프트 검출)
    try:
        undeclared = check_undeclared(
            project_dir, config, load_manifests(project_dir)
        )
    except ValueError as exc:
        undeclared = [{"type": "unsafe_path", "detail": str(exc)}]
    if undeclared:
        all_violations["_undeclared"] = undeclared

    # L3 빌드는 프로젝트 전역 — manifest 수와 무관하게 1회만 실행
    if args.level >= 3 and not args.skip_builds and manifests:
        build_viols = run_l3_builds(project_dir, config)
        if build_viols:
            all_violations["_builds"] = build_viols

    if not all_violations:
        if args.output_json:
            print(json.dumps({"status": "pass", "violations": {}}))
        else:
            print("PASS: All parity checks passed.")
        sys.exit(0)
    else:
        if args.output_json:
            print(
                json.dumps(
                    {"status": "fail", "violations": all_violations},
                    ensure_ascii=False,
                )
            )
        else:
            print(format_violations_text(all_violations))
        sys.exit(1)


if __name__ == "__main__":
    main()
