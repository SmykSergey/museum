#!/usr/bin/env bash
# Запуск сайта музея для разработки.
#
#   ./scripts/start_dev.sh          # поднять базу и сервер
#   ./scripts/start_dev.sh --stop   # остановить сервер (Ctrl+C тоже работает)
#
# Скрипт сам проверяет, что контейнер с PostgreSQL запущен (после перезагрузки
# компьютера Docker его не поднимает), и стартует Django на порту 8010.
# Порт 8000 не используется: на этой машине его занимает другой проект.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${PORT:-8010}"
CONTAINER="museum-postgres"
DB_PORT="${POSTGRES_PORT:-5440}"

step() { printf '\n\033[1m%s\033[0m\n' "$1"; }

if [[ "${1:-}" == "--stop" ]]; then
    step "Останавливаю сервер на порту $PORT"
    pkill -f "manage.py runserver 127.0.0.1:$PORT" && echo "остановлен" || echo "сервер не запущен"
    exit 0
fi

step "1/3 База данных"
if docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
    echo "контейнер $CONTAINER уже работает"
else
    if docker ps -a --format '{{.Names}}' | grep -qx "$CONTAINER"; then
        docker start "$CONTAINER" >/dev/null
        echo "контейнер $CONTAINER запущен"
    else
        echo "контейнера нет — создаю"
        docker run -d --name "$CONTAINER" \
            -e POSTGRES_USER=museum \
            -e POSTGRES_PASSWORD=museum_dev_pass \
            -e POSTGRES_DB=museum \
            -p "$DB_PORT:5432" \
            -v museum_pg_data:/var/lib/postgresql/data \
            postgres:16 >/dev/null
        echo "контейнер создан на порту $DB_PORT"
    fi
fi

echo -n "жду готовности PostgreSQL..."
for _ in $(seq 1 30); do
    if docker exec "$CONTAINER" pg_isready -U museum >/dev/null 2>&1; then
        echo " готово"
        break
    fi
    echo -n "."
    sleep 1
done

step "2/3 Проверка соединения из Django"
cd "$ROOT/backend"
# shellcheck disable=SC1091
source venv/bin/activate
python - <<'PY'
import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()
from django.db import connection
connection.ensure_connection()
from apps.heroes.models import Hero
print('OK: база на порту %s, героев в базе: %s'
      % (connection.settings_dict['PORT'], Hero.objects.count()))
PY

step "3/3 Сервер"
echo "Сайт:   http://127.0.0.1:$PORT/"
echo "Герои:  http://127.0.0.1:$PORT/geroi/"
echo "Админка: http://127.0.0.1:$PORT/admin/"
echo "API:    http://127.0.0.1:$PORT/api/v1/ping/"
echo
echo "Остановить: Ctrl+C"
echo
python manage.py runserver "127.0.0.1:$PORT"
