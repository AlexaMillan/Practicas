import shutil
import tempfile
from io import StringIO
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.inventario.models import MovimientoInventario

from .helpers_pruebas import imagen_de_prueba
from .models import Categoria, Producto, Variante
from .validators import validar_tamano_imagen

MEDIA_TEMPORAL = tempfile.mkdtemp()


def tearDownModule():
    shutil.rmtree(MEDIA_TEMPORAL, ignore_errors=True)


class ValidadorDeImagenTests(TestCase):
    def test_rechaza_imagenes_muy_pesadas(self):
        with self.assertRaises(ValidationError):
            validar_tamano_imagen(SimpleNamespace(size=6 * 1024 * 1024))

    def test_acepta_imagenes_livianas(self):
        validar_tamano_imagen(SimpleNamespace(size=300 * 1024))


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL)
class CatalogoTests(TestCase):
    def setUp(self):
        Usuario = get_user_model()
        self.admin = Usuario.objects.create_user(
            username="admin", password="clave12345", is_staff=True
        )
        self.vendedor = Usuario.objects.create_user(
            username="vendedor", password="clave12345"
        )
        self.gorros = Categoria.objects.create(nombre="Gorros")
        self.ropa = Categoria.objects.create(nombre="Ropa")
        self.gorro = Producto.objects.create(
            nombre="Bucket Hat", marca="Serom", categoria=self.gorros, precio_venta=30000
        )
        self.gorro.imagen.save("gorro.png", imagen_de_prueba(), save=True)
        self.con_stock = self.crear_variante(self.gorro, "BUC-NEG", "Única", "Negro", 5)
        self.sin_stock = self.crear_variante(self.gorro, "BUC-ROS", "Única", "Rosa", 0)
        self.client.force_login(self.vendedor)

    def crear_variante(self, producto, sku, talla, color, stock):
        variante = Variante.objects.create(
            producto=producto, sku=sku, talla=talla, color=color
        )
        if stock:
            MovimientoInventario.objects.create(
                variante=variante,
                tipo=MovimientoInventario.Tipo.ENTRADA,
                cantidad=stock,
                usuario=self.admin,
            )
        return variante

    def catalogo(self, **parametros):
        return self.client.get(reverse("productos_lista"), parametros)

    def test_requiere_iniciar_sesion(self):
        self.client.logout()
        respuesta = self.catalogo()
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("/cuentas/login/", respuesta.url)

    def test_el_vendedor_tambien_ve_el_catalogo(self):
        self.assertEqual(self.catalogo().status_code, 200)

    def test_muestra_la_imagen_del_producto(self):
        self.assertContains(self.catalogo(), self.gorro.imagen.url)

    def test_sin_imagen_muestra_el_logo_de_reemplazo(self):
        Producto.objects.create(
            nombre="Camiseta", categoria=self.ropa, precio_venta=50000
        )
        camiseta = Producto.objects.get(nombre="Camiseta")
        self.crear_variante(camiseta, "CAM-M", "M", "Azul", 2)
        self.assertContains(self.catalogo(), "producto-sin-imagen")

    def test_un_producto_con_varias_variantes_aparece_una_sola_vez(self):
        respuesta = self.catalogo()
        self.assertEqual(len(respuesta.context["productos"]), 1)
        self.assertEqual(len(respuesta.context["productos"][0].presentaciones), 2)

    def test_las_presentaciones_sin_stock_se_marcan(self):
        self.assertContains(self.catalogo(), "sin-stock")

    def test_un_producto_sin_existencias_se_marca_como_agotado(self):
        self.con_stock.activa = False
        self.con_stock.save()
        self.assertContains(self.catalogo(), "Agotado")

    def test_un_producto_con_existencias_no_se_marca_como_agotado(self):
        self.assertNotContains(self.catalogo(), "producto-agotado")

    def test_busca_por_nombre_marca_y_sku(self):
        for texto in ("bucket", "serom", "BUC-ROS"):
            respuesta = self.catalogo(q=texto)
            self.assertEqual(len(respuesta.context["productos"]), 1, texto)
        self.assertEqual(len(self.catalogo(q="zapatos").context["productos"]), 0)

    def test_filtra_por_categoria(self):
        self.assertEqual(len(self.catalogo(categoria=self.gorros.pk).context["productos"]), 1)
        self.assertEqual(len(self.catalogo(categoria=self.ropa.pk).context["productos"]), 0)

    def test_no_muestra_productos_retirados(self):
        self.gorro.activo = False
        self.gorro.save()
        self.assertEqual(len(self.catalogo().context["productos"]), 0)

    def test_no_muestra_productos_sin_presentaciones_activas(self):
        Variante.objects.filter(producto=self.gorro).update(activa=False)
        self.assertEqual(len(self.catalogo().context["productos"]), 0)


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL)
class CatalogoDemoTests(TestCase):
    def ejecutar(self):
        salida = StringIO()
        call_command("cargar_catalogo_demo", stdout=salida)
        return salida.getvalue()

    def test_exige_un_administrador(self):
        with self.assertRaises(CommandError):
            self.ejecutar()

    def test_carga_productos_variantes_existencias_y_fotos(self):
        get_user_model().objects.create_user(
            username="admin", password="clave12345", is_staff=True
        )
        self.ejecutar()
        self.assertEqual(Producto.objects.count(), 6)
        self.assertEqual(Variante.objects.count(), 22)
        self.assertEqual(MovimientoInventario.objects.count(), 22)
        self.assertEqual(Producto.objects.exclude(imagen="").count(), 2)
        self.assertTrue(Producto.objects.get(nombre="Bucket Hat Serom").imagen)

    def test_se_puede_ejecutar_varias_veces_sin_duplicar(self):
        get_user_model().objects.create_user(
            username="admin", password="clave12345", is_staff=True
        )
        self.ejecutar()
        self.ejecutar()
        self.assertEqual(Producto.objects.count(), 6)
        self.assertEqual(Variante.objects.count(), 22)
        self.assertEqual(MovimientoInventario.objects.count(), 22)


class CategoriasVistasTests(TestCase):
    def setUp(self):
        Usuario = get_user_model()
        self.admin = Usuario.objects.create_user(username="admin", password="clave12345", is_staff=True)
        self.vendedor = Usuario.objects.create_user(username="vendedor", password="clave12345")
        self.client.force_login(self.admin)

    def test_sin_sesion_redirige_al_login(self):
        self.client.logout()
        for nombre in ("categorias_lista", "categoria_crear"):
            respuesta = self.client.get(reverse(nombre))
            self.assertEqual(respuesta.status_code, 302)

    def test_vendedor_no_puede_gestionar_categorias(self):
        self.client.force_login(self.vendedor)
        self.assertEqual(self.client.get(reverse("categorias_lista")).status_code, 403)
        respuesta = self.client.post(reverse("categoria_crear"), {"nombre": "Gorras", "activa": "on"})
        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(Categoria.objects.exists())

    def test_administrador_crea_categorias(self):
        for nombre in ("Gorras", "Sombreros", "Accesorios", "Tablas skate"):
            respuesta = self.client.post(reverse("categoria_crear"), {"nombre": nombre, "activa": "on"})
            self.assertRedirects(respuesta, reverse("categorias_lista"))
        self.assertEqual(Categoria.objects.count(), 4)
        self.assertTrue(Categoria.objects.get(nombre="Tablas skate").activa)

    def test_rechaza_nombre_repetido_sin_importar_mayusculas(self):
        Categoria.objects.create(nombre="Gorras")
        respuesta = self.client.post(reverse("categoria_crear"), {"nombre": "  gorras ", "activa": "on"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Categoria.objects.count(), 1)
        self.assertContains(respuesta, "Ya existe una categoría con ese nombre.")

    def test_editar_permite_conservar_su_propio_nombre(self):
        categoria = Categoria.objects.create(nombre="Gorras")
        respuesta = self.client.post(
            reverse("categoria_editar", args=[categoria.pk]),
            {"nombre": "Gorras", "descripcion": "Snapback y trucker", "activa": "on"},
        )
        self.assertRedirects(respuesta, reverse("categorias_lista"))
        categoria.refresh_from_db()
        self.assertEqual(categoria.descripcion, "Snapback y trucker")

    def test_desactivar_oculta_la_categoria_del_formulario_de_productos(self):
        from apps.inventario.forms import ProductoInventarioForm

        categoria = Categoria.objects.create(nombre="Gorras")
        self.assertIn(categoria, ProductoInventarioForm().fields["categoria"].queryset)
        self.client.post(reverse("categoria_estado", args=[categoria.pk]))
        categoria.refresh_from_db()
        self.assertFalse(categoria.activa)
        self.assertNotIn(categoria, ProductoInventarioForm().fields["categoria"].queryset)

    def test_cambiar_estado_exige_post(self):
        categoria = Categoria.objects.create(nombre="Gorras")
        respuesta = self.client.get(reverse("categoria_estado", args=[categoria.pk]))
        self.assertEqual(respuesta.status_code, 405)
