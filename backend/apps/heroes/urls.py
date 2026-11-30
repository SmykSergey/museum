from django.urls import path

from . import views

app_name = 'heroes'

urlpatterns = [
    # портал раздела: выбор периода войны
    path('', views.hero_portal, name='periods'),

    # списки по периодам (отдельные маршруты, чтобы не путать со slug героя)
    path('2014/', views.hero_list, {'period': '2014'}, name='list-2014'),
    path('2022/', views.hero_list, {'period': '2022'}, name='list-2022'),

    path('<slug:slug>/', views.hero_detail, name='detail'),
]
