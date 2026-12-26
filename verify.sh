#!/usr/bin/env bash
# ============================================================
#  tmux ZenGarden — verification gate
#
#  Must pass before any commit is pushed (see AGENTS.md).
#  Also run by CI (.github/workflows/verify.yml).
#
#    1. syntax of every shell script, and shellcheck (when installed)
#    2. the look, the boundary to tui-zening, and nothing private in this public repo
#    3. the tests: real tmux servers on private sockets, about a minute
#       (bash verify.sh --quick leaves them out)
# ============================================================

set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1

FAILURES=0
pass() { echo "  ok    $1"; }
fail() { echo "  FAIL  $1"; FAILURES=$((FAILURES + 1)); }

echo "==> 1/3 shell scripts"
for f in deploy.sh verify.sh scripts/*.sh; do
    if bash -n "$f"; then pass "$f"; else fail "$f"; fi
done
if command -v shellcheck >/dev/null; then
    if shellcheck -S warning deploy.sh verify.sh scripts/*.sh; then pass "shellcheck"; else fail "shellcheck"; fi
else
    echo "  skip  shellcheck not installed (CI runs it)"
fi

echo "==> 2/3 the look, the boundary, and nothing private"
# One palette (AGENTS.md, "The look")
if found=$(grep -noE 'colour[0-9]+|[34]8;5;[0-9]+' tmux.conf deploy.sh scripts/*.sh | grep -vE '(colour|;)(75|114|183|80|176|111|150|147|117|214|203|232|235|238|240|242|244|250|255|24)$'); then
    fail "a colour outside the palette:"; echo "$found"
else pass "one palette"; fi
# This repo installs nothing and knows nothing of the one that installs it (AGENTS.md, "The boundary")
if found=$(grep -nE '(^|[^a-z-])(brew|apt|apt-get|dnf|pacman|sudo) |setup\.sh|\.cache/|zengarden-keys' tmux.conf deploy.sh scripts/*.sh | grep -vE '^[^:]+:[0-9]+: *#'); then
    fail "installing belongs to tui-zening:"; echo "$found"
else pass "installs nothing, needs nothing of tui-zening"; fi
# Addresses and home folders; and, where the list of machines exists, every name in it
# (the public GitHub name is no leak)
private='(^|[^0-9.])(10|127|192\.168|172\.(1[6-9]|2[0-9]|3[01]))(\.[0-9]{1,3}){2,3}([^0-9]|$)|/(Users|home)/[a-z]'
if found=$(git grep -nIE "$private" -- . ':!verify.sh'); then fail "private address or folder:"; echo "$found"; else pass "no addresses, no home folders"; fi
machines="$HOME/.config/zening/machines"
if [[ -r "$machines" ]]; then
    names=$(sed 's/#.*//' "$machines" | awk 'NF {print $1}' | tr '=@' '\n\n' | grep -E '.{4,}' | sort -u)
    if [[ -n "$names" ]] && git grep -hI '' | sed 's/roundzero-ai//g' | grep -wF "$names" >/dev/null; then fail "a name from $machines is in this repo"; else pass "no machine of yours is named"; fi
fi

echo "==> 3/3 tests"
if [[ "${1:-}" == --quick ]]; then
    echo "  skip  --quick"
elif ! command -v tmux >/dev/null || ! command -v python3 >/dev/null; then
    fail "the tests need tmux and python3"
elif python3 tests/run.py; then
    pass "tests ($(tmux -V))"
else
    fail "tests ($(tmux -V))"
fi

echo ""
if (( FAILURES > 0 )); then
    echo "verify: $FAILURES check(s) FAILED — do not push."
    exit 1
fi
echo "verify: all checks passed."
