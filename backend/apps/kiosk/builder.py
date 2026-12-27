"""Сборка офлайн-бандла для киоска из базы сайта.

Сборка идёт во временной папке и заменяет готовую целиком: если что-то
сломалось, на сайте остаётся предыдущая рабочая версия.

Киоск — это сенсорный стол в музее, интернет там может пропадать, поэтому
он работает с локальной копией. Команда `build_kiosk` собирает папку,
которую достаточно целиком скопировать на стол:

    dist/kiosk/
    ├── index.html              заставка
    ├── portal.html             выбор периода
    ├── start_2022.html         выбор рода войск + карта
    ├── preview_<branch>.html   списки по родам войск
    ├── 2022/detail/*.html      карточки героев
    ├── 2022/<рід>/<slug>/*.jpg фото (ужатые)
    ├── maps/*.svg              карты районов
    ├── style.css
    ├── soldiers_data.js        данные для поиска и фильтра по району
    ├── data.json               полный набор данных
    ├── manifest.json           версия сборки и sha256 каждого файла (для стола)
    └── sync.json               версия данных и время сборки
"""

import fcntl
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from apps.heroes.constants import BRANCH_ORDER, district_map_slug
from apps.heroes.models import Hero

# каркас стола (заставка, портал, стили) — хранится в репозитории
BUNDLED_DESIGN_DIR = Path(__file__).resolve().parent / 'design'
REQUIRED_PAGES = ('index.html', 'portal.html', 'start_2022.html', 'style.css')

# сторона уменьшенного фото для карточек списков, px
CARD_SIZE = 480

# эти файлы не входят в манифест: первый описывает остальные,
# второй меняется при каждой сборке, раздел old лежит на самом столе
MANIFEST_EXCLUDE = {'manifest.json', 'sync.json'}
LEGACY_DIR = 'old'

# имя файла-списка для каждого рода войск (как в исходном макете киоска)
BRANCH_CODES = {
    'Збройні Сили України': 'zsu',
    'Державна прикордонна служба України': 'dpsu',
    'Національна гвардія України': 'guard',
    'Міністерство внутрішніх справ України': 'mvs',
    'Служба безпеки України': 'sbu',
    'Державна служба України з надзвичайних ситуацій': 'dsns',
    'Волонтерський рух': 'volunteers',
    'Добровольчі формування': 'dobrovoltsi',
}

DETAIL_TEMPLATE = """<!DOCTYPE html>
<html lang="uk">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=1280, height=1024, initial-scale=1.0">
    <title>{name} - Меморіал</title>
    <link rel="stylesheet" href="../../style.css">
</head>
<body class="detail-page">
    <h1 class="banner-text">Герої не вмирають</h1>
    <a href="../../{back_link}" class="back-nav">ДО СПИСКУ</a>
{prev_link}
{next_link}
    <div class="container">
        <div class="bio-column">
            <div class="photo-frame"><img src="{main_photo}" alt="{name}"></div>
            <div class="bio-scroll-container">
                <div class="bio-scroll" id="bioScroll">
                    <h2 class="hero-name">{name}</h2>
                    <div class="hero-rank">{dates}</div>
                    <div class="hero-details">{details}</div>
                </div>
                <div class="scroll-controls">
                    <div class="scroll-btn" onclick="scrollText(-150)"><svg viewBox="0 0 24 24" fill="none" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><polyline points="18 15 12 9 6 15"></polyline></svg></div>
                    <div class="scroll-btn" onclick="scrollText(150)"><svg viewBox="0 0 24 24" fill="none" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"></polyline></svg></div>
                </div>
            </div>
        </div>

        <div class="interactive-column">
            <div class="main-display" id="mainDisplay">
                <img src="{main_photo}" id="displayImage" alt="{name}">
            </div>

            <div class="gallery-wrapper">
                <div class="gallery-nav" onclick="scrollGallery(-300)"><svg viewBox="0 0 24 24" fill="none" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"></polyline></svg></div>
                <div class="gallery-box" id="galleryBox">{thumbs}</div>
                <div class="gallery-nav" onclick="scrollGallery(300)"><svg viewBox="0 0 24 24" fill="none" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"></polyline></svg></div>
            </div>
        </div>
    </div>

    <script>
        function updateDisplay(src, label, el) {{
            const di = document.getElementById('displayImage');
            di.style.opacity = '0';
            setTimeout(() => {{ di.src = src; di.style.opacity = '1';
                document.querySelectorAll('.thumb').forEach(t => t.classList.remove('active'));
                el.classList.add('active');
            }}, 200);
        }}
        function scrollText(distance) {{ document.getElementById('bioScroll').scrollBy({{ top: distance, behavior: 'smooth' }}); }}
        function scrollGallery(distance) {{ document.getElementById('galleryBox').scrollBy({{ left: distance, behavior: 'smooth' }}); }}
    </script>
    <script src="../../kiosk.js"></script>
</body>
</html>
"""

PREVIEW_TEMPLATE = """<!DOCTYPE html>
<html lang="uk">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=1280, height=1024, initial-scale=1.0">
    <title>{title} - Меморіал</title>
    <link rel="stylesheet" href="style.css">
</head>
<body class="preview-page">
    <a href="start_2022.html" class="back-nav">НАЗАД</a>
    <div class="header"><h1 class="banner-text">Герої не вмирають</h1></div>
    <div class="list-wrap">
        <div class="heroes-grid" id="heroGrid">{cards}</div>
        <div class="preview-controls">
            <div class="prev-btn" onclick="scrollGrid(-450)"><svg viewBox="0 0 24 24" fill="none" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><polyline points="18 15 12 9 6 15"></polyline></svg></div>
            <div class="prev-btn" onclick="scrollGrid(450)"><svg viewBox="0 0 24 24" fill="none" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"></polyline></svg></div>
        </div>
    </div>
    <script>
        function scrollGrid(distance) {{ document.getElementById('heroGrid').scrollBy({{ top: distance, behavior: 'smooth' }}); }}
    </script>
    <script src="kiosk.js"></script>
</body>
</html>
"""


class KioskBuildError(Exception):
    """Сборка не прошла проверку; предыдущая версия не тронута."""


def file_digest(path):
    with Path(path).open('rb') as fh:
        return hashlib.file_digest(fh, 'sha256').hexdigest()


def bundle_version(files):
    """Версия сборки — хэш списка файлов. Стол пересчитывает её у себя."""
    lines = ''.join(
        '%s %s %s\n' % (item['sha256'], item['size'], item['path'])
        for item in sorted(files, key=lambda item: item['path'])
    )
    return hashlib.sha256(lines.encode('utf-8')).hexdigest()[:32]


def branch_code(branch_name):
    """Имя ветки → имя файла списка (preview_<code>.html)."""
    name = (branch_name or '').strip()
    if name in BRANCH_CODES:
        return BRANCH_CODES[name]

    from apps.core.utils import transliterate_uk
    from django.utils.text import slugify

    return slugify(transliterate_uk(name)) or 'other'


def html_escape(value):
    return (
        str(value or '')
        .replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        .replace('"', '&quot;')
    )


class KioskBuilder:
    """Собирает папку киоска из данных сайта."""

    def __init__(self, out_dir, photos='optimized', max_size=1400, quality=82,
                 with_legacy=True, verbose=None):
        self.target = Path(out_dir)
        # пока идёт сборка, пишем сюда; готовую папку подменяем в самом конце
        self.out = self.target.parent / ('.%s.building' % self.target.name)
        self.cache = self.target.parent / ('.%s.photo-cache' % self.target.name)
        self.photos_mode = photos
        self.max_size = max_size
        self.quality = quality
        self.with_legacy = with_legacy
        self.verbose = verbose or (lambda msg: None)
        self.stats = {'photos': 0, 'skipped': 0, 'heroes': 0, 'files': 0}
        self._cache_used = set()
        self._photo_paths = {}

    # ---------- публичная точка входа ----------

    def heroes(self):
        """Герои 2022+. Раздел 2014–2021 на столе пока живёт в старом виде."""
        return list(
            Hero.objects
            .filter(is_published=True, period=Hero.Period.INVASION)
            .select_related('branch')
            .prefetch_related('photos')
            .order_by('sort_key', 'full_name')
        )

    def is_current(self):
        """True, если с последней сборки ничего не поменялось."""
        try:
            sync = json.loads((self.target / 'sync.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return False
        return (
            (self.target / 'manifest.json').exists()
            and sync.get('inputs') == self.inputs_hash(self.heroes())
        )

    def build(self):
        self.target.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.target.parent / ('.%s.lock' % self.target.name)
        with lock_path.open('w') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise KioskBuildError('Другая сборка киоска уже идёт.') from None
            return self._build()

    def _build(self):
        heroes = self.heroes()
        inputs = self.inputs_hash(heroes)

        shutil.rmtree(self.out, ignore_errors=True)
        self.out.mkdir(parents=True)
        try:
            self._copy_ui(heroes)
            self._copy_maps()
            self._write_heroes(heroes)
            self._write_indexes(heroes)
            self._write_data(heroes)

            self.stats['broken_links'] = self.check_links()
            if self.stats['broken_links']:
                raise KioskBuildError(
                    'Битые ссылки в сборке (%s):\n  %s' % (
                        self.stats['broken_links'],
                        '\n  '.join(self.stats['missing_links'][:10]),
                    )
                )
            self._write_manifest(inputs)
            self._publish()
        finally:
            shutil.rmtree(self.out, ignore_errors=True)

        self._prune_cache()
        return self.stats

    def _publish(self):
        """Подменяет готовую папку новой сборкой."""
        previous = self.target.parent / ('.%s.previous' % self.target.name)
        shutil.rmtree(previous, ignore_errors=True)
        if self.target.exists():
            self.target.rename(previous)
        try:
            self.out.rename(self.target)
        except OSError:
            if previous.exists():
                previous.rename(self.target)
            raise
        shutil.rmtree(previous, ignore_errors=True)

    def inputs_hash(self, heroes):
        """Хэш всего, от чего зависит результат: данные, фото, каркас, код."""
        digest = hashlib.sha256()

        def add(*values):
            digest.update(json.dumps(values, ensure_ascii=False).encode('utf-8'))

        add(self.photos_mode, self.max_size, self.quality, self._legacy_source() is not None)
        for hero in heroes:
            branch = hero.branch
            add(hero.slug, hero.full_name, hero.rank_dates, hero.birth_raion, hero.biography,
                [branch.name, branch.order] if branch else None)
            for photo in hero.photos.all():
                add(photo.pk, self._photo_key(self._source(photo)))

        design = Path(settings.KIOSK_DESIGN_DIR)
        static = Path(settings.BASE_DIR) / 'static'
        paths = [Path(__file__), static / 'ph' / 'no-photo.jpg']
        for root in {design, BUNDLED_DESIGN_DIR, static / 'maps'}:
            paths += [path for path in root.rglob('*') if path.is_file()]
        for path in sorted(paths):
            if path.exists():
                add(path.name, file_digest(path))
        return digest.hexdigest()

    # ---------- статика ----------

    def _legacy_source(self):
        """Папка раздела 2014–2021, если её нужно положить в сборку."""
        value = getattr(settings, 'KIOSK_LEGACY_DIR', '')
        if not self.with_legacy or not value:
            return None
        return Path(value)

    def _copy_ui(self, heroes):
        """Копирует каркас: заставку, портал, страницу выбора и стили."""
        source = Path(settings.KIOSK_DESIGN_DIR)
        missing = [name for name in REQUIRED_PAGES if not (source / name).is_file()]
        if missing:
            raise KioskBuildError(
                'В папке каркаса %s нет файлов: %s' % (source, ', '.join(missing)))

        for name in REQUIRED_PAGES:
            shutil.copy2(source / name, self.out / name)
        for name in ('intro', '2022'):
            if (source / name).is_dir():
                shutil.copytree(source / name, self.out / name, dirs_exist_ok=True)
        shutil.copy2(BUNDLED_DESIGN_DIR / 'kiosk.js', self.out / 'kiosk.js')

        self._write_branch_buttons(heroes)

        legacy = self._legacy_source()
        if legacy is not None:
            if not (legacy / 'start.html').is_file():
                raise KioskBuildError('Нет раздела 2014–2021: %s' % legacy)
            shutil.copytree(legacy, self.out / LEGACY_DIR)

    def _write_branch_buttons(self, heroes):
        """Кнопки родов войск — по данным сайта, чтобы новый род не потерялся."""
        page = self.out / 'start_2022.html'
        names = self._branch_names(heroes)
        links = ''.join(
            '\n                <a href="preview_%s.html" class="branch-btn">%s</a>'
            % (branch_code(name), html_escape(name)) for name in names
        )
        block = (
            '<div class="military-branches" style="--branch-count: %d">%s\n            </div>'
            % (max(len(names), 1), links)
        )
        html = re.sub(
            r'<div class="military-branches"[^>]*>.*?</div>', lambda match: block,
            page.read_text(encoding='utf-8'), count=1, flags=re.S,
        )
        page.write_text(html, encoding='utf-8')

    @staticmethod
    def _branch_name(hero):
        return hero.branch.name if hero.branch else 'Інші'

    def _branch_names(self, heroes):
        orders = {
            self._branch_name(hero): hero.branch.order if hero.branch else 32767
            for hero in heroes
        }

        def key(name):
            known = BRANCH_ORDER.index(name) if name in BRANCH_ORDER else len(BRANCH_ORDER)
            return orders[name], known, name

        return sorted(orders, key=key)

    def _copy_maps(self):
        """Карты районов + интерактивная карта области для start_2022.html."""
        maps_out = self.out / 'maps'
        shutil.copytree(Path(settings.BASE_DIR) / 'static' / 'maps', maps_out)

        # касания карты внутри iframe тоже должны отодвигать возврат на заставку
        page = maps_out / 'odesa_raions_interactive2.html'
        html = page.read_text(encoding='utf-8')
        page.write_text(
            html.replace('</body>', '<script src="../kiosk.js"></script>\n</body>'),
            encoding='utf-8',
        )

    # ---------- фото ----------

    @staticmethod
    def _source(photo):
        return Path(settings.MEDIA_ROOT) / photo.image.name

    def _photo_key(self, source, size=None):
        """Ключ кэша: тот же файл с теми же настройками не сжимаем повторно."""
        try:
            stat = source.stat()
        except OSError:
            return None
        raw = '|'.join(map(str, (
            source, stat.st_size, stat.st_mtime_ns, size or self.max_size, self.quality)))
        return hashlib.sha256(raw.encode('utf-8')).hexdigest()

    def _photo_relative(self, photo):
        """Путь фото внутри бандла: 2022/<рід>/<slug>/<файл>."""
        hero = photo.hero
        return '2022/%s/%s/%s' % (
            self._branch_name(hero), hero.slug, Path(photo.image.name).name)

    def _existing_photo(self, photo):
        """Путь фото внутри бандла, если файл реально скопирован, иначе None."""
        return self._photo_paths.get(photo.pk) if photo else None

    def _place_resized(self, source, target, size):
        """Кладёт уменьшенную копию, по возможности готовую из кэша."""
        cached = self.cache / (self._photo_key(source, size) + '.jpg')
        self._cache_used.add(cached.name)
        fresh = not cached.exists()
        if fresh:
            self.cache.mkdir(parents=True, exist_ok=True)
            tmp = cached.with_suffix('.tmp')
            self._resize(source, tmp, size)
            tmp.replace(cached)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(cached, target)
        except OSError:
            shutil.copy2(cached, target)
        return fresh

    def _copy_photo(self, photo):
        source = self._source(photo)
        if not source.exists() or source.stat().st_size == 0:
            # битый или пустой файл — пропускаем, но не роняем всю сборку
            self.stats['broken'] = self.stats.get('broken', 0) + 1
            return None

        target_rel = self._photo_relative(photo)
        target = self.out / target_rel
        target.parent.mkdir(parents=True, exist_ok=True)

        fresh = True
        if self.photos_mode == 'original':
            shutil.copy2(source, target)
        else:
            try:
                fresh = self._place_resized(source, target, self.max_size)
            except Exception as error:  # noqa: BLE001 — файл может быть битым
                self.stats['broken'] = self.stats.get('broken', 0) + 1
                self.verbose('  ! не удалось обработать %s: %s' % (source.name, error))
                shutil.copy2(source, target)

        self.stats['photos' if fresh else 'skipped'] += 1
        self._photo_paths[photo.pk] = target_rel
        return target_rel

    def _card_photo(self, hero):
        """Маленькое фото для карточки списка: в ЗСУ их больше пятисот."""
        photo = next((p for p in hero.photos.all() if p.pk in self._photo_paths), None)
        if photo is None:
            return '2022/no-photo.jpg'
        rel = '2022/cards/%s.jpg' % hero.slug
        if (self.out / rel).exists():
            return rel
        try:
            self._place_resized(self._source(photo), self.out / rel, CARD_SIZE)
        except Exception:  # noqa: BLE001 — о битом файле уже сообщили выше
            return self._photo_paths[photo.pk]
        return rel

    def _resize(self, source, target, size):
        """Уменьшает фото под экран стола (1280×1024) и сжимает."""
        from PIL import Image, ImageFile, ImageOps

        # часть фото в архиве слегка обрезана — PIL по умолчанию на таких падает,
        # а нам достаточно показать то, что читается
        ImageFile.LOAD_TRUNCATED_IMAGES = True

        with Image.open(source) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode not in ('RGB', 'L'):
                img = img.convert('RGB')

            img.thumbnail((size, size), Image.LANCZOS)
            img.save(target, format='JPEG', quality=self.quality, optimize=True, progressive=True)

    def _prune_cache(self):
        """Удаляет из кэша фото, которых в сборке больше нет."""
        if self.cache.exists():
            for path in self.cache.iterdir():
                if path.name not in self._cache_used:
                    path.unlink()

    # ---------- данные ----------

    def _write_heroes(self, heroes):
        """Генерирует карточку героя на каждого: 2022/detail/detail_<slug>.html."""
        no_photo_src = Path(settings.BASE_DIR) / 'static' / 'ph' / 'no-photo.jpg'
        no_photo_dst = self.out / '2022' / 'no-photo.jpg'
        if no_photo_src.exists() and not no_photo_dst.exists():
            no_photo_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(no_photo_src, no_photo_dst)
        detail_dir = self.out / '2022' / 'detail'
        detail_dir.mkdir(parents=True, exist_ok=True)

        by_branch = {}
        for hero in heroes:
            by_branch.setdefault(self._branch_name(hero), []).append(hero)
        position = {
            hero.pk: index for group in by_branch.values() for index, hero in enumerate(group)
        }

        for hero in heroes:
            photos = [self._copy_photo(photo) for photo in hero.photos.all()]
            photos = [p for p in photos if p]

            map_slug = district_map_slug(hero.birth_raion)
            gallery = list(photos)
            if map_slug:
                gallery.append('maps/%s.svg' % map_slug)

            main_photo = photos[0] if photos else '2022/no-photo.jpg'

            back = 'preview_%s.html' % branch_code(self._branch_name(hero))

            # соседи по списку своего рода войск, по кругу — как на прежнем столе
            group = by_branch[self._branch_name(hero)]
            index = position[hero.pk]
            prev_hero = group[index - 1] if len(group) > 1 else None
            next_hero = group[(index + 1) % len(group)] if len(group) > 1 else None

            prev_link = (
                '    <a href="detail_%s.html" class="nav-hero-btn nav-prev">%s</a>'
                % (prev_hero.slug, self._arrow('prev'))
                if prev_hero else ''
            )
            next_link = (
                '    <a href="detail_%s.html" class="nav-hero-btn nav-next">%s</a>'
                % (next_hero.slug, self._arrow('next'))
                if next_hero else ''
            )

            thumbs = ''.join(
                '<div class="thumb%s" onclick="updateDisplay(\'../../%s\', \'\', this)">'
                '<img src="../../%s"></div>' % (' active' if pos == 0 else '', src, src)
                for pos, src in enumerate(gallery)
            )

            details = ''.join('<p>%s</p>' % html_escape(p) for p in hero.biography_paragraphs)

            html = DETAIL_TEMPLATE.format(
                name=html_escape(hero.full_name),
                dates=html_escape(hero.rank_dates),
                details=details,
                main_photo='../../' + main_photo,
                back_link=back,
                prev_link=prev_link,
                next_link=next_link,
                thumbs=thumbs,
            )
            (detail_dir / ('detail_%s.html' % hero.slug)).write_text(html, encoding='utf-8')

        self.stats['heroes'] = len(heroes)

    @staticmethod
    def _arrow(direction):
        if direction == 'prev':
            points = '15 18 9 12 15 6'
        else:
            points = '9 18 15 12 9 6'
        return (
            '<svg viewBox="0 0 24 24" fill="none" stroke-width="3" stroke-linecap="round" '
            'stroke-linejoin="round"><polyline points="%s"></polyline></svg>' % points
        )

    def check_links(self):
        """Проверяет, что все локальные ссылки из HTML-страниц ведут на существующие файлы."""
        pattern = re.compile(r'(?:src|href)="([^"]+)"')
        missing = set()

        for page in self.out.rglob('*.html'):
            if LEGACY_DIR in page.relative_to(self.out).parts:
                continue
            for value in pattern.findall(page.read_text(encoding='utf-8', errors='replace')):
                if value.startswith(('http://', 'https://', '#', 'mailto:', 'javascript:', 'data:')):
                    continue
                if '${' in value:
                    continue
                if value.startswith(LEGACY_DIR + '/') and self._legacy_source() is None:
                    continue  # раздел 2014–2021 уже лежит на самом столе
                target = (page.parent / value.split('?')[0].split('#')[0]).resolve()
                if not target.exists():
                    missing.add('%s → %s' % (page.relative_to(self.out), value))

        self.stats['missing_links'] = sorted(missing)
        return len(missing)

    def _write_indexes(self, heroes):
        """Списки по родам войск + soldiers_data.js для поиска и карты."""
        by_branch = {}
        for hero in heroes:
            by_branch.setdefault(self._branch_name(hero), []).append(hero)

        for branch_name, branch_heroes in by_branch.items():
            cards = []
            for hero in branch_heroes:
                cards.append(
                    '<a href="2022/detail/detail_%s.html" class="hero-card">'
                    '<div class="img-wrap"><img src="%s" loading="lazy"></div>'
                    '<div class="info"><div class="name">%s</div>'
                    '<div class="dates">%s</div></div></a>'
                    % (hero.slug, self._card_photo(hero),
                       html_escape(hero.full_name), html_escape(hero.rank_dates))
                )

            page = PREVIEW_TEMPLATE.format(
                title=html_escape(branch_name),
                cards=''.join(cards),
            )
            (self.out / ('preview_%s.html' % branch_code(branch_name))).write_text(
                page, encoding='utf-8',
            )

        soldiers = []
        for hero in heroes:
            soldiers.append({
                'id': hero.slug,
                'name': hero.full_name,
                'dates': hero.rank_dates,
                'url': '2022/detail/detail_%s.html' % hero.slug,
                'photo': self._card_photo(hero),
                'birth_raion': hero.birth_raion or None,
                'period': hero.period,
                'branch': hero.branch.name if hero.branch else '',
            })

        content = 'const SOLDIERS_DATA = ' + json.dumps(
            soldiers, ensure_ascii=False, indent=1,
        ) + ';\n'
        (self.out / 'soldiers_data.js').write_text(content, encoding='utf-8')

    def _write_data(self, heroes):
        """data.json — полный набор данных. Без времени сборки: файл должен
        меняться только вместе с данными, иначе стол качал бы его зря."""
        from apps.api.manifest import dataset_version

        payload = {
            'version': dataset_version(),
            'counts': {'heroes': len(heroes)},
            'heroes': [
                {
                    'id': hero.slug,
                    'name': hero.full_name,
                    'dates': hero.rank_dates,
                    'period': hero.period,
                    'branch': hero.branch.name if hero.branch else '',
                    'district': hero.birth_raion or None,
                    'biography': hero.biography_paragraphs,
                    'photos': [p for p in (self._existing_photo(ph) for ph in hero.photos.all()) if p],
                    'detail': '2022/detail/detail_%s.html' % hero.slug,
                }
                for hero in heroes
            ],
        }
        (self.out / 'data.json').write_text(
            json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8',
        )

        self.data_version = payload['version']

    def _write_manifest(self, inputs):
        """manifest.json (версия + sha256 файлов) и sync.json (сведения о сборке)."""
        files = []
        for path in sorted(self.out.rglob('*')):
            relative = path.relative_to(self.out)
            if not path.is_file() or relative.parts[0] == LEGACY_DIR:
                continue
            if relative.as_posix() in MANIFEST_EXCLUDE:
                continue
            files.append({
                'path': relative.as_posix(),
                'size': path.stat().st_size,
                'sha256': file_digest(path),
            })

        manifest = {
            'version': bundle_version(files),
            'heroes': self.stats['heroes'],
            'files': files,
        }
        (self.out / 'manifest.json').write_text(
            json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8',
        )

        sync = {
            'version': self.data_version,
            'bundle': manifest['version'],
            'inputs': inputs,
            'generated_at': timezone.now().isoformat(timespec='seconds'),
            'files': len(files),
        }
        (self.out / 'sync.json').write_text(
            json.dumps(sync, ensure_ascii=False, indent=1), encoding='utf-8',
        )
        self.stats['files'] = len(files)
        self.stats['version'] = manifest['version']
