from django.urls import path

from . import views

app_name = 'library'

urlpatterns = [
    path('', views.LibraryListView.as_view(), name='list'),
    path('<int:number>/', views.LibraryIssueDetailView.as_view(), name='detail'),
    path(
        '<int:number>/articles/<int:pk>/',
        views.LibraryArticleDetailView.as_view(),
        name='article',
    ),
]
