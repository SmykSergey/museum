"""Страницы с редактируемым содержимым: «Про музей» и «Історія музею».

Обе страницы существуют в единственном экземпляре, поэтому модели сделаны
singleton: в таблице всегда одна запись с pk=1, а редактируются они
в админке как обычные объекты.
"""

from django.db import models
from django_ckeditor_5.fields import CKEditor5Field


class SingletonModel(models.Model):
    """Модель, у которой может быть только одна запись."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        # удалять единственную страницу нельзя — иначе админка упадёт на пустой таблице
        pass

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AboutPage(SingletonModel):
    """Страница «Про музей»."""

    title = models.CharField('заголовок', max_length=200, default='Про музей')
    subtitle = models.CharField('підзаголовок', max_length=250, blank=True)
    photo = models.ImageField(
        'головне фото', upload_to='pages/', blank=True,
        help_text='Фото будівлі музею.',
    )
    intro = CKEditor5Field(
        'вступний текст', blank=True, config_name='default',
        help_text='Необов’язковий текст над картками.',
    )
    main_location = models.ForeignKey(
        'locations.Location', verbose_name='головна локація', null=True, blank=True,
        on_delete=models.SET_NULL, related_name='+',
        help_text='Звідси беруться графік роботи, адреса та ціни на квитки.',
    )
    map_embed_url = models.URLField(
        'посилання на карту', blank=True, max_length=1000,
        help_text='Адреса з атрибута src у Google Maps (iframe). '
                  'Наприклад: https://www.google.com/maps/embed?pb=...',
    )

    class Meta:
        verbose_name = 'сторінка «Про музей»'
        verbose_name_plural = 'сторінка «Про музей»'

    def __str__(self):
        return self.title


class HistoryPage(SingletonModel):
    """Страница «Історія музею»."""

    title = models.CharField('заголовок', max_length=200, default='Історія музею')
    body = CKEditor5Field(
        'текст', blank=True, config_name='default',
        help_text='Основна розповідь про історію музею.',
    )
    photo_1 = models.ImageField(
        'фото 1', upload_to='pages/', blank=True,
        help_text='Ліва колонка, верхнє зображення.',
    )
    photo_2 = models.ImageField(
        'фото 2', upload_to='pages/', blank=True,
        help_text='Ліва колонка, нижнє зображення.',
    )

    class Meta:
        verbose_name = 'сторінка «Історія музею»'
        verbose_name_plural = 'сторінка «Історія музею»'

    def __str__(self):
        return self.title

    @property
    def photos(self):
        return [photo for photo in (self.photo_1, self.photo_2) if photo]


class AnticorruptionPage(SingletonModel):
    """Страница «Запобігання корупції»: вступ, канали звернення, уповноважена особа."""

    title = models.CharField('заголовок', max_length=200, default='Запобігання корупції')
    lede = models.TextField(
        'вступний текст', blank=True,
        help_text='Короткий опис розділу під заголовком.',
    )
    report_text = models.TextField(
        'текст розділу «Повідомити про корупцію»', blank=True,
        help_text='Пояснення, як повідомити про корупційне правопорушення.',
    )
    report_form = models.FileField(
        'форма повідомлення', upload_to='anticorruption/', blank=True,
        help_text='Файл для завантаження (PDF, DOCX). Якщо порожньо — кнопка не показується.',
    )
    report_phone = models.CharField('телефон гарячої лінії', max_length=100, blank=True)
    report_email = models.CharField('електронна пошта', max_length=200, blank=True)
    report_address = models.CharField('поштова адреса', max_length=300, blank=True)
    report_hours = models.CharField('години особистого прийому', max_length=200, blank=True)
    person_name = models.CharField('ПІБ уповноваженої особи', max_length=200, blank=True)
    person_photo = models.ImageField(
        'фото уповноваженої особи', upload_to='anticorruption/', blank=True,
    )
    person_hours = models.CharField(
        'години роботи уповноваженої особи', max_length=200, blank=True,
    )
    person_email = models.CharField(
        'електронна пошта уповноваженої особи', max_length=200, blank=True,
    )

    class Meta:
        verbose_name = 'сторінка «Запобігання корупції»'
        verbose_name_plural = 'сторінка «Запобігання корупції»'

    def __str__(self):
        return self.title


class AnticorruptionDocument(models.Model):
    """Документ розділу «Запобігання корупції»: програми, звіти, порядки."""

    date = models.DateField(
        'дата документа',
        help_text='За цією датою документи групуються за роками.',
    )
    title = models.CharField('назва документа', max_length=400)
    file = models.FileField(
        'файл', upload_to='anticorruption/', blank=True,
        help_text='PDF або інший файл документа.',
    )
    external_url = models.URLField(
        'зовнішнє посилання', blank=True,
        help_text='Якщо документ лежить на іншому сайті — вкажіть посилання.',
    )
    is_published = models.BooleanField(
        'опубліковано', default=True,
        help_text='Зніміть галочку, щоб приховати документ із сайту.',
    )
    created_at = models.DateTimeField('створено', auto_now_add=True)

    class Meta:
        verbose_name = 'документ «Запобігання корупції»'
        verbose_name_plural = 'документи «Запобігання корупції»'
        ordering = ('-date', '-id')

    def __str__(self):
        return self.title

    @property
    def year(self):
        return self.date.year

    @property
    def download_url(self):
        if self.file:
            return self.file.url
        return self.external_url or ''


class PartnersPage(SingletonModel):
    """Страница «Партнери»: научные и культурные партнёры музея."""

    title = models.CharField('заголовок', max_length=200, default='Партнери')
    lede = models.TextField(
        'підзаголовок', blank=True,
        help_text='Короткий опис розділу під заголовком.',
    )
    body = CKEditor5Field('текст', blank=True, config_name='default')

    class Meta:
        verbose_name = 'сторінка «Партнери»'
        verbose_name_plural = 'сторінка «Партнери»'

    def __str__(self):
        return self.title


class EnergyPage(SingletonModel):
    """Страница «Енергоменеджмент»: документы энергетической политики."""

    title = models.CharField('заголовок', max_length=200, default='Енергоменеджмент')
    lede = models.TextField(
        'підзаголовок', blank=True,
        help_text='Короткий опис розділу під заголовком.',
    )
    body = CKEditor5Field('текст', blank=True, config_name='default')

    class Meta:
        verbose_name = 'сторінка «Енергоменеджмент»'
        verbose_name_plural = 'сторінка «Енергоменеджмент»'

    def __str__(self):
        return self.title


class EnergyDocument(models.Model):
    """Документ раздела «Енергоменеджмент»."""

    title = models.CharField('назва документа', max_length=400)
    file = models.FileField(
        'файл', upload_to='energy/', blank=True,
        help_text='PDF, зображення або інший файл документа.',
    )
    external_url = models.URLField(
        'зовнішнє посилання', blank=True,
        help_text='Якщо документ лежить на іншому сайті — вкажіть посилання.',
    )
    order = models.PositiveSmallIntegerField(
        'порядок', default=0,
        help_text='Менше число — вище у списку.',
    )
    is_published = models.BooleanField(
        'опубліковано', default=True,
        help_text='Зніміть галочку, щоб приховати документ із сайту.',
    )
    created_at = models.DateTimeField('створено', auto_now_add=True)

    class Meta:
        verbose_name = 'документ «Енергоменеджмент»'
        verbose_name_plural = 'документи «Енергоменеджмент»'
        ordering = ('order', 'id')

    def __str__(self):
        return self.title

    @property
    def download_url(self):
        if self.file:
            return self.file.url
        return self.external_url or ''
