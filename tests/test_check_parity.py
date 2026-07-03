"""check_parity.py 계약 검증 — 픽스처를 임시 디렉토리로 복사해 실제 subprocess로 호출한다.

hook-mode는 debt 파일을 쓰고 state.json을 읽으므로, 원본 픽스처를 오염시키지 않도록
매 테스트가 독립 사본에서 실행된다. 시간 의존 분기(fresh/stale)는 모킹 대신
state.json의 started_at 값을 데이터로 조작해 검증한다.
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "plugins" / "opencross" / "scripts" / "check_parity.py"
FIXTURES = REPO_ROOT / "tests" / "fixtures"


def run_cli(*args):
    """check_parity.py를 서브프로세스로 실행해 CompletedProcess를 돌려준다."""
    return subprocess.run(
        [sys.executable, str(SCRIPT)] + list(args),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


class FixtureCase(unittest.TestCase):
    """픽스처 사본 위에서 도는 테스트의 공통 뼈대."""

    fixture = None  # 서브클래스가 지정

    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="opencross-test-")
        self.project_dir = Path(self._tmp) / "project"
        if self.fixture:
            shutil.copytree(FIXTURES / self.fixture, self.project_dir)
        else:
            self.project_dir.mkdir()

    def tearDown(self):
        shutil.rmtree(self._tmp, ignore_errors=True)

    def write_state(self, started_at):
        state_dir = self.project_dir / ".opencross"
        state_dir.mkdir(exist_ok=True)
        (state_dir / "state.json").write_text(
            json.dumps({
                "active_feature": "sample",
                "started_at": started_at,
                "session_id": "test-session",
            }),
            encoding="utf-8",
        )

    def read_debt(self):
        debt_path = self.project_dir / ".opencross" / "parity-debt.json"
        if not debt_path.exists():
            return None
        return json.loads(debt_path.read_text(encoding="utf-8"))


class TestNormalModePass(FixtureCase):
    fixture = "pass_project"

    def test_l1_pass_exit_0(self):
        result = run_cli("--project-dir", str(self.project_dir), "--all", "--level", "1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_l2_pass_exit_0(self):
        result = run_cli("--project-dir", str(self.project_dir), "--all", "--level", "2")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_l3_static_pass_exit_0(self):
        result = run_cli(
            "--project-dir", str(self.project_dir),
            "--all", "--level", "3", "--skip-builds",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_json_output_pass(self):
        result = run_cli(
            "--project-dir", str(self.project_dir), "--all", "--level", "2", "--json",
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "pass")

    def test_feature_flag_selects_single_manifest(self):
        result = run_cli(
            "--project-dir", str(self.project_dir), "--feature", "sample", "--level", "2",
        )
        self.assertEqual(result.returncode, 0)


class TestNormalModeFailures(unittest.TestCase):
    def _run_fail(self, fixture, level, expected_type, extra=()):
        with tempfile.TemporaryDirectory(prefix="opencross-test-") as tmp:
            project = Path(tmp) / "project"
            shutil.copytree(FIXTURES / fixture, project)
            result = run_cli(
                "--project-dir", str(project), "--all",
                "--level", str(level), "--json", *extra,
            )
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["status"], "fail")
            types = {
                v["type"]
                for viols in payload["violations"].values()
                for v in viols
            }
            self.assertIn(expected_type, types)

    def test_missing_file_detected_at_l1(self):
        self._run_fail("fail_missing_file", 1, "missing_file")

    def test_missing_symbol_detected_at_l2(self):
        self._run_fail("fail_missing_symbol", 2, "missing_symbol")

    def test_missing_symbol_not_detected_at_l1(self):
        with tempfile.TemporaryDirectory(prefix="opencross-test-") as tmp:
            project = Path(tmp) / "project"
            shutil.copytree(FIXTURES / "fail_missing_symbol", project)
            result = run_cli("--project-dir", str(project), "--all", "--level", "1")
            self.assertEqual(result.returncode, 0, "L1은 심볼을 검사하면 안 됨")

    def test_missing_test_detected_at_l3_static(self):
        self._run_fail("fail_missing_test", 3, "missing_test", extra=("--skip-builds",))

    def test_no_config_exit_3(self):
        with tempfile.TemporaryDirectory(prefix="opencross-test-") as tmp:
            result = run_cli("--project-dir", tmp, "--all", "--level", "1")
            self.assertEqual(result.returncode, 3)


class TestHookModeNoConfig(FixtureCase):
    fixture = None  # 빈 디렉토리

    def test_noop_continue_json(self):
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertTrue(payload.get("continue"))
        self.assertTrue(payload.get("suppressOutput"))


class TestHookModeCleanProject(FixtureCase):
    fixture = "pass_project"

    def test_pass_continue_json(self):
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertTrue(payload.get("continue"))
        self.assertIsNone(self.read_debt(), "통과 시 debt를 기록하면 안 됨")


class TestHookModeViolations(FixtureCase):
    fixture = "fail_missing_symbol"

    def test_no_state_records_debt_and_approves(self):
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload.get("decision"), "approve")
        self.assertIn("parity-debt", payload.get("systemMessage", ""))
        debt = self.read_debt()
        self.assertIsNotNone(debt)
        self.assertIn("sample", debt)

    def test_fresh_state_blocks(self):
        fresh = datetime.now(timezone.utc).isoformat()
        self.write_state(fresh)
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        self.assertEqual(result.returncode, 0, "hook-mode는 블로킹이어도 exit 0")
        payload = json.loads(result.stdout)
        self.assertEqual(payload.get("decision"), "block")
        self.assertTrue(payload.get("reason"))

    def test_stale_state_approves_with_warning(self):
        stale = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
        self.write_state(stale)
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload.get("decision"), "approve")
        self.assertIn("stale", payload.get("systemMessage", ""))
        self.assertIsNotNone(self.read_debt(), "stale 경로도 debt를 기록해야 함")

    def test_hook_output_is_single_json_line(self):
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        lines = [ln for ln in result.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 1, "결정 JSON 외 stdout 잡음 금지")
        json.loads(lines[0])

    def test_debt_upsert_no_duplicates(self):
        run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        debt = self.read_debt()
        self.assertEqual(len(debt), 1, "같은 피처는 upsert 되어야 함 (누적 금지)")


class TestHookModeEdgeCases(FixtureCase):
    fixture = "fail_missing_symbol"

    def test_unparseable_started_at_treated_as_stale(self):
        self.write_state("not-a-date")
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload.get("decision"), "approve")
        self.assertIn("stale", payload.get("systemMessage", ""))

    def test_falsy_active_feature_takes_debt_path(self):
        state_dir = self.project_dir / ".opencross"
        state_dir.mkdir(exist_ok=True)
        (state_dir / "state.json").write_text(
            json.dumps({"active_feature": "", "started_at": "", "session_id": "x"}),
            encoding="utf-8",
        )
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        payload = json.loads(result.stdout)
        self.assertEqual(payload.get("decision"), "approve")
        self.assertIsNotNone(self.read_debt())

    def test_broken_config_hits_safety_net(self):
        # 필수 키가 없는 config → 내부 KeyError → 안전망이 continue JSON 출력
        (self.project_dir / ".opencross.json").write_text(
            '{"version": 1}', encoding="utf-8",
        )
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertTrue(payload.get("continue"))


class TestPathEscapeHardening(FixtureCase):
    fixture = "pass_project"

    def _set_ios_source_dir(self, value):
        config_path = self.project_dir / ".opencross.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config["ios"]["source_dir"] = value
        config_path.write_text(json.dumps(config), encoding="utf-8")

    def test_absolute_source_dir_reported_not_read(self):
        self._set_ios_source_dir("/")
        result = run_cli(
            "--project-dir", str(self.project_dir), "--all", "--level", "2", "--json",
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        types = {v["type"] for vs in payload["violations"].values() for v in vs}
        self.assertIn("unsafe_path", types)

    def test_dotdot_source_dir_reported(self):
        self._set_ios_source_dir("../../..")
        result = run_cli(
            "--project-dir", str(self.project_dir), "--all", "--level", "2", "--json",
        )
        self.assertEqual(result.returncode, 1)

    def test_escaping_manifest_entry_reported(self):
        manifest_path = self.project_dir / "parity" / "sample.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"][0]["ios"] = "/etc/hosts"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        result = run_cli(
            "--project-dir", str(self.project_dir), "--all", "--level", "1", "--json",
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        types = {v["type"] for vs in payload["violations"].values() for v in vs}
        self.assertIn("unsafe_path", types)

    def test_hook_mode_escape_visible_as_violation(self):
        self._set_ios_source_dir("/")
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        # 평시(활성 파이프라인 없음) → debt로 기록되고 approve
        self.assertEqual(payload.get("decision"), "approve")

    def test_nonexistent_feature_exits_2(self):
        result = run_cli(
            "--project-dir", str(self.project_dir), "--feature", "ghost", "--level", "1",
        )
        self.assertEqual(result.returncode, 2, "존재하지 않는 피처가 PASS 되면 안 됨")

    def test_simulator_metacharacters_rejected(self):
        import importlib.util
        spec_mod = importlib.util.spec_from_file_location("check_parity", str(SCRIPT))
        cp = importlib.util.module_from_spec(spec_mod)
        spec_mod.loader.exec_module(cp)
        config = json.loads(
            (self.project_dir / ".opencross.json").read_text(encoding="utf-8"))
        config["ios"]["simulator"] = "iPhone,arch=x86_64"
        viols = cp.run_l3_builds(str(self.project_dir), config)
        self.assertEqual(viols[0]["type"], "unsafe_config")


class TestPlatformOnlyAndUndeclared(FixtureCase):
    fixture = "pass_project"

    def _manifest(self):
        return self.project_dir / "parity" / "sample.json"

    def _edit_manifest(self, mutate):
        manifest = json.loads(self._manifest().read_text(encoding="utf-8"))
        mutate(manifest)
        self._manifest().write_text(json.dumps(manifest), encoding="utf-8")

    def _add_ios_feature_file(self, rel, content="struct Extra {}\n"):
        path = self.project_dir / "ios" / "DemoApp" / "Sources" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return rel

    def test_declared_platform_only_passes(self):
        rel = self._add_ios_feature_file("Features/Sample/WidgetSupport.swift")
        self._edit_manifest(lambda m: m.update(platform_only=[{
            "platform": "ios", "path": rel,
            "reason": "WidgetKit requires an iOS-only entry point",
        }]))
        result = run_cli("--project-dir", str(self.project_dir), "--all", "--level", "2")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_platform_only_missing_file_detected(self):
        self._edit_manifest(lambda m: m.update(platform_only=[{
            "platform": "ios", "path": "Features/Sample/Ghost.swift",
            "reason": "declared but absent",
        }]))
        result = run_cli(
            "--project-dir", str(self.project_dir), "--all", "--level", "1", "--json",
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        types = {v["type"] for vs in payload["violations"].values() for v in vs}
        self.assertIn("missing_file", types)

    def test_platform_only_requires_reason(self):
        rel = self._add_ios_feature_file("Features/Sample/WidgetSupport.swift")
        self._edit_manifest(lambda m: m.update(platform_only=[{
            "platform": "ios", "path": rel, "reason": "  ",
        }]))
        result = run_cli(
            "--project-dir", str(self.project_dir), "--all", "--level", "1", "--json",
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        types = {v["type"] for vs in payload["violations"].values() for v in vs}
        self.assertIn("missing_reason", types)

    def test_undeclared_feature_file_detected(self):
        self._add_ios_feature_file("Features/Sample/Sneaky.swift")
        result = run_cli(
            "--project-dir", str(self.project_dir), "--all", "--level", "1", "--json",
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        undeclared = payload["violations"].get("_undeclared", [])
        self.assertTrue(any(
            v["type"] == "undeclared_file"
            and v["relative"] == "Features/Sample/Sneaky.swift"
            for v in undeclared))

    def test_declaring_platform_only_clears_undeclared(self):
        rel = self._add_ios_feature_file("Features/Sample/Sneaky.swift")
        self._edit_manifest(lambda m: m.update(platform_only=[{
            "platform": "ios", "path": rel, "reason": "legit iOS-only helper",
        }]))
        result = run_cli("--project-dir", str(self.project_dir), "--all", "--level", "1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_feature_scoped_check_still_catches_undeclared(self):
        # --feature로 좁혀도 미신고 검사는 프로젝트 전역이어야 한다
        self._add_ios_feature_file("Features/Other/Stray.swift")
        result = run_cli(
            "--project-dir", str(self.project_dir),
            "--feature", "sample", "--level", "1", "--json",
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertIn("_undeclared", payload["violations"])

    def test_hook_mode_records_undeclared_as_debt(self):
        self._add_ios_feature_file("Features/Sample/Sneaky.swift")
        result = run_cli("--project-dir", str(self.project_dir), "--hook-mode")
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload.get("decision"), "approve")
        debt = self.read_debt()
        self.assertIsNotNone(debt)
        self.assertIn("_undeclared", debt)

    def test_scaffolding_outside_features_dir_ignored(self):
        # App.swift 등 Features/ 밖 스캐폴딩은 미신고 대상이 아니다
        path = self.project_dir / "ios" / "DemoApp" / "Sources" / "App.swift"
        path.write_text("@main struct App {}\n", encoding="utf-8")
        result = run_cli("--project-dir", str(self.project_dir), "--all", "--level", "1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class TestParityHookShellWrapper(FixtureCase):
    fixture = "fail_missing_symbol"

    def test_wrapper_outputs_decision_json(self):
        wrapper = REPO_ROOT / "plugins" / "opencross" / "scripts" / "parity_hook.sh"
        result = subprocess.run(
            ["bash", str(wrapper)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env={"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
                 "CLAUDE_PROJECT_DIR": str(self.project_dir)},
        )
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout.strip())
        self.assertEqual(payload.get("decision"), "approve")


if __name__ == "__main__":
    unittest.main()
