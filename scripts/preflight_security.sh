#!/usr/bin/env bash
# Checks your setup before you handle a client's data. Safe to run any time; it changes nothing.
# Usage (from inside the project):  bash scripts/preflight_security.sh
# Prints PASS / WARN / FAIL for each check. Exits 1 if anything FAILs.
set -u
fails=0
pass() { printf "  PASS  %s\n" "$1"; }
warn() { printf "  WARN  %s\n" "$1"; }
fail() { printf "  FAIL  %s\n" "$1"; fails=$((fails+1)); }
skip() { printf "  SKIP  %s\n" "$1"; }

cd "$(git rev-parse --show-toplevel 2>/dev/null)" 2>/dev/null || { echo "Run this from inside the project folder."; exit 2; }
echo "Preflight security check: $(basename "$PWD")"

echo; echo "Your computer"
if [ "$(uname)" = "Darwin" ] && command -v fdesetup >/dev/null 2>&1; then
  if fdesetup status 2>/dev/null | grep -q "FileVault is On"; then pass "FileVault disk encryption is on"
  else fail "FileVault is OFF. Turn it on: System Settings > Privacy & Security > FileVault"; fi
else skip "FileVault check (only runs on a Mac)"; fi

echo; echo "Secrets"
KEYPAT='sk-ant-[A-Za-z0-9_-]{20,}'
if grep -rIE "$KEYPAT" . --exclude-dir=.git --exclude-dir=.venv --exclude-dir=node_modules --exclude-dir=__pycache__ -l 2>/dev/null | grep -q .; then
  fail "An API key appears in your files. Remove it and rotate the key."
else pass "No API key found in your files"; fi
if [ -n "$(git log --all --oneline -S'sk-ant-' 2>/dev/null | head -1)" ]; then
  fail "An API key was committed at some point (see: git log --all -S'sk-ant-'). Rotate that key now."
else pass "No API key in git history"; fi
if git ls-files | grep -qE '(^|/)\.env$'; then fail ".env file is tracked by git"; else pass "No .env file tracked"; fi
if [ -n "${ANTHROPIC_API_KEY:-}" ]; then echo "  INFO  ANTHROPIC_API_KEY is set in this window (value not shown)"; else echo "  INFO  ANTHROPIC_API_KEY is not set in this window"; fi

echo; echo "Client data stays out of git"
for pat in 'runs' 'outputs' '.env'; do
  if grep -qE "^/?${pat}/?$" .gitignore 2>/dev/null; then pass ".gitignore covers ${pat}"; else fail ".gitignore does not cover ${pat}"; fi
done
if [ -n "$(git ls-files runs outputs 2>/dev/null | head -1)" ]; then fail "Files under runs/ or outputs/ are tracked by git (client data could be public)"; else pass "No run or output files tracked by git"; fi
RUNS="${PM_RUNS_DIR:-}"
if [ -z "$RUNS" ]; then warn "PM_RUNS_DIR is not set. Client runs will go in ./runs inside the project. Prefer: export PM_RUNS_DIR=~/ClientRuns"
else
  case "$(cd "$RUNS" 2>/dev/null && pwd -P || echo "$RUNS")" in
    "$(pwd -P)"/*|"$(pwd -P)") warn "PM_RUNS_DIR is inside the project folder" ;;
    *) pass "PM_RUNS_DIR points outside the project ($RUNS)" ;;
  esac
fi

echo; echo "GitHub"
email="$(git config user.email 2>/dev/null)"
if [ -z "$email" ] || printf '%s' "$email" | grep -q '\.local$'; then warn "Git email looks unset or machine-generated ($email). Set it so commits are credited to you."; else pass "Git email is set"; fi
if command -v gh >/dev/null 2>&1; then
  vis="$(gh repo view --json visibility -q .visibility 2>/dev/null)"
  if [ -n "$vis" ]; then echo "  INFO  This repository is $vis. Client data must never be committed to it."; else skip "Repository visibility (gh not logged in or no remote)"; fi
else skip "Repository visibility (gh not installed)"; fi

echo; echo "Do these by hand (a script cannot check them)"
echo "  [ ] Multi-factor sign-in on GitHub, the Anthropic console and your email"
echo "  [ ] A separate API key for client work, with a spend limit; rotate it after each engagement"
echo "  [ ] The client sends their file through an access-limited link, never a public one"
echo "  [ ] A signed agreement is in place before you receive any client figures"
echo "  [ ] Never paste client figures into consumer chat tools"

echo
if [ "$fails" -gt 0 ]; then echo "Result: $fails problem(s) to fix before handling client data."; exit 1; fi
echo "Result: no blocking problems. Review any WARN lines and the manual list."
