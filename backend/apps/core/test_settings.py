"""Тесты выбора dev/prod настроек по DJANGO_ENV."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

BACKEND_DIR = Path(__file__).resolve().parents[2]


def clean_env(**overrides):
    env = os.environ.copy()
    for key in (
        'DJANGO_ENV',
        'DJANGO_SETTINGS_MODULE',
        'DEBUG',
        'SECRET_KEY',
        'ALLOWED_HOSTS',
        'CSRF_TRUSTED_ORIGINS',
        'POSTGRES_DB',
        'POSTGRES_USER',
        'POSTGRES_PASSWORD',
        'POSTGRES_HOST',
        'POSTGRES_PORT',
    ):
        env.pop(key, None)
    env.update(overrides)
    return env


class SettingsSelectionTests(SimpleTestCase):
    def test_dotenv_selects_prod(self):
        with tempfile.TemporaryDirectory() as tmp:
            backend = Path(tmp) / 'backend'
            shutil.copytree(
                BACKEND_DIR / 'config',
                backend / 'config',
                ignore=shutil.ignore_patterns('__pycache__'),
            )
            (backend / '.env').write_text(
                'DJANGO_ENV=prod\n'
                'SECRET_KEY=test-secret\n'
                'ALLOWED_HOSTS=example.test\n',
                encoding='utf-8',
            )

            result = subprocess.run(
                [
                    sys.executable,
                    '-c',
                    'import config.settings as s; print(s.DEBUG); print(s.ALLOWED_HOSTS)',
                ],
                cwd=backend,
                env=clean_env(PYTHONPATH=str(backend)),
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.strip().splitlines()[-2:],
            ['False', "['example.test']"],
        )

    def test_unknown_django_env_fails(self):
        result = subprocess.run(
            [sys.executable, '-c', 'import config.settings'],
            cwd=BACKEND_DIR,
            env=clean_env(DJANGO_ENV='staging', PYTHONPATH=str(BACKEND_DIR)),
            capture_output=True,
            text=True,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn('DJANGO_ENV', result.stderr)

    def test_default_is_dev_without_env_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            backend = Path(tmp) / 'backend'
            shutil.copytree(
                BACKEND_DIR / 'config',
                backend / 'config',
                ignore=shutil.ignore_patterns('__pycache__'),
            )

            result = subprocess.run(
                [
                    sys.executable,
                    '-c',
                    'import config.settings as s; print(s.DEBUG)',
                ],
                cwd=backend,
                env=clean_env(PYTHONPATH=str(backend)),
                capture_output=True,
                text=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'True')
