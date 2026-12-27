#!/usr/bin/env bash
# Открывает стол на весь экран и перезапускает браузер, если он закрылся.
set -u

PAGE="/opt/museum-table/current/index.html"
PROFILE="${XDG_CONFIG_HOME:-$HOME/.config}/museum-table-browser"
BROWSER="$(command -v chromium || command -v chromium-browser || true)"

if [ -z "$BROWSER" ]; then
    echo "Не найден Chromium: sudo apt install chromium" >&2
    exit 1
fi

while true; do
    # после отключения питания Chromium не должен предлагать восстановить вкладки
    PREFS="$PROFILE/Default/Preferences"
    if [ -f "$PREFS" ]; then
        sed -i 's/"exit_type":"[^"]*"/"exit_type":"Normal"/; s/"exited_cleanly":false/"exited_cleanly":true/' "$PREFS"
    fi
    "$BROWSER" \
        --kiosk \
        --user-data-dir="$PROFILE" \
        --password-store=basic \
        --no-first-run \
        --noerrdialogs \
        --disable-session-crashed-bubble \
        --disable-pinch \
        --overscroll-history-navigation=0 \
        --autoplay-policy=no-user-gesture-required \
        "file://$PAGE"
    sleep 3
done
