"""Админка новостей."""

from django.contrib import admin
from django.utils.html import format_html
from modeltranslation.admin import TabbedTranslationAdmin

from apps.core.admin_mixins import PreviewAdminMixin

from .models import NewsItem, NewsPhoto


class NewsPhotoInline(admin.TabularInline):
    """Фотографии новости. Первое по порядку фото — главное (идёт в карточку)."""

    model = NewsPhoto
    extra = 1
    fields = ('preview', 'image', 'caption', 'order')
    readonly_fields = ('preview',)
    ordering = ('order', 'id')

    @admin.display(description='Прев’ю')
    def preview(self, obj):
        if not obj or not obj.pk or not obj.image:
            return '—'
        return format_html(
            '<img src="{}" style="height:90px;border-radius:4px;object-fit:cover;">',
            obj.thumb_url,
        )


@admin.register(NewsItem)
class NewsItemAdmin(PreviewAdminMixin, TabbedTranslationAdmin):
    list_display = ('preview', 'title', 'photos_count', 'published_at', 'is_published')
    list_display_links = ('preview', 'title')
    list_editable = ('is_published',)
    list_filter = ('is_published', 'published_at')
    search_fields = ('title', 'summary', 'body')
    date_hierarchy = 'published_at'
    inlines = (NewsPhotoInline,)
    save_on_top = True

    fieldsets = (
        ('Основне', {
            'fields': ('slug', 'title', 'summary', 'published_at', 'is_published'),
        }),
        ('Текст новини', {
            'fields': ('body',),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('photos')

    @admin.display(description='')
    def preview(self, obj):
        photo = obj.main_photo
        if not photo:
            return 'немає фото'
        return format_html(
            '<img src="{}" style="height:48px;width:64px;border-radius:4px;'
            'object-fit:cover;display:block;">',
            photo.thumb_url,
        )

    @admin.display(description='фото')
    def photos_count(self, obj):
        return obj.photos.count()
