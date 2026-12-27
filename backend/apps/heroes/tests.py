"""Тесты раздела «Герої не вмирають»."""

from django.test import TestCase
from django.urls import reverse

from apps.core.utils import make_sort_key, transliterate_uk

from .models import Branch, Hero, HeroPhoto


class SortKeyTests(TestCase):
    """Украинский алфавит: PostgreSQL сортирует кириллицу неверно, sort_key это чинит."""

    def test_order_of_ukrainian_letters(self):
        # И, І, Ї, Й должны идти именно в таком порядке
        self.assertLess(make_sort_key('Иваненко'), make_sort_key('Іваненко'))
        self.assertLess(make_sort_key('Іваненко'), make_sort_key('Їжакевич'))
        self.assertLess(make_sort_key('Їжакевич'), make_sort_key('Йосипенко'))

    def test_ge_and_ye_letters(self):
        self.assertLess(make_sort_key('Гаврилюк'), make_sort_key('Ґудзь'))
        self.assertLess(make_sort_key('Ґудзь'), make_sort_key('Данилюк'))

    def test_shorter_name_goes_first(self):
        self.assertLess(make_sort_key('Іванов'), make_sort_key('Іванова'))

    def test_empty_name(self):
        self.assertEqual(make_sort_key(''), '')


class TransliterationTests(TestCase):
    """Транслитерация нужна, чтобы адреса новых героев получались сами."""

    def test_surname_and_name(self):
        self.assertEqual(transliterate_uk('Шевченко Тарас'), 'Shevchenko Taras')

    def test_letters_that_depend_on_position(self):
        # Є, Ї, Й, Ю, Я в начале слова и в середине читаются по-разному
        self.assertEqual(transliterate_uk('Євген'), 'Yevhen')
        self.assertEqual(transliterate_uk('Андрієнко'), 'Andriienko')
        self.assertEqual(transliterate_uk('Їжакевич'), 'Yizhakevych')
        self.assertEqual(transliterate_uk('Юлія'), 'Yuliia')
        self.assertEqual(transliterate_uk('Ярошенко'), 'Yaroshenko')

    def test_apostrophe_is_dropped(self):
        self.assertEqual(transliterate_uk("В'ячеслав"), 'Viacheslav')

    def test_soft_sign_and_specific_letters(self):
        self.assertEqual(transliterate_uk('Хмельницький'), 'Khmelnytskyi')
        self.assertEqual(transliterate_uk('Ґудзь'), 'Gudz')


class HeroModelTests(TestCase):
    def setUp(self):
        self.hero = Hero.objects.create(
            full_name='Шевченко Тарас Григорович',
            slug='Shevchenko_Taras_Hryhorovych',
        )

    def test_sort_key_filled_on_save(self):
        self.assertTrue(self.hero.sort_key)

    def test_first_letter(self):
        self.assertEqual(self.hero.first_letter, 'Ш')

    def test_slug_generated_automatically(self):
        hero = Hero.objects.create(full_name='Коваленко Олена Петрівна')

        self.assertEqual(hero.slug, 'kovalenko-olena-petrivna')

    def test_slug_gets_suffix_when_taken(self):
        Hero.objects.create(full_name='Коваленко Олена Петрівна')
        second = Hero.objects.create(full_name='Коваленко Олена Петрівна')

        self.assertEqual(second.slug, 'kovalenko-olena-petrivna-2')

    def test_main_photo_is_first_by_order(self):
        HeroPhoto.objects.create(hero=self.hero, image='heroes/x/2.jpg', order=5)
        HeroPhoto.objects.create(hero=self.hero, image='heroes/x/1.jpg', order=1)

        self.assertTrue(self.hero.main_photo.image.name.endswith('1.jpg'))

    def test_gallery_excludes_main_photo(self):
        HeroPhoto.objects.create(hero=self.hero, image='heroes/x/1.jpg', order=0)
        HeroPhoto.objects.create(hero=self.hero, image='heroes/x/2.jpg', order=1)

        self.assertEqual(len(self.hero.gallery), 1)
        self.assertTrue(self.hero.gallery[0].image.name.endswith('2.jpg'))

    def test_biography_paragraphs_ignores_empty_lines(self):
        self.hero.biography = 'Первый абзац.\n\n\nВторой абзац.\n'
        self.hero.save()

        self.assertEqual(self.hero.biography_paragraphs, ['Первый абзац.', 'Второй абзац.'])

    def test_absolute_url(self):
        self.assertEqual(self.hero.get_absolute_url(), '/geroi/Shevchenko_Taras_Hryhorovych/')

    def test_str(self):
        self.assertEqual(str(self.hero), 'Шевченко Тарас Григорович')


class HeroViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        branch = Branch.objects.create(name='Збройні Сили України')
        cls.alpha = Hero.objects.create(
            full_name='Андрієнко Петро Іванович', branch=branch,
            rank_dates='(01.01.1980 – 02.02.2023)', biography='Перший абзац.\nДругий абзац.',
            birth_raion='Одеський',
        )
        cls.beta = Hero.objects.create(full_name='Бондаренко Іван Сергійович', branch=branch)
        cls.hidden = Hero.objects.create(full_name='Ярошенко Олег Петрович', is_published=False)

    def test_list_returns_published_heroes(self):
        response = self.client.get(reverse('heroes:list-2022'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Андрієнко Петро Іванович')
        self.assertContains(response, 'Бондаренко Іван Сергійович')
        self.assertNotContains(response, 'Ярошенко Олег Петрович')

    def test_list_grouped_by_letter(self):
        response = self.client.get(reverse('heroes:list-2022'))

        letters = [group['letter'] for group in response.context['groups']]
        self.assertEqual(letters, ['А', 'Б'])

    def test_list_search_filters_by_surname(self):
        response = self.client.get(reverse('heroes:list-2022'), {'q': 'андр'})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Андрієнко Петро Іванович')
        self.assertNotContains(response, 'Бондаренко Іван Сергійович')

    def test_list_search_without_results_shows_message(self):
        response = self.client.get(reverse('heroes:list-2022'), {'q': 'Неіснуючий'})

        self.assertContains(response, 'Нічого не знайдено')
        self.assertEqual(response.context['found_count'], 0)

    def test_list_handles_hero_without_photo(self):
        response = self.client.get(reverse('heroes:list-2022'))

        self.assertContains(response, 'ph/no-photo.jpg')

    def test_detail_page(self):
        response = self.client.get(self.alpha.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Андрієнко Петро Іванович')
        self.assertContains(response, 'Збройні Сили України')
        self.assertEqual(len(response.context['paragraphs']), 2)

    def test_detail_wraps_around_to_last_hero(self):
        response = self.client.get(self.alpha.get_absolute_url())

        self.assertEqual(response.context['prev_hero'].pk, self.beta.pk)

    def test_detail_hidden_hero_returns_404(self):
        response = self.client.get(self.hidden.get_absolute_url())

        self.assertEqual(response.status_code, 404)


class HeroBranchMapTests(TestCase):
    """Фильтр по роду войск и карта районов на странице периода."""

    @classmethod
    def setUpTestData(cls):
        cls.zsu = Branch.objects.create(name='Збройні Сили України', order=10)
        cls.guard = Branch.objects.create(name='Національна гвардія України', order=20)
        cls.alpha = Hero.objects.create(
            full_name='Андрієнко Петро Іванович', branch=cls.zsu,
            period='2022', birth_raion='Одеський',
        )
        cls.beta = Hero.objects.create(
            full_name='Бондаренко Іван Сергійович', branch=cls.guard,
            period='2022', birth_raion='Ізмаїльський',
        )
        cls.old = Hero.objects.create(
            full_name='Вовк Олег Петрович', branch=cls.zsu, period='2014',
        )
        cls.hidden = Hero.objects.create(
            full_name='Ярошенко Олег Петрович', branch=cls.zsu,
            period='2022', is_published=False,
        )

    def test_branch_filter_shows_only_selected_branch(self):
        response = self.client.get(
            reverse('heroes:list-2022'), {'branch': self.guard.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['selected_branch'], self.guard)
        self.assertContains(response, 'Бондаренко Іван Сергійович')
        self.assertNotContains(response, 'Андрієнко Петро Іванович')
        self.assertNotContains(response, 'Ярошенко Олег Петрович')

    def test_branch_filter_and_search_work_together(self):
        response = self.client.get(
            reverse('heroes:list-2022'),
            {'branch': self.zsu.pk, 'q': 'Петро'},
        )

        self.assertEqual(response.context['found_count'], 1)
        self.assertContains(response, 'Андрієнко Петро Іванович')
        self.assertNotContains(response, 'Бондаренко Іван Сергійович')

    def test_branch_counts_only_published_heroes_of_period(self):
        response = self.client.get(reverse('heroes:period-2022'))

        totals = {
            item['id']: item['total'] for item in response.context['branch_filters']
        }
        self.assertEqual(totals, {self.zsu.pk: 1, self.guard.pk: 1})

    def test_branch_without_heroes_in_period_is_still_listed(self):
        other = Branch.objects.create(name='Служба безпеки України', order=30)
        Hero.objects.create(
            full_name='Тільки у 2014 році', branch=other, period='2014',
        )

        response = self.client.get(reverse('heroes:period-2022'))

        totals = {
            item['id']: item['total'] for item in response.context['branch_filters']
        }
        self.assertEqual(totals[other.pk], 0)

    def test_unknown_branch_is_ignored(self):
        response = self.client.get(
            reverse('heroes:list-2022'), {'branch': '999999'},
        )

        self.assertIsNone(response.context['selected_branch'])
        self.assertContains(response, 'Андрієнко Петро Іванович')
        self.assertContains(response, 'Бондаренко Іван Сергійович')

    def test_branch_filter_with_empty_search_shows_message(self):
        response = self.client.get(
            reverse('heroes:list-2022'),
            {'branch': self.zsu.pk, 'q': 'Неіснуючий'},
        )

        self.assertEqual(response.context['found_count'], 0)
        self.assertContains(response, 'Нічого не знайдено')

    def test_results_page_has_no_map_or_branch_panel(self):
        response = self.client.get(reverse('heroes:list-2022'))

        self.assertNotContains(response, 'id="geroiMapFrame"')
        self.assertNotContains(response, 'geroi-branch-list')


class HeroPeriodLandingTests(TestCase):
    """Страница периода: алфавит, рода войск и карта без списка героев."""

    @classmethod
    def setUpTestData(cls):
        cls.zsu = Branch.objects.create(name='Збройні Сили України', order=10)
        cls.guard = Branch.objects.create(name='Національна гвардія України', order=20)
        cls.alpha = Hero.objects.create(
            full_name='Андрієнко Петро Іванович', branch=cls.zsu,
            period='2022', birth_raion='Одеський',
        )
        cls.beta = Hero.objects.create(
            full_name='Бондаренко Іван Сергійович', branch=cls.guard,
            period='2022', birth_raion='Ізмаїльський',
        )
        cls.hidden = Hero.objects.create(
            full_name='Ярошенко Олег Петрович', branch=cls.zsu,
            period='2022', is_published=False,
        )

    def test_2022_landing_has_controls_but_no_hero_list(self):
        response = self.client.get(reverse('heroes:period-2022'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Пошук за алфавітом')
        self.assertContains(response, 'Рід військ')
        self.assertContains(response, 'Район народження')
        self.assertContains(response, 'id="geroiMapFrame"')
        self.assertNotContains(response, 'Андрієнко Петро Іванович')
        self.assertNotContains(response, 'hero-card')
        self.assertNotContains(response, 'id="searchInput"')

    def test_2014_landing_has_alphabet_branches_and_map_without_heroes(self):
        response = self.client.get(reverse('heroes:period-2014'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Пошук за алфавітом')
        self.assertContains(response, 'Рід військ')
        self.assertContains(response, 'Район народження')
        self.assertContains(response, 'Збройні Сили України')
        self.assertContains(response, 'Національна гвардія України')
        self.assertContains(response, '?letter=А')
        self.assertContains(response, 'id="geroiMapFrame"')
        self.assertContains(response, 'Записів за цей період ще немає')
        self.assertNotContains(response, 'Андрієнко Петро Іванович')

        totals = {
            item['id']: item['total'] for item in response.context['branch_filters']
        }
        self.assertEqual(totals, {self.zsu.pk: 0, self.guard.pk: 0})

    def test_letter_branch_and_map_links_open_filtered_list(self):
        response = self.client.get(reverse('heroes:period-2022'))
        list_url = reverse('heroes:list-2022')

        self.assertContains(response, '%s?letter=А' % list_url)
        self.assertContains(response, '%s?branch=%s' % (list_url, self.zsu.pk))
        self.assertContains(response, 'data-results-url="%s"' % list_url)

    def test_landing_links_back_to_period_portal(self):
        response = self.client.get(reverse('heroes:period-2022'))

        self.assertContains(response, reverse('heroes:periods'))

    def test_assets_have_version_to_bypass_browser_cache(self):
        response = self.client.get(reverse('heroes:period-2022'))

        self.assertContains(response, 'css/geroi.css?v=')
        self.assertContains(response, 'js/geroi.js?v=')

    def test_branch_counts_and_results_counter_are_not_rendered(self):
        landing = self.client.get(reverse('heroes:period-2022'))
        results = self.client.get(
            reverse('heroes:list-2022'), {'raion': 'Одеський район'},
        )

        self.assertNotContains(landing, 'geroi-branch-count')
        self.assertNotContains(results, 'Знайдено')
        self.assertNotContains(results, 'Обрано')

    def test_letter_filter_returns_only_that_letter(self):
        response = self.client.get(
            reverse('heroes:list-2022'), {'letter': 'А'},
        )

        self.assertEqual(response.context['selected_letter'], 'А')
        self.assertContains(response, 'Андрієнко Петро Іванович')
        self.assertNotContains(response, 'Бондаренко Іван Сергійович')

    def test_raion_filter_accepts_map_suffix(self):
        response = self.client.get(
            reverse('heroes:list-2022'), {'raion': 'Одеський район'},
        )

        self.assertEqual(response.context['selected_raion'], 'Одеський')
        self.assertContains(response, 'Андрієнко Петро Іванович')
        self.assertNotContains(response, 'Бондаренко Іван Сергійович')

    def test_empty_letter_filter_shows_message(self):
        response = self.client.get(
            reverse('heroes:list-2022'), {'letter': 'Я'},
        )

        self.assertEqual(response.context['found_count'], 0)
        self.assertContains(response, 'На цю літеру записів немає')

    def test_results_page_links_back_to_period_page(self):
        response = self.client.get(reverse('heroes:list-2022'))

        self.assertContains(response, 'href="%s"' % reverse('heroes:period-2022'))
        self.assertNotContains(response, 'id="geroiMapFrame"')


class ThumbnailTests(TestCase):
    """Миниатюры для карточек списков: 500 полноразмерных фото — слишком много."""

    def setUp(self):
        import tempfile
        from pathlib import Path

        from PIL import Image

        self.tmp = Path(tempfile.mkdtemp())
        self.media = self.tmp / 'media'
        (self.media / 'heroes' / 'x').mkdir(parents=True)

        self.override = self.settings(MEDIA_ROOT=str(self.media))
        self.override.enable()
        self.addCleanup(self.override.disable)

        Image.new('RGB', (1200, 900), 'red').save(
            self.media / 'heroes' / 'x' / '1.jpg', format='JPEG',
        )

        self.hero = Hero.objects.create(full_name='Тестовий Герой')
        self.photo = HeroPhoto.objects.create(
            hero=self.hero, image='heroes/x/1.jpg', order=0,
        )

    def test_thumb_created_on_save(self):
        self.assertTrue(self.photo.thumb)
        self.assertTrue(self.photo.thumb.name.endswith('.jpg'))

    def test_thumb_is_smaller_than_original(self):
        self.assertLess(self.photo.thumb.size, self.photo.image.size)

    def test_thumb_fits_max_size(self):
        from PIL import Image

        with Image.open(self.photo.thumb.path) as img:
            self.assertLessEqual(max(img.size), 400)

    def test_thumb_url_falls_back_to_image(self):
        self.assertTrue(self.photo.thumb_url.endswith('/thumbs/1.jpg'))

        self.photo.thumb = ''
        self.assertEqual(self.photo.thumb_url, self.photo.image.url)

    def test_broken_image_does_not_break_save(self):
        (self.media / 'heroes' / 'x' / 'broken.jpg').write_bytes(b'not an image')

        photo = HeroPhoto.objects.create(
            hero=self.hero, image='heroes/x/broken.jpg', order=1,
        )

        self.assertFalse(photo.thumb)

class HeroPortalTests(TestCase):
    """Портал раздела: сначала выбор периода, потом список."""

    @classmethod
    def setUpTestData(cls):
        cls.hero_2022 = Hero.objects.create(
            full_name='Андрієнко Петро Іванович', period='2022',
        )
        cls.hero_2014 = Hero.objects.create(
            full_name='Агапій Олександр Петрович', period='2014',
        )
        cls.hidden_2014 = Hero.objects.create(
            full_name='Схований Герой', period='2014', is_published=False,
        )

    def test_portal_shows_both_periods(self):
        response = self.client.get(reverse('heroes:periods'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Меморіал Героїв')
        self.assertContains(response, '2014 – 2021')
        self.assertContains(response, 'АТО / ООС')
        self.assertContains(response, '2022 – ....')
        self.assertContains(response, 'Повномасштабне вторгнення')

    def test_portal_links_to_period_pages(self):
        response = self.client.get(reverse('heroes:periods'))

        self.assertContains(response, reverse('heroes:period-2022'))
        self.assertContains(response, reverse('heroes:period-2014'))

    def test_portal_counts_ignore_unpublished(self):
        response = self.client.get(reverse('heroes:periods'))

        counts = {card['value']: card['count'] for card in response.context['periods']}
        self.assertEqual(counts['2014'], 1)
        self.assertEqual(counts['2022'], 1)

    def test_portal_does_not_show_hero_counts(self):
        Hero.objects.filter(period='2014').delete()

        response = self.client.get(reverse('heroes:periods'))

        self.assertNotContains(response, 'memorial-card-count')
        self.assertNotContains(response, '1 герой')
        self.assertNotContains(response, 'Записи ще не додані')

    def test_portal_does_not_list_heroes(self):
        response = self.client.get(reverse('heroes:periods'))

        self.assertNotContains(response, 'Андрієнко Петро Іванович')

    def test_list_2022_shows_only_2022(self):
        response = self.client.get(reverse('heroes:list-2022'))

        self.assertEqual(response.context['period'], '2022')
        self.assertContains(response, 'Андрієнко Петро Іванович')
        self.assertNotContains(response, 'Агапій Олександр Петрович')

    def test_list_2014_shows_only_2014(self):
        response = self.client.get(reverse('heroes:list-2014'))

        self.assertEqual(response.context['period'], '2014')
        self.assertContains(response, 'Агапій Олександр Петрович')
        self.assertNotContains(response, 'Андрієнко Петро Іванович')

    def test_list_has_link_back_to_period_page(self):
        response = self.client.get(reverse('heroes:list-2014'))

        self.assertContains(response, reverse('heroes:period-2014'))

    def test_empty_period_shows_message(self):
        Hero.objects.filter(period='2014').delete()

        response = self.client.get(reverse('heroes:list-2014'))

        self.assertTrue(response.context['period_is_empty'])
        self.assertContains(response, 'Записів за цей період ще немає')

    def test_search_stays_inside_period(self):
        response = self.client.get(
            reverse('heroes:list-2014'), {'q': 'Андрієнко'},
        )

        self.assertEqual(response.context['found_count'], 0)

    def test_legacy_period_query_redirects_to_period_page(self):
        response = self.client.get(reverse('heroes:periods'), {'period': '2014'})

        self.assertRedirects(response, reverse('heroes:period-2014'))

    def test_unknown_period_returns_404(self):
        response = self.client.get('/geroi/1999/')

        self.assertEqual(response.status_code, 404)

    def test_detail_neighbours_stay_inside_period(self):
        response = self.client.get(self.hero_2014.get_absolute_url())

        self.assertEqual(response.context['period'], '2014')
        self.assertIsNone(response.context['prev_hero'])
        self.assertIsNone(response.context['next_hero'])

    def test_detail_back_link_goes_to_own_period(self):
        response = self.client.get(self.hero_2014.get_absolute_url())

        self.assertContains(response, reverse('heroes:list-2014'))
