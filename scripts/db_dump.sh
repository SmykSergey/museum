#!/usr/bin/env bash
# Резервная копия базы музея.
#
#   ./scripts/db_dump.sh              # дамп в backups/museum-ГГГГММДД-ЧЧММ.sql.gz
#   ./scripts/db_dump.sh --keep 10    # оставить только 10 последних дампов
#
# Дамп проверяется на целостность (gzip -t). Фото в него не входят —
# они лежат в backend/media/ и переносятся отдельно.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONTAINER="${CONTAINER:-museum-postgres}"
DB_USER="${DB_USER:-museum}"
DB_NAME="${DB_NAME:-museum}"
KEEP=20

if [[ "${1:-}" == "--keep" ]]; then
    KEEP="${2:?укажите количество дампов}"
fi

mkdir -p "$ROOT/backups"
STAMP="$(date +%Y%m%d-%H%M)"
TARGET="$ROOT/backups/museum-$STAMP.sql.gz"

if ! docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
    echo "Контейнер $CONTAINER не запущен. Запустите: docker start $CONTAINER"
    exit 1
fi

echo "Снимаю дамп базы $DB_NAME из контейнера $CONTAINER..."
docker exec "$CONTAINER" pg_dump -U "$DB_USER" -d "$DB_NAME" --no-owner --no-privileges \
    | gzip > "$TARGET"

if ! gzip -t "$TARGET" 2>/dev/null; then
    echo "ОШИБКА: архив повреждён, удаляю"
    rm -f "$TARGET"
    exit 1
fi

SIZE=$(du -h "$TARGET" | cut -f1)
echo "Готово: $TARGET ($SIZE)"

# ротация: оставляем только последние KEEP дампов
COUNT=$(ls -1 "$ROOT/backups"/museum-*.sql.gz 2>/dev/null | wc -l)
if [ "$COUNT" -gt "$KEEP" ]; then
    ls -1t "$ROOT/backups"/museum-*.sql.gz | tail -n "+$((KEEP + 1))" | while read -r old; do
        rm -f "$old"
        echo "Удалён старый дамп: $(basename "$old")"
    done
fi

cat <<EOF

Восстановить:
  zcat "$TARGET" | docker exec -i $CONTAINER psql -U $DB_USER -d $DB_NAME
EOF
