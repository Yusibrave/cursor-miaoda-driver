#!/usr/bin/env python3
"""Commit, push and release a Miaoda (Feishu Spark) app repository in one step.

Sequence: commit -> git push origin sprint/default -> apps +release-create ->
poll apps +release-get with the same release_id -> apps +access-scope-get.
Prints a JSON summary. Standard library only.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable, Sequence

BRANCH = "sprint/default"
POLL_INTERVAL = 20
DEFAULT_TIMEOUT = 300
MAX_GET_ERRORS = 3
CREATIVE_SCOPE_UNSUPPORTED = 40002

EXIT_FINISHED = 0
EXIT_FAILED = 1
EXIT_PENDING = 2
EXIT_PRECONDITION = 3

AUTH_MARKERS = (
    "authentication failed",
    "could not read username",
    "terminal prompts disabled",
    "credential",
    "unauthorized",
    "forbidden",
)
AUTH_STATUS = re.compile(r"\b(?:401|403)\b")
NON_FF_MARKERS = ("non-fast-forward", "fetch first", "[rejected]", "updates were rejected")
SENSITIVE_PATTERNS = (".env", ".env.*", ".npmrc", "*.pem", "*.key", "id_rsa*", "*.p12")

Runner = Callable[[Sequence[str], Path], "subprocess.CompletedProcess[str]"]


class PushError(Exception):
    def __init__(self, stage: str, message: str, code: int = EXIT_PRECONDITION, api_code: Any = None):
        super().__init__(message)
        self.stage = stage
        self.code = code
        self.api_code = api_code


def default_runner(cmd: Sequence[str], cwd: Path) -> "subprocess.CompletedProcess[str]":
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    return subprocess.run(
        list(cmd),
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )


def parse_json(text: str) -> dict[str, Any]:
    start = text.find("{")
    if start < 0:
        return {}
    try:
        value = json.loads(text[start:])
    except json.JSONDecodeError:
        try:
            value, _ = json.JSONDecoder().raw_decode(text[start:])
        except json.JSONDecodeError:
            return {}
    return value if isinstance(value, dict) else {}


def dig(payload: dict[str, Any], key: str) -> Any:
    """Find key at top level, under data, or under data.release."""
    candidates: list[Any] = [payload]
    data = payload.get("data")
    if isinstance(data, dict):
        candidates.append(data)
        release = data.get("release")
        if isinstance(release, dict):
            candidates.append(release)
    for item in candidates:
        if key in item and item[key] not in (None, ""):
            return item[key]
    return None


class MiaodaPusher:
    def __init__(
        self,
        repo: Path,
        app_id: str | None = None,
        message: str = "chore: update via cursor-miaoda-driver",
        paths: Sequence[str] = (".",),
        timeout: int = DEFAULT_TIMEOUT,
        interval: int = POLL_INTERVAL,
        dry_run: bool = False,
        skip_scope: bool = False,
        runner: Runner = default_runner,
        sleep: Callable[[float], None] = time.sleep,
        lark_bin: str | None = None,
    ):
        self.repo = repo
        self.app_id = app_id
        self.message = message
        self.paths = list(paths)
        self.timeout = timeout
        self.interval = interval
        self.dry_run = dry_run
        self.skip_scope = skip_scope
        self.runner = runner
        self.sleep = sleep
        self.lark_bin = lark_bin or shutil.which("lark-cli") or "lark-cli"
        self.result: dict[str, Any] = {"dry_run": dry_run, "branch": BRANCH, "steps": []}

    def step(self, name: str, **info: Any) -> None:
        self.result["steps"].append({"step": name, **info})

    def git(self, *args: str) -> "subprocess.CompletedProcess[str]":
        return self.runner(["git", *args], self.repo)

    def lark(self, *args: str) -> dict[str, Any]:
        proc = self.runner([self.lark_bin, "apps", *args, "--as", "user"], self.repo)
        payload = parse_json(proc.stdout) or parse_json(proc.stderr)
        if proc.returncode != 0 or payload.get("ok") is False:
            error = payload.get("error") if isinstance(payload.get("error"), dict) else {}
            parts = [p for p in (error.get("message"), error.get("hint")) if p]
            detail = " | ".join(parts) or (proc.stderr or proc.stdout).strip()
            raise PushError(args[0], f"lark-cli apps {args[0]} failed: {detail}", EXIT_FAILED, error.get("code"))
        return payload

    def resolve_app_id(self) -> str:
        if self.app_id:
            app_id = self.app_id
        else:
            meta = self.repo / ".spark" / "meta.json"
            if not meta.is_file():
                raise PushError("resolve", "no --app-id and .spark/meta.json not found; run apps +init first")
            data = json.loads(meta.read_text(encoding="utf-8"))
            app_id = data.get("app_id") or data.get("appId") or ""
        if app_id.startswith("cli_"):
            raise PushError("resolve", "cli_ IDs are Lark open-platform app IDs, not Miaoda app IDs")
        if not app_id.startswith("app_"):
            raise PushError("resolve", f"invalid Miaoda app_id: {app_id!r}")
        self.result["app_id"] = app_id
        return app_id

    def check_branch(self) -> None:
        proc = self.git("rev-parse", "--abbrev-ref", "HEAD")
        if proc.returncode != 0:
            raise PushError("branch", f"not a git repository: {self.repo}")
        current = proc.stdout.strip()
        if current != BRANCH:
            raise PushError("branch", f"current branch is {current!r}; Miaoda releases deploy {BRANCH}")

    def pending_files(self) -> list[str]:
        proc = self.git("status", "--porcelain", "--", *self.paths)
        files = []
        for line in proc.stdout.splitlines():
            if len(line) > 3:
                files.append(line[3:].strip().strip('"').split(" -> ")[-1])
        return files

    def check_sensitive(self, files: Sequence[str]) -> None:
        bad = [
            f for f in files
            if any(fnmatch.fnmatch(Path(f).name, pattern) for pattern in SENSITIVE_PATTERNS)
        ]
        if bad:
            raise PushError("commit", f"refusing to commit sensitive files: {', '.join(bad)}")

    def commit(self, files: Sequence[str]) -> None:
        if not files:
            self.step("commit", skipped=True, reason="no changes")
            return
        self.check_sensitive(files)
        if self.dry_run:
            self.step("commit", planned=True, files=list(files), message=self.message)
            return
        add = self.git("add", "-A", "--", *self.paths)
        if add.returncode != 0:
            raise PushError("commit", add.stderr.strip() or "git add failed")
        proc = self.git("commit", "-m", self.message)
        if proc.returncode != 0:
            raise PushError("commit", proc.stderr.strip() or proc.stdout.strip() or "git commit failed")
        self.step("commit", files=list(files), message=self.message)

    def push(self, app_id: str) -> None:
        if self.dry_run:
            self.step("push", planned=True, command=f"git push origin {BRANCH}")
            return
        proc = self.git("push", "origin", BRANCH)
        if proc.returncode != 0 and self._is_auth_error(proc):
            self.lark("+git-credential-init", "--app-id", app_id)
            self.step("git-credential-init", reason="push auth failure")
            proc = self.git("push", "origin", BRANCH)
        if proc.returncode != 0:
            output = (proc.stderr + proc.stdout).lower()
            if any(marker in output for marker in NON_FF_MARKERS):
                raise PushError(
                    "push",
                    f"remote {BRANCH} has new commits; run git pull --rebase origin {BRANCH}, "
                    "resolve conflicts, then retry (never force-push)",
                )
            raise PushError("push", proc.stderr.strip() or "git push failed")
        self.step("push", branch=BRANCH)

    @staticmethod
    def _is_auth_error(proc: "subprocess.CompletedProcess[str]") -> bool:
        output = (proc.stderr + proc.stdout).lower()
        if any(marker in output for marker in NON_FF_MARKERS):
            return False
        return any(marker in output for marker in AUTH_MARKERS) or bool(AUTH_STATUS.search(output))

    def head_commit(self) -> str | None:
        proc = self.git("rev-parse", "HEAD")
        return proc.stdout.strip() if proc.returncode == 0 else None

    def release(self, app_id: str) -> int:
        if self.dry_run:
            self.lark("+release-create", "--app-id", app_id, "--branch", BRANCH, "--dry-run")
            self.step("release-create", planned=True)
            self.result["status"] = "dry-run"
            return EXIT_FINISHED
        created = self.lark("+release-create", "--app-id", app_id, "--branch", BRANCH)
        release_id = dig(created, "release_id")
        if not release_id:
            raise PushError("release-create", "release_id missing from +release-create output", EXIT_FAILED)
        status = dig(created, "status") or "publishing"
        self.result["release_id"] = release_id
        self.step("release-create", release_id=release_id, status=status)

        detail = created
        waited = 0
        get_errors = 0
        while status not in ("finished", "failed"):
            if waited >= self.timeout:
                break
            self.sleep(self.interval)
            waited += self.interval
            try:
                detail = self.lark("+release-get", "--app-id", app_id, "--release-id", str(release_id))
            except PushError:
                # A fresh release may not be queryable yet; only give up after repeated failures.
                get_errors += 1
                if get_errors >= MAX_GET_ERRORS:
                    raise
                continue
            get_errors = 0
            status = dig(detail, "status") or status

        self.result["status"] = status
        self.result["waited_seconds"] = waited
        commit_id = dig(detail, "commit_id")
        if commit_id:
            self.result["release_commit"] = commit_id
        if status == "finished":
            online_url = dig(detail, "online_url")
            if online_url:
                self.result["online_url"] = online_url
            return EXIT_FINISHED
        if status == "failed":
            logs = dig(detail, "error_logs")
            if logs:
                self.result["error_logs"] = logs
            return EXIT_FAILED
        self.result["note"] = (
            f"still {status} after {waited}s; query again with "
            f"lark-cli apps +release-get --app-id {app_id} --release-id {release_id} --as user"
        )
        return EXIT_PENDING

    def access_scope(self, app_id: str) -> None:
        if self.skip_scope or self.dry_run:
            return
        try:
            payload = self.lark("+access-scope-get", "--app-id", app_id)
        except PushError as exc:
            if exc.api_code == CREATIVE_SCOPE_UNSUPPORTED:
                self.result["access_scope"] = self.link_share_summary(app_id)
            else:
                self.result["access_scope_error"] = str(exc)
            return
        data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        summary = {"scope": data.get("scope")}
        if "require_login" in data:
            summary["require_login"] = data["require_login"]
        for key in ("users", "departments", "chats"):
            if isinstance(data.get(key), list):
                summary[f"{key}_count"] = len(data[key])
        self.result["access_scope"] = summary

    def link_share_summary(self, app_id: str) -> dict[str, Any]:
        """Creative-mode (html) apps expose visibility via member settings, not access scope."""
        summary: dict[str, Any] = {"scope": "unsupported", "source": "+member-settings-get"}
        try:
            payload = self.lark("+member-settings-get", "--app-id", app_id)
        except PushError as exc:
            summary["error"] = str(exc)
            return summary
        settings = dig(payload, "settings")
        if isinstance(settings, dict):
            for key in ("link_share", "external_access"):
                if key in settings:
                    summary[key] = settings[key]
        return summary

    def run(self) -> int:
        try:
            app_id = self.resolve_app_id()
            self.check_branch()
            self.commit(self.pending_files())
            self.push(app_id)
            commit = self.head_commit()
            if commit:
                self.result["commit"] = commit
            code = self.release(app_id)
            if code == EXIT_FINISHED:
                self.access_scope(app_id)
            return code
        except PushError as exc:
            self.result["status"] = "error"
            self.result["error"] = {"stage": exc.stage, "message": str(exc)}
            return exc.code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=".", help="Miaoda app repository (default: cwd)")
    parser.add_argument("--app-id", help="app_ ID; defaults to .spark/meta.json")
    parser.add_argument("--message", "-m", default="chore: update via cursor-miaoda-driver")
    parser.add_argument("--paths", nargs="+", default=["."], help="paths to stage (default: .)")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="poll timeout seconds")
    parser.add_argument("--interval", type=int, default=POLL_INTERVAL, help="poll interval seconds")
    parser.add_argument("--dry-run", action="store_true", help="show the plan, do not commit/push/release")
    parser.add_argument("--skip-scope", action="store_true", help="skip access-scope readback")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo = Path(args.repo).resolve()
    pusher = MiaodaPusher(
        repo=repo,
        app_id=args.app_id,
        message=args.message,
        paths=args.paths,
        timeout=args.timeout,
        interval=args.interval,
        dry_run=args.dry_run,
        skip_scope=args.skip_scope,
    )
    code = pusher.run()
    print(json.dumps(pusher.result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
