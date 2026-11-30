from django.urls import path

from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("reportes/", views.panel, name="reportes_panel"),
    path("reportes/inventario/", views.reporte_inventario, name="reportes_inventario"),
    path("reportes/bajo-stock/", views.reporte_bajo_stock, name="reportes_bajo_stock"),
    path("reportes/ventas/", views.reporte_ventas, name="reportes_ventas"),
]
