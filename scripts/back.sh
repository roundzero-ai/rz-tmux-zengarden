#!/usr/bin/env bash
# back.sh — after tmux has ended (a crash, a restart), bring the Claude Code sessions back
#
#   back.sh note           write down which session is in which tab (called by agents.sh when one starts or ends)
#   back.sh ask [client]   the first terminal of a new tmux asks once (hook in tmux.conf)
#   back.sh open           open them; `zen back`
#
# Only the id, the folder and the name of the tab are kept, in a file that only you can read. Never any text.
# What comes back is the conversation. Nothing starts to work by itself.
#
# Each by the program it belongs to, because its conversation must not go to another model:
#   in ~/.claude        plain `claude`; one started with settings or a server of its own is named, and not opened
#   in ~/.claude-NAME   the program or alias `claude-NAME`, for a folder of its own (CLAUDE_CONFIG_DIR)
#
# Not wanted: set -g @zen_back off

set -u
umask 077
[[ -n "${TMUX:-}" ]] || { echo "  ! Only inside tmux"; exit 1; }
PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
SELF="$HOME/.tmux/scripts/back.sh"
CLAUDE="$HOME/.claude"
DIR="${XDG_STATE_HOME:-$HOME/.local/state}/zengarden"
NOW="$DIR/claude-now" BEFORE="$DIR/claude-before" ASK="$DIR/claude-ask"
server=${TMUX#*,} server=${server%%,*}
TAB=$'\t'

# The folders of Claude Code here, and the one that `how` of a list belongs to
homes() { local home; for home in "$CLAUDE" "$CLAUDE"-*; do [[ -d "$home/sessions" ]] && printf '%s\n' "$home"; done; }
home_of() { [[ "$1" == claude-* ]] && printf '%s' "$HOME/.$1" || printf '%s' "$CLAUDE"; }
own_program() { [[ "$1" =~ ^claude-[A-Za-z0-9_-]+$ ]]; }

mark() { printf '  \033[38;5;%sm%s\033[0m %s\n' "$1" "$2" "$3"; }
runs() { [[ "$1" =~ ^[0-9]+$ ]] && [[ "$(ps -o comm= -p "$1" 2>/dev/null)" == *"$2"* ]]; }
# A text or a number of a file of Claude Code; nothing for a text with a \\ in it
value() { sed -n -e 's/.*"'"$1"'":"\([^"\\]*\)".*/\1/p' -e 's/.*"'"$1"'":\([0-9][0-9]*\)[,}].*/\1/p' "$2" 2>/dev/null | head -1; }

# The list of a tmux that is no more becomes "before". Fails while another tmux keeps the list.
take_over() {
    local last
    [[ -r "$NOW" ]] || return 0
    read -r last < "$NOW"
    [[ "$last" == "$server" ]] && return 0
    runs "$last" tmux && return 1
    mv "$NOW" "$NOW.$$" 2>/dev/null || return 0                      # another one of us was faster
    if [[ -n "$(sed 1d "$NOW.$$")" ]]; then
        sed 1d "$NOW.$$" > "$BEFORE" && : > "$ASK"
    fi
    rm -f "$NOW.$$"
}

# Started as plain `claude`? What it was told on the way and where it sends to must both be the usual.
plain() {   # pid, its command line
    local usual='^(node )?([^ ]*/)?claude( (-c|--continue|--fork-session|--dangerously-skip-permissions|(-r|--resume|-n|--name|--session-id|--permission-mode)( [^-][^ ]*)?))*$' env
    [[ "$2" =~ $usual ]] || return 1
    if [[ -r "/proc/$1/environ" ]]; then env=$(tr '\0' '\n' < "/proc/$1/environ" | sed -n 's/^\([A-Z_a-z0-9]*\)=.*/\1/p')
    else env=$(ps -Eww -o command= -p "$1" 2>/dev/null | tr ' ' '\n' | sed -n 's/^\([A-Z_a-z0-9]*\)=.*/\1/p'); fi
    [[ $'\n'"$env"$'\n' == *$'\n'HOME$'\n'* ]] || return 1          # cannot be seen: then it is not known to be plain
    ! grep -qE '^(ANTHROPIC_(BASE_URL|AUTH_TOKEN|MODEL)|CLAUDE_CONFIG_DIR|CLAUDE_CODE_USE_[A-Z]+)$' <<< "$env"
}

note_down() {
    local home file pid id cwd tty args panes line how
    [[ "$(tmux show-options -gqv @zen_back)" == off ]] && { rm -f "$NOW" "$BEFORE" "$ASK"; return; }
    [[ -n "$(homes)" ]] || return 0
    mkdir -p "$DIR" && take_over || return 0
    panes=$(tmux list-panes -a -F "#{pane_tty}$TAB#{window_index}$TAB#{?automatic-rename,auto,own}$TAB#{window_name}" 2>/dev/null)
    {
        echo "$server"
        homes | while IFS= read -r home; do for file in "$home"/sessions/*.json; do
            [[ -r "$file" && "$(value kind "$file")" == interactive ]] || continue
            pid=$(value pid "$file") id=$(value sessionId "$file") cwd=$(value cwd "$file")
            [[ "$pid" =~ ^[0-9]+$ && "$id" =~ ^[0-9a-f-]{36}$ && "$cwd" == /* ]] || continue
            read -r tty args <<< "$(ps -o tty=,args= -p "$pid" 2>/dev/null)"
            line=$(awk -F "$TAB" -v tty="/dev/$tty" '$1 == tty { sub(/^[^\t]*\t/, ""); print; exit }' <<< "$panes")
            [[ -n "$line" ]] || continue
            how=${home##*/.}
            if [[ "$home" == "$CLAUDE" ]]; then plain "$pid" "$args" && how=plain || how=other
            elif ! own_program "$how"; then how=other; fi
            printf '%s\n' "$id$TAB$how$TAB$cwd$TAB$line"
        done; done | sort -t "$TAB" -k4,4n
    } > "$NOW.new" && mv "$NOW.new" "$NOW"
}

ask() {
    [[ "$(tmux show-options -gqv @zen_back)" == off ]] && return
    take_over || return 0
    rm "$ASK" 2>/dev/null || return 0                                # one terminal asks, once
    local lines size=()
    lines=$(grep -c . "$BEFORE")
    size=(-w 76 -h $(( (lines < 12 ? lines : 12) + 8 )))
    tmux display-popup ${1:+-c "$1"} -E -T " Bring back " "${size[@]}" "$SELF question" 2>/dev/null ||
        tmux display-popup ${1:+-c "$1"} -E "${size[@]}" "$SELF question" 2>/dev/null
    return 0
}

question() {
    local count key='' id how cwd index auto name shown=0
    count=$(grep -c . "$BEFORE")
    printf '\n  tmux has ended. %s\n\n' "$( (( count == 1 )) && echo "One Claude session was open:" || echo "$count Claude sessions were open:")"
    while IFS="$TAB" read -r id how cwd index auto name; do
        (( ++shown > 12 )) && { echo "      and $(( count - 12 )) more"; break; }
        case "$how" in plain) how='' ;; other) how='(not plain claude)' ;; *) how="($how)" ;; esac
        printf '  \033[38;5;75m%3s\033[0m  %s  \033[38;5;244m%s\033[0m\n' "$index" "${name:0:50}" "$how"
    done < "$BEFORE"
    printf '\n  Bring them back? \033[1m(y/n)\033[0m  \033[38;5;244mNo answer in 60 s: no\033[0m '
    read -rsn1 -t 60 key
    echo
    if [[ "$key" == [yY] ]]; then open_all; else mark 244 · "Later: zen back"; sleep 1; fi
    return 0
}

open_all() {
    local id how cwd index auto name opened=0 left='' live=' ' file pid
    [[ -s "$BEFORE" ]] || { mark 244 · "No Claude sessions to bring back"; return 0; }
    command -v claude >/dev/null || { mark 214 ! "Claude Code is not installed here"; sleep 3; return 0; }
    while IFS= read -r file; do
        pid=$(value pid "$file")
        [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null && live+="$(value sessionId "$file") "
    done < <(homes | while IFS= read -r file; do printf '%s\n' "$file"/sessions/*.json; done)
    while IFS="$TAB" read -r id how cwd index auto name; do
        if [[ "$live" == *" $id "* ]]; then mark 244 · "Is open already: $name"; continue; fi
        live+="$id "
        if [[ "$how" != plain ]] && ! own_program "$how"; then mark 214 ! "Not plain claude, open it yourself: $name"; left=1
        elif [[ -z "$(find "$(home_of "$how")/projects" -maxdepth 2 -name "$id.jsonl" 2>/dev/null | head -1)" ]]; then mark 214 ! "No conversation left: $name"; left=1
        elif [[ ! -d "$cwd" ]]; then mark 214 ! "Its folder is gone: $name"; left=1
        else
            if [[ "$auto" == own ]]; then set -- -n "$name"; else set --; fi
            if tmux new-window -d "$@" -c "$cwd" "exec '$SELF' resume $id $how"; then opened=$((opened + 1))
            else mark 203 ✗ "Could not be opened: $name"; left=1; fi
        fi
    done < "$BEFORE"
    rm -f "$BEFORE"
    if (( opened == 1 )); then mark 114 ✓ "1 tab is back"; elif (( opened )); then mark 114 ✓ "$opened tabs are back"; fi
    if [[ -n "$left" ]]; then sleep 6; else sleep 1; fi
}

# In your own shell, as if typed there; it stays when Claude ends
resume() {
    [[ "${1:-}" =~ ^[0-9a-f-]{36}$ ]] || exit 1
    local shell=${SHELL:-/bin/sh} program='command claude' hint=''
    if own_program "${2:-}"; then
        program=$2
        hint="type $2 >/dev/null 2>&1 || echo 'No $2 here. This session: CLAUDE_CONFIG_DIR=~/.$2 claude --resume $1'; "
    fi
    exec "$shell" -ic "$hint$program --resume $1; exec '$shell'"
}

case "${1:-}" in
    note)     note_down ;;
    ask)      ask "${2:-}" ;;
    question) question ;;
    open)     open_all ;;
    resume)   resume "${2:-}" "${3:-}" ;;
    *)        sed -n '2,/^$/s/^# \{0,1\}//p' "$0" ;;
esac
