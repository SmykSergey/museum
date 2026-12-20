# CHANGELOG_AI.md — история изменений проекта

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

**Git:** коммит и push не выполнялись — в рабочем дереве есть незакоммиченные
изменения предыдущей задачи (посетители, выпуск библиотеки, 404), общие файлы
пересекаются; требуется решение по разбиению коммитов.

**Оставшиеся проблемы:** нет поиска по документам «Запобігання корупції»
(в макете только фильтр по годам); страница «Новини» пока в старом дизайне
(в макете `news.html` — тот же новый список, что и `events.html`).
