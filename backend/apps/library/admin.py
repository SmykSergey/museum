"""Админка библиотеки."""

from django.contrib import admin
from modeltranslation.admin import TabbedTranslationAdmin

from .models import LibraryArticle, LibraryIssue


class LibraryArticleInline(admin.TabularInline):
    """Статьи внутри выпуска «Вісника»."""

    model = LibraryArticle
    extra = 1
    fields = ('title', 'author', 'pages', 'order', 'file', 'external_url', 'body')
    ordering = ('order', 'id')


@admin.register(LibraryIssue)
class LibraryIssueAdmin(TabbedTranslationAdmin):
    list_display = ('number', 'title', 'published_at', 'has_file', 'is_published')
    list_editable = ('is_published',)
    list_filter = ('is_published',)
    search_fields = ('title', 'number')
    ordering = ('-number',)
    inlines = (LibraryArticleInline,)

    @admin.display(description='файл', boolean=True)
    def has_file(self, obj):
        return bool(obj.file or obj.external_url)
