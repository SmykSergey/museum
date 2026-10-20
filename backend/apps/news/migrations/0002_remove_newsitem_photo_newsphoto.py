import apps.news.models
import django.db.models.deletion
from django.db import migrations, models


def photo_to_gallery(apps, schema_editor):
    """Переносит одиночное фото новости в галерею (первым по порядку)."""
    NewsItem = apps.get_model('news', 'NewsItem')
    NewsPhoto = apps.get_model('news', 'NewsPhoto')

    for item in NewsItem.objects.exclude(photo=''):
        if not item.photo:
            continue
        NewsPhoto.objects.create(news=item, image=item.photo.name, order=0)


def gallery_to_photo(apps, schema_editor):
    """Обратный перенос: первое фото галереи возвращается в поле photo."""
    NewsPhoto = apps.get_model('news', 'NewsPhoto')

    for photo in NewsPhoto.objects.order_by('news_id', 'order', 'id'):
        NewsItem = apps.get_model('news', 'NewsItem')
        item = NewsItem.objects.filter(pk=photo.news_id).first()
        if item is not None and not item.photo:
            item.photo = photo.image.name
            item.save(update_fields=['photo'])


class Migration(migrations.Migration):

    dependencies = [
        ("news", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="NewsPhoto",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "image",
                    models.ImageField(
                        upload_to=apps.news.models.news_photo_path, verbose_name="фото"
                    ),
                ),
                (
                    "thumb",
                    models.ImageField(
                        blank=True,
                        editable=False,
                        help_text="Створюється автоматично: зменшена копія для карток.",
                        upload_to=apps.news.models.news_thumb_path,
                        verbose_name="мініатюра",
                    ),
                ),
                (
                    "caption",
                    models.CharField(blank=True, max_length=250, verbose_name="підпис"),
                ),
                (
                    "order",
                    models.PositiveSmallIntegerField(
                        default=0,
                        help_text="Найменший порядок = головне фото картки.",
                        verbose_name="порядок",
                    ),
                ),
                (
                    "news",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="photos",
                        to="news.newsitem",
                        verbose_name="новина",
                    ),
                ),
            ],
            options={
                "verbose_name": "фото новини",
                "verbose_name_plural": "фото новини",
                "ordering": ("order", "id"),
            },
        ),
        # сначала переносим уже загруженные фото, только потом удаляем поле
        migrations.RunPython(photo_to_gallery, gallery_to_photo),
        migrations.RemoveField(
            model_name="newsitem",
            name="photo",
        ),
    ]
