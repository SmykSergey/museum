"""Модели библиотеки музея (випуски «Вісника»)."""

from django.db import models
from django.urls import reverse
from django_ckeditor_5.fields import CKEditor5Field


class LibraryIssue(models.Model):
    """Випуск періодичного видання музею."""

    number = models.PositiveIntegerField(
        'номер випуску', unique=True,
        help_text='Порядковий номер. За ним випуски сортуються.',
    )
    title = models.CharField(
        'назва', max_length=250, blank=True,
        help_text='Якщо порожньо — показується «Вісник музею».',
    )
    published_at = models.DateField(
        'дата випуску', null=True, blank=True,
    )
    file = models.FileField(
        'файл', upload_to='library/', blank=True,
        help_text='PDF або інший файл випуску.',
    )
    external_url = models.URLField(
        'зовнішнє посилання', blank=True,
        help_text='Якщо файл лежить на іншому сайті — вкажіть посилання.',
    )
    is_published = models.BooleanField(
        'опубліковано', default=True,
        help_text='Зніміть галочку, щоб приховати випуск із сайту.',
    )

    created_at = models.DateTimeField('створено', auto_now_add=True)

    class Meta:
        verbose_name = 'випуск бібліотеки'
        verbose_name_plural = 'бібліотека (випуски)'
        ordering = ('-number',)

    def __str__(self):
        return 'Випуск %s' % self.number

    @property
    def download_url(self):
        """Ссылка на файл: загруженный файл или внешний адрес."""
        if self.file:
            return self.file.url
        return self.external_url or ''

    @property
    def display_title(self):
        return self.title or 'Вісник музею'

    def get_absolute_url(self):
        return reverse('library:detail', kwargs={'number': self.number})


class LibraryArticle(models.Model):
    """Стаття одного випуску «Вісника»."""

    issue = models.ForeignKey(
        LibraryIssue, verbose_name='випуск', on_delete=models.CASCADE,
        related_name='articles',
    )
    title = models.CharField('назва статті', max_length=300)
    author = models.CharField('автор', max_length=250, blank=True)
    pages = models.CharField(
        'сторінки', max_length=50, blank=True,
        help_text='Наприклад: 5–14.',
    )
    file = models.FileField(
        'файл статті', upload_to='library/articles/', blank=True,
        help_text='PDF або інший файл статті.',
    )
    external_url = models.URLField(
        'зовнішнє посилання', blank=True,
        help_text='Якщо файл лежить на іншому сайті — вкажіть посилання.',
    )
    body = CKEditor5Field(
        'текст статті', blank=True, config_name='default',
        help_text='Повний текст статті. Якщо він порожній, відвідувач '
                  'побачить посилання на PDF.',
    )
    order = models.PositiveSmallIntegerField('порядок', default=0)

    class Meta:
        verbose_name = 'стаття випуску'
        verbose_name_plural = 'статті випуску'
        ordering = ('order', 'id')

    def __str__(self):
        return self.title

    @property
    def download_url(self):
        """Ссылка на файл статьи или внешний адрес."""
        if self.file:
            return self.file.url
        return self.external_url or ''

    def get_absolute_url(self):
        return reverse('library:article', kwargs={
            'number': self.issue.number, 'pk': self.pk,
        })
