#!/usr/bin/env bash
# zen.sh — the actions behind the ZenGarden keys; `zen` in a shell
#
#   zen next [client]        go to the window that has waited for you the longest
#   zen machines [client]    menu of your machines
#   zen go NAME [client]     window of that machine: the open one, or a new one
#   zen ssh TARGET           ssh that comes back by itself after a lost connection
#   zen git                  lazygit in this folder
#   zen keys                 the keys on one page
#
# Machines: ~/.config/zening/machines, one per line: [name=]ssh-target [...]
# Without that file, the hosts named in ~/.ssh/config.

set -u
PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
SELF="$HOME/.tmux/scripts/zen.sh"
MACHINES="${ZEN_MACHINES:-$HOME/.config/zening/machines}"

say() {   # client text
    if [[ -n "${TMUX:-}" ]]; then tmux display-message ${1:+-c "$1"} " $2"; else echo "$2"; fi
}

# "name target" per machine. Only plain names: they become part of tmux commands.
machines() {
    if [[ -r "$MACHINES" ]]; then
        sed 's/#.*//' "$MACHINES" | awk 'NF { name = target = $1
            if (target ~ /=/) { sub(/=.*/, "", name); sub(/^[^=]*=/, "", target) } else sub(/^.*@/, "", name)
            if (name !~ /^[0-9.]+$/) sub(/\..*/, "", name)
            print name, target }'
    elif [[ -r "$HOME/.ssh/config" ]]; then
        awk 'tolower($1) == "host" { for (i = 2; i <= NF; i++) if ($i !~ /[*?!]/) print $i, $i }' "$HOME/.ssh/config"
    fi | grep -E '^[A-Za-z0-9._-]+ [A-Za-z0-9._@:-]+$'
}

# This machine itself does not belong in the menu: tmux inside itself.
here() {
    local host=${1##*@}
    [[ "$host" == "$(hostname)" || "$host" == "$(hostname -s)" ]] && return 0
    [[ "$host" =~ ^[0-9.]+$ ]] || return 1
    { ifconfig 2>/dev/null || ip -4 addr 2>/dev/null; } | grep -qE "inet (addr:)?${host//./\\.}[ /]"
}

next() {
    local window
    window=$(tmux list-windows -a -F '#{window_bell_flag} #{window_activity} #{session_name}:#{window_index}' \
        | sort -k2,2n | sed -n 's/^1 [0-9]* //p' | head -1)
    if [[ -n "$window" ]]; then tmux switch-client ${1:+-c "$1"} -t "$window"
    else say "${1:-}" "No window waits for you"; fi
}

menu() {
    local client=${1:-} name target key items=() keys=123456789abcdefghijklmnoprstuvwxyz
    while read -r name target; do
        here "$target" && continue
        key=${keys:$(( ${#items[@]} / 3 )):1}
        items+=("$name" "$key" "run-shell -b \"$SELF go $name '$client'\"")
    done <<< "$(machines)"
    if (( ${#items[@]} )); then
        tmux display-menu ${client:+-c "$client"} -T " Machines " -x C -y C "${items[@]}"
    else
        say "$client" "No machines yet: list them in ~/.config/zening/machines"
    fi
}

go() {
    local name=${1:?name of a machine} client=${2:-} target window
    target=$(machines | awk -v name="$name" '$1 == name {print $2; exit}')
    [[ -n "$target" ]] || { say "$client" "No machine called $name"; return 1; }
    [[ -n "${TMUX:-}" ]] || connect "$target"
    window=$(tmux list-windows -a -F '#{@zen_machine} #{window_id}' | awk -v target="$target" '$1 == target {print $2; exit}')
    if [[ -z "$window" ]]; then
        window=$(tmux new-window -d -P -F '#{window_id}' ${client:+-t "$(tmux display-message -p -c "$client" '#{session_name}'):"} \
            -n "$name" "$SELF ssh $target")
        tmux set-option -w -t "$window" @zen_machine "$target"
    fi
    tmux switch-client ${client:+-c "$client"} -t "$window"
}

# The far side attaches to its own tmux, so a new connection finds everything as it was.
connect() {
    local target=${1:?ssh target} mark status key wait=1
    mark=$(mktemp "${TMPDIR:-/tmp}/zen-ssh.XXXXXX") || exit 1
    # Ctrl+Alt+key goes to the far tmux from this pane (tmux.conf)
    [[ -n "${TMUX_PANE:-}" ]] && tmux set-option -p -t "$TMUX_PANE" @zen_far 1
    trap 'rm -f "$mark"; [[ -n "${TMUX_PANE:-}" ]] && tmux set-option -pu -t "$TMUX_PANE" @zen_far 2>/dev/null' EXIT
    while :; do
        rm -f "$mark"
        # A connection of its own: a shared one runs no LocalCommand and hangs with the others
        ssh -t -o ControlMaster=no -o ControlPath=none -o ConnectTimeout=10 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 \
            -o PermitLocalCommand=yes -o "LocalCommand=touch '$mark'" "$target"
        status=$?
        (( status == 255 )) || exit "$status"           # ssh itself says 255; anything else is a normal end
        # Leave the far side's screen, mouse, paste and keyboard modes
        printf '\033[?1049l\033[?1000l\033[?1002l\033[?1003l\033[?1006l\033[?1015l\033[?1004l\033[?2004l\033[>4m\033[?25h\r\n'
        if [[ -e "$mark" ]]; then wait=1; CONNECTED=1; fi
        if [[ -n "${CONNECTED:-}" ]]; then
            echo "Connection to $target lost. Next try in ${wait} s (Enter: now, q: close)"
            read -rsn1 -t "$wait" key && [[ "$key" == q ]] && exit 255
            wait=$(( wait < 15 ? wait * 2 : 15 ))
        else
            echo "No connection to $target. Enter: try again, q: close"
            read -rsn1 key && [[ "$key" != q ]] || exit 255
        fi
    done
}

git_ui() {
    if ! command -v lazygit >/dev/null; then echo "lazygit is not installed (setup.sh --yazi brings it)"
    elif ! git rev-parse --git-dir >/dev/null 2>&1; then echo "No git repository here: $PWD"
    else exec lazygit; fi
    read -rsn1 -t 5
}

keys() {
    cat <<'SHEET'
 Alt+key        the tmux in front of you      (Mac: Alt is Option)
 Ctrl+Alt+key   the tmux on the far machine; without one, same as Alt
 F12            all keys to the far one; F12 again to come back

 Without Ghostty: Ctrl+Space, then the key (or Ctrl and the key).

 AGENTS       a       next window that waits for you  (● in its tab)
              `       back to the window before
              w       overview with live preview

 MACHINES     s       pick a machine (reconnects by itself)
 TOOLS        g       lazygit here        e       extra shell here

 WINDOWS      1-9     go to               Tab     next
              c       new                 ; '     move left, right

 PANES        h j k l move focus          arrows  resize
              \       split right         -       split below
              /       third on the right  =       quarter below
              z       zoom                x       close
              . ,     swap down, up

 TEXT         [       copy mode: v select, y copy     ]  paste
              drag    copies              Shift+drag  Ghostty's own

 r            reload the configuration
 Ctrl+Space d leave tmux (all keeps running)    Ctrl+Space ? this page

 Tab marks    ● waits for you   ◐ agent works   ! new output   Z zoomed
SHEET
    [[ -t 0 ]] && read -rsn1
}

command=${1:-help}
[[ $# -gt 0 ]] && shift
case "$command" in
    next)     next "$@" ;;
    machines) menu "$@" ;;
    go)       go "$@" ;;
    ssh)      connect "$@" ;;
    git)      git_ui ;;
    keys)     keys ;;
    list)     machines ;;
    here)     here "${1:?ssh target}" ;;        # for sync-fleet.sh: is that this machine?
    *)        sed -n '2,/^$/s/^# \{0,1\}//p' "$0" ;;
esac
