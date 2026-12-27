#!/usr/bin/env python3
"""Обновление сенсорного стола с сайта музея (Raspberry Pi).

Нужен только Python 3.9+, без сторонних библиотек. Запускается по таймеру:

  1. спрашивает у сайта манифест: версию сборки и sha256 каждого файла;
  2. если версия новая — готовит её в отдельной папке: неизменившиеся файлы
     берёт с диска, остальные скачивает и сверяет контрольные суммы;
  3. когда всё на месте, одним действием переключает ссылку `current`.

При обрыве связи, выключении питания или повреждённом файле стол продолжает
показывать прежнюю версию, а следующий запуск докачивает недостающее.

    museum_table_sync.py              обновить, если есть новая версия
    museum_table_sync.py --status     что сейчас стоит на столе
    museum_table_sync.py --rollback   вернуть предыдущую версию
    museum_table_sync.py --force      принять версию, даже если героев стало
                                      намного меньше или её откатывали
"""

import argparse
import configparser
import fcntl
import hashlib
import http.client
import json
import os
import re
import shutil
import ssl
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import quote, urlsplit

DEFAULT_CONFIG = '/etc/museum-table.conf'
API = '/api/v1/kiosk/'
TIMEOUT = 30
CHUNK = 256 * 1024
ATTEMPTS = 3

MAX_MANIFEST = 20 * 1024 * 1024
MAX_FILES = 50_000
MAX_TOTAL = 5 * 1024 ** 3
FREE_RESERVE = 300 * 1024 ** 2
# если героев стало меньше более чем на 20 %, это скорее сбой на сайте
MIN_HEROES_RATIO = 0.8

REQUIRED = {'index.html', 'portal.html', 'start_2022.html', 'style.css', 'soldiers_data.js'}
LOCAL_HOSTS = {'localhost', '127.0.0.1', '::1'}


class SyncError(Exception):
    """Понятная человеку причина, почему обновление не состоялось."""


def log(message):
    print(message, flush=True)


# ---------- сайт ----------

class Site:
    """Скачивает файлы через одно постоянное соединение."""

    def __init__(self, url, ca_file=None):
        parts = urlsplit(url)
        if parts.scheme not in ('http', 'https') or not parts.hostname:
            raise SyncError('Неверный адрес сайта: %r' % url)
        if parts.scheme == 'http' and parts.hostname not in LOCAL_HOSTS:
            raise SyncError('Адрес сайта должен начинаться с https://')
        self.host, self.port = parts.hostname, parts.port
        self.base = parts.path.rstrip('/')
        self.context = None
        if parts.scheme == 'https':
            try:
                self.context = ssl.create_default_context(cafile=ca_file or None)
            except OSError as error:
                raise SyncError('Не читается сертификат %s: %s' % (ca_file, error)) from error
        self.connection = None

    def _connect(self):
        if self.connection is None:
            if self.context:
                self.connection = http.client.HTTPSConnection(
                    self.host, self.port, timeout=TIMEOUT, context=self.context)
            else:
                self.connection = http.client.HTTPConnection(
                    self.host, self.port, timeout=TIMEOUT)
        return self.connection

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def fetch(self, path, limit, write):
        """Передаёт тело ответа в write(); больше limit байт не читает."""
        url = self.base + API + quote(path)
        for attempt in range(1, ATTEMPTS + 1):
            try:
                connection = self._connect()
                connection.request('GET', url, headers={'User-Agent': 'museum-table'})
                response = connection.getresponse()
                break
            except (OSError, http.client.HTTPException) as error:
                # сервер мог закрыть простаивавшее соединение
                self.close()
                if attempt == ATTEMPTS or isinstance(error, ssl.SSLCertVerificationError):
                    raise SyncError('Нет связи с сайтом: %s' % error) from error
        try:
            if response.status != 200:
                raise SyncError('Сайт ответил %s на %s' % (response.status, url))
            received = 0
            while True:
                chunk = response.read(CHUNK)
                if not chunk:
                    return
                received += len(chunk)
                if received > limit:
                    raise SyncError('Файл больше заявленного: %s' % path)
                write(chunk)
        except (OSError, http.client.HTTPException) as error:
            self.close()
            raise SyncError('Связь оборвалась на %s: %s' % (path, error)) from error
        except SyncError:
            self.close()  # тело ответа не дочитано — соединение не переиспользовать
            raise

    def manifest(self):
        body = bytearray()
        self.fetch('manifest/', MAX_MANIFEST, body.extend)
        try:
            data = json.loads(body.decode('utf-8'))
        except ValueError as error:
            raise SyncError('Манифест повреждён: %s' % error) from error
        return check_manifest(data)


# ---------- манифест ----------

def bundle_version(files):
    """Тот же расчёт, что и на сервере (apps/kiosk/builder.py)."""
    lines = ''.join(
        '%s %s %s\n' % (item['sha256'], item['size'], item['path'])
        for item in sorted(files, key=lambda item: item['path'])
    )
    return hashlib.sha256(lines.encode('utf-8')).hexdigest()[:32]


def safe_path(value):
    """Путь обязан оставаться внутри папки версии."""
    if not isinstance(value, str) or not value or '\\' in value or '\0' in value:
        return False
    path = PurePosixPath(value)
    return (
        not path.is_absolute()
        and path.as_posix() == value
        and not any(part.startswith('.') for part in path.parts)
        and path.parts[0] != 'old'
    )


def check_manifest(data):
    try:
        version, heroes, files = data['version'], data['heroes'], data['files']
        ok = (
            isinstance(version, str) and isinstance(heroes, int) and isinstance(files, list)
            and 0 < len(files) <= MAX_FILES
            and all(
                safe_path(item['path'])
                and isinstance(item['size'], int) and item['size'] >= 0
                and re.fullmatch(r'[0-9a-f]{64}', item['sha256'])
                for item in files
            )
        )
    except (KeyError, TypeError) as error:
        raise SyncError('Манифест неполный: %r' % error) from error
    if not ok:
        raise SyncError('В манифесте недопустимые данные')

    paths = {item['path'] for item in files}
    if len(paths) != len(files):
        raise SyncError('В манифесте повторяются файлы')
    if not REQUIRED <= paths:
        raise SyncError('В версии нет обязательных страниц: %s'
                        % ', '.join(sorted(REQUIRED - paths)))
    if sum(item['size'] for item in files) > MAX_TOTAL:
        raise SyncError('Версия подозрительно большая')
    if bundle_version(files) != version:
        raise SyncError('Версия не совпадает со списком файлов')
    return data


def digest(path):
    value = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b''):
            value.update(chunk)
    return value.hexdigest()


# ---------- стол ----------

class Table:
    """Папка стола: releases/<версия>/, ссылка current и раздел 2014–2021."""

    def __init__(self, root):
        self.root = Path(root)
        self.releases = self.root / 'releases'
        self.current = self.root / 'current'
        self.legacy = self.root / 'legacy' / 'old'
        self.state_file = self.root / 'state.json'

    def current_version(self):
        try:
            return Path(os.readlink(self.current)).name
        except OSError:
            return None

    def state(self):
        try:
            return json.loads(self.state_file.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}

    def save_state(self, **values):
        tmp = self.state_file.with_suffix('.tmp')
        tmp.write_text(json.dumps(values), encoding='utf-8')
        tmp.replace(self.state_file)

    def local_manifest(self, version):
        if not version:
            return None
        try:
            path = self.releases / version / 'manifest.json'
            return json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None

    def switch(self, version):
        """Переключает стол. Замена ссылки атомарна: полуверсии не бывает."""
        link = self.root / '.current.tmp'
        if link.is_symlink():
            link.unlink()
        link.symlink_to(Path('releases') / version)
        os.replace(link, self.current)
        os.sync()

    def install(self, site, manifest):
        version = manifest['version']
        release = self.releases / version
        staging = self.releases / ('.%s.partial' % version)
        self.releases.mkdir(parents=True, exist_ok=True)

        # недокачанные остатки других версий уже не пригодятся
        for path in self.releases.glob('.*.partial'):
            if path != staging:
                shutil.rmtree(path)
        staging.mkdir(exist_ok=True)

        old_version = self.current_version()
        old_manifest = self.local_manifest(old_version) or {'files': []}
        have = {
            item['sha256']: self.releases / old_version / item['path']
            for item in old_manifest['files']
        }

        missing = []
        reused = 0
        for item in manifest['files']:
            target = staging / item['path']
            if target.is_file():
                if digest(target) == item['sha256']:
                    continue  # скачан прошлым, прерванным запуском
                target.unlink()
            source = have.get(item['sha256'])
            # перечитываем и старый файл: карта памяти могла его испортить
            if source and source.is_file() and digest(source) == item['sha256']:
                target.parent.mkdir(parents=True, exist_ok=True)
                os.link(source, target)
                reused += 1
            else:
                missing.append(item)

        need = sum(item['size'] for item in missing)
        if shutil.disk_usage(self.releases).free < need + FREE_RESERVE:
            raise SyncError('Мало места на диске: нужно ещё %.0f МБ' % (need / 1048576))

        log('Без изменений: %d, скачать: %d (%.1f МБ)' % (reused, len(missing), need / 1048576))
        for number, item in enumerate(missing, 1):
            self.download(site, item, staging / item['path'])
            if number % 200 == 0:
                log('  скачано %d из %d' % (number, len(missing)))

        (staging / 'manifest.json').write_text(
            json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
        if self.legacy.is_dir():
            link = staging / 'old'
            if not link.is_symlink():
                link.symlink_to(Path('..') / '..' / 'legacy' / 'old')

        os.sync()  # на диске должно лежать всё до переключения
        if release.exists():
            shutil.rmtree(release)
        staging.rename(release)
        self.switch(version)
        self.save_state(previous=old_version)
        self.prune({version, old_version})

    @staticmethod
    def download(site, item, target):
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name('.' + target.name + '.part')
        value = hashlib.sha256()
        with open(part, 'wb') as fh:
            def write(chunk):
                fh.write(chunk)
                value.update(chunk)
            site.fetch('files/' + item['path'], item['size'], write)
        if value.hexdigest() != item['sha256']:
            part.unlink()
            raise SyncError('Файл не прошёл проверку: %s' % item['path'])
        part.replace(target)

    def prune(self, keep):
        for path in self.releases.iterdir():
            if path.name not in keep:
                shutil.rmtree(path)


# ---------- команды ----------

def update(table, site, force=False):
    """Возвращает True, если на стол поставлена новая версия."""
    manifest = site.manifest()
    version = manifest['version']
    current = table.current_version()
    installed = table.local_manifest(current)

    if version == current and installed:
        log('Обновлений нет (версия %s, героев: %s)' % (version, manifest['heroes']))
        return False
    if version == table.state().get('blocked') and not force:
        log('Версию %s откатили вручную — жду следующую.' % version)
        return False
    if installed and not force and manifest['heroes'] < installed['heroes'] * MIN_HEROES_RATIO:
        raise SyncError(
            'На сайте стало намного меньше героев (%s вместо %s). Похоже на сбой, стол '
            'не обновлён. Если всё верно, запустите с --force.'
            % (manifest['heroes'], installed['heroes']))

    log('Новая версия %s, героев: %s' % (version, manifest['heroes']))
    table.install(site, manifest)
    log('Стол обновлён.')
    return True


def rollback(table):
    current = table.current_version()
    previous = table.state().get('previous')
    if not previous or previous == current or not table.local_manifest(previous):
        raise SyncError('Предыдущей версии нет — откатываться не на что.')
    # сначала запрет, чтобы таймер не вернул откаченную версию
    table.save_state(blocked=current)
    table.switch(previous)
    log('Возвращена версия %s. Версия %s больше не установится сама.' % (previous, current))


def status(table):
    version = table.current_version()
    manifest = table.local_manifest(version)
    if not manifest:
        log('Версия на столе ещё не установлена.')
        return
    log('Версия:              %s' % version)
    log('Героев:              %s' % manifest['heroes'])
    log('Предыдущая версия:   %s' % (table.state().get('previous') or 'нет'))
    log('Раздел 2014–2021:    %s' % ('есть' if table.legacy.is_dir() else 'НЕТ'))


def main(argv=None):
    parser = argparse.ArgumentParser(description='Обновление сенсорного стола с сайта музея')
    parser.add_argument('--config', default=DEFAULT_CONFIG)
    parser.add_argument('--force', action='store_true')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--status', action='store_true')
    group.add_argument('--rollback', action='store_true')
    args = parser.parse_args(argv)

    try:
        config = configparser.ConfigParser(interpolation=None)
        if not config.read(args.config, encoding='utf-8') or 'table' not in config:
            raise SyncError('Не читается файл настроек %s' % args.config)
        options = config['table']
        table = Table(options.get('dir', '/opt/museum-table'))
        if args.status:
            status(table)
            return 0

        table.root.mkdir(parents=True, exist_ok=True)
        with open(table.root / '.lock', 'w') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SyncError('Обновление уже идёт.') from None
            if args.rollback:
                rollback(table)
            else:
                site = Site(options.get('site', ''), options.get('ca_file'))
                try:
                    update(table, site, force=args.force)
                finally:
                    site.close()
    except (SyncError, OSError) as error:
        print('ОШИБКА: %s' % error, file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
