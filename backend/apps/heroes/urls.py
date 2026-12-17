from django.urls import path

from . import views

app_name = 'heroes'

urlpatterns = [
    # портал раздела: выбор периода войны
    path('', views.hero_portal, name='periods'),

    # страница периода: алфавит, рода войск и карта (без списка героев)
    path('2014/', views.hero_period, {'period': '2014'}, name='period-2014'),
    path('2022/', views.hero_period, {'period': '2022'}, name='period-2022'),

    # отдельная отсортированная страница героев периода
    path('2014/list/', views.hero_list, {'period': '2014'}, name='list-2014'),
    path('2022/list/', views.hero_list, {'period': '2022'}, name='list-2022'),

    path('<slug:slug>/', views.hero_detail, name='detail'),
]
