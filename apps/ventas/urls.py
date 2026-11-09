from django.urls import path

from . import views

app_name = "ventas"

urlpatterns = [
    path("", views.lista_ventas, name="lista"),
    path("nueva/", views.nueva_venta, name="nueva"),
    path("carrito/agregar/", views.agregar_al_carrito, name="agregar"),
    path("carrito/quitar/<int:variante_id>/", views.quitar_del_carrito, name="quitar"),
    path("carrito/vaciar/", views.vaciar_carrito, name="vaciar"),
    path("confirmar/", views.confirmar_venta, name="confirmar"),
    path("<int:pk>/comprobante/", views.comprobante, name="comprobante"),
]

