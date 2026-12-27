"""Обновление стола целиком: сборка → сайт → скрипт для Raspberry Pi."""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management import CommandError, call_command
from django.test import LiveServerTestCase, SimpleTestCase

from apps.heroes.models import Branch, Hero, HeroPhoto

from .builder import BUNDLED_DESIGN_DIR, KioskBuilder
from .tests import make_image

SCRIPT = Path(settings.BASE_DIR).parent / 'deploy' / 'raspberry' / 'museum_table_sync.py'
spec = importlib.util.spec_from_file_location('museum_table_sync', SCRIPT)
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class TableSyncTests(LiveServerTestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.build_dir = self.tmp / 'dist' / 'kiosk'
        override = self.settings(
            MEDIA_ROOT=str(self.tmp / 'media'),
            KIOSK_DESIGN_DIR=str(BUNDLED_DESIGN_DIR),
            KIOSK_BUILD_DIR=str(self.build_dir),
            KIOSK_LEGACY_DIR='',
        )
        override.enable()
        self.addCleanup(override.disable)

        self.branch = Branch.objects.create(name='Збройні Сили України')
        self.heroes = [self.add_hero('Герой %s' % letter) for letter in 'АБВГД']
        self.build()

        self.root = self.tmp / 'table'
        (self.root / 'legacy' / 'old').mkdir(parents=True)
        (self.root / 'legacy' / 'old' / 'start.html').write_text('2014', encoding='utf-8')
        self.config = self.tmp / 'table.conf'
        self.config.write_text(
            '[table]\nsite = %s\ndir = %s\n' % (self.live_server_url, self.root),
            encoding='utf-8')
        self.table = sync.Table(self.root)

    def add_hero(self, name, color='red'):
        hero = Hero.objects.create(full_name=name, branch=self.branch, birth_raion='Одеський')
        make_image(self.tmp / 'media' / 'heroes' / hero.slug / '1.jpg', color)
        HeroPhoto.objects.create(hero=hero, image='heroes/%s/1.jpg' % hero.slug)
        return hero

    def build(self):
        return KioskBuilder(self.build_dir).build()

    def run_sync(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sync.main(['--config', str(self.config), *args])
        return code, out.getvalue() + err.getvalue()

    def on_table(self, hero):
        page = self.root / 'current' / '2022' / 'detail' / ('detail_%s.html' % hero.slug)
        return page.exists()

    # ---------- обычная работа ----------

    def test_first_sync_installs_everything(self):
        code, output = self.run_sync()

        self.assertEqual(code, 0, output)
        self.assertTrue(all(self.on_table(hero) for hero in self.heroes))
        self.assertEqual((self.root / 'current/old/start.html').read_text(), '2014')
        manifest = json.loads((self.root / 'current/manifest.json').read_text(encoding='utf-8'))
        for item in manifest['files']:
            self.assertEqual(sync.digest(self.root / 'current' / item['path']), item['sha256'])

    def test_new_hero_appears_and_only_changes_are_downloaded(self):
        self.run_sync()
        hero = self.add_hero('Новий Герой', 'blue')
        self.build()

        code, output = self.run_sync()

        self.assertEqual(code, 0, output)
        self.assertTrue(self.on_table(hero))
        before = len(json.loads(
            (self.root / 'current/manifest.json').read_text(encoding='utf-8'))['files'])
        downloaded = int(output.split('скачать: ')[1].split()[0])
        self.assertLess(downloaded, before / 2)

    def test_unpublished_hero_disappears(self):
        self.run_sync()
        hero = self.heroes[0]
        hero.is_published = False
        hero.save()
        self.build()

        self.assertEqual(self.run_sync()[0], 0)
        self.assertFalse(self.on_table(hero))

    def test_nothing_to_do_when_version_is_the_same(self):
        self.run_sync()
        self.build()  # пересборка без изменений не меняет версию

        code, output = self.run_sync()

        self.assertEqual(code, 0)
        self.assertIn('Обновлений нет', output)

    # ---------- сбои ----------

    def test_corrupted_file_keeps_old_version_and_next_run_recovers(self):
        self.run_sync()
        before = self.table.current_version()
        hero = self.add_hero('Новий Герой', 'blue')
        self.build()
        page = self.build_dir / '2022' / 'detail' / ('detail_%s.html' % hero.slug)
        good = page.read_bytes()
        page.write_bytes(b'x' * len(good))

        code, output = self.run_sync()

        self.assertEqual(code, 1)
        self.assertIn('не прошёл проверку', output)
        self.assertEqual(self.table.current_version(), before)

        page.write_bytes(good)
        self.assertEqual(self.run_sync()[0], 0)
        self.assertTrue(self.on_table(hero))

    def test_site_unavailable_keeps_table_working(self):
        self.run_sync()
        before = self.table.current_version()
        self.config.write_text(
            '[table]\nsite = http://127.0.0.1:9\ndir = %s\n' % self.root, encoding='utf-8')

        code, output = self.run_sync()

        self.assertEqual(code, 1)
        self.assertIn('Нет связи', output)
        self.assertEqual(self.table.current_version(), before)

    def test_damaged_local_file_is_downloaded_again(self):
        self.run_sync()
        style = self.root / 'current' / 'style.css'
        style.write_bytes(b'broken')
        self.add_hero('Новий Герой', 'blue')
        self.build()

        self.assertEqual(self.run_sync()[0], 0)
        self.assertEqual(
            (self.root / 'current/style.css').read_bytes(),
            (BUNDLED_DESIGN_DIR / 'style.css').read_bytes())

    def test_mass_disappearance_needs_force(self):
        self.run_sync()
        Hero.objects.exclude(pk=self.heroes[0].pk).delete()
        self.build()

        code, output = self.run_sync()
        self.assertEqual(code, 1)
        self.assertIn('намного меньше', output)
        self.assertTrue(self.on_table(self.heroes[1]))

        self.assertEqual(self.run_sync('--force')[0], 0)
        self.assertFalse(self.on_table(self.heroes[1]))

    def test_rollback_is_not_undone_by_timer(self):
        self.run_sync()
        first = self.table.current_version()
        hero = self.add_hero('Новий Герой', 'blue')
        self.build()
        self.run_sync()

        self.assertEqual(self.run_sync('--rollback')[0], 0)
        self.assertEqual(self.table.current_version(), first)
        self.run_sync()
        self.assertEqual(self.table.current_version(), first)

        # следующая версия ставится как обычно
        self.add_hero('Ще Герой', 'green')
        self.build()
        self.run_sync()
        self.assertTrue(self.on_table(hero))

    def test_only_current_and_previous_versions_are_kept(self):
        for number in range(4):
            self.add_hero('Герой %s' % number)
            self.build()
            self.assertEqual(self.run_sync()[0], 0)

        self.assertEqual(len(os.listdir(self.root / 'releases')), 2)

    # ---------- сервер ----------

    def test_failed_build_keeps_previous_version(self):
        manifest = (self.build_dir / 'manifest.json').read_bytes()
        with self.settings(KIOSK_DESIGN_DIR=str(self.tmp / 'nothing')):
            with self.assertRaises(CommandError):
                call_command('build_kiosk', out=str(self.build_dir), stdout=io.StringIO())
        self.assertEqual((self.build_dir / 'manifest.json').read_bytes(), manifest)

    def test_if_changed(self):
        def build():
            out = io.StringIO()
            call_command('build_kiosk', out=str(self.build_dir), if_changed=True, stdout=out)
            return out.getvalue()

        self.assertIn('Изменений нет', build())
        self.branch.name = 'Нова назва'
        self.branch.save()
        self.assertIn('Готово', build())

    def test_new_branch_gets_button(self):
        self.branch = Branch.objects.create(name='Волонтерський рух')
        self.add_hero('Волонтер')
        self.build()

        page = (self.build_dir / 'start_2022.html').read_text(encoding='utf-8')
        self.assertIn('href="preview_volunteers.html"', page)
        self.assertIn('--branch-count: 2', page)

    def test_2014_heroes_do_not_get_into_2022_section(self):
        hero = Hero.objects.create(full_name='Герой АТО', period='2014', branch=self.branch)
        self.build()
        self.assertNotIn(hero.slug, (self.build_dir / 'soldiers_data.js').read_text('utf-8'))

    def test_api_does_not_leave_build_folder(self):
        (self.build_dir.parent / 'secret.txt').write_text('secret')
        for path in ('../secret.txt', '..%2Fsecret.txt', '/etc/passwd', '%2Fetc/passwd', ''):
            response = self.client.get('/api/v1/kiosk/files/' + path)
            self.assertEqual(response.status_code, 404, path)

    def test_manifest_404_when_not_built(self):
        shutil.rmtree(self.build_dir)
        self.assertEqual(self.client.get('/api/v1/kiosk/manifest/').status_code, 404)


class ManifestCheckTests(SimpleTestCase):
    def manifest(self, *extra):
        files = [
            {'path': path, 'size': 1, 'sha256': 'a' * 64}
            for path in (*sync.REQUIRED, *extra)
        ]
        return {'version': sync.bundle_version(files), 'heroes': 1, 'files': files}

    def test_valid(self):
        sync.check_manifest(self.manifest('2022/Збройні Сили України/x/1.jpg'))

    def test_dangerous_paths_are_rejected(self):
        for path in ('../x', '/etc/x', 'a/../../x', 'a//b', './x', '.hidden', 'a\\b', 'old/x', ''):
            with self.subTest(path), self.assertRaises(sync.SyncError):
                sync.check_manifest(self.manifest(path))

    def test_tampered_list_is_rejected(self):
        data = self.manifest()
        data['files'][0]['sha256'] = 'b' * 64
        with self.assertRaises(sync.SyncError):
            sync.check_manifest(data)

    def test_plain_http_is_refused(self):
        with self.assertRaises(sync.SyncError):
            sync.Site('http://museum.example.com')
