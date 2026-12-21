"""Импорт архива старого сайта history.odessa.ua.

Команда разбирает HTML-снимок старого сайта (папка museum_page/history.odessa.ua)
и переносит в базу новости, выпуски «Вісника» с PDF и текстами статей,
документы держзакупівель, а также наполняет страницы «Партнери» и
«Енергоменеджмент».

Примеры:
    python manage.py import_old_site --dry-run
    python manage.py import_old_site --download-missing
    python manage.py import_old_site --news --download-missing
    python manage.py import_old_site --library --procurement --pages
"""

from __future__ import annotations

import html as html_lib
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, time as datetime_time
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.library.models import LibraryArticle, LibraryIssue
from apps.news.models import NewsItem, NewsPhoto
from apps.pages.models import EnergyDocument, EnergyPage, PartnersPage
from apps.core.utils import transliterated_slug
from apps.procurement.models import ProcurementDocument

SITE_URL = 'https://history.odessa.ua'
IMAGE_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.gif', '.webp')

# основы названий месяцев (русские и украинские), сверху — более безопасные
# (без коротких «ма», которые встречаются в обычных словах)
MONTH_PATTERNS = (
    (re.compile(r'январ'), 1),
    (re.compile(r'феврал'), 2),
    (re.compile(r'март'), 3),
    (re.compile(r'апрел'), 4),
    (re.compile(r'ма[йя]'), 5),
    (re.compile(r'июн'), 6),
    (re.compile(r'июл'), 7),
    (re.compile(r'август'), 8),
    (re.compile(r'сентябр'), 9),
    (re.compile(r'октябр'), 10),
    (re.compile(r'ноябр'), 11),
    (re.compile(r'декабр'), 12),
    (re.compile(r'січ'), 1),
    (re.compile(r'лют'), 2),
    (re.compile(r'берез'), 3),
    (re.compile(r'квіт'), 4),
    (re.compile(r'трав'), 5),
    (re.compile(r'черв'), 6),
    (re.compile(r'лип'), 7),
    (re.compile(r'серп'), 8),
    (re.compile(r'верес'), 9),
    (re.compile(r'жовт'), 10),
    (re.compile(r'листопад'), 11),
    (re.compile(r'груд'), 12),
)


# ---------------------------------------------------------------------------
# HTML-помощники
# ---------------------------------------------------------------------------


def read_html(path: Path) -> str:
    """Читает HTML старого сайта, подбирая кодировку из meta."""
    raw = path.read_bytes()
    match = re.search(rb'charset=["\']?([\w-]+)', raw[:4000], re.I)
    encodings = []
    if match:
        encodings.append(match.group(1).decode('ascii', 'ignore'))
    encodings.extend(('utf-8', 'cp1251'))
    for encoding in encodings:
        try:
            return raw.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode('utf-8', 'replace')


def html_to_text(value: str) -> str:
    """Текст без тегов, с схлопнутыми пробелами."""
    value = re.sub(r'(?is)<(script|style|noscript)\b[^>]*>.*?</\1\s*>', ' ', value)
    value = html_lib.unescape(re.sub(r'(?s)<[^>]+>', ' ', value))
    return re.sub(r'\s+', ' ', value).strip()


def normalize_text(value: str) -> str:
    """Для сравнения заголовков: без регистра и знаков препинания."""
    return re.sub(r'[^\w]+', '', (value or '').casefold(), flags=re.UNICODE)


def looks_like_date(value: str) -> bool:
    if not value:
        return False
    lowered = value.casefold().replace('ё', 'е')
    if re.search(r'(?:19|20)\d{2}', lowered):
        return True
    return any(pattern.search(lowered) for pattern, _ in MONTH_PATTERNS)


def parse_old_date(value: str, fallback_year: int) -> date:
    """Превращает подпись даты со старого сайта в date.

    Поддерживает «7 декабря 2005 г.», «27-28 апреля 2006 г.», «февраль 2006 г.»,
    «з 02 лютого по 13 березня 2022 р.» и т.п. Для диапазонов берётся начало.
    Если год не найден или выглядит опечаткой (например, 1944 у новости 2012
    года), используется год страницы-архива.
    """
    if not value:
        return date(fallback_year, 1, 1)
    lowered = value.casefold().replace('ё', 'е')
    found = None
    for pattern, month in MONTH_PATTERNS:
        match = pattern.search(lowered)
        if match and (found is None or match.start() < found[0]):
            found = (match.start(), month)
    if found:
        position, month = found
        before = lowered[:position]
        days = re.findall(r'\d{1,2}', before)
        day = int(days[0]) if days else 1
        after = lowered[position:]
        year_match = re.search(r'(?:19|20)\d{2}', after)
        if not year_match:
            year_match = re.search(r'(?:19|20)\d{2}', lowered)
        year = int(year_match.group(0)) if year_match else fallback_year
        if not 2005 <= year <= date.today().year:
            year = fallback_year
        try:
            return date(year, month, day)
        except ValueError:
            return date(year, month, 1)
    year_match = re.search(r'(?:19|20)\d{2}', lowered)
    if year_match:
        year = int(year_match.group(0))
        if 2005 <= year <= date.today().year:
            return date(year, 1, 1)
    return date(fallback_year, 1, 1)


def extract_main_cell(html: str) -> str:
    match = re.search(
        r'<td\b[^>]*width=["\']?650["\']?[^>]*>(.*?)</td>',
        html, re.I | re.S,
    )
    if match:
        return match.group(1)
    return html


def extract_justify_div(html: str) -> str | None:
    """Содержимое <div align="justify"> с учётом вложенности div."""
    match = re.search(r'<div\b[^>]*\balign\s*=\s*["\']?justify["\']?[^>]*>', html, re.I)
    if not match:
        return None
    start = match.end()
    depth = 1
    for inner in re.finditer(r'<div\b[^>]*>|</div\s*>', html[start:], re.I):
        depth += -1 if inner.group(0).startswith('</') else 1
        if depth == 0:
            return html[start:start + inner.start()]
    return html[start:]


def extract_wp_entry(html: str) -> str | None:
    """Содержимое блока entry-content WordPress-поста."""
    match = re.search(
        r'<div\b[^>]*class="[^"]*entry-content[^"]*"[^>]*>',
        html, re.I,
    )
    if not match:
        return None
    start = match.end()
    depth = 1
    for inner in re.finditer(r'<div\b[^>]*>|</div\s*>', html[start:], re.I):
        depth += -1 if inner.group(0).startswith('</') else 1
        if depth == 0:
            return html[start:start + inner.start()]
    return html[start:]


def remove_header(content: str, words: tuple[str, ...]) -> str:
    """Удаляет шапку страницы («НОВОСТИ» / «ВІСНИК») и разделитель HR."""
    for word in words:
        match = re.search(word, content, re.I)
        if not match:
            continue
        hr = re.search(r'<hr\b[^>]*>', content[match.start():], re.I)
        if hr:
            return content[match.start() + hr.end():]
    return content


def image_sources(content: str) -> list[str]:
    result = []
    for src in re.findall(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', content, re.I):
        src = html_lib.unescape(src).strip()
        if not src or src.startswith('hall/'):
            continue
        if not src.lower().split('?', 1)[0].endswith(IMAGE_EXTENSIONS):
            continue
        if src not in result:
            result.append(src)
    return result


def remove_images(body: str) -> str:
    """Убирает картинки и обёртки, которые после этого остались пустыми."""
    body = re.sub(
        r'(?is)<figure\b[^>]*>.*?<img\b.*?</figure\s*>', '', body,
    )
    body = re.sub(r'(?is)<picture\b[^>]*>.*?</picture\s*>', '', body)
    body = re.sub(r'(?is)<img\b[^>]*>', '', body)
    body = re.sub(r'(?is)<source\b[^>]*>', '', body)
    body = re.sub(r'(?is)<a\b[^>]*>\s*(?:&nbsp;|\s)*</a>', '', body)
    return body


def sanitize_html(value: str) -> str:
    """Убирает скрипты и активные элементы, оставляет безопасную разметку."""
    value = re.sub(r'(?is)<!--.*?-->', '', value)
    value = re.sub(
        r'(?is)<(script|style|noscript)\b[^>]*>.*?</\1\s*>', '', value,
    )
    value = re.sub(
        r'(?is)<(iframe|object|embed|form|input|button|textarea|select)\b[^>]*>.*?</\1\s*>',
        '', value,
    )
    value = re.sub(
        r'(?is)<(iframe|object|embed|form|input|button|textarea|select)\b[^>]*/?>',
        '', value,
    )
    value = re.sub(r'(?i)\s+on[a-z]+\s*=\s*"[^"]*"', '', value)
    value = re.sub(r"(?i)\s+on[a-z]+\s*=\s*'[^']*'", '', value)
    value = re.sub(r'(?i)\s+style\s*=\s*"[^"]*"', '', value)
    value = re.sub(r"(?i)\s+style\s*=\s*'[^']*'", '', value)
    value = re.sub(
        r'(?i)href\s*=\s*(["\'])\s*javascript:[^"\']*\1',
        'href="#"', value,
    )
    # убираем остальные div-обёртки, сохраняя содержимое
    value = re.sub(r'(?is)</?div\b[^>]*>', '', value)
    return value


def rewrite_links(value: str, base_url: str) -> str:
    """Относительные ссылки старого сайта делает абсолютными."""

    def replace(match):
        quote = match.group(1)
        href = html_lib.unescape(match.group(2))
        lowered = href.strip().lower()
        if lowered.startswith(('javascript:',)):
            return 'href="#"'
        if href.startswith('#') or lowered.startswith(('mailto:', 'tel:', 'data:')):
            return match.group(0)
        absolute = urllib.parse.urljoin(base_url, href)
        return 'href=%s%s%s' % (
            quote, html_lib.escape(absolute, quote=True), quote,
        )

    return re.sub(r'href\s*=\s*(["\'])(.*?)\1', replace, value, flags=re.I | re.S)


def strip_presentational(value: str) -> str:
    value = re.sub(r'(?is)</?font\b[^>]*>', '', value)
    value = re.sub(r'(?is)</?(?:center|tt)\b[^>]*>', '', value)
    return value


def is_short_date_element(text: str, date_norm: str) -> bool:
    """Похоже ли содержимое элемента на подпись даты, а не на начало текста."""
    if not date_norm or not looks_like_date(text):
        return False
    norm = normalize_text(text)
    return bool(norm) and len(norm) <= len(date_norm) + 20


def strip_leading_noise(body: str, title: str = '', date_label: str = '') -> str:
    title_norm = normalize_text(title)
    date_norm = normalize_text(date_label) if looks_like_date(date_label) else ''
    void_re = re.compile(
        r'^(?:\s|<br\s*/?>|&nbsp;|<hr\b[^>]*>'
        r'|<p[^>]*>\s*(?:&nbsp;|\s)*</p>)+',
        re.I,
    )
    for _ in range(6):
        before = body
        body = void_re.sub('', body, count=1)
        match = re.match(r'<font\b[^>]*>(.*?)</font\s*>', body, re.I | re.S)
        if match:
            text = html_to_text(match.group(1))
            norm = normalize_text(text)
            if (
                is_short_date_element(text, date_norm)
                or (date_norm and norm == date_norm)
                or (title_norm and norm == title_norm)
            ):
                body = body[match.end():]
                continue
        match = re.match(
            r'<(b|strong|big|em|i|h[1-6]|p)\b[^>]*>(.*?)</\1\s*>',
            body, re.I | re.S,
        )
        if match:
            text = html_to_text(match.group(2))
            norm = normalize_text(text)
            if text and (
                is_short_date_element(text, date_norm)
                or (date_norm and norm == date_norm)
                or (title_norm and norm == title_norm)
            ):
                body = body[match.end():]
                continue
        match = re.match(
            r'^\s*(\d{1,2}\s+[А-Яа-яІіЇїЄєҐґA-Za-z]+\s+'
            r'(?:19|20)\d{2}\s*(?:р\.?|г\.?)?)',
            body, re.I,
        )
        if match and looks_like_date(match.group(1)):
            body = body[match.end():]
            continue
        if body == before:
            break
    body = re.sub(
        r'(?:\s|<br\s*/?>|&nbsp;|<p[^>]*>\s*(?:&nbsp;|\s)*</p>)+$',
        '', body, flags=re.I,
    )
    return body.strip()


def first_sentence_title(body: str) -> str:
    for match in re.finditer(
        r'<(b|strong|big|h[1-6])\b[^>]*>(.*?)</\1\s*>',
        body, re.I | re.S,
    ):
        text = html_to_text(match.group(2))
        if len(text) >= 3:
            return text
    text = html_to_text(body)
    first = re.split(r'(?<=[.!?])\s+', text, maxsplit=1)[0].strip()
    return first


def make_summary(body: str) -> str:
    text = html_to_text(body)
    if len(text) <= 280:
        return text
    cut = text[:280]
    cut = cut.rsplit(' ', 1)[0]
    return cut + '…'


def parse_news_index(html: str, fallback_year: int) -> list[dict]:
    """Разбирает страницу-архив новостей на записи (href, title, date_label)."""
    entries = []
    previous_end = 0
    for anchor in re.finditer(
        r'<a\b[^>]*href=["\'](news/news\d+u?\.htm)["\'][^>]*>',
        html, re.I,
    ):
        block = html[previous_end:anchor.start()]
        previous_end = anchor.end()
        hr_matches = list(re.finditer(r'<hr\b[^>]*>', block, re.I))
        if hr_matches:
            last_hr = hr_matches[-1]
            date_part = block[:last_hr.start()]
            title_part = block[last_hr.end():]
        else:
            date_part = block
            title_part = ''
        fonts = re.findall(r'<font\b[^>]*>(.*?)</font\s*>', date_part, re.I | re.S)
        date_label = html_to_text(fonts[-1]) if fonts else html_to_text(date_part)
        title = html_to_text(title_part)
        entries.append({
            'href': anchor.group(1),
            'title': title,
            'date_label': date_label,
            'fallback_year': fallback_year,
        })
    return entries


def parse_vestnik_entries(html: str, issue_number: int) -> list[dict]:
    """Разбирает страницу выпуска «Вісника»: название, автор, ссылка."""
    allowed = re.compile(
        r'^(?:stat\d+s?\.htm|\d+\.pdf|redak\.htm|avtori\.(?:htm|pdf))$',
        re.I,
    )
    anchors = list(re.finditer(
        r'<a\b[^>]*href=["\'](publication\d+/[^"\']+)["\'][^>]*>(.*?)</a\s*>',
        html, re.I | re.S,
    ))
    entries = []
    seen = set()
    for index, anchor in enumerate(anchors):
        href = anchor.group(1)
        base_name = href.rsplit('/', 1)[-1]
        if not allowed.match(base_name):
            continue
        if href in seen:
            continue
        seen.add(href)
        inner = anchor.group(2)
        italic = re.search(r'<i\b[^>]*>(.*?)</i\s*>', inner, re.I | re.S)
        title = html_to_text(italic.group(1) if italic else inner)
        next_start = anchors[index + 1].start() if index + 1 < len(anchors) else len(html)
        after = html[anchor.end():next_start]
        author_match = re.search(
            r'<font\b[^>]*color=["\']?#ff0000["\']?[^>]*>\s*'
            r'<small\b[^>]*>(.*?)</small\s*>\s*</font\s*>',
            after, re.I | re.S,
        )
        author = html_to_text(author_match.group(1)) if author_match else ''
        entries.append({
            'href': href,
            'title': title.strip(),
            'author': author.strip(),
            'base_name': base_name,
        })
    return entries


# ---------------------------------------------------------------------------
# Команда
# ---------------------------------------------------------------------------


class Command(BaseCommand):
    help = 'Импортирует содержимое старого сайта history.odessa.ua'

    def add_arguments(self, parser):
        parser.add_argument(
            '--source',
            default=str(settings.BASE_DIR.parent / 'museum_page' / 'history.odessa.ua'),
            help='Папка со снимком старого сайта',
        )
        parser.add_argument('--news', action='store_true', help='Импортировать новости')
        parser.add_argument('--library', action='store_true', help='Импортировать «Вісник»')
        parser.add_argument(
            '--procurement', action='store_true',
            help='Импортировать документы держзакупівель',
        )
        parser.add_argument(
            '--pages', action='store_true',
            help='Заполнить страницы «Партнери» и «Енергоменеджмент»',
        )
        parser.add_argument(
            '--download-missing', action='store_true',
            help='Докачать отсутствующие файлы со старого сайта',
        )
        parser.add_argument(
            '--dry-run', action='store_true',
            help='Только разобрать архив и показать статистику, ничего не менять',
        )
        parser.add_argument(
            '--limit', type=int, default=0,
            help='Ограничить количество новостей (для проверки)',
        )

    def handle(self, *args, **options):
        self.source = Path(options['source']).expanduser().resolve()
        if not self.source.is_dir():
            self.stderr.write(self.style.ERROR('Папка не найдена: %s' % self.source))
            return
        self.dry_run = options['dry_run']
        self.download_missing = options['download_missing'] and not self.dry_run
        self.limit = options['limit'] or None
        parts = [
            name for name in ('news', 'library', 'procurement', 'pages')
            if options[name]
        ]
        if not parts:
            parts = ['news', 'library', 'procurement', 'pages']
        self.stdout.write('Источник: %s' % self.source)
        self.stdout.write('Режим: %s' % ('dry-run' if self.dry_run else 'импорт'))
        if self.download_missing:
            self.stdout.write('Недостающие файлы: скачиваем со старого сайта')

        for part in parts:
            getattr(self, 'import_%s' % part)()

    # -- общие помощники -----------------------------------------------------

    def _read(self, path: Path) -> str:
        return read_html(path)

    def _missing(self, path: Path, url: str) -> dict:
        return {'path': path, 'url': url}

    def _download_one(self, path: Path, url: str) -> bool:
        """Скачивает файл в путь архива. Возвращает True при успехе."""
        try:
            resolved = path.resolve()
            if not str(resolved).startswith(str(self.source)):
                raise ValueError('путь вне архива: %s' % path)
            request = urllib.request.Request(
                url, headers={'User-Agent': 'MuseumArchiveImporter/1.0'},
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                data = response.read()
            if not data:
                raise ValueError('пустой ответ')
            resolved.parent.mkdir(parents=True, exist_ok=True)
            temp = resolved.with_name(resolved.name + '.part')
            temp.write_bytes(data)
            temp.replace(resolved)
            return True
        except Exception as exc:  # noqa: BLE001 — считаем и продолжаем
            self.stderr.write('Не удалось скачать %s: %s' % (url, exc))
            return False

    def _download_many(self, missing: list[dict]) -> None:
        if not missing or not self.download_missing:
            return
        unique = {}
        for item in missing:
            if not item['path'].exists():
                unique[str(item['path'])] = item
        items = list(unique.values())
        if not items:
            return
        self.stdout.write('Скачиваем файлов: %s' % len(items))
        done = 0
        failed = 0
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = {
                pool.submit(self._download_one, item['path'], item['url']): item
                for item in items
            }
            for future in as_completed(futures):
                done += 1
                if not future.result():
                    failed += 1
                if done % 200 == 0 or done == len(items):
                    self.stdout.write('  обработано %s/%s' % (done, len(items)))
        if failed:
            self.stderr.write('Не скачано файлов: %s' % failed)

    # -- новости -------------------------------------------------------------

    def _news_index_files(self) -> list[tuple[Path, int]]:
        result = []
        for path in sorted(self.source.glob('news20*.htm')):
            found = re.search(r'(20\d{2})', path.name)
            if found:
                result.append((path, int(found.group(1))))
        ukr = self.source / 'news_ukr.htm'
        if ukr.exists():
            result.append((ukr, 2025))
        rus = self.source / 'news.htm'
        if rus.exists():
            result.append((rus, 2022))
        return result

    def _collect_news_records(self) -> tuple[list[dict], list[dict]]:
        entries = []
        seen = set()
        for path, fallback_year in self._news_index_files():
            for entry in parse_news_index(self._read(path), fallback_year):
                if entry['href'] in seen:
                    continue
                seen.add(entry['href'])
                entries.append(entry)

        missing = []
        records = []
        for entry in entries:
            href = entry['href']
            title = entry['title'].strip()
            date_label = entry['date_label'].strip()
            if not title and date_label and not looks_like_date(date_label):
                title, date_label = date_label, ''
            published = parse_old_date(date_label, entry['fallback_year'])
            article_path = self.source / href
            if not article_path.exists():
                if self.download_missing:
                    ok = self._download_one(
                        article_path, '%s/%s' % (SITE_URL, urllib.parse.quote(href)),
                    )
                    if not ok:
                        self.stderr.write('Нет статьи: %s' % href)
                        continue
                else:
                    missing.append(self._missing(
                        article_path, '%s/%s' % (SITE_URL, urllib.parse.quote(href)),
                    ))
                    continue
            html = self._read(article_path)
            cell = extract_main_cell(html)
            cell = remove_header(cell, ('НОВОСТИ', 'НОВИНИ'))
            srcs = image_sources(cell)
            body = extract_justify_div(cell)
            if body is None:
                body = cell
            body = remove_images(body)
            body = sanitize_html(body)
            body = rewrite_links(
                body, '%s/%s' % (SITE_URL, href),
            )
            body = strip_leading_noise(body, title, date_label)
            body = strip_presentational(body)
            if not title:
                title = first_sentence_title(body) or 'Новина'
            title = title[:300]

            images = []
            for src in srcs:
                local = (self.source / 'news' / src).resolve()
                if not str(local).startswith(str(self.source)):
                    continue
                url = '%s/news/%s' % (SITE_URL, urllib.parse.quote(src, safe='/'))
                images.append({'path': local, 'url': url})
                if not local.exists():
                    missing.append(self._missing(local, url))

            records.append({
                'title': title,
                'date': published,
                'body': body,
                'images': images,
                'source': 'static',
                'href': href,
            })

        wp_records, wp_missing = self._collect_wp_records(
            static_records=records,
        )
        missing.extend(wp_missing)
        records.extend(wp_records)
        if self.limit:
            records = records[:self.limit]
        return records, missing

    def _collect_wp_records(self, static_records: list[dict]) -> tuple[list[dict], list[dict]]:
        records = []
        missing = []
        static_pairs = [
            (normalize_text(item['title']), item['date']) for item in static_records
        ]
        directories = []
        for path in self.source.iterdir():
            if not path.is_dir():
                continue
            if not re.match(r'^\d{1,2}[a-z]?-\d{1,2}-20\d{2}$', path.name):
                continue
            if not (path / 'index.html').exists():
                continue
            directories.append(path)
        directories.sort()

        for directory in directories:
            html = self._read(directory / 'index.html')
            title_match = (
                re.search(
                    r'<h[12]\b[^>]*class="[^"]*post-title[^"]*"[^>]*>(.*?)</h[12]\s*>',
                    html, re.S | re.I,
                )
                or re.search(r'<h1\b[^>]*>(.*?)</h1\s*>', html, re.S | re.I)
            )
            title = html_to_text(title_match.group(1)) if title_match else ''
            if not title:
                tag = re.search(r'<title>(.*?)</title>', html, re.S | re.I)
                if tag:
                    title = html_to_text(tag.group(1)).split(' — ')[0].strip()
            parts = directory.name.split('-')
            day_part = re.sub(r'[a-z]$', '', parts[0])
            published = date(int(parts[2]), int(parts[1]), int(day_part))

            norm_title = normalize_text(title)
            duplicate = any(
                norm_title == other_title and abs((published - other_date).days) <= 45
                for other_title, other_date in static_pairs
            )
            if duplicate:
                self.stdout.write('Пропуск дубля WP-новости: %s' % title[:80])
                continue

            entry = extract_wp_entry(html) or ''
            srcs = [
                html_lib.unescape(src)
                for src in re.findall(
                    r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', entry, re.I,
                )
            ]
            body = remove_images(entry)
            body = sanitize_html(body)
            body = rewrite_links(body, '%s/%s/' % (SITE_URL, directory.name))
            body = strip_leading_noise(body, title)
            body = strip_presentational(body)

            images = []
            for src in srcs:
                parsed = urllib.parse.urlparse(src)
                if parsed.scheme not in ('http', 'https'):
                    continue
                if parsed.netloc not in ('history.odessa.ua', 'www.history.odessa.ua'):
                    continue
                relative = urllib.parse.unquote(parsed.path.lstrip('/'))
                local = (self.source / relative).resolve()
                if not str(local).startswith(str(self.source)):
                    continue
                if local.exists():
                    images.append({'path': local, 'url': src})
                else:
                    missing.append(self._missing(local, src))

            records.append({
                'title': title[:300],
                'date': published,
                'body': body,
                'images': images,
                'source': 'wp',
                'href': directory.name,
            })
        return records, missing

    def import_news(self):
        self.stdout.write('\n=== Новини ===')
        records, missing = self._collect_news_records()
        self.stdout.write('Найдено записей: %s' % len(records))
        if missing:
            if self.download_missing:
                self._download_many(missing)
            else:
                self.stdout.write(
                    'Не хватает файлов: %s (запустите с --download-missing)'
                    % len(missing),
                )
        if self.dry_run:
            existing = self._existing_news_keys()
            would_create = 0
            for record in records:
                key = (record['title'], record['date'])
                if key not in existing:
                    would_create += 1
            self.stdout.write(
                'Будет создано: %s, уже есть: %s'
                % (would_create, len(records) - would_create),
            )
            return
        existing = self._existing_news_keys()
        created = 0
        skipped = 0
        for index, record in enumerate(records, start=1):
            key = (record['title'], record['date'])
            if key in existing:
                skipped += 1
                continue
            if self._create_news(record):
                created += 1
            if index % 50 == 0:
                self.stdout.write('  обработано %s/%s' % (index, len(records)))
        self.stdout.write(
            self.style.SUCCESS('Новости: создано %s, пропущено %s' % (created, skipped)),
        )

    def _existing_news_keys(self) -> set:
        return {
            (item.title, timezone.localtime(item.published_at).date())
            for item in NewsItem.objects.all()
        }

    def _create_news(self, record: dict) -> bool:
        local_date = record['date']
        published_at = timezone.make_aware(
            datetime.combine(local_date, datetime_time(12, 0)),
            timezone.get_current_timezone(),
        )
        try:
            with transaction.atomic():
                item = NewsItem(
                    title=record['title'],
                    summary=make_summary(record['body']),
                    body=record['body'],
                    published_at=published_at,
                    is_published=True,
                )
                # длинные заголовки давали slug в 200 символов и путь к фото
                # длиннее 100 символов, поэтому ограничиваем адрес страницы
                item.slug = transliterated_slug(item, record['title'], max_length=80)
                item.save()
                attached = 0
                for order, image in enumerate(record['images'], start=1):
                    path = image['path']
                    if not path.exists():
                        continue
                    try:
                        data = path.read_bytes()
                    except OSError:
                        continue
                    photo = NewsPhoto(news=item, order=order)
                    extension = path.suffix.lower() or '.jpg'
                    photo.image.save(
                        '%03d%s' % (order, extension), ContentFile(data), save=False,
                    )
                    photo.save()
                    attached += 1
                if attached == 0 and not record['body']:
                    raise ValueError('пустая новость')
            return True
        except Exception as exc:  # noqa: BLE001
            self.stderr.write(
                'Ошибка новости «%s»: %s' % (record['title'][:80], exc),
            )
            return False

    # -- страницы ------------------------------------------------------------

    def import_pages(self):
        self.stdout.write('\n=== Партнери та Енергоменеджмент ===')
        partners = self._parse_partners()
        energy_docs = self._parse_energy_documents()
        self.stdout.write('Партнёров: %s, документов: %s' % (
            len(partners), len(energy_docs),
        ))
        if self.dry_run:
            return

        partners_page = PartnersPage.load()
        if not partners_page.body:
            partners_page.title = 'Партнери'
            partners_page.lede = (
                'Наукові партнери Одеського історико-краєзнавчого музею.'
            )
            partners_page.body = '<ul>%s</ul>' % ''.join(
                '<li>%s</li>' % html_lib.escape(name) for name in partners
            )
            partners_page.save()
            self.stdout.write('Страница «Партнери» заполнена')

        energy_page = EnergyPage.load()
        if not energy_page.title:
            energy_page.title = 'Енергоменеджмент'
            energy_page.save()

        created = 0
        for index, item in enumerate(energy_docs, start=1):
            document, created_new = EnergyDocument.objects.get_or_create(
                title=item['title'],
                defaults={'order': index, 'is_published': True},
            )
            if created_new:
                created += 1
            if not document.file and item['path'].exists():
                document.file.save(
                    item['path'].name,
                    ContentFile(item['path'].read_bytes()),
                    save=False,
                )
                document.save()
        self.stdout.write(
            self.style.SUCCESS('Энергоменеджмент: добавлено документов %s' % created),
        )

    def _parse_partners(self) -> list[str]:
        path = self.source / 'partners.htm'
        if not path.exists():
            return []
        html = self._read(path)
        cell = extract_main_cell(html)
        div = extract_justify_div(cell)
        content = div if div is not None else cell
        # После заголовка «Наукові партнери ...:» идут строки через <br>.
        text = remove_header(content, ('Наукові партнери', 'Научные партнеры'))
        parts = re.split(r'<br\s*/?>|</p\s*>', text, flags=re.I)
        names = []
        for part in parts:
            name = html_to_text(part)
            if not name or 'Наукові партнери' in name or 'Ссылки на' in name:
                continue
            if len(name) < 5:
                continue
            names.append(name.strip().rstrip(';').strip())
        return names

    def _parse_energy_documents(self) -> list[dict]:
        path = self.source / 'energomenegment_ukr.htm'
        if not path.exists():
            return []
        html = self._read(path)
        documents = []
        for match in re.finditer(
            r'<a\b[^>]*href=["\'](energomenegment/[^"\']+)["\'][^>]*>(.*?)</a\s*>',
            html, re.I | re.S,
        ):
            title = html_to_text(match.group(2))
            local = (self.source / match.group(1)).resolve()
            if title and local.exists():
                documents.append({'title': title[:400], 'path': local})
        return documents

    # -- библиотека ----------------------------------------------------------

    def import_library(self):
        self.stdout.write('\n=== Вісник ===')
        records, issue_files, missing = self._collect_library_records()
        total_articles = sum(len(entries) for entries in records.values())
        self.stdout.write('Статей: %s, выпусков с PDF: %s' % (
            total_articles, len(issue_files),
        ))
        if missing:
            if self.download_missing:
                self._download_many(missing)
            else:
                self.stdout.write('Не хватает файлов библиотеки: %s' % len(missing))
        if self.dry_run:
            return

        for number in range(1, 22):
            issue, _ = LibraryIssue.objects.get_or_create(number=number)
            if number in issue_files and not issue.file:
                path = issue_files[number]
                if path.exists():
                    issue.file.save(
                        'visnyk-%02d.pdf' % number,
                        ContentFile(path.read_bytes()),
                        save=False,
                    )
                    issue.save()
                    self.stdout.write('PDF выпуска №%s прикреплён' % number)

        created = 0
        skipped = 0
        for number, entries in records.items():
            issue = LibraryIssue.objects.get(number=number)
            existing = {normalize_text(a.title): a for a in issue.articles.all()}
            for order, entry in enumerate(entries, start=1):
                norm_title = normalize_text(entry['title'])
                if norm_title in existing:
                    skipped += 1
                    continue
                article = LibraryArticle(
                    issue=issue,
                    title=entry['title'][:300],
                    author=entry['author'][:250],
                    order=order,
                )
                if entry.get('pdf_path') and entry['pdf_path'].exists():
                    article.file.save(
                        '%02d-%s' % (number, entry['pdf_path'].name),
                        ContentFile(entry['pdf_path'].read_bytes()),
                        save=False,
                    )
                body = entry.get('body', '')
                if entry.get('images'):
                    body = self._store_article_images(
                        body, number, order, entry['images'],
                    )
                article.body = body
                article.save()
                existing[norm_title] = article
                created += 1
        self.stdout.write(
            self.style.SUCCESS('Вісник: создано статей %s, пропущено %s' % (
                created, skipped,
            )),
        )

    def _collect_library_records(self):
        records = {}
        issue_files = {}
        missing = []
        for number in range(1, 22):
            vestnik_path = self.source / ('vestnik%d.htm' % number)
            if not vestnik_path.exists():
                self.stderr.write('Нет страницы выпуска: %s' % vestnik_path.name)
                continue
            html = self._read(vestnik_path)
            if number >= 16:
                pdf = re.search(
                    r'href=["\'](publication\d+/[^"\']+\.pdf)["\']', html, re.I,
                )
                if pdf:
                    path = (self.source / pdf.group(1)).resolve()
                    issue_files[number] = path
                    if not path.exists():
                        missing.append(self._missing(
                            path, '%s/%s' % (SITE_URL, pdf.group(1)),
                        ))
                continue
            entries = parse_vestnik_entries(html, number)
            parsed = []
            for entry in entries:
                source_path = (self.source / entry['href']).resolve()
                pdf_path = None
                body = ''
                images = []
                if entry['href'].lower().endswith('.pdf'):
                    pdf_path = source_path
                    if not source_path.exists():
                        missing.append(self._missing(
                            source_path, '%s/%s' % (SITE_URL, entry['href']),
                        ))
                else:
                    s_path = source_path.with_name(
                        source_path.stem + 's' + source_path.suffix,
                    )
                    body_path = s_path if s_path.exists() else source_path
                    if not body_path.exists():
                        missing.append(self._missing(
                            source_path, '%s/%s' % (SITE_URL, entry['href']),
                        ))
                    if body_path.exists():
                        html_body = self._read(body_path)
                        cell = extract_main_cell(html_body)
                        cell = remove_header(cell, ('ВІСНИК',))
                        srcs = image_sources(cell)
                        for src in srcs:
                            local = (body_path.parent / src).resolve()
                            images.append({'src': src, 'path': local})
                            if not local.exists():
                                missing.append(self._missing(
                                    local,
                                    '%s/%s' % (SITE_URL, entry['href'].rsplit('/', 1)[0]
                                               + '/' + src),
                                ))
                        raw_body = extract_justify_div(cell)
                        if raw_body is None:
                            raw_body = cell
                        pdf_match = re.search(
                            r'href=["\']([^"\']+\.pdf)["\']', raw_body, re.I,
                        )
                        if pdf_match:
                            candidate = (body_path.parent / pdf_match.group(1)).resolve()
                            if candidate.exists():
                                pdf_path = candidate
                            else:
                                missing.append(self._missing(
                                    candidate,
                                    '%s/%s' % (SITE_URL, entry['href'].rsplit('/', 1)[0]
                                               + '/' + pdf_match.group(1)),
                                ))
                        raw_body = self._clean_library_body(
                            raw_body, entry['title'], entry['author'],
                        )
                        body = raw_body
                parsed.append({
                    'title': entry['title'],
                    'author': entry['author'],
                    'pdf_path': pdf_path,
                    'body': body,
                    'images': images,
                })
            records[number] = parsed
        return records, issue_files, missing

    def _clean_library_body(self, body: str, title: str, author: str) -> str:
        body = re.sub(
            r'(?is)<a\b[^>]*href=["\'][^"\']+\.pdf["\'][^>]*>.*?</a\s*>',
            '', body,
        )
        body = re.sub(r'(?i)\(\s*скачать\s+pdf\s*\)', '', body)
        title_norm = normalize_text(title)
        author_norm = normalize_text(author)

        def remove_title_author(match):
            text = html_to_text(match.group(1))
            norm = normalize_text(text)
            if (title_norm and norm == title_norm) or (
                author_norm and norm == author_norm
            ):
                return ''
            return match.group(0)

        body = re.sub(
            r'<font\b[^>]*>(.*?)</font\s*>', remove_title_author, body,
            flags=re.I | re.S,
        )
        body = sanitize_html(body)
        body = strip_leading_noise(body, title, '')
        body = strip_presentational(body)
        return body

    def _store_article_images(self, body: str, issue_number: int, order: int,
                              images: list[dict]) -> str:
        media_root = Path(settings.MEDIA_ROOT)
        mapping = {}
        for index, image in enumerate(images, start=1):
            path = image['path']
            if not path.exists():
                continue
            relative = 'library/articles/%02d/%02d-%s%s' % (
                issue_number, order, index, path.suffix.lower() or '.jpg',
            )
            target = media_root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                target.write_bytes(path.read_bytes())
            url = settings.MEDIA_URL.rstrip('/') + '/' + relative
            mapping[image['src']] = url

        def replace_src(match):
            tag = match.group(0)
            src_match = re.search(r'src=["\']([^"\']+)["\']', tag, re.I)
            if not src_match:
                return tag
            src = html_lib.unescape(src_match.group(1))
            if src not in mapping:
                return ''
            return re.sub(
                r'src=["\'][^"\']*["\']',
                'src="%s"' % mapping[src],
                tag, count=1, flags=re.I,
            )

        body = re.sub(r'<img\b[^>]*>', replace_src, body, flags=re.I)
        return body

    # -- держзакупівлі -------------------------------------------------------

    def import_procurement(self):
        self.stdout.write('\n=== Держзакупівлі ===')
        records, missing = self._collect_procurement_records()
        self.stdout.write('Найдено документов: %s' % len(records))
        if missing:
            if self.download_missing:
                self._download_many(missing)
            else:
                self.stdout.write('Не хватает файлов закупівель: %s' % len(missing))
        if self.dry_run:
            return
        existing_files = set(
            ProcurementDocument.objects.exclude(file='').values_list(
                'file', flat=True,
            )
        )
        existing_plain = {
            (doc.title, doc.date, doc.date_is_exact)
            for doc in ProcurementDocument.objects.filter(file='')
        }
        created = 0
        skipped = 0
        for record in records:
            expected_name = 'procurement/%s' % record['path'].name
            title = record['title'][:400]
            key = (title, record['date'], record['exact'])
            if expected_name in existing_files:
                skipped += 1
                continue
            if not record['path'].exists() and key in existing_plain:
                skipped += 1
                continue
            document = ProcurementDocument(
                date=record['date'],
                date_is_exact=record['exact'],
                title=title,
                is_published=True,
            )
            if record['path'].exists():
                document.file.save(
                    record['path'].name,
                    ContentFile(record['path'].read_bytes()),
                    save=False,
                )
            document.save()
            created += 1
        self.stdout.write(
            self.style.SUCCESS('Закупівлі: создано %s, пропущено %s' % (
                created, skipped,
            )),
        )

    def _collect_procurement_records(self):
        path = self.source / 'tenders_ukr.htm'
        if not path.exists():
            return [], []
        html = self._read(path)
        parts = re.split(
            r'<b\b[^>]*>\s*<font\b[^>]*color=["\']#ff0000["\'][^>]*>\s*'
            r'(\d{4})\s*рік\s*</font\s*>\s*</b\s*>',
            html, flags=re.I | re.S,
        )
        records = []
        seen = set()
        missing = []
        if len(parts) > 1:
            for index in range(1, len(parts), 2):
                year = int(parts[index])
                chunk = parts[index + 1] if index + 1 < len(parts) else ''
                for anchor in re.finditer(
                    r'<a\b[^>]*href=["\'](tenders/[^"\']+)["\'][^>]*>(.*?)</a\s*>',
                    chunk, re.I | re.S,
                ):
                    href = anchor.group(1)
                    if href in seen:
                        continue
                    seen.add(href)
                    title = html_to_text(anchor.group(2)).strip().rstrip('>').strip()
                    if not title:
                        continue
                    exact_date = self._extract_tender_date(title)
                    if exact_date is None:
                        exact_date = date(year, 1, 1)
                        exact = False
                    else:
                        exact = True
                    local = (self.source / href).resolve()
                    if not local.exists():
                        missing.append(self._missing(
                            local, '%s/%s' % (SITE_URL, href),
                        ))
                    records.append({
                        'title': title,
                        'date': exact_date,
                        'exact': exact,
                        'path': local,
                        'href': href,
                    })
        return records, missing

    def _extract_tender_date(self, title: str) -> date | None:
        match = re.search(r'UA-(\d{4})-(\d{2})-(\d{2})-', title, re.I)
        if match:
            try:
                return date(
                    int(match.group(1)), int(match.group(2)), int(match.group(3)),
                )
            except ValueError:
                return None
        match = re.search(
            r'(?:від|вд|на)\s+(\d{1,2})[./]\s*(\d{1,2})[./]\s*(\d{4})',
            title, re.I,
        )
        if match:
            try:
                return date(
                    int(match.group(3)), int(match.group(2)), int(match.group(1)),
                )
            except ValueError:
                return None
        return None
