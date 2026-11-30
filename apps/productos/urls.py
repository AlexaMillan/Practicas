from django.urls import path

from . import views

urlpatterns = [
    path("", views.lista_productos, name="productos_lista"),
    path("categorias/", views.categorias_lista, name="categorias_lista"),
    path("categorias/nueva/", views.categoria_crear, name="categoria_crear"),
    path("categorias/<int:pk>/editar/", views.categoria_editar, name="categoria_editar"),
    path("categorias/<int:pk>/estado/", views.categoria_estado, name="categoria_estado"),
]
