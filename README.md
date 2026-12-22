# Сайт музею

Сайт Одеського історико-краєзнавчого музею: Django + PostgreSQL + Docker,
українська та англійська мови.

**Стан:** у розробці. Працюють усі основні розділи сайту, API для кіоска
та збирання офлайн-бандла для сенсорного столу. 244 тести проходять.

> **Повна документація — у файлі [`ДОКУМЕНТАЦІЯ.md`](ДОКУМЕНТАЦІЯ.md).**
> Там описано, як створити проєкт з нуля, структура, налаштування,
> наповнення, API, тести, резервні копії та типові проблеми.

## Швидкий старт

```bash
# 1. База даних у Docker (один раз)
docker run -d --name museum-postgres \
  -e POSTGRES_USER=museum -e POSTGRES_PASSWORD=museum_dev_pass \
  -e POSTGRES_DB=museum -p 5440:5432 \
  -v museum_pg_data:/var/lib/postgresql/data postgres:16

# 2. Віртуальне середовище та залежності (один раз)
cd backend && python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # заповніть SECRET_KEY і POSTGRES_PORT

# 3. Міграції та дані (один раз)
python manage.py migrate
python manage.py seed_demo

# 4. Запуск
python manage.py runserver 8010
```

Або однією командою, якщо все вже налаштовано:

```bash
./scripts/start_dev.sh
```

Сайт: http://127.0.0.1:8010/ · Адмінка: http://127.0.0.1:8010/admin/

## Розгортання на VPS

Підготовлено native-конфігурацію для Ubuntu 24.04:

- Nginx віддає статику та media і проксує запити до Gunicorn;
- Gunicorn працює під systemd-сервісом `museum`;
- PostgreSQL 16 встановлюється пакетом;
- змінні оточення лежать у `/etc/museum/museum.env`;
- оновлення — `sudo /opt/museum/deploy/deploy.sh`.

Тестовий стенд розгорнуто на VPS `185.168.131.218` (self-signed TLS). Для
публічного запуску потрібні домен, DNS і Let's Encrypt.

Покрокова інструкція, TLS, healthcheck, backup і rollback:
[`deploy/README.md`](deploy/README.md).

## Технології

- Python 3.12+ (локально 3.14, на VPS 3.12), Django 6.1
- PostgreSQL 16 (Docker локально / пакет Ubuntu на VPS)
- Gunicorn + Nginx + systemd на VPS
- django-modeltranslation (переклад моделей)
- django-ckeditor-5 (текст із форматуванням)
- Pillow (мініатюри), python-dotenv (конфігурація)

## Що вже працює

| Розділ | Адреса |
|---|---|
| Головна | `/` |
| Про музей, історія музею | `/about/`, `/about/history/` |
| Партнери | `/about/partners/` |
| Енергоменеджмент | `/about/energy/` |
| Відвідувачам | `/visitors/` |
| Новини | `/news/`, `/news/<slug>/` |
| Події (усі опубліковані) та архів | `/events/`, `/events/<slug>/`, `/events/archive/` |
| Локації | `/locations/`, `/locations/<slug>/` |
| Герої: портал періодів | `/geroi/` |
| Герої: вибір періоду | `/geroi/2022/`, `/geroi/2014/` |
| Герої: список періоду | `/geroi/2022/list/`, `/geroi/2014/list/` |
| Картка героя | `/geroi/<slug>/` |
| Експонати | `/exhibits/<slug>/` |
| Бібліотека | `/library/` |
| Випуск «Вісника» | `/library/<номер>/` |
| Стаття «Вісника» | `/library/<номер>/articles/<id>/` |
| Державні закупівлі | `/procurement/` |
| API для кіоска | `/api/v1/ping/` |

На сторінці періоду героїв — пошук за алфавітом, роди військ і інтерактивна
карта районів Одещини. Вибір літери, роду військ або району на карті
відкриває окрему сторінку з відсортованим списком героїв.

У базі: **500 героїв**, **1003 фото**, **6 родів військ**. Після імпорту
старого сайту в локальній базі також 793 опубліковані новини (6097 фото),
383 статті «Вісника» і 606 документів держзакупівель.

## Команди

```bash
python manage.py seed_demo         # демонстраційні дані
python manage.py import_heroes     # імпорт 500 героїв з архіву
python manage.py import_old_site   # імпорт архіву старого сайту (потрібен снімок)
python manage.py make_thumbs       # мініатюри для фото
python manage.py build_kiosk --zip # зібрати бандл для кіоска
python manage.py test              # тести
```

```bash
./scripts/db_dump.sh               # резервна копія бази
./scripts/kiosk_sync.py --api URL  # оновлення кіоска на столі
```

## Що не зберігається в git

`media/` (фото и документы, ~1,6 ГБ), `backups/` (дампи бази), `museum_page/` (макеты
та архів фото), `dist/` (збірка кіоска), `.env` (секрети).

Тому після клонування фото треба перенести окремо. Дані та медіа,
імпортовані зі старого сайту, теж не потрапляють у git: на іншому сервері
виконайте `python manage.py import_old_site --download-missing` (потрібен
снімок `museum_page/history.odessa.ua/`).

## Документація

- [`ДОКУМЕНТАЦІЯ.md`](ДОКУМЕНТАЦІЯ.md) — повний посібник
- [`docs/kiosk-guide.md`](docs/kiosk-guide.md) — оновлення даних і кіоска
- [`docs/figma-prompts.md`](docs/figma-prompts.md) — промти для дизайну
- [`to-do.md`](to-do.md) — план робіт
