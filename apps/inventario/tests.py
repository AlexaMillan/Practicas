from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.productos.models import Categoria, Producto, Variante

from .models import MovimientoInventario
from .services import stock_actual


class InventarioVistasTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(
            username="vendedor", password="clave12345"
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
