#!/usr/bin/env bash
# Установка стола на Raspberry Pi OS. Прежнюю папку стола не меняет.
#
#   sudo ./install.sh --site https://АДРЕС_САЙТА --old-table /путь/к/папке/стола
#
#   --site       адрес сайта музея
#   --old-table  нынешняя папка стола; из неё копируется раздел 2014–2021 (old)
#   --cert       сертификат сайта, если он самоподписанный
#   --user       пользователь, под которым открывается экран (по умолчанию — вы)
set -euo pipefail

SITE="" OLD_TABLE="" CERT="" DESKTOP_USER="${SUDO_USER:-}"
while [ $# -gt 0 ]; do
    [ $# -ge 2 ] || { echo "Нет значения для $1" >&2; exit 1; }
    case "$1" in
        --site) SITE="$2" ;;
        --old-table) OLD_TABLE="$2" ;;
        --cert) CERT="$2" ;;
        --user) DESKTOP_USER="$2" ;;
        *) echo "Неизвестный параметр: $1" >&2; exit 1 ;;
    esac
    shift 2
done

fail() { echo "$1" >&2; exit 1; }
[ "$(id -u)" -eq 0 ] || fail "Запустите через sudo."
[ -n "$SITE" ] || fail "Укажите --site https://..."
[ -f "$OLD_TABLE/old/start.html" ] || fail "В --old-table не найден раздел 2014–2021 (old/start.html)."
[ -z "$CERT" ] || [ -f "$CERT" ] || fail "Не найден сертификат: $CERT"
[ -n "$DESKTOP_USER" ] && [ "$DESKTOP_USER" != root ] || fail "Укажите --user ИМЯ_ПОЛЬЗОВАТЕЛЯ."
id "$DESKTOP_USER" >/dev/null 2>&1 || fail "Нет пользователя $DESKTOP_USER."
command -v chromium >/dev/null || command -v chromium-browser >/dev/null \
    || fail "Не найден Chromium: sudo apt install chromium"

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT=/opt/museum-table
LIB=/usr/local/lib/museum-table

echo "1/5 Программа обновления"
id museum-table >/dev/null 2>&1 \
    || useradd --system --user-group --home-dir "$ROOT" --shell /usr/sbin/nologin museum-table
install -d -m 0755 "$LIB"
install -d -o museum-table -g museum-table -m 0755 "$ROOT"
install -m 0755 "$HERE/museum_table_sync.py" "$HERE/museum-table-browser.sh" "$LIB/"
cat > /usr/local/bin/museum-table <<EOF
#!/bin/sh
exec runuser -u museum-table -- python3 $LIB/museum_table_sync.py "\$@"
EOF
chmod 0755 /usr/local/bin/museum-table

echo "2/5 Настройки: /etc/museum-table.conf"
CA_LINE=""
if [ -n "$CERT" ]; then
    install -m 0644 "$CERT" /etc/museum-table.crt
    CA_LINE="ca_file = /etc/museum-table.crt"
fi
cat > /etc/museum-table.conf <<EOF
[table]
site = $SITE
dir = $ROOT
$CA_LINE
EOF
chmod 0644 /etc/museum-table.conf

echo "3/5 Раздел 2014–2021"
if [ ! -d "$ROOT/legacy/old" ]; then
    rm -rf "$ROOT/legacy.tmp"
    install -d "$ROOT/legacy.tmp"
    cp -r "$OLD_TABLE/old" "$ROOT/legacy.tmp/old"
    # возврат на заставку после простоя — как на остальных страницах
    find "$ROOT/legacy.tmp/old" -maxdepth 1 -name '*.html' -exec \
        sed -i 's#</body>#<script src="../kiosk.js"></script></body>#I' {} +
    chmod -R a+rX "$ROOT/legacy.tmp"
    chown -R museum-table:museum-table "$ROOT/legacy.tmp"
    mv "$ROOT/legacy.tmp" "$ROOT/legacy"
fi

echo "4/5 Первая загрузка с сайта (несколько минут)"
museum-table

echo "5/5 Автообновление и запуск экрана"
install -m 0644 "$HERE/museum-table-sync.service" "$HERE/museum-table-sync.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now museum-table-sync.timer

DESKTOP_HOME="$(getent passwd "$DESKTOP_USER" | cut -d: -f6)"
DESKTOP_GROUP="$(id -gn "$DESKTOP_USER")"
install -d -o "$DESKTOP_USER" -g "$DESKTOP_GROUP" "$DESKTOP_HOME/.config" "$DESKTOP_HOME/.config/autostart"
cat > "$DESKTOP_HOME/.config/autostart/museum-table.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Museum table
Exec=$LIB/museum-table-browser.sh
EOF
chown "$DESKTOP_USER:$DESKTOP_GROUP" "$DESKTOP_HOME/.config/autostart/museum-table.desktop"

echo
echo "Готово."
museum-table --status
echo
echo "Осталось отключить прежний автозапуск стола и перезагрузить Raspberry Pi."
