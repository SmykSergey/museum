from django.urls import path

from . import views

app_name = 'pages'

urlpatterns = [
    path('about/', views.about, name='about'),
    path('about/history/', views.history, name='history'),
    path('about/partners/', views.partners, name='partners'),
    path('about/energy/', views.energy, name='energy'),
    path('visitors/', views.visitors, name='visitors'),
    path('anticorruption/', views.anticorruption, name='anticorruption'),
]
