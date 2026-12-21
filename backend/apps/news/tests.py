"""Тесты модели новостей."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import NewsItem, NewsPhoto


class NewsItemModelTests(TestCase):
    def test_slug_generated_from_title(self):
        item = NewsItem.objects.create(title='Відкриття виставки')

        self.assertEqual(item.slug, 'vidkryttia-vystavky')

    def test_slug_is_unique(self):
        NewsItem.objects.create(title='Відкриття виставки')
        second = NewsItem.objects.create(title='Відкриття виставки')

        self.assertEqual(second.slug, 'vidkryttia-vystavky-2')

    def test_published_hides_unpublished(self):
        NewsItem.objects.create(title='Чернетка', is_published=False)
        published = NewsItem.objects.create(title='Опублікована')

        self.assertEqual(list(NewsItem.objects.published()), [published])

    def test_recent_sorts_newest_first(self):
        now = timezone.now()
        old = NewsItem.objects.create(title='Стара', published_at=now - timedelta(days=10))
        new = NewsItem.objects.create(title='Нова', published_at=now)

        self.assertEqual(list(NewsItem.objects.recent()), [new, old])

    def test_recent_excludes_unpublished(self):
        NewsItem.objects.create(title='Чернетка', is_published=False)

        self.assertEqual(NewsItem.objects.recent().count(), 0)

    def test_str(self):
        item = NewsItem.objects.create(title='Відкриття виставки')

        self.assertEqual(str(item), 'Відкриття виставки')


class NewsViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        now = timezone.now()
        for i in range(7):
            NewsItem.objects.create(
                title='Новина %s' % i,
                summary='Опис %s' % i,
                published_at=now - timedelta(days=i),
            )
        cls.draft = NewsItem.objects.create(title='Чернетка', is_published=False)

    def test_list_page(self):
        response = self.client.get(reverse('news:list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Новина 0')
        self.assertNotContains(response, 'Чернетка')

    def test_list_is_paginated(self):
        response = self.client.get(reverse('news:list'))

        self.assertTrue(response.context['is_paginated'])
        self.assertEqual(len(response.context['news_list']), 6)

    def test_second_page(self):
        response = self.client.get(reverse('news:list'), {'page': 2})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['news_list']), 1)

    def test_list_sorted_newest_first(self):
        response = self.client.get(reverse('news:list'))

        self.assertEqual(response.context['news_list'][0].title, 'Новина 0')

    def test_detail_page(self):
        item = NewsItem.objects.get(title='Новина 0')
        response = self.client.get(item.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Новина 0')

    def test_detail_hides_unpublished(self):
        response = self.client.get(self.draft.get_absolute_url())

        self.assertEqual(response.status_code, 404)

    def test_unknown_news_returns_404(self):
        response = self.client.get('/news/nesnuyucha-novyna/')

        self.assertEqual(response.status_code, 404)

    def test_detail_shows_neighbors(self):
        item = NewsItem.objects.get(title='Новина 1')
        previous = NewsItem.objects.get(title='Новина 0')
        following = NewsItem.objects.get(title='Новина 2')

        response = self.client.get(item.get_absolute_url())

        self.assertContains(response, previous.get_absolute_url())
        self.assertContains(response, following.get_absolute_url())


class NewsPhotoGalleryTests(TestCase):
    """Галерея новости: первое фото — главное, остальные в галерее."""

    def setUp(self):
        self.item = NewsItem.objects.create(title='Тестова новина')

    def add_photo(self, name, order):
        return NewsPhoto.objects.create(
            news=self.item, image='news/test/%s' % name, order=order,
        )

    def test_main_photo_is_first_by_order(self):
        self.add_photo('2.jpg', 2)
        self.add_photo('1.jpg', 1)

        self.assertTrue(self.item.main_photo.image.name.endswith('1.jpg'))

    def test_gallery_excludes_main_photo(self):
        self.add_photo('1.jpg', 0)
        self.add_photo('2.jpg', 1)
        self.add_photo('3.jpg', 2)

        names = [photo.image.name for photo in self.item.gallery]
        self.assertEqual(len(names), 2)
        self.assertTrue(all(not name.endswith('1.jpg') for name in names))

    def test_no_photos(self):
        self.assertIsNone(self.item.main_photo)
        self.assertEqual(self.item.gallery, [])

    def test_thumb_url_falls_back_to_image(self):
        photo = self.add_photo('1.jpg', 0)

        self.assertEqual(photo.thumb_url, photo.image.url)

    def test_gallery_rendered_on_detail_page(self):
        self.add_photo('1.jpg', 0)
        self.add_photo('2.jpg', 1)
        self.add_photo('3.jpg', 2)

        response = self.client.get(self.item.get_absolute_url())

        html = response.content.decode()
        self.assertEqual(html.count('class="post-photo"'), 3)
        self.assertIn('news/test/1.jpg', html)

    def test_single_photo_shown_without_gallery(self):
        self.add_photo('1.jpg', 0)

        response = self.client.get(self.item.get_absolute_url())

        html = response.content.decode()
        self.assertEqual(html.count('class="post-photo"'), 1)

    def test_detail_shows_main_photo(self):
        self.add_photo('1.jpg', 0)

        response = self.client.get(self.item.get_absolute_url())

        self.assertContains(response, 'news/test/1.jpg')
