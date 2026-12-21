"""Модели новостей музея."""

from django.db import models
from django.urls import reverse
from django.utils import timezone
from django_ckeditor_5.fields import CKEditor5Field

from apps.core.utils import transliterated_slug


class NewsQuerySet(models.QuerySet):
    def published(self):
        """Только то, что можно показывать на сайте."""
        return self.filter(is_published=True)

    def recent(self):
        """Свежие новости первыми."""
        return self.published().order_by('-published_at', '-id')


def news_photo_path(instance, filename):
    """media/news/<slug новости>/<файл>"""
    slug = instance.news.slug or 'news'
    return 'news/%s/%s' % (slug, filename)


def news_thumb_path(instance, filename):
    """media/news/<slug новости>/thumbs/<файл>"""
    slug = instance.news.slug or 'news'
    return 'news/%s/thumbs/%s' % (slug, filename)


class NewsPhoto(models.Model):
    """Фото новости. Первое по порядку — главное, оно идёт в карточку."""

    news = models.ForeignKey(
        'NewsItem', verbose_name='новина', on_delete=models.CASCADE, related_name='photos',
    )
    image = models.ImageField(
        'фото', upload_to=news_photo_path, max_length=500,
    )
    thumb = models.ImageField(
        'мініатюра', upload_to=news_thumb_path, blank=True, editable=False,
        max_length=500,
        help_text='Створюється автоматично: зменшена копія для карток.',
    )
    caption = models.CharField('підпис', max_length=250, blank=True)
    order = models.PositiveSmallIntegerField(
        'порядок', default=0,
        help_text='Найменший порядок = головне фото картки.',
    )

    class Meta:
        verbose_name = 'фото новини'
        verbose_name_plural = 'фото новини'
        ordering = ('order', 'id')

    def __str__(self):
        return self.caption or ('Фото #%s' % self.pk)

    def save(self, *args, **kwargs):
        from apps.core.images import build_thumb

        build_thumb(self)
        super().save(*args, **kwargs)

    @property
    def thumb_url(self):
        return self.thumb.url if self.thumb else self.image.url


class NewsItem(models.Model):
    """Новость: карточка на главной и отдельная страница."""

    slug = models.SlugField(
        'ідентифікатор', max_length=200, unique=True, blank=True,
        help_text='Латиницею, використовується в адресі сторінки. '
                  'Можна залишити порожнім — згенерується із заголовка автоматично.',
    )
    title = models.CharField('заголовок', max_length=300)
    summary = models.TextField(
        'короткий опис', blank=True, max_length=500,
        help_text='Показується в картці на головній сторінці.',
    )
    body = CKEditor5Field(
        'текст новини', blank=True, config_name='default',
        help_text='Повний текст для сторінки новини.',
    )
    published_at = models.DateTimeField(
        'дата публікації', default=timezone.now,
        help_text='За цією датою новини сортуються.',
    )
    is_published = models.BooleanField(
        'опубліковано', default=True,
        help_text='Зніміть галочку, щоб підготувати новину заздалегідь.',
    )

    created_at = models.DateTimeField('створено', auto_now_add=True)
    updated_at = models.DateTimeField('оновлено', auto_now=True)

    objects = NewsQuerySet.as_manager()

    class Meta:
        verbose_name = 'новина'
        verbose_name_plural = 'новини'
        ordering = ('-published_at', '-id')

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            title = getattr(self, 'title_uk', None) or self.title
            self.slug = transliterated_slug(self, title)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('news:detail', kwargs={'slug': self.slug})

    @property
    def main_photo(self):
        """Главное фото: первое по порядку."""
        photos = list(self.photos.all())
        return photos[0] if photos else None

    @property
    def gallery(self):
        """Остальные фото — для галереи на странице новости."""
        return list(self.photos.all())[1:]
