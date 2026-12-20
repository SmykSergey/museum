"""Админка экспонатов."""

from django.contrib import admin
from django.utils.html import format_html
from modeltranslation.admin import TabbedTranslationAdmin

from apps.core.admin_mixins import PreviewAdminMixin

from .models import Exhibit


@admin.register(Exhibit)
class ExhibitAdmin(PreviewAdminMixin, TabbedTranslationAdmin):
    list_display = ('preview', 'title', 'category', 'order', 'is_published')
    list_display_links = ('preview', 'title')
    list_editable = ('order', 'is_published')
    list_filter = ('is_published', 'category')
    search_fields = ('title', 'summary', 'body', 'category')
    save_on_top = True

    fieldsets = (
        ('Основне', {'fields': ('slug', 'title', 'category', 'summary', 'order', 'is_published')}),
        ('Опис', {'fields': ('body',)}),
        ('Фото', {'fields': ('image',)}),
    )

    @admin.display(description='')
    def preview(self, obj):
        if not obj.image:
            return 'немає фото'
        return format_html(
            '<img src="{}" style="height:48px;width:64px;border-radius:4px;'
            'object-fit:cover;display:block;">',
            obj.image.url,
        )
