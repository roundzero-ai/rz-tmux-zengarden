#!/usr/bin/env bash
# zen.sh — the actions behind the ZenGarden keys; `zen` in a shell
#
#   zen next [client]        go to the tab that has waited for you the longest
#   zen machines [client]    menu of your servers
#   zen go NAME [client]     tab of that server: the open one, or a new one
#   zen ssh TARGET           ssh that comes back by itself after a lost connection
#   zen git                  lazygit in this folder
#   zen keys                 the keys on one page
#   zen back                 bring back the Claude sessions of the last tmux
#   zen open CLIENT PANE X Y =ROW [LINK]   the link under the mouse, for tmux.conf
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

note() { printf '  \033[38;5;214m!\033[0m %s\n' "$1"; }          # in the terminal

# "name target" per machine. Only plain names: they become part of tmux commands.
machines() {
    if [[ -r "$MACHINES" ]]; then
        sed 's/#.*//' "$MACHINES" | awk 'NF { name = target = $1
            if (target ~ /=/) { sub(/=.*/, "", name); sub(/^[^=]*=/, "", target) } else sub(/^.*@/, "", name)
            full[NR] = name
            if (name !~ /^[0-9.]+$/) sub(/\..*/, "", name)
            short[NR] = name; to[NR] = target; times[name]++ }
            END { for (i = 1; i <= NR; i++) if (i in to) print (times[short[i]] > 1 ? full[i] : short[i]), to[i] }'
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
    else say "${1:-}" "No tab waits for you"; fi
}

menu() {
    local client=${1:-} name target key items=() keys=123456789abcdefghijklmnoprstuvwxyz
    while read -r name target; do
        here "$target" && continue
        key=${keys:$(( ${#items[@]} / 3 )):1}
        items+=("$name" "$key" "run-shell -b \"$SELF go $name '$client'\"")
    done <<< "$(machines)"
    if (( ${#items[@]} )); then
        tmux display-menu ${client:+-c "$client"} -T " Servers " -x C -y C "${items[@]}"
    else
        say "$client" "No servers yet: list them in ~/.config/zening/machines"
    fi
}

go() {
    local name=${1:?name of a machine} client=${2:-} target window
    target=$(machines | awk -v name="$name" '$1 == name {print $2; exit}')
    [[ -n "$target" ]] || { say "$client" "No server called $name"; return 1; }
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
        [[ -z "${TMUX_PANE:-}" || "$(tmux display-message -p -t "$TMUX_PANE" '#{alternate_on}')" == 1 ]] && printf '\033[?1049l'
        printf '\0337\033[r\0338\033[?1000l\033[?1002l\033[?1003l\033[?1006l\033[?1015l\033[?1004l\033[?2004l\033[?2031l\033[>4m\033[0m\033(B\017\033[0 q\033[?1l\033>\033[?25h\r\n'
        if [[ -e "$mark" ]]; then wait=1; CONNECTED=1; fi
        if [[ -n "${CONNECTED:-}" ]]; then
            note "Connection to $target lost. Next try in ${wait} s (Enter: now, q: close)"
            read -rsn1 -t "$wait" key && [[ "$key" == q ]] && exit 255
            wait=$(( wait < 15 ? wait * 2 : 15 ))
        else
            note "No connection to $target (Enter: try again, q: close)"
            read -rsn1 key && [[ "$key" != q ]] || exit 255
        fi
    done
}

# Opens the link in your browser. If this tmux is itself reached over ssh, or has no
# desktop, the link goes to your clipboard: a browser over there helps nobody.
open_link() {
    local client=$1 pane=$2 x=$3 y=$4 row=${5#=} url=${6:-} line
    if [[ -z "$url" ]]; then
        # A long address goes on in the next rows, and the click may be on any of them:
        # -J joins rows; go up as long as the joined line still reaches the clicked one
        local width up=0 found above
        read -r width above found <<< "$(tmux display-message -p -t "$pane" '#{pane_width} #{history_size} #{?scroll_position,#{scroll_position},0}')"
        y=$(( y - found ))
        joined() { tmux capture-pane -pJ -t "$pane" -S "$(( y - $1 ))" -E "$(( y + 40 ))" | head -1; }
        line=$(joined 0)
        while (( up < 40 && y - up > -above )); do
            found=$(joined $(( up + 1 )))
            (( ${#found} > (up + 1) * width )) || break
            line=$found up=$(( up + 1 ))
        done
        # If the screen has moved since the click, the row as it was then has to do.
        # (Up to the click only: at the right end copy mode shows its position.)
        if [[ "${line:up * width}" == "${row:0:x+1}"* ]]; then x=$(( x + up * width )); else line=$row; fi
        # The address at that place, or the only one in the line. A sign like 中 is two columns wide.
        url=$(perl -CSA -e '
            my ($x, $line) = @ARGV;
            while ($line =~ m{https?://[^\s<>"`|]+}g) {
                my ($url, $before) = ($&, $`);
                while ($url =~ /[.,;:!?\x27\])}]$/) { last if $url =~ /\(.*\)$/; chop $url }
                my $from = length($before) + (() = $before =~ /\p{Ea=W}|\p{Ea=F}/g);
                if ($x >= $from && $x < $from + length $url) { print $url; exit }
                push @all, $url;
            }
            print $all[0] if @all == 1;' "$x" "$line")
        [[ -n "$url" || "$line" != *http*://*http*://* ]] || say "$client" "Two links here: click on the one you want"
    fi
    [[ -n "$url" ]] || return 0
    case "$url" in
        http://*|https://*|mailto:*)
            if ! tmux show-environment SSH_CONNECTION 2>/dev/null | grep -q '^SSH_CONNECTION='; then
                if [[ "$(uname)" == Darwin ]]; then open "$url" && return
                elif [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]] && command -v xdg-open >/dev/null; then xdg-open "$url" >/dev/null 2>&1 && return; fi
            fi ;;
    esac
    # Anything else (a file, an app) is never opened by a click
    tmux set-buffer -w ${client:+-t "$client"} -- "$url"
    say "$client" "Link copied"
}

git_ui() {
    if ! command -v lazygit >/dev/null; then note "lazygit is not installed: https://github.com/jesseduffield/lazygit"
    elif ! git rev-parse --git-dir >/dev/null 2>&1; then note "No git repository here: $PWD"
    else exec lazygit; fi
    read -rsn1 -t 5
}

# One line of the keyboard: indent, then "colour|key|what it does" per key. "-" is a key that stays free.
row() {
    local indent=$1 spec c k t top='' low=''
    shift
    for spec; do
        IFS='|' read -r c k t <<< "$spec"
        if [[ "$c" == - ]]; then
            top+=$'\033[48;5;235m\033[38;5;242m'" $k     "; low+=$'\033[48;5;235m'"       "
        else
            top+=$'\033[48;5;'"${c}m"$'\033[38;5;232m\033[1m'" $(pad "$k" 6)"; low+=$'\033[48;5;'"${c}m"$'\033[38;5;232m\033[22m'" $(pad "$t" 6)"
        fi
        top+=$'\033[0m '; low+=$'\033[0m '
    done
    printf '%s%*s%s\n%s%*s%s\n\n' "$PAD" "$indent" '' "$top" "$PAD" "$indent" '' "$low"
}
pad() { local n=$(( $2 - ${#1} )); printf '%s%*s' "$1" $(( n > 0 ? n : 0 )) ''; }

keys() {
    local width tab=75 pane=114 go=214 tool=183 far=203 b=$'\033[1m' d=$'\033[2m' n=$'\033[0m'
    width=$({ stty size < /dev/tty; } 2>/dev/null | cut -d' ' -f2)
    if (( ${width:-0} >= 114 )); then
        PAD=$(printf '%*s' $(( (width - 111) / 2 )) '')
        printf '\n%s%sOption + key%s  the tmux in front of you      %sCtrl + Option + key%s  the remote one (none there: same as Option)\n\n' "$PAD" "$b" "$n" "$b" "$n"
        row 0 "$tab|\`|back" "$tab|1|tab 1" "$tab|2|tab 2" "$tab|3|tab 3" "$tab|4|tab 4" "$tab|5|tab 5" "$tab|6|tab 6" "$tab|7|tab 7" "$tab|8|tab 8" "$tab|9|tab 9" "$far|0|REMOTE" "$pane|-|half ↓" "$pane|=|¼ ↓"
        row 0 "$tab|Tab|next" "$tool|q|leave" "$tab|w|all" "$tool|e|shell" "$tool|r|reload" '-|t' '-|y' '-|u' "$tool|i|keys" '-|o' '-|p' "$tool|[|copy" "$tool|]|paste" "$pane|\\|half →"
        row 10 "$go|a|agent" "$go|s|server" '-|d' '-|f' "$tool|g|git" "$pane|h|←" "$pane|j|↓" "$pane|k|↑" "$pane|l|→" "$tab|;|◀ tab" "$tab|'|tab ▶"
        row 14 "$pane|z|zoom" "$pane|x|close" "$tab|c|new" '-|v' '-|b' '-|n' '-|m' "$pane|,|swap ↑" "$pane|.|swap ↓" "$pane|/|⅓ →"
        printf '%s\033[48;5;%sm\033[38;5;232m Tabs %s  \033[48;5;%sm\033[38;5;232m Panes %s arrows resize   \033[48;5;%sm\033[38;5;232m Go to %s  \033[48;5;%sm\033[38;5;232m Tools %s  \033[48;5;%sm\033[38;5;232m Everything to the remote one, on and off %s\n\n' \
            "$PAD" $tab "$n" $pane "$n" $go "$n" $tool "$n" $far "$n"
        printf '%s%sLook at the key:%s  \\ /  stand up, so the new pane is at the side.   - =  lie flat, so it is below.\n' "$PAD" "$b" "$n"
        printf '%s%sTwo keys side by side:%s  left one goes back, right one forward:  ; %s tab   , . pane   [ ] copy, paste\n' "$PAD" "$b" "$n" "'"
        printf '%s%sMouse:%s  Option+click opens a link   drag copies   double click copies a word   wheel looks back\n\n' "$PAD" "$b" "$n"
        printf '%s%sTab marks  ● waits for you   ◐ agent works   ! new output   Z zoomed      Without Ghostty: Ctrl+Space, then the key%s\n' "$PAD" "$d" "$n"
    else
        cat <<'SHEET'
 Option+key        the tmux in front of you
 Ctrl+Option+key   the one on the remote machine
 0                 everything to the remote one, on/off

 GO TO   a agent that waits    s server
 TABS    1-9 go to   Tab next  ` back   w all
         c new       ; left    ' right
 PANES   h j k l move focus    arrows resize
         \ half right          / third right
         - half below          = quarter below
         z zoom      x close   , . swap
 TOOLS   e shell     g git     i these keys
         [ copy      ] paste
         r reload    q leave (all keeps running)

 MOUSE   Option+click link    drag copies

 ● waits for you   ◐ agent works   ! new output
 Without Ghostty: Ctrl+Space, then the key
SHEET
    fi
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
    back)     exec "${SELF%/*}/back.sh" open ;;
    open)     open_link "$@" ;;
    list)     machines ;;
    here)     here "${1:?ssh target}" ;;        # for sync-fleet.sh: is that this machine?
    *)        sed -n '2,/^$/s/^# \{0,1\}//p' "$0" ;;
esac
