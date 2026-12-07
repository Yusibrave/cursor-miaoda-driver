import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "cursor-miaoda-driver" / "scripts"))

import miaoda_push  # noqa: E402
from miaoda_push import (  # noqa: E402
    EXIT_FAILED,
    EXIT_FINISHED,
    EXIT_PENDING,
    EXIT_PRECONDITION,
    MiaodaPusher,
)

APP_ID = "app_demo"


def proc(cmd, rc=0, out="", err=""):
    return subprocess.CompletedProcess(list(cmd), rc, out, err)


def envelope(**data):
    return json.dumps({"ok": True, "data": data})


class FakeRunner:
    """Scripted git / lark-cli. Responses are consumed per command key."""

    def __init__(self, branch="sprint/default", status="", responses=None):
        self.calls = []
        self.branch = branch
        self.status = status
        self.responses = {k: list(v) for k, v in (responses or {}).items()}

    def key(self, cmd):
        if cmd[0] == "git":
            return f"git {cmd[1]}"
        return cmd[2]

    def __call__(self, cmd, cwd):
        self.calls.append(list(cmd))
        key = self.key(cmd)
        queue = self.responses.get(key)
        if queue:
            rc, out, err = queue.pop(0)
            return proc(cmd, rc, out, err)
        if key == "git rev-parse":
            return proc(cmd, out=(self.branch if "--abbrev-ref" in cmd else "abc123") + "\n")
        if key == "git status":
            return proc(cmd, out=self.status)
        if key.startswith("git "):
            return proc(cmd)
        if key == "+access-scope-get":
            return proc(cmd, out=envelope(scope="Range", users=["u"], departments=[], chats=[]))
        return proc(cmd, out=envelope())

    def keys(self):
        return [self.key(c) for c in self.calls]


class PusherTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        (self.repo / ".spark").mkdir()
        (self.repo / ".spark" / "meta.json").write_text(json.dumps({"app_id": APP_ID}), encoding="utf-8")
        self.sleeps = []

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, runner, **kwargs):
        return MiaodaPusher(
            repo=self.repo, runner=runner, sleep=self.sleeps.append, lark_bin="lark-cli", **kwargs
        )

    def test_full_flow_polls_same_release_until_finished(self):
        runner = FakeRunner(
            status=" M index.html\n",
            responses={
                "+release-create": [(0, envelope(release_id="rel_1", status="publishing"), "")],
                "+release-get": [
                    (0, envelope(release={"release_id": "rel_1", "status": "publishing"}), ""),
                    (0, envelope(release_id="rel_1", status="finished", online_url="https://x/page/t",
                                 commit_id="abc123"), ""),
                ],
            },
        )
        pusher = self.make(runner, message="feat: demo")
        code = pusher.run()
        self.assertEqual(code, EXIT_FINISHED)
        r = pusher.result
        self.assertEqual(r["release_id"], "rel_1")
        self.assertEqual(r["online_url"], "https://x/page/t")
        self.assertEqual(r["access_scope"], {"scope": "Range", "users_count": 1,
                                             "departments_count": 0, "chats_count": 0})
        self.assertEqual(self.sleeps, [20, 20])
        gets = [c for c in runner.calls if c[2:3] == ["+release-get"]]
        self.assertTrue(all("rel_1" in c for c in gets))
        self.assertIn(["git", "push", "origin", "sprint/default"], runner.calls)
        self.assertTrue(all("--force" not in c and "-f" not in c for c in runner.calls))
        self.assertIn("git commit", runner.keys())

    def test_no_changes_skips_commit(self):
        runner = FakeRunner(responses={
            "+release-create": [(0, envelope(release_id="r", status="finished", online_url="u"), "")],
        })
        pusher = self.make(runner)
        self.assertEqual(pusher.run(), EXIT_FINISHED)
        self.assertNotIn("git commit", runner.keys())
        self.assertEqual(self.sleeps, [])

    def test_timeout_reports_pending(self):
        runner = FakeRunner(responses={
            "+release-create": [(0, envelope(release_id="r", status="publishing"), "")],
            "+release-get": [(0, envelope(status="publishing"), "")] * 10,
        })
        pusher = self.make(runner, timeout=60)
        self.assertEqual(pusher.run(), EXIT_PENDING)
        self.assertEqual(pusher.result["status"], "publishing")
        self.assertEqual(len(self.sleeps), 3)
        self.assertIn("+release-get", pusher.result["note"])
        self.assertNotIn("access_scope", pusher.result)

    def test_release_get_transient_error_is_retried(self):
        unknown = json.dumps({"ok": False, "error": {"hint": "release_id is unknown or invalid"}})
        runner = FakeRunner(responses={
            "+release-create": [(0, envelope(release_id="7716447194207079433", status="publishing"), "")],
            "+release-get": [
                (1, "", unknown),
                (0, envelope(status="finished", online_url="https://x/page/t"), ""),
            ],
        })
        pusher = self.make(runner)
        self.assertEqual(pusher.run(), EXIT_FINISHED)
        self.assertEqual(pusher.result["online_url"], "https://x/page/t")

    def test_release_get_repeated_errors_give_up(self):
        unknown = json.dumps({"ok": False, "error": {"hint": "release_id is unknown or invalid"}})
        runner = FakeRunner(responses={
            "+release-create": [(0, envelope(release_id="r", status="publishing"), "")],
            "+release-get": [(1, "", unknown)] * 5,
        })
        pusher = self.make(runner)
        self.assertEqual(pusher.run(), EXIT_FAILED)
        self.assertEqual(len(self.sleeps), 3)
        self.assertEqual(pusher.result["release_id"], "r")

    def test_creative_app_scope_unsupported_is_not_an_error(self):
        err = json.dumps({"ok": False, "error": {
            "code": 40002, "message": "创意模式应用不支持查询可用范围，请前往妙搭后台操作", "hint": "verify --app-id"}})
        runner = FakeRunner(responses={
            "+release-create": [(0, envelope(release_id="r", status="finished", online_url="u"), "")],
            "+access-scope-get": [(1, "", err)],
            "+member-settings-get": [(0, envelope(settings={
                "link_share": "tenant-readable", "external_access": "enabled", "comment_by": "viewer"}), "")],
        })
        pusher = self.make(runner)
        self.assertEqual(pusher.run(), EXIT_FINISHED)
        self.assertEqual(pusher.result["access_scope"], {
            "scope": "unsupported", "source": "+member-settings-get",
            "link_share": "tenant-readable", "external_access": "enabled"})
        self.assertNotIn("access_scope_error", pusher.result)

    def test_failed_release_returns_error_logs(self):
        runner = FakeRunner(responses={
            "+release-create": [(0, envelope(release_id="r", status="publishing"), "")],
            "+release-get": [(0, envelope(status="failed", error_logs=[{"step": "build"}]), "")],
        })
        pusher = self.make(runner)
        self.assertEqual(pusher.run(), EXIT_FAILED)
        self.assertEqual(pusher.result["error_logs"], [{"step": "build"}])

    def test_auth_failure_refreshes_credentials_once(self):
        runner = FakeRunner(responses={
            "git push": [(128, "", "remote: HTTP Basic: Access denied\nfatal: Authentication failed"), (0, "", "")],
            "+release-create": [(0, envelope(release_id="r", status="finished"), "")],
        })
        pusher = self.make(runner)
        self.assertEqual(pusher.run(), EXIT_FINISHED)
        keys = runner.keys()
        self.assertEqual(keys.count("git push"), 2)
        self.assertEqual(keys.count("+git-credential-init"), 1)
        self.assertLess(keys.index("+git-credential-init"), keys.index("+release-create"))

    def test_non_fast_forward_stops_without_credential_refresh(self):
        runner = FakeRunner(responses={
            "git push": [(1, "", " ! [rejected] sprint/default (fetch first)\nerror: failed to push")],
        })
        pusher = self.make(runner)
        self.assertEqual(pusher.run(), EXIT_PRECONDITION)
        self.assertEqual(pusher.result["error"]["stage"], "push")
        self.assertIn("never force-push", pusher.result["error"]["message"])
        self.assertNotIn("+git-credential-init", runner.keys())
        self.assertNotIn("+release-create", runner.keys())

    def test_dry_run_does_not_commit_push_or_release(self):
        runner = FakeRunner(status="?? index.html\n")
        pusher = self.make(runner, dry_run=True)
        self.assertEqual(pusher.run(), EXIT_FINISHED)
        keys = runner.keys()
        for forbidden in ("git add", "git commit", "git push", "+access-scope-get"):
            self.assertNotIn(forbidden, keys)
        create = [c for c in runner.calls if c[2:3] == ["+release-create"]]
        self.assertEqual(len(create), 1)
        self.assertIn("--dry-run", create[0])
        self.assertEqual(pusher.result["status"], "dry-run")

    def test_wrong_branch_is_rejected(self):
        pusher = self.make(FakeRunner(branch="main"))
        self.assertEqual(pusher.run(), EXIT_PRECONDITION)
        self.assertEqual(pusher.result["error"]["stage"], "branch")

    def test_cli_app_id_is_rejected(self):
        pusher = self.make(FakeRunner(), app_id="cli_abc")
        self.assertEqual(pusher.run(), EXIT_PRECONDITION)
        self.assertIn("cli_", pusher.result["error"]["message"])

    def test_sensitive_files_block_commit(self):
        runner = FakeRunner(status="?? .env\n M index.html\n")
        pusher = self.make(runner)
        self.assertEqual(pusher.run(), EXIT_PRECONDITION)
        self.assertIn(".env", pusher.result["error"]["message"])
        self.assertNotIn("git push", runner.keys())

    def test_lark_error_hint_is_surfaced(self):
        err = json.dumps({"ok": False, "error": {
            "message": "need user authorization", "hint": "run lark-cli auth login --domain apps"}})
        runner = FakeRunner(responses={"+release-create": [(10, "", err)]})
        pusher = self.make(runner)
        self.assertEqual(pusher.run(), EXIT_FAILED)
        self.assertIn("need user authorization", pusher.result["error"]["message"])
        self.assertIn("auth login", pusher.result["error"]["message"])

    def test_parse_json_tolerates_prefix_text(self):
        self.assertEqual(miaoda_push.parse_json('note\n{"ok": true}'), {"ok": True})
        self.assertEqual(miaoda_push.parse_json("no json"), {})


if __name__ == "__main__":
    unittest.main()
