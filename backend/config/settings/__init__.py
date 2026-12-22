"""Выбор настроек по DJANGO_ENV.

Импорт base загружает backend/.env до чтения DJANGO_ENV, поэтому значение
из .env тоже работает. Неизвестное окружение — ошибка запуска, а не dev.
"""

import os

from django.core.exceptions import ImproperlyConfigured

# base загружает .env (BASE_DIR / '.env') и должен импортироваться до чтения
# DJANGO_ENV. dev/prod ниже повторно импортируют уже загруженный base.
from .base import *  # noqa: F401,F403

env = os.getenv('DJANGO_ENV', 'dev')

if env == 'prod':
    from .prod import *  # noqa: F401,F403
elif env == 'dev':
    from .dev import *  # noqa: F401,F403
else:
    raise ImproperlyConfigured(
        f'DJANGO_ENV должен быть "dev" или "prod", получено: {env!r}'
    )
