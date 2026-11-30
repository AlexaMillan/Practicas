from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

Usuario = get_user_model()
CLAVE = "Contrasena-Segura-2026"


class UsuariosVistasTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            username="admin", password="clave12345", is_staff=True
        )
        self.vendedor = Usuario.objects.create_user(
            username="vendedor", password="clave12345"
        )
        self.client.force_login(self.admin)

    def datos(self, **cambios):
        datos = {
            "username": "ana",
            "first_name": "Ana",
            "last_name": "Pérez",
            "email": "ana@correo.com",
            "telefono": "3001234567",
            "password1": CLAVE,
            "password2": CLAVE,
            "rol": "vendedor",
        }
        datos.update(cambios)
        return datos

    def registrar(self, **cambios):
        return self.client.post(reverse("usuarios:crear"), self.datos(**cambios))

    # ----- permisos -----
    def test_sin_sesion_se_redirige_al_login(self):
        self.client.logout()
        for nombre in ("usuarios:lista", "usuarios:crear"):
            respuesta = self.client.get(reverse(nombre))
            self.assertEqual(respuesta.status_code, 302)
            self.assertIn("/cuentas/login/", respuesta.url)

    def test_un_vendedor_no_puede_gestionar_usuarios(self):
        self.client.force_login(self.vendedor)
        self.assertEqual(self.client.get(reverse("usuarios:lista")).status_code, 403)
        self.assertEqual(self.client.get(reverse("usuarios:crear")).status_code, 403)
        self.assertEqual(self.registrar().status_code, 403)
        self.assertFalse(Usuario.objects.filter(username="ana").exists())
        respuesta = self.client.post(reverse("usuarios:estado", args=[self.admin.pk]))
        self.assertEqual(respuesta.status_code, 403)

    def test_la_pagina_de_acceso_denegado_es_amigable(self):
        self.client.force_login(self.vendedor)
        respuesta = self.client.get(reverse("usuarios:lista"))
        self.assertContains(respuesta, "No tienes permiso", status_code=403)

    # ----- registro -----
    def test_el_administrador_registra_un_vendedor(self):
        respuesta = self.registrar()
        self.assertRedirects(respuesta, reverse("usuarios:lista"))
        ana = Usuario.objects.get(username="ana")
        self.assertFalse(ana.is_staff)
        self.assertTrue(ana.is_active)
        self.assertEqual(ana.telefono, "3001234567")
        self.client.logout()
        self.assertTrue(self.client.login(username="ana", password=CLAVE))

    def test_el_administrador_registra_otro_administrador(self):
        self.registrar(username="luis", rol="administrador")
        self.assertTrue(Usuario.objects.get(username="luis").is_staff)

    def test_el_registro_confirma_con_un_aviso(self):
        respuesta = self.client.post(
            reverse("usuarios:crear"), self.datos(), follow=True
        )
        self.assertContains(respuesta, "se registró como vendedor")

    def test_nombres_y_apellidos_son_obligatorios(self):
        respuesta = self.registrar(first_name="", last_name="")
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Este campo es obligatorio")
        self.assertFalse(Usuario.objects.filter(username="ana").exists())

    def test_las_contrasenas_deben_coincidir(self):
        respuesta = self.registrar(password2="otra-Contrasena-2026")
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Usuario.objects.filter(username="ana").exists())

    def test_no_permite_un_usuario_repetido(self):
        respuesta = self.registrar(username="vendedor")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Usuario.objects.filter(username__iexact="vendedor").count(), 1)

    # ----- activar y desactivar -----
    def test_desactivar_y_activar_un_usuario(self):
        url = reverse("usuarios:estado", args=[self.vendedor.pk])
        self.client.post(url)
        self.vendedor.refresh_from_db()
        self.assertFalse(self.vendedor.is_active)
        self.client.logout()
        self.assertFalse(self.client.login(username="vendedor", password="clave12345"))
        self.client.force_login(self.admin)
        self.client.post(url)
        self.vendedor.refresh_from_db()
        self.assertTrue(self.vendedor.is_active)

    def test_no_se_puede_desactivar_la_propia_cuenta(self):
        respuesta = self.client.post(
            reverse("usuarios:estado", args=[self.admin.pk]), follow=True
        )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertContains(respuesta, "alert-danger")

    def test_cambiar_el_estado_solo_acepta_post(self):
        respuesta = self.client.get(reverse("usuarios:estado", args=[self.vendedor.pk]))
        self.assertEqual(respuesta.status_code, 405)

    # ----- menú -----
    def test_el_menu_muestra_usuarios_y_reportes_solo_al_administrador(self):
        respuesta = self.client.get(reverse("inicio"))
        self.assertContains(respuesta, reverse("usuarios:lista"))
        self.assertContains(respuesta, reverse("reportes_panel"))
        self.client.force_login(self.vendedor)
        respuesta = self.client.get(reverse("inicio"))
        self.assertNotContains(respuesta, reverse("usuarios:lista"))
        self.assertNotContains(respuesta, reverse("reportes_panel"))
        self.assertContains(respuesta, reverse("ventas:nueva"))
