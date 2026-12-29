#!/usr/bin/env bash
# agents.sh — notice when a coding agent stops working and waits for you
#
# Called from status line 1 every status-interval; prints "● 2 wait  ◐ 3 work".
#
# A working agent redraws its screen all the time (spinner, seconds, text); one
# that finished or asks something stands still. So this compares a checksum of
# each agent's screen with the one before. That needs no hook in any agent, and
# works for a new one as soon as its name is in @zen_agents (tmux.conf).
#
#   changed twice in a row  → works:  window option @zen_busy, ◐ in the tab
#   then the same for 2 s   → waits:  the bell rings in its pane, ● in the tab
#
# No bell for the window you are looking at. Only checksums are kept, never text.

set -u
[[ -n "${TMUX:-}" ]] || exit 0
PATH="$HOME/.local/bin:$PATH"          # a newer tmux than the system's

server=${TMUX#*,}
DIR="${TMPDIR:-/tmp}/tmux-zengarden-${UID:-$(id -u)}"
STATE="$DIR/agents-${server%%,*}"
LOCK="$STATE.lock"
mkdir -p "$DIR" && chmod 700 "$DIR" 2>/dev/null
now=$(date +%s)

summary() {
    tmux list-windows -a -F '#{window_bell_flag}#{?@zen_busy,1,0}' 2>/dev/null | awk '
        /^1/  { waits++ }
        /^.1/ { works++ }
        END {
            if (waits) printf "#[fg=colour214]#[bold]● %d wait%s#[nobold]  ", waits, (waits == 1 ? "s" : "")
            if (works) printf "#[fg=colour75]◐ %d work%s", works, (works == 1 ? "s" : "")
        }'
}

# Every attached terminal calls this; one of them does the work.
if ! mkdir "$LOCK" 2>/dev/null; then
    [[ -n "$(find "$LOCK" -maxdepth 0 -mmin +1 2>/dev/null)" ]] && rmdir "$LOCK" 2>/dev/null
    summary
    exit 0
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

old='' last=0
[[ -r "$STATE" ]] && { read -r last; old=$(cat); } < "$STATE"
[[ "$last" =~ ^[0-9]+$ ]] || last=0
if (( now - last < 3 && now >= last )); then
    summary
    exit 0
fi

# ── Which panes run an agent ──────────────────────────────────
# By the name of the foreground program; or, when that is node, python, a shell
# or docker exec, by what it runs; or by the program's folder (~/.hermes/...).
# "vim codex" and "ssh hermes" are no agents.
names=$(tmux show-options -gqv @zen_agents)
procs=$(ps -axo tty=,pgid=,tpgid=,args= 2>/dev/null | awk -v names="$names" '
    BEGIN { n = split(names, list, " "); for (i = 1; i <= n; i++) agent[list[i]] = 1 }
    function base(word) { sub(/^.*\//, "", word); sub(/^-/, "", word); sub(/\.(js|mjs|cjs|py)$/, "", word); return word }
    $2 == $3 && !($1 in found) {
        if (match($4, /\/\.[a-z]+\//)) {
            word = substr($4, RSTART + 2, RLENGTH - 3)
            if (word in agent) { found[$1] = word; next }
        }
        word = base($4)
        if (word in agent) { found[$1] = word; next }
        if (word ~ /^(node|bun|bunx|npx|deno|uv|uvx|env|sh|bash|zsh|[Pp]ython[0-9.]*)$/) { skip = 0; first = 5 }
        else if (word ~ /^(docker|podman)$/ && $5 ~ /^(exec|run)$/)                      { skip = 1; first = 6 }
        else next
        # The first word that is no option; in a container command one of those after its name
        for (i = first; i <= NF; i++) {
            if ($i ~ /^-/ || skip-- > 0) continue
            word = base($i)
            if (word in agent) found[$1] = word
            if (first == 5 || word in agent) break
        }
    }
    END { for (tty in found) print "/dev/" tty, found[tty] }')

# What each focused terminal shows, and when a key was last pressed there
looks=$(tmux list-clients -F '#{client_flags} #{window_id} #{client_activity}' 2>/dev/null | awk '$1 ~ /focused/ {print $2, $3}')

screen() { tmux capture-pane -p -t "$1" 2>/dev/null | cksum | cut -d' ' -f1; }

# seen <window>: a focused terminal shows it. typed: and a key was pressed there since the last look
seen()  { [[ $'\n'"$looks" == *$'\n'"$1 "* ]]; }
typed() {
    local window at
    while read -r window at; do
        [[ "$window" == "$1" ]] && (( at >= last )) && return 0
    done <<< "$looks"
    return 1
}

new='' busy=' ' settle=() marked=' ' rang='' renamed=''
panes=$(tmux list-panes -a -F '#{pane_id} #{pane_tty} #{window_id} #{pane_width}x#{pane_height} #{?@zen_busy,1,0} #{@zen_agent}')
while read -r pane tty window size was_busy was_agent; do
    [[ -n "$pane" ]] || continue
    (( was_busy )) && marked+="$window "
    agent=''
    [[ $'\n'"$procs"$'\n' =~ $'\n'"$tty "([^$'\n']+) ]] && agent=${BASH_REMATCH[1]}
    if [[ "$agent" != "$was_agent" ]]; then
        if [[ -n "$agent" ]]; then tmux set-option -p -t "$pane" @zen_agent "$agent"
        else tmux set-option -pu -t "$pane" @zen_agent; fi 2>/dev/null
        renamed=1
    fi
    [[ -n "$agent" ]] || continue

    sum=$(screen "$pane")
    # phase: 0 stands still · 1 changed once · 2 works
    if [[ $'\n'"$old"$'\n' =~ $'\n'"$pane "([0-9]+)" "([0-9x]+)" "([012]) ]]; then
        old_sum=${BASH_REMATCH[1]} old_size=${BASH_REMATCH[2]} phase=${BASH_REMATCH[3]}
        if [[ "$size" != "$old_size" ]]; then
            :                                   # redrawn because of a new size: says nothing
        elif [[ "$sum" != "$old_sum" ]]; then
            if (( phase < 2 )); then
                if typed "$window"; then phase=0; else phase=$((phase + 1)); fi
            fi
        elif (( phase == 2 )); then
            settle+=("$pane $tty $window $size $sum")   # looks finished; look again below
            continue
        else
            phase=0
        fi
    else
        phase=0
    fi
    (( phase == 2 )) && busy+="$window "
    new+="$pane $sum $size $phase"$'\n'
done <<< "$panes"

# tmux looks at a window's name again only when its pane prints something, and a
# waiting agent does not. Setting this option makes it look at all of them.
[[ -n "$renamed" ]] && tmux set-option -gw automatic-rename on

if (( ${#settle[@]} )); then
    sleep 2
    for line in "${settle[@]}"; do
        read -r pane tty window size sum <<< "$line"
        again=$(screen "$pane")
        if [[ "$again" == "$sum" ]]; then
            new+="$pane $sum $size 0"$'\n'
            seen "$window" || { printf '\a' > "$tty"; rang=1; } 2>/dev/null
        else
            new+="$pane $again $size 2"$'\n'
            busy+="$window "
        fi
    done
fi

for window in $busy;   do [[ "$marked" == *" $window "* ]] || tmux set-option -w -t "$window" @zen_busy 1; done 2>/dev/null
for window in $marked; do [[ "$busy"   == *" $window "* ]] || tmux set-option -wu -t "$window" @zen_busy;  done 2>/dev/null

printf '%s\n%s' "$now" "$new" > "$STATE.new" && mv "$STATE.new" "$STATE"
# A Claude session has started or ended, or a minute is over: write down which are open (back.sh). Its file comes a
# little after the program; "not newer" and not "older", because these times may count in whole seconds.
back="$DIR/back-${server%%,*}"
due=
for sessions in "$HOME/.claude/sessions" "$HOME"/.claude-*/sessions; do
    [[ -d "$sessions" ]] && { [[ ! "$back" -nt "$sessions" ]] || [[ -n "$(find "$back" -mmin +1 2>/dev/null)" ]]; } && due=1 && break
done
if [[ -n "$due" ]]; then
    : > "$back"
    "${BASH_SOURCE[0]%/*}/back.sh" note >/dev/null 2>&1 &
fi
[[ -n "$rang" ]] && sleep 0.2                  # until tmux has read the bell, so it is counted now
summary
