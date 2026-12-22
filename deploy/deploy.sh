#!/usr/bin/env bash
# Обновление кода на VPS и перезапуск сервиса.
# Запускать от root: sudo /opt/museum/deploy/deploy.sh
set -euo pipefail

APP_DIR="/opt/museum"
ENV_FILE="/etc/museum/museum.env"
BRANCH="${DEPLOY_BRANCH:-dev}"

if [ "$(id -u)" -ne 0 ]; then
    echo "Запустите от root: sudo $0" >&2
    exit 1
fi

if [ "$(runuser -u museum -- git -C "$APP_DIR" rev-parse --abbrev-ref HEAD)" != "$BRANCH" ]; then
    echo "Ожидается ветка $BRANCH" >&2
    exit 1
fi

if [ -n "$(runuser -u museum -- git -C "$APP_DIR" status --porcelain)" ]; then
    echo "Рабочее дерево не чистое; обновление остановлено." >&2
    exit 1
fi

runuser -u museum -- git -C "$APP_DIR" pull --ff-only origin "$BRANCH"
runuser -u museum -- "$APP_DIR/venv/bin/pip" install -q -r "$APP_DIR/backend/requirements.txt"
runuser -u museum -- bash -c "
    set -a
    . '$ENV_FILE'
    set +a
    cd '$APP_DIR/backend'
    '$APP_DIR/venv/bin/python' manage.py migrate --noinput
    '$APP_DIR/venv/bin/python' manage.py collectstatic --noinput
"

SITE_HOST="$(grep -E '^ALLOWED_HOSTS=' "$ENV_FILE" | cut -d= -f2- | cut -d, -f1)"
if [ -z "$SITE_HOST" ]; then
    echo "ALLOWED_HOSTS не задан в $ENV_FILE" >&2
    exit 1
fi

systemctl restart museum
for _ in $(seq 1 20); do
    if curl -fsSk --max-time 5 -H "Host: $SITE_HOST" https://127.0.0.1/api/v1/ping/ >/dev/null 2>&1; then
        echo "Deploy OK: $SITE_HOST"
        exit 0
    fi
    sleep 1
done
echo "Healthcheck failed for $SITE_HOST" >&2
exit 1
