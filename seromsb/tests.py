from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.messages import constants as mensajes
from django.test import TestCase
from django.urls import reverse


class ConfiguracionTests(TestCase):
    def test_idioma_y_zona_horaria_son_de_colombia(self):
        self.assertEqual(settings.LANGUAGE_CODE, "es-co")
        self.assertEqual(settings.TIME_ZONE, "America/Bogota")

    def test_los_errores_usan_la_clase_danger_de_bootstrap(self):
        self.assertEqual(settings.MESSAGE_TAGS[mensajes.ERROR], "danger")

    def test_el_correo_usa_la_configuracion_estandar_de_django(self):
        self.assertTrue(hasattr(settings, "EMAIL_BACKEND"))
        self.assertFalse(hasattr(settings, "MAILERS"))


class NavegacionTests(TestCase):
    def setUp(self):
        usuario = get_user_model().objects.create_user(username="u", password="clave12345")
        self.client.force_login(usuario)

    def test_el_menu_incluye_inventario(self):
        respuesta = self.client.get(reverse("inicio"))
        self.assertContains(respuesta, reverse("inventario:lista"))
        self.assertContains(respuesta, ">Inventario</a>")
        