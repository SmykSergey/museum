"""Тести спільного попереднього перегляду чернеток."""

from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.events.models import Event
from apps.exhibits.models import Exhibit
from apps.heroes.models import Hero
from apps.locations.models import Location
from apps.news.models import NewsItem


class PreviewViewTests(TestCase):
    """Адміністратор бачить чернетку за ?preview=1, інші — ні."""

    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            username='editor', password='pass', is_staff=True,
        )
        now = timezone.now()
        cls.drafts = [
            NewsItem.objects.create(title='Чернетка новини', is_published=False),
            Event.objects.create(
                title='Чернетка події',
                starts_at=now + timedelta(days=1),
                is_published=False,
            ),
            Location.objects.create(name='Чернетка локації', is_published=False),
            Exhibit.objects.create(title='Чернетка експоната', is_published=False),
            Hero.objects.create(full_name='Чернетка героя', is_published=False),
        ]

    def test_staff_sees_draft_in_preview(self):
        self.client.force_login(self.staff)
        for draft in self.drafts:
            with self.subTest(draft=draft):
                response = self.client.get(draft.get_absolute_url(), {'preview': '1'})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'Попередній перегляд')

    def test_staff_without_preview_flag_gets_404_for_draft(self):
        self.client.force_login(self.staff)
        for draft in self.drafts:
            with self.subTest(draft=draft):
                response = self.client.get(draft.get_absolute_url())
                self.assertEqual(response.status_code, 404)

    def test_anonymous_cannot_use_preview(self):
        for draft in self.drafts:
            with self.subTest(draft=draft):
                response = self.client.get(draft.get_absolute_url(), {'preview': '1'})
                self.assertEqual(response.status_code, 404)

    def test_regular_user_cannot_use_preview(self):
        user = get_user_model().objects.create_user(username='guest', password='pass')
        self.client.force_login(user)
        for draft in self.drafts:
            with self.subTest(draft=draft):
                response = self.client.get(draft.get_absolute_url(), {'preview': '1'})
                self.assertEqual(response.status_code, 404)

    def test_published_page_has_no_preview_banner(self):
        published = NewsItem.objects.create(title='Опублікована новина')
        response = self.client.get(published.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Попередній перегляд')


class AdminPreviewTests(TestCase):
    """Кнопка «Зберегти й переглянути» на формах адмінки."""

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser(
            username='root', email='root@example.com', password='pass',
        )

    def setUp(self):
        self.client.force_login(self.user)

    def news_payload(self, **overrides):
        data = {
            'title_uk': 'Новина з адмінки',
            'title_en': '',
            'summary_uk': 'Опис',
            'summary_en': '',
            'published_at_0': '2026-12-20',
            'published_at_1': '12:00:00',
            'body_uk': '<p>Текст</p>',
            'body_en': '',
            'photos-TOTAL_FORMS': '0',
            'photos-INITIAL_FORMS': '0',
            'photos-MIN_NUM_FORMS': '0',
            'photos-MAX_NUM_FORMS': '1000',
        }
        data.update(overrides)
        return data

    def test_news_add_page_has_preview_button(self):
        response = self.client.get(reverse('admin:news_newsitem_add'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="_preview"')
        self.assertContains(response, 'Зберегти чернетку й переглянути')

    def test_news_preview_saves_draft_and_opens_preview(self):
        response = self.client.post(
            reverse('admin:news_newsitem_add'),
            self.news_payload(
                is_published='on',
                _preview='Зберегти чернетку й переглянути',
            ),
        )

        self.assertEqual(response.status_code, 302)
        item = NewsItem.objects.get(title_uk='Новина з адмінки')
        self.assertFalse(item.is_published)

        parsed = urlparse(response.url)
        self.assertEqual(parsed.path, item.get_absolute_url())
        params = parse_qs(parsed.query)
        self.assertEqual(params['preview'], ['1'])
        self.assertEqual(
            params['back'][0],
            reverse('admin:news_newsitem_change', args=[item.pk]),
        )

        preview = self.client.get(response.url)
        self.assertEqual(preview.status_code, 200)
        self.assertContains(preview, 'Новина з адмінки')
        self.assertContains(preview, 'Повернутися до редагування')
        self.assertContains(
            preview,
            'href="%s"' % reverse('admin:news_newsitem_change', args=[item.pk]),
        )

    def test_news_change_preview_updates_and_redirects(self):
        item = NewsItem.objects.create(title='Стара назва', slug='stara-nazva')

        response = self.client.post(
            reverse('admin:news_newsitem_change', args=[item.pk]),
            self.news_payload(
                slug=item.slug,
                title_uk='Нова назва',
                _preview='Зберегти й переглянути',
            ),
        )

        self.assertEqual(response.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.title, 'Нова назва')
        self.assertEqual(urlparse(response.url).path, item.get_absolute_url())

    def test_event_preview_redirects_to_preview(self):
        response = self.client.post(
            reverse('admin:events_event_add'),
            {
                'title_uk': 'Подія з адмінки',
                'title_en': '',
                'summary_uk': '',
                'summary_en': '',
                'location': '',
                'starts_at_0': '2026-12-21',
                'starts_at_1': '12:00:00',
                'ends_at_0': '',
                'ends_at_1': '',
                'body_uk': '',
                'body_en': '',
                'is_published': 'on',
                '_preview': 'Зберегти чернетку й переглянути',
            },
        )

        self.assertEqual(response.status_code, 302)
        event = Event.objects.get(title_uk='Подія з адмінки')
        self.assertFalse(event.is_published)
        self.assertEqual(urlparse(response.url).path, event.get_absolute_url())
        self.assertEqual(parse_qs(urlparse(response.url).query)['preview'], ['1'])

    def test_other_admin_forms_have_no_preview_button(self):
        response = self.client.get(
            reverse('admin:auth_user_change', args=[self.user.pk]),
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="_preview"')


@override_settings(DEBUG=False)
class Custom404Tests(TestCase):
    """Неизвестный URL отдаёт брендированную 404-страницу сайта."""

    def test_unknown_url_renders_custom_404(self):
        response = self.client.get('/no-such-page/')

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, 'Сторінку не знайдено', status_code=404)
        self.assertContains(response, 'На головну', status_code=404)
        self.assertContains(response, 'Герої не вмирають', status_code=404)
        self.assertNotContains(response, 'Traceback', status_code=404)
        self.assertTemplateUsed(response, '404.html')
