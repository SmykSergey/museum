# CHANGELOG_AI.md — история изменений проекта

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
