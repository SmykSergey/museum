"""Тесты библиотеки."""

from django.test import TestCase
from django.urls import reverse

from .models import LibraryArticle, LibraryIssue


class LibraryIssueTests(TestCase):
    def test_display_title_default(self):
        issue = LibraryIssue.objects.create(number=1)

        self.assertEqual(issue.display_title, 'Вісник музею')

    def test_display_title_custom(self):
        issue = LibraryIssue.objects.create(number=1, title='Спецвипуск')

        self.assertEqual(issue.display_title, 'Спецвипуск')

    def test_download_url_from_file(self):
        issue = LibraryIssue.objects.create(number=1, file='library/visnyk-01.pdf')

        self.assertTrue(issue.download_url.endswith('visnyk-01.pdf'))

    def test_download_url_from_external_link(self):
        issue = LibraryIssue.objects.create(
            number=1, external_url='https://example.com/visnyk.pdf',
        )

        self.assertEqual(issue.download_url, 'https://example.com/visnyk.pdf')

    def test_download_url_empty(self):
        issue = LibraryIssue.objects.create(number=1)

        self.assertEqual(issue.download_url, '')

    def test_ordering_newest_first(self):
        first = LibraryIssue.objects.create(number=1)
        second = LibraryIssue.objects.create(number=2)

        self.assertEqual(list(LibraryIssue.objects.all()), [second, first])


class LibraryViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for number in range(1, 23):
            LibraryIssue.objects.create(number=number, title='Вісник музею')
        cls.hidden = LibraryIssue.objects.create(number=99, is_published=False)

    def test_list_page(self):
        response = self.client.get(reverse('library:list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '№22')
        self.assertNotContains(response, '№99')

    def test_search_by_number(self):
        response = self.client.get(reverse('library:list'), {'q': '5'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['issues']), 1)
        self.assertEqual(response.context['issues'][0].number, 5)

    def test_search_by_title(self):
        LibraryIssue.objects.create(number=50, title='Спецвипуск про Одесу')

        response = self.client.get(reverse('library:list'), {'q': 'спецвипуск'})

        self.assertEqual(len(response.context['issues']), 1)

    def test_search_without_results(self):
        response = self.client.get(reverse('library:list'), {'q': 'неіснуючий'})

        self.assertEqual(len(response.context['issues']), 0)
        self.assertContains(response, 'не знайдено')

    def test_list_is_paginated_when_many_issues(self):
        for number in range(100, 110):
            LibraryIssue.objects.create(number=number)

        response = self.client.get(reverse('library:list'))

        self.assertTrue(response.context['is_paginated'])
        self.assertEqual(len(response.context['issues']), 24)

class LibraryArticleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.issue = LibraryIssue.objects.create(number=1)

    def test_download_url_from_file(self):
        article = LibraryArticle.objects.create(
            issue=self.issue, title='Стаття', file='library/articles/a.pdf',
        )

        self.assertTrue(article.download_url.endswith('a.pdf'))

    def test_download_url_from_external_link(self):
        article = LibraryArticle.objects.create(
            issue=self.issue, title='Стаття',
            external_url='https://example.com/article.pdf',
        )

        self.assertEqual(article.download_url, 'https://example.com/article.pdf')

    def test_download_url_empty(self):
        article = LibraryArticle.objects.create(issue=self.issue, title='Стаття')

        self.assertEqual(article.download_url, '')

    def test_articles_are_ordered_by_order(self):
        second = LibraryArticle.objects.create(
            issue=self.issue, title='Друга', order=20,
        )
        first = LibraryArticle.objects.create(
            issue=self.issue, title='Перша', order=10,
        )

        self.assertEqual(list(self.issue.articles.all()), [first, second])

    def test_issue_absolute_url(self):
        self.issue.number = 7
        self.issue.save()

        self.assertEqual(self.issue.get_absolute_url(), '/library/7/')


class LibraryIssueDetailTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.issue1 = LibraryIssue.objects.create(number=1)
        cls.issue2 = LibraryIssue.objects.create(
            number=2,
            title='Другий випуск',
            external_url='https://example.com/issue-2.pdf',
        )
        cls.issue3 = LibraryIssue.objects.create(number=3)
        cls.article1 = LibraryArticle.objects.create(
            issue=cls.issue2,
            title='Археологія Одеси',
            author='Іван Петренко',
            pages='5–14',
            order=10,
        )
        cls.article2 = LibraryArticle.objects.create(
            issue=cls.issue2,
            title='Історія музею',
            author='Марія Коваль',
            pages='15–20',
            order=20,
        )
        cls.hidden = LibraryIssue.objects.create(number=99, is_published=False)

    def test_detail_page(self):
        response = self.client.get(reverse('library:detail', args=[2]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Другий випуск')
        self.assertContains(response, '№02')
        self.assertContains(response, 'Археологія Одеси')
        self.assertContains(response, 'Іван Петренко')
        self.assertContains(response, 'Історія музею')
        self.assertContains(response, 'Завантажити випуск')
        self.assertContains(response, 'https://example.com/issue-2.pdf')

    def test_detail_hides_unpublished_issue(self):
        response = self.client.get(reverse('library:detail', args=[99]))

        self.assertEqual(response.status_code, 404)

    def test_detail_unknown_issue_returns_404(self):
        response = self.client.get(reverse('library:detail', args=[1000]))

        self.assertEqual(response.status_code, 404)

    def test_search_by_article_title(self):
        response = self.client.get(
            reverse('library:detail', args=[2]), {'q': 'археолог'},
        )

        self.assertContains(response, 'Археологія Одеси')
        self.assertNotContains(response, 'Історія музею')
        self.assertEqual(len(response.context['articles']), 1)
        self.assertEqual(response.context['total_articles'], 2)

    def test_search_by_article_author(self):
        response = self.client.get(
            reverse('library:detail', args=[2]), {'q': 'Коваль'},
        )

        self.assertContains(response, 'Історія музею')
        self.assertNotContains(response, 'Археологія Одеси')

    def test_search_without_results(self):
        response = self.client.get(
            reverse('library:detail', args=[2]), {'q': 'неіснуюча стаття'},
        )

        self.assertContains(response, 'За вашим запитом статей не знайдено.')
        self.assertEqual(response.context['articles'], [])

    def test_issue_without_articles_shows_empty_message(self):
        response = self.client.get(reverse('library:detail', args=[1]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Статті цього випуску незабаром')

    def test_prev_and_next_issue_links(self):
        response = self.client.get(reverse('library:detail', args=[2]))

        self.assertContains(response, self.issue1.get_absolute_url())
        self.assertContains(response, self.issue3.get_absolute_url())
        self.assertEqual(response.context['prev_issue'], self.issue1)
        self.assertEqual(response.context['next_issue'], self.issue3)

    def test_article_position_survives_search(self):
        response = self.client.get(
            reverse('library:detail', args=[2]), {'q': 'Коваль'},
        )

        self.assertEqual(response.context['articles'][0].position, 2)

    def test_list_links_to_issue_page(self):
        response = self.client.get(reverse('library:list'))

        self.assertContains(response, reverse('library:detail', args=[2]))


class LibraryArticlePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.issue = LibraryIssue.objects.create(number=2)
        cls.hidden_issue = LibraryIssue.objects.create(number=99, is_published=False)
        cls.with_text = LibraryArticle.objects.create(
            issue=cls.issue,
            title='Археологія Одеси',
            author='Іван Петренко',
            body='<p>Повний текст статті.</p>',
            order=10,
        )
        cls.only_pdf = LibraryArticle.objects.create(
            issue=cls.issue,
            title='Стаття лише в PDF',
            author='Марія Коваль',
            external_url='https://example.com/article.pdf',
            order=20,
        )
        cls.hidden_article = LibraryArticle.objects.create(
            issue=cls.hidden_issue,
            title='Чернетка',
            body='<p>Прихований випуск.</p>',
        )

    def test_article_absolute_url(self):
        self.assertEqual(
            self.with_text.get_absolute_url(),
            '/library/2/articles/%s/' % self.with_text.pk,
        )

    def test_article_page_shows_body_and_author(self):
        response = self.client.get(self.with_text.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Археологія Одеси')
        self.assertContains(response, 'Іван Петренко')
        self.assertContains(response, 'Повний текст статті.')
        self.assertEqual(response.context['prev_article'], None)
        self.assertEqual(response.context['next_article'], self.only_pdf)

    def test_article_page_shows_pdf_link_when_no_body(self):
        response = self.client.get(self.only_pdf.get_absolute_url())

        self.assertContains(response, 'Завантажити PDF')
        self.assertContains(response, 'https://example.com/article.pdf')
        self.assertContains(response, 'Текст статті доступний у PDF.')

    def test_article_page_hides_unpublished_issue(self):
        response = self.client.get(self.hidden_article.get_absolute_url())

        self.assertEqual(response.status_code, 404)

    def test_article_belongs_to_issue_in_url(self):
        LibraryIssue.objects.create(number=1)

        response = self.client.get(reverse(
            'library:article',
            kwargs={'number': 1, 'pk': self.with_text.pk},
        ))

        self.assertEqual(response.status_code, 404)

    def test_issue_list_links_to_article_page_and_pdf(self):
        response = self.client.get(reverse('library:detail', args=[2]))

        self.assertContains(response, self.with_text.get_absolute_url())
        self.assertContains(response, 'https://example.com/article.pdf')
