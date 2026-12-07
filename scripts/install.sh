#!/usr/bin/env bash
# Install the cursor-miaoda-driver skill into Cursor and check its dependencies.
# Usage: scripts/install.sh [--target DIR] [--project DIR] [--force]
set -euo pipefail

NAME="cursor-miaoda-driver"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="${HOME}/.cursor/skills"
PROJECT=""
FORCE=0

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --project) PROJECT="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

ok()   { printf '[ok]   %s\n' "$1"; }
warn() { printf '[warn] %s\n' "$1"; }

VERSION="$(tr -d '[:space:]' < "${REPO_ROOT}/VERSION")"
DEST="${TARGET}/${NAME}"

if [ -d "$DEST" ]; then
  INSTALLED="$(tr -d '[:space:]' < "${DEST}/VERSION" 2>/dev/null || true)"
  if [ "$INSTALLED" = "$VERSION" ] && [ "$FORCE" -eq 0 ]; then
    ok "${NAME} ${VERSION} already installed at ${DEST} (use --force to reinstall)"
  else
    warn "replacing ${NAME} ${INSTALLED:-unknown} -> ${VERSION} at ${DEST}"
    rm -rf "$DEST"
  fi
fi
if [ ! -d "$DEST" ]; then
  mkdir -p "$TARGET"
  cp -R "${REPO_ROOT}/skills/${NAME}" "$DEST"
  printf '%s\n' "$VERSION" > "${DEST}/VERSION"
  ok "installed ${NAME} ${VERSION} to ${DEST}"
fi

if [ -n "$PROJECT" ]; then
  mkdir -p "${PROJECT}/.cursor/rules"
  cp "${REPO_ROOT}/rules/miaoda-driver.mdc" "${PROJECT}/.cursor/rules/"
  ok "rule template copied to ${PROJECT}/.cursor/rules"
fi

HAS_LARK=0
if command -v lark-cli >/dev/null 2>&1; then
  HAS_LARK=1
  ok "lark-cli $(lark-cli --version 2>/dev/null)"
else
  warn "lark-cli not found: install it (npm install -g @larksuite/cli) and re-run"
fi
command -v git >/dev/null 2>&1 && ok "git available" || warn "git not found"
command -v python3 >/dev/null 2>&1 && ok "python3 available" || warn "python3 not found (needed for miaoda_push.py)"

for dep in lark-apps lark-shared; do
  found=""
  for root in "${HOME}/.cursor/skills" "${HOME}/.agents/skills" ".agents/skills" ".cursor/skills"; do
    if [ -f "${root}/${dep}/SKILL.md" ]; then found="$root"; break; fi
  done
  if [ -n "$found" ]; then
    ok "${dep} skill found in ${found}"
  elif [ "$HAS_LARK" -eq 1 ]; then
    note=""
    [ "$dep" = "lark-apps" ] && note=" (embedded copy has no creative-design assets)"
    warn "${dep} skill not installed; the skill will fall back to 'lark-cli skills read ${dep}'${note}"
  else
    warn "${dep} skill not installed"
  fi
done

if [ "$HAS_LARK" -eq 1 ]; then
  if lark-cli auth status 2>/dev/null | python3 -c 'import json,sys; sys.exit(0 if json.load(sys.stdin)["identities"]["user"]["available"] else 1)' 2>/dev/null; then
    ok "lark-cli user identity ready"
  else
    warn "lark-cli user identity missing: run 'lark-cli auth login --domain apps'"
  fi
fi
