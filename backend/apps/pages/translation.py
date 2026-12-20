"""Переводимые поля страниц."""

from modeltranslation.translator import TranslationOptions, register

from .models import AboutPage, AnticorruptionDocument, AnticorruptionPage, HistoryPage


@register(AboutPage)
class AboutPageTranslationOptions(TranslationOptions):
    fields = ('title', 'subtitle', 'intro')


@register(HistoryPage)
class HistoryPageTranslationOptions(TranslationOptions):
    fields = ('title', 'body')


@register(AnticorruptionPage)
class AnticorruptionPageTranslationOptions(TranslationOptions):
    fields = ('title', 'lede', 'report_text')


@register(AnticorruptionDocument)
class AnticorruptionDocumentTranslationOptions(TranslationOptions):
    fields = ('title',)
