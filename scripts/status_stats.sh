#!/usr/bin/env bash
# status_stats.sh — CPU, memory and GPU for status line 1
#
#   shared memory (Apple Silicon, Jetson, GB10):  CPU · UMA · GPU
#   own graphics memory (discrete NVIDIA):        CPU · RAM · GPU · VRAM
#   no GPU found (Raspberry Pi):                  CPU · RAM
#
# Runs every status-interval on every machine, so it starts as few programs as
# it can: on Linux all but the NVIDIA numbers come straight from /proc and /sys.

set -u

DIR="${TMPDIR:-/tmp}/tmux-zengarden-${UID:-$(id -u)}"
CACHE="$DIR/status-stats-v4.cache"
TTL=4
mkdir -p "$DIR"

now=$(date +%s)
last=0 ticks_total=0 ticks_idle=0 line=''
[[ -r "$CACHE" ]] && { read -r last ticks_total ticks_idle; IFS= read -r line; } < "$CACHE"
if [[ "$last" =~ ^[0-9]+$ ]] && (( now - last < TTL && now >= last )); then
    printf '%s' "$line"
    exit 0
fi

number() { [[ "${1:-}" =~ ^[0-9]+$ ]]; }

colour() {
    if   (( $1 >= 80 )); then printf 'colour203'
    elif (( $1 >= 50 )); then printf 'colour214'
    else                      printf 'colour114'; fi
}

size() {
    if   (( $1 >= 10240 )); then printf '%dG' $(( ($1 + 512) / 1024 ))
    elif (( $1 >= 1024 ));  then printf '%d.%dG' $(( $1 / 1024 )) $(( $1 % 1024 * 10 / 1024 ))
    else                         printf '%dM' "$1"; fi
}

out=''
add_percent() {   # label percent
    number "$2" || return 0
    out+="${out:+ #[fg=colour238]│ }#[fg=$(colour "$2")]$1 $(printf '%3d' "$2")%#[default]"
}
add_memory() {    # label used total (MB)
    number "$2" && number "$3" && (( $3 > 0 )) || return 0
    local percent=$(( $2 * 100 / $3 ))
    out+="${out:+ #[fg=colour238]│ }#[fg=$(colour "$percent")]$1 $(size "$2")/$(size "$3") ${percent}%#[default]"
}

cpu='' used='' total='' gpu='' vram_used='' vram_total='' memory=RAM
total_now=0 idle_now=0

if [[ "$(uname)" == Darwin ]]; then
    # Second line of iostat = the last second; the first one is since boot
    cpu=$(iostat -n 0 -c 2 -w 1 2>/dev/null | awk 'END { if ($3 ~ /^[0-9]+$/) print 100 - $3 }')
    total=$(( $(sysctl -n hw.memsize 2>/dev/null || echo 0) / 1048576 ))
    used=$(vm_stat 2>/dev/null | awk -v total="$total" '
        /page size of/ { for (i = 1; i <= NF; i++) if ($i ~ /^[0-9]+$/) page = $i }
        /^Pages (free|speculative|inactive)/ { free += $NF }
        END { used = total - free * page / 1048576; printf "%d", (used > 0 ? used : 0) }')
    gpu=$(ioreg -r -d 1 -c IOAccelerator 2>/dev/null | sed -n 's/.*"Device Utilization %"=\([0-9]*\).*/\1/p' | head -1)
    [[ "$(uname -m)" == arm64 ]] && memory=UMA
else
    # Share of busy time since the last look
    read -r _ user nice system idle iowait irq softirq steal _ < /proc/stat
    idle_now=$(( idle + iowait ))
    total_now=$(( user + nice + system + idle_now + irq + softirq + steal ))
    if number "$ticks_total" && number "$ticks_idle" && (( ticks_total > 0 && total_now > ticks_total )); then
        cpu=$(( 100 - (idle_now - ticks_idle) * 100 / (total_now - ticks_total) ))
        (( cpu < 0 )) && cpu=0
        (( cpu > 100 )) && cpu=100
    fi
    while read -r key value _; do
        case "$key" in
            MemTotal:)     total=$(( value / 1024 )) ;;
            MemAvailable:) used=$(( total - value / 1024 )); break ;;
        esac
    done < /proc/meminfo

    for load in /sys/devices/platform/gpu.0/load /sys/class/devfreq/*.gpu/device/load; do
        [[ -r "$load" ]] || continue          # Jetson: tenths of a percent
        read -r gpu < "$load" 2>/dev/null && number "$gpu" && gpu=$(( gpu / 10 ))
        memory=UMA
        break
    done
    if [[ "$memory" == RAM ]] && command -v nvidia-smi >/dev/null 2>&1; then
        IFS=, read -r name gpu vram_used vram_total <<< "$(nvidia-smi --query-gpu=name,utilization.gpu,memory.used,memory.total \
            --format=csv,noheader,nounits 2>/dev/null | head -1)"
        gpu=${gpu// /} vram_used=${vram_used// /} vram_total=${vram_total// /}
        # Shared memory has no graphics memory of its own to report
        [[ "$name" =~ GB10|Spark ]] && memory=UMA vram_used='' vram_total=''
    fi
fi

add_percent CPU "$cpu"
add_memory "$memory" "$used" "$total"
add_percent GPU "$gpu"
add_memory VRAM "$vram_used" "$vram_total"

printf '%s %s %s\n%s\n' "$now" "$total_now" "$idle_now" "$out" > "$CACHE.$$" && mv "$CACHE.$$" "$CACHE"
printf '%s' "$out"
