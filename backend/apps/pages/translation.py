"""Переводимые поля страниц."""

from modeltranslation.translator import TranslationOptions, register

from .models import (
    AboutPage, AnticorruptionDocument, AnticorruptionPage, EnergyDocument,
    EnergyPage, HistoryPage, PartnersPage,
)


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


@register(PartnersPage)
class PartnersPageTranslationOptions(TranslationOptions):
    fields = ('title', 'lede', 'body')


@register(EnergyPage)
class EnergyPageTranslationOptions(TranslationOptions):
    fields = ('title', 'lede', 'body')


@register(EnergyDocument)
class EnergyDocumentTranslationOptions(TranslationOptions):
    fields = ('title',)
