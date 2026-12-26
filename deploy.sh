#!/usr/bin/env bash
# ============================================================
#  tmux ZenGarden — deploy script, for any machine
#  Usage: bash deploy.sh [--reload]
#
#  Installs tmux.conf → ~/.tmux.conf and scripts/ → ~/.tmux/scripts/.
#  --reload   also load the new config into the running tmux
#             (sessions and the programs in them go on)
# ============================================================

set -euo pipefail
PATH="$HOME/.local/bin:$PATH"          # a newer tmux than the system's; "ssh host command" does not look there

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPTS="$HOME/.tmux/scripts"
CONF="$HOME/.tmux.conf"

RELOAD=false
for arg in "$@"; do
    case "$arg" in
        --reload|-r) RELOAD=true ;;
        *) echo "Unknown option: $arg (there is only --reload)" >&2; exit 2 ;;
    esac
done

# Status bars run these scripts every few seconds: put each one in place with a
# rename, so none is ever read half-written.
put() {   # source target mode
    cp "$1" "$2.new"
    chmod "$3" "$2.new"
    mv -f "$2.new" "$2"
}

mkdir -p "$SCRIPTS"
for script in "$HERE"/scripts/*.sh; do
    put "$script" "$SCRIPTS/${script##*/}" 755
done
for script in "$SCRIPTS"/*.sh; do          # retired ones
    [[ -e "$HERE/scripts/${script##*/}" ]] || rm -f "$script"
done
echo "    Scripts  -> $SCRIPTS"

# Keep the config that was there if it differs; the three newest copies are enough
if [[ -f "$CONF" ]] && ! cmp -s "$HERE/tmux.conf" "$CONF"; then
    cp "$CONF" "$CONF.bak.$(date +%Y%m%d_%H%M%S)"
    find "$HOME" -maxdepth 1 -name '.tmux.conf.bak.*' | sort -r | tail -n +4 | while IFS= read -r old; do rm -f "$old"; done
fi
put "$HERE/tmux.conf" "$CONF" 644
echo "    Config   -> $CONF"

if ! command -v tmux >/dev/null; then
    echo "    [!] tmux is not installed"
elif [[ "$RELOAD" == true ]] && tmux list-sessions >/dev/null 2>&1; then
    tmux source-file "$CONF"
    echo "    Loaded into the running tmux"
fi
echo "    Keys on one page: Option+i, or: zen keys"
