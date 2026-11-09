from django.urls import path

from . import views

urlpatterns = [
    path("", views.lista_variantes, name="productos_lista"),
]
