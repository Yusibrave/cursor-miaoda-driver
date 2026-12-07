#!/usr/bin/env python3
"""Validate the cursor-miaoda-driver skill contract before publishing."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "cursor-miaoda-driver"
SKILL = SKILL_DIR / "SKILL.md"
PUSH_SCRIPT = SKILL_DIR / "scripts" / "miaoda_push.py"
RULE = ROOT / "rules" / "miaoda-driver.mdc"
REFERENCES = {
    "creation-and-collaboration.md",
    "data-and-base-architecture.md",
    "database-governance.md",
    "access-and-security.md",
    "qa-release-and-observability.md",
    "failure-patterns.md",
    "cursor-harness.md",
    "design-push.md",
}
REQUIRED_CONCEPTS = [
    "HTML",
    "云端会话",
    "本地全栈",
    "Base",
    "应用数据库",
    "单写入者",
    "release_id",
    "access scope",
    "sprint/default",
    "日志",
    "Trace",
    "幂等",
    "AskQuestion",
    "+file-upload",
    "frontend",
    "+member-settings",
    "link_share",
    "+export",
    "+delete",
]
MAX_SKILL_LINES = 160


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def read(path: Path) -> str:
    if not path.is_file():
        fail(f"{path.relative_to(ROOT)} is missing")
    return path.read_text(encoding="utf-8")


skill_text = read(SKILL)
lines = skill_text.splitlines()
if len(lines) > MAX_SKILL_LINES:
    fail(f"SKILL.md has {len(lines)} lines; keep it <= {MAX_SKILL_LINES}")
if not lines or lines[0] != "---":
    fail("SKILL.md must start with YAML frontmatter")
try:
    closing = lines.index("---", 1)
except ValueError:
    fail("SKILL.md frontmatter is not closed")
frontmatter = lines[1:closing]
keys = [line.split(":", 1)[0].strip() for line in frontmatter if ":" in line]
if keys != ["name", "description"]:
    fail(f"frontmatter must contain only name and description, found {keys}")
if "name: cursor-miaoda-driver" not in frontmatter:
    fail("frontmatter name must be cursor-miaoda-driver")

ref_dir = SKILL_DIR / "references"
actual = {p.name for p in ref_dir.glob("*.md")}
if actual != REFERENCES:
    fail(f"reference set mismatch: missing={sorted(REFERENCES - actual)}, extra={sorted(actual - REFERENCES)}")

ref_texts = {}
for name in sorted(REFERENCES):
    if f"(references/{name})" not in skill_text:
        fail(f"SKILL.md must link directly to references/{name}")
    text = read(ref_dir / name)
    if len(text.splitlines()) > 100 and "## 目录" not in text:
        fail(f"references/{name} exceeds 100 lines and needs a ## 目录 section")
    for target in re.findall(r"\]\(([^)#]+\.md)\)", text):
        if not (ref_dir / target).is_file():
            fail(f"references/{name} links to missing file {target}")
    ref_texts[name] = text

all_markdown = "\n".join([skill_text, *ref_texts.values()])
for concept in REQUIRED_CONCEPTS:
    if concept not in all_markdown:
        fail(f"required concept is missing: {concept}")

if re.search(r"--env\b", all_markdown):
    fail("deprecated --env parameter found; use --environment")
if re.search(r"push\s+(?:-f|--force)\b", all_markdown):
    fail("force-push instruction found")
if re.search(r"html-publish", all_markdown) and "不用 `+html-publish`" not in all_markdown:
    fail("+html-publish must only appear as a prohibited fallback")

push_text = read(PUSH_SCRIPT)
for needle in (
    "+release-create",
    "+release-get",
    "+access-scope-get",
    "+member-settings-get",
    "+git-credential-init",
    "sprint/default",
):
    if needle not in push_text:
        fail(f"miaoda_push.py must use {needle}")
if re.search(r"[\"']--force[\"']|[\"']-f[\"']", push_text):
    fail("miaoda_push.py must never force-push")

shareable = "\n".join([all_markdown, push_text, read(RULE), read(ROOT / "README.md")])
for pattern, label in (
    (r"(?:/Users/[a-z]|/home/[a-z]|[A-Za-z]:\\Users\\)", "absolute user path"),
    (r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", "email address"),
    (r"(?<!\d)1[3-9]\d{9}(?!\d)", "mainland China mobile number"),
    (r"https://[^\s)]+/(?:docx|wiki|base|app|page)/[A-Za-z0-9_-]{8,}", "real-looking workspace URL"),
    (r"\bapp_[A-Za-z0-9]{8,}\b", "real-looking Miaoda app ID"),
    (r"\bcli_[A-Za-z0-9]{8,}\b", "real-looking Lark app ID"),
    (r"\b(?:ou|od|oc)_[A-Za-z0-9]{8,}\b", "real-looking identity ID"),
    (r"\b(?:ghp|gho|github_pat)_[A-Za-z0-9_]{10,}", "GitHub token"),
):
    if re.search(pattern, shareable, flags=re.IGNORECASE):
        fail(f"shareability check failed: {label}")

print(
    "PASS: frontmatter, references linked, required concepts, push script contract, "
    "no deprecated params, no force-push, shareability and sanitized IDs"
)
