from django.urls import path

from . import views

app_name = "usuarios"

urlpatterns = [
    path("", views.lista_usuarios, name="lista"),
    path("nuevo/", views.crear_usuario, name="crear"),
    path("<int:pk>/estado/", views.cambiar_estado, name="estado"),
]
