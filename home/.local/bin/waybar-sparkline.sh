#!/bin/bash
# Live sparkline widget for waybar: cpu | memory | temp
# Usage: waybar-sparkline.sh <cpu|memory|temp>
set -u

metric="${1:-cpu}"
cache_dir="$HOME/.cache/waybar"
mkdir -p "$cache_dir"
hist_file="$cache_dir/${metric}.hist"
hist_len=10

blocks=(▁ ▂ ▃ ▄ ▅ ▆ ▇ █)

icon_cpu=$''
icon_mem=$''
icon_temp=$''

sparkline() {
    # $1 = space-separated history, $2 = scale min, $3 = scale max
    local hist=($1) min=$2 max=$3
    local out="" v level range
    range=$(awk -v a="$max" -v b="$min" 'BEGIN{print a-b}')
    for v in "${hist[@]}"; do
        level=$(awk -v v="$v" -v min="$min" -v range="$range" 'BEGIN{
            if (range <= 0) { print 0; exit }
            l = (v - min) / range * 7
            if (l < 0) l = 0
            if (l > 7) l = 7
            printf "%d", l + 0.5
        }')
        out+="${blocks[$level]}"
    done
    printf '%s' "$out"
}

push_history() {
    # $1 = new value, prints updated (trimmed) history
    local new="$1" prev=""
    [ -f "$hist_file" ] && prev=$(cat "$hist_file")
    local updated="$prev $new"
    updated=$(echo "$updated" | awk -v n="$hist_len" '{
        c=NF-n; if (c<0) c=0
        for (i=c+1;i<=NF;i++) printf "%s ", $i
    }')
    echo "$updated" > "$hist_file"
    printf '%s' "$updated"
}

class_for() {
    # $1 = value, $2 warn threshold, $3 crit threshold
    local v=${1%.*} warn=$2 crit=$3
    if [ "$v" -ge "$crit" ]; then echo critical
    elif [ "$v" -ge "$warn" ]; then echo warning
    else echo normal
    fi
}

case "$metric" in
cpu)
    state_file="$cache_dir/cpu.state"

    declare -A idle_now=() total_now=() idle_prev=() total_prev=()
    while read -r label u n s i io irq sirq steal _; do
        [[ $label == cpu* ]] || continue
        idle_now[$label]=$((i + io))
        total_now[$label]=$((u + n + s + i + io + irq + sirq + steal))
    done < <(grep '^cpu' /proc/stat)

    if [ -f "$state_file" ]; then
        while read -r label pidle ptotal; do
            idle_prev[$label]=$pidle
            total_prev[$label]=$ptotal
        done < "$state_file"
    fi

    : > "$state_file"
    for label in "${!idle_now[@]}"; do
        echo "$label ${idle_now[$label]} ${total_now[$label]}" >> "$state_file"
    done

    pct() {
        local label=$1 di=0 dt=0
        if [ -n "${idle_prev[$label]+x}" ]; then
            di=$((idle_now[$label] - idle_prev[$label]))
            dt=$((total_now[$label] - total_prev[$label]))
        fi
        if [ "$dt" -le 0 ]; then
            echo "0.0"
        else
            awk -v dt="$dt" -v di="$di" 'BEGIN{printf "%.1f", (dt-di)/dt*100}'
        fi
    }

    usage=$(pct cpu)
    hist=$(push_history "$usage")
    spark=$(sparkline "$hist" 0 100)
    class=$(class_for "$usage" 75 90)

    ncores=$(grep -c '^cpu[0-9]' /proc/stat)
    half=$(( (ncores + 1) / 2 ))
    tooltip="CPU usage: ${usage}%\n"
    for ((core=0; core<half; core++)); do
        line=$(printf "Core %2d: %5s%%" "$core" "$(pct "cpu$core")")
        right=$((core + half))
        if [ "$right" -lt "$ncores" ]; then
            line+=$(printf "   Core %2d: %5s%%" "$right" "$(pct "cpu$right")")
        fi
        tooltip+="${line}\n"
    done
    tooltip="${tooltip%\\n}"

    printf '{"text":"%s %s %s%%","tooltip":"%s","class":"%s"}\n' "$icon_cpu" "$spark" "$usage" "$tooltip" "$class"
    ;;
memory)
    total_kb=$(awk '/^MemTotal:/{print $2}' /proc/meminfo)
    avail_kb=$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)
    usage=$(awk -v t="$total_kb" -v a="$avail_kb" 'BEGIN{printf "%.1f", (t-a)/t*100}')
    hist=$(push_history "$usage")
    spark=$(sparkline "$hist" 0 100)
    class=$(class_for "$usage" 75 90)
    used_gib=$(awk -v t="$total_kb" -v a="$avail_kb" 'BEGIN{printf "%.1f", (t-a)/1048576}')
    total_gib=$(awk -v t="$total_kb" 'BEGIN{printf "%.1f", t/1048576}')
    printf '{"text":"%s %s %s%%","tooltip":"RAM: %sGiB / %sGiB (%s%%)","class":"%s"}\n' "$icon_mem" "$spark" "$usage" "$used_gib" "$total_gib" "$usage" "$class"
    ;;
temp)
    temp=$(sensors 2>/dev/null | awk '/^Tctl:/ {gsub(/[+°C]/,"",$2); print $2; exit}')
    if [ -z "$temp" ]; then
        printf '{"text":"%s N/A","tooltip":"sensors: Tctl not found","class":"unknown"}\n' "$icon_temp"
        exit 0
    fi
    hist=$(push_history "$temp")
    spark=$(sparkline "$hist" 30 95)
    class=$(class_for "$temp" 75 90)
    printf '{"text":"%s %s %s°C","tooltip":"CPU temp (Tctl): %s°C","class":"%s"}\n' "$icon_temp" "$spark" "$temp" "$temp" "$class"
    ;;
esac
