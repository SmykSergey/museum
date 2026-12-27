# CHANGELOG_AI.md — история изменений проекта

## 2026-12-28 — UI: убран счётчик героев на портале `/geroi/`

**Задача:** не показывать на `/geroi/`, сколько героев есть в каждом периоде.

**Выполнено:**

- Из `hero_portal.html` удалён блок `.memorial-card-count` с количеством
  героев и сообщением для пустого периода. Карточки периодов, годы, подписи
  и ссылки сохранены.
- Удалено неиспользуемое правило `.memorial-card-count` из `pages.css`.
- Добавлен тест `test_portal_does_not_show_hero_counts`: проверяет отсутствие
  счётчика и пустого сообщения при пустом периоде.
- Обновлено описание `/geroi/` в `PROJECT_CONTEXT.md`.
- Изменение развёрнуто на VPS (`8f21b1c..3d1e111`). Вместе с ним на VPS
  впервые попал уже готовый коммит `7b9b153` (автообновление стола).
- Проверено на живом сайте: `/geroi/` — 200, блок счётчика и CSS-правило
  отсутствуют, карточки `2014–2021` / `2022–...` и ссылки на месте;
  `/geroi/2022/list/` по-прежнему содержит 600 героев; `/api/v1/ping/` —
  600 героев, 1189 фото.

**Изменённые файлы:** `backend/apps/heroes/templates/heroes/hero_portal.html`,
`backend/apps/heroes/tests.py`, `backend/static/css/pages.css`,
`PROJECT_CONTEXT.md`, `NEXT_STEP.md`, `CHANGELOG_AI.md`.

**Проверка:** локально `manage.py check` — OK;
`makemigrations --check --dry-run` — изменений нет; `manage.py test` — 265, OK.
На VPS `deploy/deploy.sh` — Deploy OK, healthcheck `/api/v1/ping/` прошёл.
Полный `manage.py test` на VPS не запустился: у пользователя БД `museum` нет
права `CREATEDB` (`permission denied to create database`); локальный прогон
на том же коде — 265, OK.

**Git:** ветка `dev`. Коммит `3d1e111`. Push в `origin/dev` выполнен:
`440f708..3d1e111 dev -> dev`.

**Осталось:**

- код автообновления стола на VPS уже есть, но сборка киоска и systemd-таймеры
  не настроены; `/api/v1/kiosk/manifest/` отвечает `404 kiosk_not_built`;
- на VPS не запускается полный набор тестов из-за отсутствия права `CREATEDB`
  у пользователя БД;
- `apps/heroes/data/heroes-data.json` содержит прежние 500 записей;
- дубль Луковця и прочие замечания из записи DATA от 2026-12-27 остаются.

## 2026-12-27 — DATA: 100 новых героев перенесены на тестовый VPS

**Задача:** проверить изменения в `dev` и добавить новых героев на сайт.

**Выполнено:**

- Сверка локальной БД и VPS: на VPS было 500 героев (набор совпадает с
  `apps/heroes/data/heroes-data.json`), в локальной БД — 600. Отсутствуют
  100 героев и 186 фото. Новые записи взяты из
  `new_final_18_12_2026/heroes.json` (без служебной записи Додона с id-ПІБ).
- Перед изменением сделан дамп БД VPS:
  `/opt/museum/backups/museum_before_heroes100_20261227_235257.dump`.
- На VPS перенесены 186 оригиналов фото (35 603 073 байта); SHA-256 всех
  файлов сверены. У всех 186 фото есть миниатюры.
- Выполнен `import_heroes` для 100 записей (`--skip-photos`): создано 100 героев,
  186 фото. Для Ніколаєнка Андрія Івановича перенесена исправленная дата
  `01.03.2025` (как в локальной базе).
- Итог VPS: 600 героев (все опубликованы), 1189 фото, 6 родов войск;
  media — 15 576 файлов, как локально.
- Дайджест старых 500 записей до импорта совпадал с локальным, после импорта
  не изменился: `9ef944d4a2cbeaf6cdf019a71523aacf6fd0eb92d85b452f7e3d1704e3ce8a57`
  (500 героев, 1003 фото).
- Все 100 страниц новых героев отвечают 200; `/geroi/` показывает 600 героев;
  `/api/v1/ping/` — 600 героев и 1189 фото; `/api/v1/heroes/?q=Макану` находит
  нового героя; фото и миниатюры отдаются с 200.
- После импорта сделан дамп:
  `/opt/museum/backups/museum_after_heroes100_20261227_235424.dump`.
- `manage.py check` — OK; `makemigrations --check --dry-run` — изменений нет.

**Изменённые файлы:** `CHANGELOG_AI.md`, `README.md`, `ДОКУМЕНТАЦІЯ.md`,
`PROJECT_CONTEXT.md`, `NEXT_STEP.md`; данные — в БД и media VPS (вне git).

**Проверка:** сверка наборов героев, SHA-256 фото, дайджест старых 500 записей,
HTTP-проверка 100 карточек, `/api/v1/ping/`, `manage.py check`,
`makemigrations --check --dry-run`. Полный `manage.py test` не запускался:
код не менялся.

**Git:** ветка `dev`. Коммит `78f77bf`. Push в `origin/dev` выполнен:
`7b9b153..78f77bf dev -> dev`.

**Осталось:**

- на VPS развёрнут код `8f21b1c`; коммит `7b9b153` (автообновление стола,
  `/api/v1/kiosk/`) не развёрнут;
- `apps/heroes/data/heroes-data.json` содержит прежние 500 записей;
- дубль Луковця и прочие замечания из записи DATA от 2026-12-27 остаются;
- архив киоска на VPS не пересобран, systemd-таймеры и установщик Raspberry Pi
  не проверялись.

## 2026-12-27 — T1.2, T1.3, T2.3 (частично): автообновление стола на Raspberry Pi

**Задача:** новые герои с сайта должны сами попадать на сенсорный стол.

**Выполнено:**

- Каркас стола перенесён в `apps/kiosk/design/`; внешний вид сохранён.
- `build_kiosk` собирает версию во временной папке, проверяет ссылки, подменяет
  готовую целиком; добавлены `--if-changed`, кэш сжатых фото, `manifest.json`.
- Уменьшенные фото для списков; кнопки родов войск строятся по данным;
  герои периода 2014 не попадают в раздел 2022.
- API: `/api/v1/kiosk/manifest/`, `/api/v1/kiosk/files/<путь>`.
- `deploy/raspberry/`: скрипт обновления, запуск Chromium, установщик, таймер.
- `deploy/systemd/museum-kiosk-build.*`: сборка на сервере по таймеру.
- `kiosk.js`: возврат на заставку через 3 минуты простоя, заставка раз в 5 минут
  перечитывает версию с диска.

**Изменённые файлы:** `backend/apps/kiosk/`, `backend/apps/api/{urls,views}.py`,
`backend/config/settings/base.py`, `deploy/raspberry/`, `deploy/systemd/`,
`deploy/README.md`, `docs/kiosk-guide.md`, документы проекта.

**Проверка:** `manage.py test` — 264, OK; `check`, `makemigrations --check` — OK.
Реальная сборка (600 героев, 2420 файлов) скачана по TLS с самоподписанным
сертификатом, в том числе после принудительного прерывания; страницы в Chrome
1280×1024 совпадают с прежним столом.

**Не проверено:** установщик, systemd-таймеры и запуск Chromium на самом
Raspberry Pi; на VPS ничего не развёрнуто.

## 2026-12-27 — DATA: 100 героев со стола добавлены в локальную базу

**Задача:** догрузить героев, которые есть на сенсорном столе
(`new_final_18_12_2026/heroes.json`, 600 записей), но отсутствуют на сайте.

**Выполнено:**

- Проверка на дубликаты по ПІБ, датам, биографии и фото: среди 100 записей
  дубликатов нет.
- Команда `import_heroes` запущена только для 100 новых записей: 100 героев,
  186 фото. В локальной базе стало 600 героев и 1189 фото.
- Исправлена опечатка в дате у Ніколаєнка Андрія Івановича
  (`01.03..2025` → `01.03.2025`); исходный файл стола не менялся.

**Изменённые файлы:** `CHANGELOG_AI.md`; код не менялся (данные — в локальной
БД и `backend/media/`, вне git).

**Проверка:** контрольная сумма прежних 500 записей и их галерей до и после
импорта совпадает; у всех 186 фото есть файл и миниатюра; страницы всех 100
героев отвечают 200; `manage.py check` — OK. Тесты не запускались: код не менялся.

**Резервная копия до импорта:** `backups/museum_before_heroes100_20261227_231203.dump`.

**Осталось:**

- на VPS данные не переносились;
- `apps/heroes/data/heroes-data.json` содержит прежние 500 записей;
- дубль: Луковець Станіслав Вікторович (`Lukovets_Stanislav_Viktorovych` и
  `Lukovets_Stanislav_Viktorovych_2`);
- у 8 новых героев не указан район; у Паука Івана Павловича нет портрета
  (только фото ордена); у Пенкова Валерія Петровича указан только год рождения;
  у Мельника Дмитра нет отчества;
- архив киоска не пересобран (T1.2, T1.3).

## 2026-12-22 — T1.1 + T2.1: native VPS deployment (Nginx + Gunicorn + PostgreSQL)

**Задача (ID `T1.1`, `T2.1`, deploy):** исправить выбор production-окружения,
подготовить воспроизводимую native-конфигурацию VPS и развернуть тестовый стенд
музейного сайта.

**Выполнено:**

- **T1.1.** `config/settings/__init__.py` импортирует `base` (который загружает
  `.env`) до чтения `DJANGO_ENV`; неизвестное значение вызывает
  `ImproperlyConfigured`. Неиспользуемая `DEBUG` удалена из `.env.example`.
- Добавлены тесты `apps.core.test_settings` (3): prod из `.env`, ошибка для
  неизвестного окружения, dev по умолчанию.
- **T2.1.** Добавлены Gunicorn 27.0.1 в `requirements.txt`,
  `deploy/gunicorn.conf.py`, `deploy/systemd/museum.service`,
  `deploy/nginx/museum.conf.example`, `deploy/museum.env.example`,
  `deploy/deploy.sh` и инструкция `deploy/README.md`.
- `deploy.sh` делает `git pull --ff-only`, `pip install`, `migrate`,
  `collectstatic`, `systemctl restart museum` и повторяет healthcheck
  `/api/v1/ping/` до готовности Gunicorn; отказывается работать при грязном
  дереве или ветке не `dev`.
- В `.gitignore` добавлены runtime-каталоги `.cache/` и `.gunicorn/`;
  control socket Gunicorn отключён.
- Тестовый VPS (Ubuntu 24.04, Python 3.12.3, PostgreSQL 16, Nginx 1.24,
  Gunicorn 27.0.1, systemd) развёрнут по IP `185.168.131.218` с self-signed
  TLS; UFW active (22/80/443).
- На VPS восстановлена база: 803 новости, 500 героев, 4 события, 37 миграций.
  Media перенесены: 15 204 файла, ~1.59 ГБ; проверены `rsync` dry-run и HTTP.
- `deploy.sh` проверен обновлением на VPS; откат кода на предыдущий коммит
  проверен и возврат на `dev` выполнен.
- Проверена резервная копия БД на VPS: `pg_dump` и `pg_restore --list`.

**Изменённые файлы:**

- `backend/config/settings/__init__.py`, `.env.example`, `requirements.txt`
- `backend/apps/core/test_settings.py` (новый)
- `deploy/README.md`, `deploy/deploy.sh`, `deploy/gunicorn.conf.py`,
  `deploy/nginx/museum.conf.example`, `deploy/systemd/museum.service`,
  `deploy/museum.env.example`
- `.gitignore`, `README.md`, `ДОКУМЕНТАЦІЯ.md`, `PROJECT_CONTEXT.md`,
  `PROJECT_AUDIT.md`, `IMPROVEMENT_PLAN.md`, `NEXT_STEP.md`

**Тестирование:**

- `python manage.py check` — OK.
- `python manage.py makemigrations --check --dry-run` — `No changes detected`.
- `python manage.py test` — **244 теста**, OK (локально Python 3.14.11 и на VPS
  Python 3.12.3).
- `DJANGO_ENV=prod … manage.py check --deploy` — без предупреждений.
- `gunicorn --check-config` — OK.
- Smoke на VPS: `/`, `/news/`, `/events/`, `/geroi/`, `/library/`,
  `/admin/login/`, `/static/css/style.css` — 200; `/api/v1/ping/` — 200 JSON;
  HTTP → HTTPS — 301; media (JPEG/PDF) — 200; secure CSRF cookie и HSTS
  присутствуют.
- `deploy.sh` — обновление и healthcheck прошли; откат и возврат на `dev`
  проверены.

**Git:** ветка `dev`. Коммиты `aa418f7` (T1.1 + native config),
`5465daf` (runtime ignores/control socket), `49d5c32` (healthcheck retry),
`2f6c522` (финальные документы). Push в `origin/dev` выполнен:
`138bde2..2f6c522`.

**Оставшиеся проблемы:**

- TLS self-signed; для публичного запуска нужны домен, DNS и Let's Encrypt.
- Включены `PermitRootLogin yes` и `PasswordAuthentication yes`; нужен
  отдельный deploy-пользователь и key-only вход.
- Нет CI/CD, автоматических backup/restore и мониторинга/алертов.
- `/api/v1/bundle/` на тестовом VPS возвращает 404: `dist/kiosk.zip` не собран.
- Изменения Nginx/systemd-конфигов из репозитория применяются вручную.

---

## 2026-12-22 — Страница «Події»: все события на одной странице

**Задача (ID `EVENTS-LIST-ALL`):** убрать кнопку «Архів» на `/events/` и
показывать на этой странице все опубликованные события.

**Выполнено:**

- `EventListView` отдаёт все опубликованные события (`Event.objects.published()`)
  в порядке от новых к старым; черновики по-прежнему скрыты.
- Из шаблона `events/event_list.html` убрана кнопка «Архів»; пустое состояние
  заменено на «Подій поки немає.».
- Маршрут `/events/archive/` и ссылки на архив в карточке события оставлены
  без изменений — вне объёма задачи.
- Тест списка обновлён: проверяет наличие будущего и прошедшего события,
  отсутствие черновика и кнопки архива.

**Изменённые файлы:**

- `backend/apps/events/views.py`
- `backend/apps/events/templates/events/event_list.html`
- `backend/apps/events/tests.py`
- `PROJECT_CONTEXT.md`, `README.md`, `CHANGELOG_AI.md`

**Тестирование:**

- `python manage.py check` — OK.
- `python manage.py makemigrations --check --dry-run` — «No changes detected».
- `python manage.py test` — **241 тест**, OK.
- Live-проверка на dev-сервере: `/events/` отдаёт 4 карточки (все
  опубликованные события), кнопка `btn-archive` на странице отсутствует.

**Git:** ветка `dev`. Коммит `36fa037`. Push в `origin/dev` выполнен:
`5d23111..36fa037 dev -> dev`.

**Оставшиеся проблемы:** страница `/events/archive/` и ссылки на неё с
детальной страницы события сохранены как отдельный фильтр прошедших событий;
если архив нужно убрать полностью, это отдельная задача.

---


## 2026-12-22 — Импорт архива старого сайта history.odessa.ua

**Задача:** перенести согласованное содержимое старого сайта `history.odessa.ua`
в текущий проект: новости 2005–2026, «Вісник» с текстами статей, держзакупівлі,
страницы «Партнери» и «Енергоменеджмент»; скрыть демо-новости и демо-закупки.

**Выполнено:**

- Добавлена идемпотентная management-команда `import_old_site`: разбор HTML
  старого сайта, копирование медиа, докачивание отсутствующих файлов
  (`--download-missing`), `--dry-run`, выбор частей (`--news`, `--library`,
  `--procurement`, `--pages`), `--source`, `--limit`.
- `library`: поле `LibraryArticle.body`; страница статьи
  `/library/<номер>/articles/<id>/` с текстом, автором, PDF и соседними статьями;
  список статей выпуска ведёт на страницу текста или на PDF; при отсутствии
  файла и текста строка не является ссылкой.
- `pages`: модели `PartnersPage`, `EnergyPage`, `EnergyDocument`; страницы
  `/about/partners/` и `/about/energy/`, админка, переводы, пункты меню.
- `procurement`: поле `date_is_exact` (для документов, у которых известен только
  год), вывод года без фиктивной даты, строки без файла больше не ссылки.
- `news`: увеличен `max_length` путей `NewsPhoto.image`/`thumb` до 500; команда
  ограничивает slug импортируемых новостей 80 символами; в карточку новости
  добавлен класс `article-body` для корректного вывода списков/ссылок.
- Локальный импорт (dev-база): **793 опубликованные новости** (743 со старого
  HTML + 50 WP, диапазон 2005-11-07 — 2026-12-12), **6097 фото**; **383 статьи**
  «Вісника» (335 с текстом, 188 с PDF), 21 выпуск, 6 полных PDF (выпуски 16–21);
  **606 документов** закупок (596 с файлами; 246 с точностью до года);
  страница «Партнери» (19 организаций), «Енергоменеджмент» (5 документов).
- Скрыты 10 демо-новостей и 24 демо-документа закупок (`is_published=False`).
- Медиа импорта: `media/news` 824 МБ, `media/library` 182 МБ,
  `media/procurement` 331 МБ, `media/energy` 7 МБ (в git не входят).

**Изменённые файлы:**

- `backend/apps/core/management/commands/import_old_site.py` (новый), `tests.py`
- `backend/apps/library/models.py`, `views.py`, `urls.py`, `admin.py`, `tests.py`,
  `templates/library/issue_detail.html`, `templates/library/article_detail.html` (новый),
  `migrations/0003_libraryarticle_body.py` (новый)
- `backend/apps/news/models.py`, `templates/news/news_detail.html`,
  `migrations/0003_alter_newsphoto_image_alter_newsphoto_thumb.py` (новый)
- `backend/apps/pages/models.py`, `views.py`, `urls.py`, `admin.py`, `translation.py`,
  `tests.py`, `templates/pages/partners.html` (новый),
  `templates/pages/energy.html` (новый),
  `migrations/0003_energydocument_energypage_partnerspage.py` (новый)
- `backend/apps/procurement/models.py`, `admin.py`, `tests.py`,
  `templates/procurement/procurement_list.html`,
  `migrations/0002_procurementdocument_date_is_exact.py` (новый)
- `backend/templates/base.html`
- `backend/static/css/pages.css`, `issue.css`, `procurement.css`, `energy.css` (новый)
- `README.md`, `PROJECT_CONTEXT.md`, `PROJECT_AUDIT.md`, `IMPROVEMENT_PLAN.md`,
  `NEXT_STEP.md`, `ДОКУМЕНТАЦІЯ.md`, `CHANGELOG_AI.md`

**Тестирование:**

- `python manage.py check` — OK.
- `python manage.py test` — **241 тест**, OK.
- `python manage.py makemigrations --check --dry-run` — «No changes detected».
- `python manage.py check --deploy` — 5 предупреждений (dev-настройки:
  HSTS, SSL redirect, secure cookies, DEBUG).
- Импорт проверен: 793 из 793 записей новостей соответствуют базе;
  `news`/`library`/`procurement` страницы отвечают 200; 9 изображений
  новостей остались недоступны (404 на старом сайте).

**Миграции:** созданы и применены к локальной dev-базе
(`library.0003`, `pages.0002–0003`, `procurement.0002`, `news.0003`,
`exhibits.0002`). Для production нужно выполнить `python manage.py migrate`
и повторить импорт с архивом старого сайта; медиа и база в git не входят.

**Git:** ветка `dev`. Коммит `ad8a815`. Push в `origin/dev` выполнен: `ce8790c..ad8a815 dev -> dev`.

**Оставшиеся проблемы:**

- 9 изображений новостей отсутствуют и на старом сайте (404).
- 3 статьи «Вісника» без текста и файла (2 страницы старого сайта 404 +
  «Наші автори» выпуска 10).
- 10 документов закупок без файла (404 на старом сайте).
- Английские переводы новых страниц/полей не заполнены.
- Старый текст «Експозиції» не переносился по согласованию.
- В шапке сайта по-прежнему нет пункта «Новини»; у архива новостей нет
  фильтра по годам.

---

## 2026-12-21 — Остальные страницы макета: «Новини», «Локації», детальные «Події» и архив

**Задача:** перенести на новый дизайн из макета оставшиеся страницы:
«Новини» (список и страница), детальную «Події», архив подій, «Локації»
(список и детальная).

**Выполнено:**

- `news`: список (`news_list.html`) и страница новости (`news_detail.html`)
  переведены на `posts.css` / `post.html`; добавлены переходы к соседним
  новостям (`prev_item`, `next_item`).
- `events`: детальная страница и архив переведены на `posts.css`; переходы
  к соседним событиям (`prev_event`, `next_event`) с учётом актуальных/архивных.
- `locations`: список и детальная переведены на `locations.css`; у `Location`
  добавлены свойства `route_url` и `map_embed_url`; контакты площадок вынесены
  в `apps/locations/contacts.py` (используются также на «Відвідувачам»).
- `apps/core/utils.py`: общий помощник `neighbors` для соседних объектов.
- Тесты обновлены и добавлены.

**Изменённые файлы:**

- `backend/apps/news/templates/news/news_list.html`, `news_detail.html`
- `backend/apps/news/views.py`, `tests.py`
- `backend/apps/events/templates/events/event_detail.html`, `event_archive.html`
- `backend/apps/events/views.py`
- `backend/apps/locations/templates/locations/location_list.html`, `location_detail.html`
- `backend/apps/locations/models.py`, `views.py`, `tests.py`, `contacts.py` (новый)
- `backend/apps/core/utils.py`
- `backend/apps/pages/views.py`
- `backend/static/css/posts.css`, `locations.css` (новый)
- `to-do.md`, `ДОКУМЕНТАЦІЯ.md`, `PROJECT_CONTEXT.md`, `CHANGELOG_AI.md`, `NEXT_STEP.md`

**Тестирование:** `python manage.py check` — OK; `makemigrations --check --dry-run`
— «No changes detected»; `python manage.py test` — 219 тестов, OK.

**Git:** ветка `dev`. Коммит `41619e5`. Push в `origin/dev` выполнен:
`886ceee..41619e5 dev -> dev`.

---

## 2026-12-20 — Перенос страниц из нового макета: «Експозиція», «Запобігання корупції», новый дизайн «Події»

**Задача:** добавить в Django-проект страницы из `museum_page/museum предварительно конечный/museum/`:
«Експозиція» (`exposition.html`), «Запобігання корупції» (`anticorruption.html`)
и новый макет списка «Події» (`events.html`).

**Выполнено:**

- `exhibits`:
  - поле `category` у `Exhibit`;
  - `ExhibitListView` (`/exhibits/`) с поиском (`?q=`), фильтром по категории
    (`?category=`) и пагинацией по 9 карточек;
  - шаблон `exhibits/exhibit_list.html`;
  - админка: категория в списке, фильтре, поиске и форме;
  - тесты на список, поиск, фильтр, пагинацию и скрытые записи.
- `pages`:
  - модели `AnticorruptionPage` (синглтон) и `AnticorruptionDocument`;
  - страница `/anticorruption/`: архив документов с фильтром по году, каналы
    обращения, уповноважена особа;
  - шаблон `pages/anticorruption.html`, админка, переводы, тесты.
- `events`: список «Події» переведён на новый макет (`posts.css`, `.posts-page`),
  при этом сохранены пагинация и ссылка на архив.
- `base.html`: пункты «Експозиція» и «Запобігання корупції» теперь ведут на
  реальные страницы; активные состояния меню обновлены.
- `about.html`: карточка «Експозиція» ведёт на `/exhibits/`.
- `includes/pagination.html`: GET-параметры сохраняются при перелистывании
  (`{% querystring %}`), чтобы фильтры экспозиции не терялись.
- Документация: `to-do.md`, `ДОКУМЕНТАЦІЯ.md`, `PROJECT_CONTEXT.md`.

**Изменённые файлы:**

- `backend/apps/exhibits/models.py`, `views.py`, `urls.py`, `admin.py`, `tests.py`
- `backend/apps/exhibits/templates/exhibits/exhibit_list.html` (новый)
- `backend/apps/exhibits/migrations/0002_exhibit_category.py` (новый)
- `backend/apps/pages/models.py`, `views.py`, `urls.py`, `admin.py`, `translation.py`, `tests.py`
- `backend/apps/pages/templates/pages/anticorruption.html` (новый)
- `backend/apps/pages/templates/pages/about.html`
- `backend/apps/pages/migrations/0002_anticorruptiondocument_anticorruptionpage.py` (новый)
- `backend/apps/events/templates/events/event_list.html`
- `backend/apps/core/management/commands/seed_demo.py` (категория демо-экспоната)
- `backend/templates/base.html`
- `backend/templates/includes/pagination.html`
- `backend/static/css/anticorruption.css`, `exposition.css`, `posts.css` (новые)
- `to-do.md`, `ДОКУМЕНТАЦІЯ.md`, `PROJECT_CONTEXT.md`
- `CHANGELOG_AI.md`, `NEXT_STEP.md` (созданы)

**Тестирование:**

- `python manage.py check` — OK.
- `python manage.py makemigrations --check --dry-run` — «No changes detected».
- `python manage.py test` — 215 тестов, OK.
- `python manage.py check --deploy` — 5 предупреждений безопасности
  (связаны с dev-настройками и не относятся к задаче).

**Миграции:** файлы миграций созданы, к рабочей БД не применялись
(`python manage.py migrate` выполняется отдельно).

**Git:** ветка `dev`. Коммит `3e159b6` (по решению владельца включает и
незакоммиченные изменения предыдущей задачи). Push в `origin/dev` выполнен:
`41301ff..3e159b6 dev -> dev`.

**Оставшиеся проблемы:** нет поиска по документам «Запобігання корупції»
(в макете только фильтр по годам); страница «Новини» пока в старом дизайне
(в макете `news.html` — тот же новый список, что и `events.html`).
