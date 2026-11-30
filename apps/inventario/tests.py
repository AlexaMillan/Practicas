import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.productos.helpers_pruebas import imagen_de_prueba
from apps.productos.models import Categoria, Producto, Variante

from .models import MovimientoInventario
from .services import stock_actual


MEDIA_TEMPORAL = tempfile.mkdtemp()


def tearDownModule():
    shutil.rmtree(MEDIA_TEMPORAL, ignore_errors=True)


class InventarioVistasTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(
            username="administrador", password="clave12345", is_staff=True
        )
        self.categoria = Categoria.objects.create(nombre="Camisetas")
        self.client.force_login(self.usuario)

    def datos(self, **cambios):
        datos = {
            "nombre": "Camiseta básica",
            "marca": "Serom",
            "descripcion": "",
            "categoria": self.categoria.pk,
            "precio_venta": "50000",
            "activo": "on",
            "sku": "CAM-M-AZUL",
            "talla": "M",
            "color": "Azul",
            "stock_minimo": "2",
            "activa": "on",
            "cantidad_inicial": "10",
        }
        datos.update(cambios)
        return datos

    def agregar(self, **cambios):
        return self.client.post(
            reverse("inventario:agregar"), self.datos(**cambios), follow=True
        )

    def test_las_pantallas_requieren_iniciar_sesion(self):
        self.client.logout()
        respuesta = self.client.get(reverse("inventario:lista"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("/cuentas/login/", respuesta.url)

    def test_la_lista_y_el_formulario_cargan(self):
        self.assertEqual(self.client.get(reverse("inventario:lista")).status_code, 200)
        self.assertEqual(self.client.get(reverse("inventario:agregar")).status_code, 200)

    def test_agregar_producto_crea_variante_y_entrada_inicial(self):
        self.agregar()
        variante = Variante.objects.get(sku="CAM-M-AZUL")
        self.assertEqual(stock_actual(variante), 10)
        movimiento = MovimientoInventario.objects.get(variante=variante)
        self.assertEqual(movimiento.tipo, MovimientoInventario.Tipo.ENTRADA)
        self.assertEqual(movimiento.usuario, self.usuario)

    def test_otra_talla_se_agrega_al_mismo_producto(self):
        self.agregar()
        self.agregar(sku="CAM-L-AZUL", talla="L")
        self.assertEqual(Producto.objects.count(), 1)
        self.assertEqual(Variante.objects.count(), 2)

    def test_no_permite_repetir_talla_y_color_del_mismo_producto(self):
        self.agregar()
        respuesta = self.agregar(sku="OTRO-SKU")
        self.assertEqual(Variante.objects.count(), 1)
        self.assertContains(respuesta, "ya tiene una presentación")

    def test_cantidad_inicial_invalida_muestra_aviso_de_error(self):
        respuesta = self.agregar(cantidad_inicial="abc")
        self.assertEqual(Variante.objects.count(), 0)
        self.assertContains(respuesta, "alert-danger")

    def test_modificar_existencias_registra_un_ajuste(self):
        self.agregar()
        variante = Variante.objects.get(sku="CAM-M-AZUL")
        datos = self.datos(cantidad="7")
        datos.pop("cantidad_inicial")
        self.client.post(reverse("inventario:modificar", args=[variante.pk]), datos)
        self.assertEqual(stock_actual(variante), 7)
        ajuste = MovimientoInventario.objects.get(
            variante=variante, tipo=MovimientoInventario.Tipo.AJUSTE
        )
        self.assertEqual(ajuste.cantidad, -3)

    def test_modificar_no_permite_duplicar_otra_presentacion(self):
        self.agregar()
        self.agregar(sku="CAM-L-AZUL", talla="L")
        variante_l = Variante.objects.get(sku="CAM-L-AZUL")
        datos = self.datos(sku="CAM-L-AZUL", talla="M", cantidad="10")
        datos.pop("cantidad_inicial")
        respuesta = self.client.post(
            reverse("inventario:modificar", args=[variante_l.pk]), datos
        )
        self.assertEqual(respuesta.status_code, 200)
        variante_l.refresh_from_db()
        self.assertEqual(variante_l.talla, "L")

    def test_retirar_oculta_el_producto_y_conserva_el_historial(self):
        self.agregar()
        variante = Variante.objects.get(sku="CAM-M-AZUL")
        self.client.post(reverse("inventario:eliminar", args=[variante.pk]))
        variante.refresh_from_db()
        self.assertFalse(variante.activa)
        self.assertFalse(variante.producto.activo)
        self.assertEqual(
            MovimientoInventario.objects.filter(variante=variante).count(), 1
        )
        respuesta = self.client.get(reverse("inventario:lista"))
        self.assertNotContains(respuesta, "CAM-M-AZUL")

    def test_la_lista_marca_stock_bajo_segun_el_minimo_de_cada_variante(self):
        self.agregar(stock_minimo="20")
        respuesta = self.client.get(reverse("inventario:lista"))
        self.assertContains(respuesta, "Stock bajo")


class InventarioPermisosTests(TestCase):
    """El vendedor consulta el inventario; solo el administrador lo modifica."""

    def setUp(self):
        Usuario = get_user_model()
        self.admin = Usuario.objects.create_user(
            username="administrador", password="clave12345", is_staff=True
        )
        self.vendedor = Usuario.objects.create_user(
            username="vendedor", password="clave12345"
        )
        categoria = Categoria.objects.create(nombre="Camisetas")
        producto = Producto.objects.create(
            nombre="Camiseta básica", categoria=categoria, precio_venta="50000"
        )
        self.variante = Variante.objects.create(
            producto=producto, sku="CAM-M", talla="M", color="Azul"
        )
        self.client.force_login(self.vendedor)

    def test_el_vendedor_puede_consultar_el_inventario(self):
        respuesta = self.client.get(reverse("inventario:lista"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "CAM-M")

    def test_el_vendedor_no_ve_los_botones_de_modificar(self):
        respuesta = self.client.get(reverse("inventario:lista"))
        self.assertNotContains(respuesta, reverse("inventario:agregar"))
        self.assertNotContains(
            respuesta, reverse("inventario:modificar", args=[self.variante.pk])
        )
        self.assertNotContains(respuesta, "Acciones")

    def test_el_administrador_si_ve_los_botones(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(reverse("inventario:lista"))
        self.assertContains(respuesta, reverse("inventario:agregar"))
        self.assertContains(
            respuesta, reverse("inventario:modificar", args=[self.variante.pk])
        )

    def test_el_vendedor_no_puede_agregar_modificar_ni_retirar(self):
        self.assertEqual(self.client.get(reverse("inventario:agregar")).status_code, 403)
        self.assertEqual(
            self.client.get(
                reverse("inventario:modificar", args=[self.variante.pk])
            ).status_code,
            403,
        )
        respuesta = self.client.post(
            reverse("inventario:eliminar", args=[self.variante.pk])
        )
        self.assertEqual(respuesta.status_code, 403)
        self.variante.refresh_from_db()
        self.assertTrue(self.variante.activa)


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL)
class InventarioImagenesTests(TestCase):
    """Fotos de producto: subir, reemplazar, quitar y validar."""

    def setUp(self):
        self.admin = get_user_model().objects.create_user(
            username="administrador", password="clave12345", is_staff=True
        )
        self.categoria = Categoria.objects.create(nombre="Gorros")
        self.client.force_login(self.admin)

    def datos(self, **cambios):
        datos = {
            "nombre": "Bucket Hat",
            "marca": "Serom",
            "descripcion": "",
            "categoria": self.categoria.pk,
            "precio_venta": "30000",
            "activo": "on",
            "sku": "BUC-NEG",
            "talla": "Única",
            "color": "Negro",
            "stock_minimo": "2",
            "activa": "on",
        }
        datos.update(cambios)
        return datos

    def agregar(self, **cambios):
        datos = self.datos(cantidad_inicial="5", **cambios)
        return self.client.post(reverse("inventario:agregar"), datos, follow=True)

    def modificar(self, variante, **cambios):
        datos = self.datos(cantidad="5", **cambios)
        return self.client.post(
            reverse("inventario:modificar", args=[variante.pk]), datos, follow=True
        )

    def producto_con_imagen(self):
        self.agregar(imagen=imagen_de_prueba("uno.png"))
        return Producto.objects.get()

    def test_agregar_un_producto_con_imagen(self):
        producto = self.producto_con_imagen()
        self.assertTrue(producto.imagen)
        self.assertTrue(producto.imagen.storage.exists(producto.imagen.name))

    def test_agregar_un_producto_sin_imagen_sigue_funcionando(self):
        self.agregar()
        self.assertFalse(Producto.objects.get().imagen)

    def test_rechaza_archivos_que_no_son_imagen(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        falso = SimpleUploadedFile("malo.png", b"no soy una imagen", content_type="image/png")
        respuesta = self.agregar(imagen=falso)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Producto.objects.count(), 0)

    def test_rechaza_formatos_no_permitidos(self):
        respuesta = self.agregar(imagen=imagen_de_prueba("foto.gif", formato="GIF"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Producto.objects.count(), 0)

    def test_el_formulario_de_modificar_muestra_la_imagen_actual(self):
        producto = self.producto_con_imagen()
        variante = producto.variantes.get()
        respuesta = self.client.get(reverse("inventario:modificar", args=[variante.pk]))
        self.assertContains(respuesta, producto.imagen.url)
        self.assertContains(respuesta, "Quitar la imagen actual")

    def test_modificar_sin_subir_archivo_conserva_la_imagen(self):
        producto = self.producto_con_imagen()
        nombre = producto.imagen.name
        self.modificar(producto.variantes.get(), nombre="Bucket Hat Serom")
        producto.refresh_from_db()
        self.assertEqual(producto.imagen.name, nombre)
        self.assertEqual(producto.nombre, "Bucket Hat Serom")

    def test_reemplazar_la_imagen_borra_la_anterior(self):
        producto = self.producto_con_imagen()
        anterior = producto.imagen.name
        self.modificar(producto.variantes.get(), imagen=imagen_de_prueba("dos.png"))
        producto.refresh_from_db()
        self.assertNotEqual(producto.imagen.name, anterior)
        self.assertFalse(producto.imagen.storage.exists(anterior))
        self.assertTrue(producto.imagen.storage.exists(producto.imagen.name))

    def test_quitar_la_imagen(self):
        producto = self.producto_con_imagen()
        anterior = producto.imagen.name
        self.modificar(producto.variantes.get(), quitar_imagen="on")
        producto.refresh_from_db()
        self.assertFalse(producto.imagen)
        self.assertFalse(producto.imagen.storage.exists(anterior))

    def test_otra_talla_con_foto_completa_un_producto_que_no_tenia(self):
        self.agregar()
        self.agregar(sku="BUC-ROS", color="Rosa", imagen=imagen_de_prueba("tres.png"))
        producto = Producto.objects.get()
        self.assertEqual(producto.variantes.count(), 2)
        self.assertTrue(producto.imagen)

    def test_la_lista_de_inventario_muestra_la_miniatura(self):
        producto = self.producto_con_imagen()
        respuesta = self.client.get(reverse("inventario:lista"))
        self.assertContains(respuesta, producto.imagen.url)
        self.assertContains(respuesta, "miniatura")
