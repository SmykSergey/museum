# Развёртывание на VPS (native)

Схема: **Nginx → Gunicorn → PostgreSQL**. Nginx отдаёт статику и media,
Django работает за Gunicorn под systemd.

Целевая ОС — Ubuntu 24.04 LTS. Пути по умолчанию:

| Что | Путь |
|---|---|
| Код и `.git` | `/opt/museum` |
| Виртуальное окружение | `/opt/museum/venv` |
| Backend | `/opt/museum/backend` |
| Переменные окружения | `/etc/museum/museum.env` |
| systemd unit | `/etc/systemd/system/museum.service` |
| Nginx site | `/etc/nginx/sites-available/museum` |
| TLS | `/etc/museum/tls/` (self-signed) или Let's Encrypt |
| Static | `/opt/museum/backend/staticfiles/` |
| Media | `/opt/museum/backend/media/` |

## 1. Пакеты

```bash
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y \
    nginx postgresql postgresql-contrib python3-venv python3-pip rsync git ufw
```

Django 6.1.1 требует Python ≥ 3.12. На Ubuntu 24.04 используется системный
Python 3.12.3.

## 2. Пользователь и каталоги

```bash
useradd --system --user-group --home-dir /opt/museum \
    --shell /usr/sbin/nologin museum
install -d -o museum -g museum -m 0755 /opt/museum
install -d -o root -g museum -m 0750 /etc/museum
install -d -o root -g root -m 0755 /var/www/letsencrypt
runuser -u museum -- env HOME=/opt/museum git clone -b dev \
    https://github.com/SmykSergey/museum.git /opt/museum
```

## 3. Окружение и PostgreSQL

Скопируйте шаблон и заполните значения:

```bash
cp /opt/museum/deploy/museum.env.example /etc/museum/museum.env
chown root:museum /etc/museum/museum.env
chmod 0640 /etc/museum/museum.env
```

В `museum.env` обязательны `DJANGO_ENV=prod`, `SECRET_KEY`, `ALLOWED_HOSTS`,
`CSRF_TRUSTED_ORIGINS` и параметры `POSTGRES_*`. Пароль PostgreSQL и
`SECRET_KEY` сгенерируйте отдельно, например:

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
```

Создайте роль и БД с тем же паролем, который указан в `POSTGRES_PASSWORD`:

```bash
systemctl enable --now postgresql
runuser -u postgres -- psql -c "CREATE ROLE museum LOGIN PASSWORD '<пароль>';"
runuser -u postgres -- createdb -O museum museum
```

Для тестового стенда по IP в `ALLOWED_HOSTS` укажите IP и loopback
(`185.168.131.218,127.0.0.1,localhost`), а в
`CSRF_TRUSTED_ORIGINS` — `https://185.168.131.218`.

## 4. Виртуальное окружение

Код уже склонирован в разделе 2.

```bash
runuser -u museum -- python3 -m venv /opt/museum/venv
runuser -u museum -- /opt/museum/venv/bin/pip install \
    -r /opt/museum/backend/requirements.txt
```

## 5. TLS

Для теста по IP создаётся self-signed сертификат:

```bash
install -d -o root -g root -m 0700 /etc/museum/tls
openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
    -keyout /etc/museum/tls/museum.key \
    -out /etc/museum/tls/museum.crt \
    -subj '/CN=<IP>' \
    -addext 'subjectAltName=IP:<IP>'
chmod 0600 /etc/museum/tls/museum.key
```

Браузер покажет предупреждение о self-signed сертификате — для теста по IP
это ожидаемо. Для домена используйте Let's Encrypt:

```bash
apt-get install -y certbot
certbot certonly --webroot -w /var/www/letsencrypt -d museum.example.com
```

## 6. Nginx

```bash
sed \
    -e 's|__SERVER_NAME__|museum.example.com|g' \
    -e 's|__TLS_CERT__|/etc/letsencrypt/live/museum.example.com/fullchain.pem|g' \
    -e 's|__TLS_KEY__|/etc/letsencrypt/live/museum.example.com/privkey.pem|g' \
    /opt/museum/deploy/nginx/museum.conf.example > /etc/nginx/sites-available/museum
ln -sf /etc/nginx/sites-available/museum /etc/nginx/sites-enabled/museum
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl reload nginx
```

Для self-signed замените `__SERVER_NAME__` на IP, а
`__TLS_CERT__`/`__TLS_KEY__` — на пути `/etc/museum/tls/museum.crt` и
`/etc/museum/tls/museum.key`.

## 7. systemd

```bash
cp /opt/museum/deploy/systemd/museum.service /etc/systemd/system/museum.service
systemctl daemon-reload
systemctl enable museum
```

Сервис запустится после миграций и `collectstatic` в разделе 8.

Логи:

```bash
journalctl -u museum -f
```

## 8. Миграции и статика

При первом запуске и после каждого обновления:

```bash
runuser -u museum -- bash -c '
    set -a
    . /etc/museum/museum.env
    set +a
    cd /opt/museum/backend
    /opt/museum/venv/bin/python manage.py migrate --noinput
    /opt/museum/venv/bin/python manage.py collectstatic --noinput
'
systemctl restart museum
```

Проверка production-настроек:

```bash
runuser -u museum -- bash -c '
    set -a
    . /etc/museum/museum.env
    set +a
    cd /opt/museum/backend
    /opt/museum/venv/bin/python manage.py check --deploy
'
```

## 9. Обновление

```bash
sudo /opt/museum/deploy/deploy.sh
```

Скрипт делает `git pull --ff-only origin dev`, устанавливает зависимости,
выполняет `migrate` и `collectstatic`, перезапускает `museum` и проверяет
`/api/v1/ping/`, дожидаясь готовности сервиса (до 20 секунд). Если рабочее
дерево грязное или ветка не `dev`, скрипт останавливается.

## 10. Healthcheck

```bash
curl -k -H 'Host: museum.example.com' https://127.0.0.1/api/v1/ping/
```

Для теста по IP используйте `Host: 185.168.131.218`. Ожидается JSON со
`"status": "ok"`.

## 11. Бэкап и откат

Перед обновлением сохраните текущий commit и дамп:

```bash
runuser -u museum -- git -C /opt/museum rev-parse HEAD > /root/museum-release.commit
set -a; . /etc/museum/museum.env; set +a
PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h "$POSTGRES_HOST" -U "$POSTGRES_USER" \
    -d "$POSTGRES_DB" -Fc -f "/root/museum-$(date +%F-%H%M).dump"
```

Media:

```bash
tar -C /opt/museum/backend -czf "/root/museum-media-$(date +%F-%H%M).tar.gz" media
```

Откат кода — перейти на прежний commit и перезапустить сервис:

```bash
runuser -u museum -- git -C /opt/museum checkout <previous-commit>
systemctl restart museum
```

При откате схемы БД восстановите дамп. `git reset --hard` на сервере не
используйте.

После отката репозиторий будет в detached HEAD. Для возврата к обновлениям
выполните `git checkout dev` и `git pull --ff-only origin dev`.

## 12. Firewall

Внешний SSH-порт VPS может быть нестандартным, но внутри машины sshd
слушает `22`. Разрешите его до включения UFW:

```bash
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw enable
```

## 13. Перенос данных с локальной машины

На локальной машине снимите дамп (нужен запущенный Docker-контейнер
`museum-postgres`):

```bash
./scripts/db_dump.sh
scp -P <порт> backups/museum-*.sql.gz root@<host>:/root/
```

На VPS восстановите дамп в пустую базу (объекты создаются от имени
`museum`):

```bash
set -a
. /etc/museum/museum.env
set +a
LATEST="$(ls -1t /root/museum-*.sql.gz | head -n1)"
gunzip -c "$LATEST" | \
    PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" \
    -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1
```

Media переносится отдельно:

```bash
ssh -p <порт> root@<host> \
    'install -d -o museum -g museum -m 0755 /opt/museum/backend/media'
rsync -rltpz --partial -e 'ssh -p <порт>' \
    backend/media/ root@<host>:/opt/museum/backend/media/
ssh -p <порт> root@<host> \
    'chown -R museum:museum /opt/museum/backend/media'
```

После восстановления выполните `migrate` и `collectstatic` (раздел 8).

## Версия для стола

Таймер раз в 5 минут проверяет, изменились ли герои, и при необходимости
собирает новую версию в `/opt/museum/dist/kiosk/`. Стол забирает её через
`/api/v1/kiosk/`. Установка (один раз):

```bash
cp /opt/museum/deploy/systemd/museum-kiosk-build.{service,timer} /etc/systemd/system/
systemctl daemon-reload
systemctl start museum-kiosk-build.service
systemctl enable --now museum-kiosk-build.timer
curl -k https://127.0.0.1/api/v1/kiosk/manifest/ -H "Host: <адрес сайта>" | head -c 200
```

Журнал: `journalctl -u museum-kiosk-build`. Настройка самого стола —
`deploy/raspberry/README.md`.
