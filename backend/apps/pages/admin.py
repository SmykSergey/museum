"""Админка страниц «Про музей» и «Історія музею»."""

from django.contrib import admin
from modeltranslation.admin import TabbedTranslationAdmin

from .models import (
    AboutPage, AnticorruptionDocument, AnticorruptionPage, EnergyDocument,
    EnergyPage, HistoryPage, PartnersPage,
)


@admin.register(AboutPage)
class AboutPageAdmin(TabbedTranslationAdmin):
    fieldsets = (
        ('Заголовок', {'fields': ('title', 'subtitle')}),
        ('Фото та текст', {'fields': ('photo', 'intro')}),
        ('Контакти', {
            'fields': ('main_location', 'map_embed_url'),
            'description': 'Графік роботи, адреса та ціни беруться з обраної локації.',
        }),
    )

    def has_add_permission(self, request):
        # страница всегда одна — добавить вторую нельзя
        return not AboutPage.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(HistoryPage)
class HistoryPageAdmin(TabbedTranslationAdmin):
    fieldsets = (
        ('Заголовок', {'fields': ('title',)}),
        ('Текст', {'fields': ('body',)}),
        ('Фото', {'fields': ('photo_1', 'photo_2')}),
    )

    def has_add_permission(self, request):
        return not HistoryPage.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AnticorruptionPage)
class AnticorruptionPageAdmin(TabbedTranslationAdmin):
    fieldsets = (
        ('Заголовок', {'fields': ('title', 'lede')}),
        ('Повідомити про корупцію', {
            'fields': ('report_text', 'report_form'),
        }),
        ('Канали звернення', {
            'fields': ('report_phone', 'report_email', 'report_address', 'report_hours'),
        }),
        ('Уповноважена особа', {
            'fields': ('person_name', 'person_photo', 'person_hours', 'person_email'),
        }),
    )

    def has_add_permission(self, request):
        return not AnticorruptionPage.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AnticorruptionDocument)
class AnticorruptionDocumentAdmin(TabbedTranslationAdmin):
    list_display = ('date', 'title', 'has_file', 'is_published')
    list_editable = ('is_published',)
    list_filter = ('is_published', 'date')
    search_fields = ('title',)
    date_hierarchy = 'date'
    ordering = ('-date',)

    @admin.display(description='файл', boolean=True)
    def has_file(self, obj):
        return bool(obj.file or obj.external_url)


@admin.register(PartnersPage)
class PartnersPageAdmin(TabbedTranslationAdmin):
    fieldsets = (
        ('Заголовок', {'fields': ('title', 'lede')}),
        ('Текст', {'fields': ('body',)}),
    )

    def has_add_permission(self, request):
        return not PartnersPage.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(EnergyPage)
class EnergyPageAdmin(TabbedTranslationAdmin):
    fieldsets = (
        ('Заголовок', {'fields': ('title', 'lede')}),
        ('Текст', {'fields': ('body',)}),
    )

    def has_add_permission(self, request):
        return not EnergyPage.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(EnergyDocument)
class EnergyDocumentAdmin(TabbedTranslationAdmin):
    list_display = ('title', 'order', 'has_file', 'is_published')
    list_editable = ('order', 'is_published')
    list_filter = ('is_published',)
    search_fields = ('title',)
    ordering = ('order', 'id')

    @admin.display(description='файл', boolean=True)
    def has_file(self, obj):
        return bool(obj.file or obj.external_url)
