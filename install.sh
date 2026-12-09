#!/usr/bin/env bash
# webview-cli installer — one-command setup
# Usage:
#   curl -sSL https://raw.githubusercontent.com/giannimassi/webview-cli/main/install.sh | bash
#   curl -sSL https://raw.githubusercontent.com/giannimassi/webview-cli/main/install.sh | bash -s -- --with-claude-skill

set -euo pipefail

YELLOW=$'\033[0;33m'; GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; BLUE=$'\033[0;34m'; RESET=$'\033[0m'

info()  { echo "${BLUE}▸${RESET} $*"; }
ok()    { echo "${GREEN}✓${RESET} $*"; }
warn()  { echo "${YELLOW}⚠${RESET} $*"; }
fail()  { echo "${RED}✗${RESET} $*" >&2; exit 1; }

# Platform guard
[[ "$(uname -s)" == "Darwin" ]] || fail "webview-cli is macOS-only (detected $(uname -s))"

# Parse flags
INSTALL_CLAUDE_SKILL="auto"
for arg in "$@"; do
  case "$arg" in
    --with-claude-skill) INSTALL_CLAUDE_SKILL="yes" ;;
    --no-claude-skill)   INSTALL_CLAUDE_SKILL="no" ;;
  esac
done

# Install the binary via brew
if command -v webview-cli >/dev/null 2>&1; then
  ok "webview-cli already on PATH: $(command -v webview-cli)"
else
  info "Installing webview-cli via Homebrew tap..."
  command -v brew >/dev/null 2>&1 || fail "Homebrew not found. Install from https://brew.sh first."
  brew tap giannimassi/tap 2>&1 | tail -2
  brew install webview-cli
  ok "webview-cli installed: $(command -v webview-cli)"
fi

# Verify
webview-cli --help 2>&1 >/dev/null | head -1 | grep -q Usage || fail "webview-cli installed but --help failed"

# Claude Code skill (auto-detect or flag)
CLAUDE_DIR="$HOME/.claude/skills"
if [[ "$INSTALL_CLAUDE_SKILL" == "no" ]]; then
  info "Skipping Claude Code skill install (--no-claude-skill)"
elif [[ "$INSTALL_CLAUDE_SKILL" == "yes" ]] || [[ -d "$HOME/.claude" ]]; then
  # Homebrew doesn't keep the source tree, so clone the skills sparsely.
  TMP=$(mktemp -d)
  git clone --depth 1 --filter=blob:none --sparse https://github.com/giannimassi/webview-cli.git "$TMP/webview-cli" >/dev/null 2>&1
  git -C "$TMP/webview-cli" sparse-checkout set skill skills/explainer >/dev/null 2>&1
  mkdir -p "$CLAUDE_DIR"
  for pair in "skill:webview" "skills/explainer:explainer"; do
    src="${pair%%:*}"; name="${pair##*:}"; SKILL_TARGET="$CLAUDE_DIR/$name"
    if [[ -e "$SKILL_TARGET" ]]; then
      warn "Skill already exists at $SKILL_TARGET — not overwriting. Delete it and re-run to update."
    elif [[ -d "$TMP/webview-cli/$src" ]]; then
      cp -r "$TMP/webview-cli/$src" "$SKILL_TARGET"
      ok "Skill installed to $SKILL_TARGET"
    else
      warn "Could not fetch $src; skipping the $name skill."
    fi
  done
  rm -rf "$TMP"
  info "Restart Claude Code to pick them up: /webview for forms and approvals, /explainer for visual explainer pages."
else
  info "No ~/.claude directory detected; skipping Claude Code skill. Re-run with --with-claude-skill to force."
fi

# Smoke test
info "Smoke test..."
smoke_rc=0
echo '{"surfaceUpdate":{"components":[{"id":"root","component":{"Text":{"usageHint":"h2","text":{"literalString":"Hello from webview-cli"}}}}]}}
{"beginRendering":{"root":"root"}}' | webview-cli --a2ui --title "webview-cli install OK" --width 420 --height 180 --timeout 2 >/dev/null 2>&1 || smoke_rc=$?
[ "${smoke_rc:-0}" -le 2 ] && ok "Smoke test passed (window opened)" || warn "Smoke test failed — manual check recommended"

echo ""
ok "webview-cli is installed and ready."
echo ""
echo "Quick start:"
echo "  webview-cli --help"
echo "  curl -sL https://raw.githubusercontent.com/giannimassi/webview-cli/main/examples/hero-deploy-approval.jsonl | webview-cli --a2ui --timeout 120"
echo ""
echo "Docs: https://github.com/giannimassi/webview-cli"
