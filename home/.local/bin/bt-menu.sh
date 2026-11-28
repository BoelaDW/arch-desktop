#!/usr/bin/env bash
# Minimal keyboard-driven bluetooth menu: rofi dmenu wrapping bluetoothctl.
set -euo pipefail

menu() { rofi -dmenu -i -p "bluetooth" "$@"; }

bluetoothctl power on >/dev/null

main_menu() {
    printf '%s\n' "Scan for devices" "Connect" "Disconnect" "Pair" "Remove device" "Toggle power"
}

action=$(main_menu | menu)

case "$action" in
    "Scan for devices")
        notify-send "Bluetooth" "Scanning for 8 seconds..." 2>/dev/null || true
        timeout 8 bluetoothctl scan on || true
        ;;
    "Connect")
        dev=$(bluetoothctl devices | menu -p "connect to")
        mac=$(awk '{print $2}' <<<"$dev")
        [ -n "$mac" ] && bluetoothctl connect "$mac"
        ;;
    "Disconnect")
        dev=$(bluetoothctl devices Connected | menu -p "disconnect")
        mac=$(awk '{print $2}' <<<"$dev")
        [ -n "$mac" ] && bluetoothctl disconnect "$mac"
        ;;
    "Pair")
        dev=$(bluetoothctl devices | menu -p "pair with")
        mac=$(awk '{print $2}' <<<"$dev")
        [ -n "$mac" ] && bluetoothctl pair "$mac" && bluetoothctl trust "$mac"
        ;;
    "Remove device")
        dev=$(bluetoothctl devices | menu -p "remove")
        mac=$(awk '{print $2}' <<<"$dev")
        [ -n "$mac" ] && bluetoothctl remove "$mac"
        ;;
    "Toggle power")
        state=$(bluetoothctl show | awk '/Powered:/{print $2}')
        if [ "$state" = "yes" ]; then bluetoothctl power off; else bluetoothctl power on; fi
        ;;
esac
