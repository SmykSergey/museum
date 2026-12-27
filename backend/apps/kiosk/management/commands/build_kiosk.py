"""Собирает папку киоска из данных сайта.

    python manage.py build_kiosk                    # в dist/kiosk
    python manage.py build_kiosk --out /media/tablet/kiosk
    python manage.py build_kiosk --photos original  # без сжатия
    python manage.py build_kiosk --if-changed       # только если данные поменялись
    python manage.py build_kiosk --clean            # пересжать все фото заново
"""

import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.kiosk.builder import KioskBuilder, KioskBuildError


class Command(BaseCommand):
    help = 'Собирает офлайн-бандл киоска (страницы, фото, data.json)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--out', default=settings.KIOSK_BUILD_DIR,
            help='Папка для сборки',
        )
        parser.add_argument(
            '--photos', default='optimized', choices=['optimized', 'original'],
            help='Сжимать фото под экран стола или копировать как есть',
        )
        parser.add_argument('--max-size', type=int, default=1400,
                            help='Максимальная сторона фото при сжатии, px')
        parser.add_argument('--quality', type=int, default=82,
                            help='Качество JPEG при сжатии')
        parser.add_argument('--clean', action='store_true',
                            help='Сбросить кэш сжатых фото (сама сборка всегда идёт с нуля)')
        parser.add_argument('--if-changed', action='store_true',
                            help='Ничего не делать, если с прошлой сборки данные не менялись')
        parser.add_argument('--no-legacy', action='store_true',
                            help='Не включать раздел 2014–2021 из KIOSK_LEGACY_DIR')
        parser.add_argument('--zip', action='store_true',
                            help='Дополнительно упаковать сборку в архив рядом с папкой')

    def handle(self, *args, **options):
        out = Path(options['out'])

        builder = KioskBuilder(
            out_dir=out,
            photos=options['photos'],
            max_size=options['max_size'],
            quality=options['quality'],
            with_legacy=not options['no_legacy'],
            verbose=self.stdout.write,
        )
        archive = out.with_suffix('.zip')

        if options['if_changed'] and builder.is_current():
            if not options['zip'] or archive.exists():
                self.stdout.write('Изменений нет, сборка актуальна.')
                return

        if options['clean'] and builder.cache.exists():
            shutil.rmtree(builder.cache)

        self.stdout.write('Сборка киоска → %s' % out)
        self.stdout.write('Фото: %s' % options['photos'])
        self.stdout.write('')

        try:
            stats = builder.build()
        except KioskBuildError as error:
            raise CommandError('%s\nПредыдущая сборка не изменена.' % error) from error

        total = sum(p.stat().st_size for p in out.rglob('*') if p.is_file())
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('Готово:'))
        self.stdout.write('  героев: %s' % stats['heroes'])
        self.stdout.write('  фото сжато: %s (взято готовых: %s)' % (stats['photos'], stats['skipped']))
        self.stdout.write('  файлов в сборке: %s' % stats['files'])
        self.stdout.write('  размер: %.1f МБ' % (total / 1048576))
        if stats.get('broken'):
            self.stdout.write(self.style.WARNING(
                '  битых или пустых фото: %s' % stats['broken']))
        self.stdout.write('  версия: %s' % stats['version'])

        if options['zip']:
            import zipfile

            self.stdout.write('')
            self.stdout.write('Упаковка в %s ...' % archive)
            # пишем рядом и подменяем: скачивающий не увидит недописанный архив
            partial = archive.with_suffix('.zip.part')
            with zipfile.ZipFile(partial, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
                for path in sorted(out.rglob('*')):
                    if path.is_file():
                        zf.write(path, path.relative_to(out).as_posix())
            partial.replace(archive)
            self.stdout.write('  архив: %.1f МБ' % (archive.stat().st_size / 1048576))
        self.stdout.write('  папка: %s' % out)
