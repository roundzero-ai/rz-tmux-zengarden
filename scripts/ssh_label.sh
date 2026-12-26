#!/usr/bin/env bash
# ssh_label.sh — where the ssh in a pane goes, as typed (user@host, or an alias)
# Usage: ssh_label.sh <pane_pid>
# Called from automatic-rename-format only when pane_current_command == ssh

target=$(ps -axo ppid=,args= 2>/dev/null | awk -v parent="${1:-0}" '
    $1 == parent && $2 ~ /(^|\/)ssh$/ {
        # The first word that is neither an option nor the value of one
        for (i = 3; i <= NF; i++) {
            if ($i ~ /^-[46AaCfGgKkMNnqsTtVvXxYy]*[BbcDEeFIiJLlmOoPpQRSWw]$/) { i++; continue }
            if ($i ~ /^-/) continue
            print $i
            exit
        }
    }')
printf '%s' "${target:-ssh}"
