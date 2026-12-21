"""Тесты страниц «Про музей» и «Історія музею»."""

from datetime import date

from django.test import TestCase
from django.urls import reverse

from apps.exhibits.models import Exhibit
from apps.locations.models import Location

from .models import (
    AboutPage, AnticorruptionDocument, AnticorruptionPage, EnergyDocument,
    EnergyPage, HistoryPage, PartnersPage,
)


class SingletonTests(TestCase):
    def test_about_page_is_single(self):
        first = AboutPage.load()
        second = AboutPage.load()

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(AboutPage.objects.count(), 1)

    def test_history_page_is_single(self):
        HistoryPage.load()
        HistoryPage.load()

        self.assertEqual(HistoryPage.objects.count(), 1)

    def test_saving_second_object_overwrites_first(self):
        AboutPage.load().save()
        page = AboutPage(title='Друга')
        page.save()

        self.assertEqual(AboutPage.objects.count(), 1)
        self.assertEqual(AboutPage.objects.first().title, 'Друга')


class PagesViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.location = Location.objects.create(
            name='Головний музей',
            address='вул. Гаванна, 4',
            schedule='Пн–Пт: 10:00 – 18:00',
            prices='<p>Квиток — 100 ₴</p>',
        )
        page = AboutPage.load()
        page.subtitle = 'Одеський історико-краєзнавчий музей'
        page.main_location = cls.location
        page.save()

        history = HistoryPage.load()
        history.title = 'Історія музею'
        history.body = '<p>Музей засновано давно.</p>'
        history.save()

        Exhibit.objects.create(
            title='Шолом', summary='Короткий опис', order=10,
        )

    def test_about_page(self):
        response = self.client.get(reverse('pages:about'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Про музей')
        self.assertContains(response, 'Одеський історико-краєзнавчий музей')
        # данные локации подтягиваются на страницу
        self.assertContains(response, 'вул. Гаванна, 4')
        self.assertContains(response, 'Квиток — 100 ₴')

    def test_about_page_shows_exhibits(self):
        response = self.client.get(reverse('pages:about'))

        self.assertContains(response, 'Шолом')
        self.assertEqual(len(response.context['exhibits']), 1)

    def test_about_page_hides_unpublished_exhibits(self):
        Exhibit.objects.create(title='Схований', is_published=False)

        response = self.client.get(reverse('pages:about'))

        self.assertNotContains(response, 'Схований')

    def test_history_page(self):
        response = self.client.get(reverse('pages:history'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Історія музею')
        self.assertContains(response, 'Музей засновано давно.')

class VisitorsViewTests(TestCase):
    """Страница «Відвідувачам»: график и контакты берутся из локаций."""

    @classmethod
    def setUpTestData(cls):
        cls.main = Location.objects.create(
            name='Одеський історико-краєзнавчий музей',
            slug='odeskyi-istoryko-kraieznavchyi-muzei',
            address='вул. Гаванна, 4',
            schedule='Пн–Пт: 10:00 – 18:00\nСб: 10:00 – 17:00',
            order=10,
        )
        cls.other = Location.objects.create(
            name='Музей Степова Україна',
            slug='muzei-stepova-ukraina',
            address='вул. Ланжеронівська 24-а',
            schedule='Пн–Пт: 10:00 – 18:00',
            order=20,
        )
        cls.hidden = Location.objects.create(
            name='Схована локація', is_published=False,
        )
        page = AboutPage.load()
        page.map_embed_url = 'https://maps.example/embed'
        page.save()

    def test_visitors_url(self):
        self.assertEqual(reverse('pages:visitors'), '/visitors/')

    def test_visitors_page_shows_locations_and_tickets(self):
        response = self.client.get(reverse('pages:visitors'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Відвідувачам')
        self.assertContains(response, 'Графік роботи')
        self.assertContains(response, self.main.name)
        self.assertContains(response, self.other.name)
        self.assertContains(response, 'вул. Гаванна, 4')
        self.assertContains(response, '10:00 – 18:00')
        self.assertContains(response, 'Ціни на квитки')
        self.assertContains(response, 'Правила відвідування')
        self.assertContains(response, 'Доступність')
        self.assertContains(response, 'https://maps.example/embed')
        self.assertNotContains(response, self.hidden.name)

    def test_visitors_page_shows_known_phones_and_email(self):
        response = self.client.get(reverse('pages:visitors'))

        self.assertContains(response, '+38 (048) 726-26-08')
        self.assertContains(response, 'orhmuseum@gmail.com')

    def test_visitors_page_uses_main_location_for_quick_info(self):
        response = self.client.get(reverse('pages:visitors'))

        self.assertEqual(response.context['main_location'], self.main)
        self.assertEqual(response.context['main_schedule'][0], 'Пн–Пт: 10:00 – 18:00')

    def test_visitors_page_works_without_locations(self):
        Location.objects.all().delete()

        response = self.client.get(reverse('pages:visitors'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Відвідувачам')
        self.assertContains(response, 'вул. Гаванна, 4')

    def test_navigation_links_to_visitors(self):
        response = self.client.get(reverse('pages:about'))

        self.assertContains(response, 'href="/visitors/"')


class AnticorruptionViewTests(TestCase):
    """Страница «Запобігання корупції»: документы по годам и контакты."""

    @classmethod
    def setUpTestData(cls):
        page = AnticorruptionPage.load()
        page.title = 'Запобігання корупції'
        page.lede = 'Прозорість та доброчесність.'
        page.report_phone = '+38 (048) 000-00-00'
        page.report_email = 'anticorruption@example.com'
        page.report_address = 'вул. Гаванна, 4'
        page.report_hours = 'Щосереди, 14:00–17:00'
        page.person_name = 'Іван Іванов'
        page.person_email = 'person@example.com'
        page.save()

        cls.doc_2025 = AnticorruptionDocument.objects.create(
            date=date(2025, 3, 15), title='Порядок повідомлення про корупцію',
        )
        cls.doc_2024 = AnticorruptionDocument.objects.create(
            date=date(2024, 11, 18), title='Декларація доброчесності музею',
        )
        cls.hidden = AnticorruptionDocument.objects.create(
            date=date(2025, 1, 1), title='Чернетка', is_published=False,
        )

    def test_url(self):
        self.assertEqual(reverse('pages:anticorruption'), '/anticorruption/')

    def test_page_shows_content_and_documents(self):
        response = self.client.get(reverse('pages:anticorruption'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Запобігання корупції')
        self.assertContains(response, 'Прозорість та доброчесність.')
        self.assertContains(response, 'Архів документів')
        self.assertContains(response, self.doc_2025.title)
        self.assertContains(response, self.doc_2024.title)
        self.assertContains(response, 'Щосереди, 14:00–17:00')
        self.assertContains(response, 'Іван Іванов')
        self.assertNotContains(response, self.hidden.title)

    def test_year_filter(self):
        response = self.client.get(reverse('pages:anticorruption') + '?year=2025')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.doc_2025.title)
        self.assertNotContains(response, self.doc_2024.title)

    def test_document_download_url(self):
        self.assertEqual(self.doc_2025.download_url, '')
        self.assertEqual(self.doc_2025.year, 2025)

    def test_page_works_without_documents(self):
        AnticorruptionDocument.objects.all().delete()

        response = self.client.get(reverse('pages:anticorruption'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Запобігання корупції')


class PartnersPageTests(TestCase):
    def test_url(self):
        self.assertEqual(reverse('pages:partners'), '/about/partners/')

    def test_page_shows_content(self):
        page = PartnersPage.load()
        page.title = 'Наукові партнери'
        page.lede = 'Установи, з якими співпрацює музей.'
        page.body = '<ul><li>Одеський національний університет</li></ul>'
        page.save()

        response = self.client.get(reverse('pages:partners'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Наукові партнери')
        self.assertContains(response, 'Установи, з якими співпрацює музей.')
        self.assertContains(response, 'Одеський національний університет')

    def test_page_is_single(self):
        PartnersPage.load()
        PartnersPage.load()

        self.assertEqual(PartnersPage.objects.count(), 1)


class EnergyPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        page = EnergyPage.load()
        page.title = 'Енергоменеджмент'
        page.lede = 'Документи енергетичної політики музею.'
        page.save()
        cls.published = EnergyDocument.objects.create(
            title='Декларація енергетичної політики',
            external_url='https://example.com/declaration.pdf',
            order=10,
        )
        cls.hidden = EnergyDocument.objects.create(
            title='Чернетка документа',
            is_published=False,
        )

    def test_url(self):
        self.assertEqual(reverse('pages:energy'), '/about/energy/')

    def test_page_shows_documents(self):
        response = self.client.get(reverse('pages:energy'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Енергоменеджмент')
        self.assertContains(response, 'Документи енергетичної політики музею.')
        self.assertContains(response, self.published.title)
        self.assertContains(response, self.published.external_url)
        self.assertNotContains(response, self.hidden.title)

    def test_document_download_url(self):
        self.assertEqual(
            self.published.download_url,
            'https://example.com/declaration.pdf',
        )

    def test_page_without_documents(self):
        EnergyDocument.objects.all().delete()

        response = self.client.get(reverse('pages:energy'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Документи незабаром з’являться.')

    def test_navigation_contains_new_sections(self):
        response = self.client.get(reverse('pages:about'))

        self.assertContains(response, reverse('pages:partners'))
        self.assertContains(response, reverse('pages:energy'))
