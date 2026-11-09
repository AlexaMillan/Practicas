
from django.urls import path
from . import views

app_name = "inventario"

urlpatterns = [
    path("", views.lista_inventario, name="lista"),
    path("agregar/", views.agregar_producto, name="agregar"),
    path(
        "modificar/<int:variante_id>/",
        views.modificar_producto,
        name="modificar",
    ),
    path(
        "eliminar/<int:variante_id>/",
        views.eliminar_producto,
        name="eliminar",
    ),
]

