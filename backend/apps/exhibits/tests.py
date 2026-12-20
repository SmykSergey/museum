"""Тесты экспонатов."""

from django.test import TestCase
from django.urls import reverse

from .models import Exhibit


class ExhibitModelTests(TestCase):
    def test_slug_generated_from_title(self):
        exhibit = Exhibit.objects.create(title='Шолом типу «Моріон»')

        self.assertEqual(exhibit.slug, 'sholom-typu-morion')

    def test_slug_is_unique(self):
        Exhibit.objects.create(title='Шолом')
        second = Exhibit.objects.create(title='Шолом')

        self.assertEqual(second.slug, 'sholom-2')

    def test_ordering_by_order(self):
        second = Exhibit.objects.create(title='Другий', order=20)
        first = Exhibit.objects.create(title='Перший', order=10)

        self.assertEqual(list(Exhibit.objects.all()), [first, second])

    def test_str(self):
        exhibit = Exhibit.objects.create(title='Шолом')

        self.assertEqual(str(exhibit), 'Шолом')


class ExhibitViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.exhibit = Exhibit.objects.create(
            title='Шолом типу «Моріон»',
            summary='Зразок захисного озброєння',
            body='<p>Детальний опис експоната.</p>',
        )
        cls.hidden = Exhibit.objects.create(title='Схований', is_published=False)

    def test_detail_page(self):
        response = self.client.get(self.exhibit.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Шолом типу «Моріон»')
        self.assertContains(response, 'Детальний опис експоната.')

    def test_detail_hides_unpublished(self):
        response = self.client.get(self.hidden.get_absolute_url())

        self.assertEqual(response.status_code, 404)

    def test_unknown_exhibit_returns_404(self):
        response = self.client.get('/exhibits/nesnuyuchyi/')

        self.assertEqual(response.status_code, 404)


class ExhibitListViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.first = Exhibit.objects.create(
            title='Шолом', category='Зброя', summary='Захисний шолом', order=10,
        )
        cls.second = Exhibit.objects.create(
            title='Монета', category='Нумізматика', summary='Срібна монета', order=20,
        )
        cls.hidden = Exhibit.objects.create(
            title='Схований', category='Зброя', is_published=False,
        )

    def test_url(self):
        self.assertEqual(reverse('exhibits:list'), '/exhibits/')

    def test_list_page_shows_published(self):
        response = self.client.get(reverse('exhibits:list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Шолом')
        self.assertContains(response, 'Монета')
        self.assertNotContains(response, 'Схований')

    def test_search(self):
        response = self.client.get(reverse('exhibits:list') + '?q=монет')

        self.assertContains(response, 'Монета')
        self.assertNotContains(response, 'Шолом')

    def test_category_filter(self):
        response = self.client.get(reverse('exhibits:list') + '?category=Зброя')

        self.assertContains(response, 'Шолом')
        self.assertNotContains(response, 'Монета')

    def test_total_shows_filtered_count(self):
        response = self.client.get(reverse('exhibits:list') + '?category=Зброя')

        self.assertEqual(response.context['total'], 1)

    def test_pagination_keeps_filters(self):
        for i in range(10):
            Exhibit.objects.create(title='Експонат %s' % i, category='Зброя')

        response = self.client.get(reverse('exhibits:list') + '?q=Експонат&category=Зброя')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'page=2')
        self.assertContains(response, 'category=')
        self.assertContains(response, 'q=')
