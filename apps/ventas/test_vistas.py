from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.clientes.models import Cliente
from apps.inventario.models import MovimientoInventario
from apps.inventario.services import stock_actual
from apps.productos.models import Categoria, Producto, Variante

from .models import Venta


class VistasVentaTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(username="caja", password="clave12345")
        categoria = Categoria.objects.create(nombre="Camisetas")
        producto = Producto.objects.create(
            nombre="Camiseta básica", categoria=categoria, precio_venta=Decimal("50000")
        )
        self.variante = Variante.objects.create(producto=producto, sku="CAM-M", talla="M", color="Azul")
        self.agotada = Variante.objects.create(producto=producto, sku="CAM-L", talla="L", color="Azul")
        MovimientoInventario.objects.create(
            variante=self.variante, tipo=MovimientoInventario.Tipo.ENTRADA, cantidad=5, usuario=self.usuario
        )
        self.client.force_login(self.usuario)

    def _agregar(self, cantidad, variante=None):
        return self.client.post(
            reverse("ventas:agregar"),
            {"variante_id": (variante or self.variante).pk, "cantidad": cantidad},
            follow=True,
        )

    def _confirmar(self, **extra):
        datos = {"metodo_pago": "EFECTIVO"}
        datos.update(extra)
        return self.client.post(reverse("ventas:confirmar"), datos)

    def test_las_pantallas_exigen_iniciar_sesion(self):
        self.client.logout()
        for nombre in ("ventas:nueva", "ventas:lista"):
            respuesta = self.client.get(reverse(nombre))
            self.assertEqual(respuesta.status_code, 302)
            self.assertIn("/cuentas/login/", respuesta["Location"])

    def test_acciones_del_carrito_solo_aceptan_post(self):
        self.assertEqual(self.client.get(reverse("ventas:agregar")).status_code, 405)
        self.assertEqual(self.client.get(reverse("ventas:confirmar")).status_code, 405)

    def test_solo_se_ofrecen_variantes_con_stock(self):
        respuesta = self.client.get(reverse("ventas:nueva"))
        self.assertContains(respuesta, "CAM-M")
        self.assertNotContains(respuesta, "CAM-L")

    def test_la_busqueda_filtra_por_sku(self):
        respuesta = self.client.get(reverse("ventas:nueva"), {"q": "NO-EXISTE"})
        self.assertNotContains(respuesta, "CAM-M")

    def test_agregar_muestra_el_producto_y_el_total(self):
        respuesta = self._agregar(2)
        self.assertContains(respuesta, "100.000")  # 2 x 50.000

    def test_no_se_puede_agregar_mas_que_el_stock(self):
        self._agregar(3)
        respuesta = self._agregar(3)  # 3 + 3 > 5
        self.assertContains(respuesta, "No hay suficiente stock")
        self.assertEqual(self.client.session["carrito_venta"][str(self.variante.pk)], 3)

    def test_cantidad_invalida_se_rechaza(self):
        for valor in ("0", "-2", "abc", ""):
            respuesta = self._agregar(valor)
            self.assertContains(respuesta, "número entero mayor que cero")

    def test_quitar_y_vaciar(self):
        self._agregar(1)
        self.client.post(reverse("ventas:quitar", args=[self.variante.pk]))
        self.assertEqual(self.client.session["carrito_venta"], {})
        self._agregar(1)
        self.client.post(reverse("ventas:vaciar"))
        self.assertEqual(self.client.session["carrito_venta"], {})

    def test_confirmar_registra_la_venta_y_descuenta_stock(self):
        cliente = Cliente.objects.create(nombre="Ana Pérez")
        self._agregar(2)
        respuesta = self._confirmar(cliente=cliente.pk, observaciones="Regalo")
        venta = Venta.objects.get()
        self.assertRedirects(respuesta, reverse("ventas:comprobante", args=[venta.pk]))
        self.assertEqual(venta.total, Decimal("100000"))
        self.assertEqual(venta.vendedor, self.usuario)
        self.assertEqual(venta.cliente, cliente)
        self.assertEqual(stock_actual(self.variante), 3)
        self.assertEqual(self.client.session["carrito_venta"], {})

    def test_confirmar_con_carrito_vacio_no_crea_venta(self):
        respuesta = self.client.post(reverse("ventas:confirmar"), {"metodo_pago": "EFECTIVO"}, follow=True)
        self.assertContains(respuesta, "carrito está vacío")
        self.assertEqual(Venta.objects.count(), 0)

    def test_si_el_stock_cambia_antes_de_confirmar_no_se_guarda_nada(self):
        self._agregar(4)
        # Mientras tanto otra persona retira 3 unidades (queda 2).
        MovimientoInventario.objects.create(
            variante=self.variante, tipo=MovimientoInventario.Tipo.AJUSTE, cantidad=-3, usuario=self.usuario
        )
        respuesta = self.client.post(reverse("ventas:confirmar"), {"metodo_pago": "EFECTIVO"}, follow=True)
        self.assertEqual(Venta.objects.count(), 0)
        self.assertEqual(stock_actual(self.variante), 2)
        self.assertContains(respuesta, "alert-danger")
        self.assertEqual(self.client.session["carrito_venta"][str(self.variante.pk)], 4)

    def test_el_carrito_marca_lo_que_supera_el_stock(self):
        self._agregar(4)
        MovimientoInventario.objects.create(
            variante=self.variante, tipo=MovimientoInventario.Tipo.AJUSTE, cantidad=-3, usuario=self.usuario
        )
        respuesta = self.client.get(reverse("ventas:nueva"))
        self.assertContains(respuesta, "Solo quedan 2")

    def test_comprobante_muestra_detalle_y_total(self):
        self._agregar(2)
        self._confirmar()
        venta = Venta.objects.get()
        respuesta = self.client.get(reverse("ventas:comprobante", args=[venta.pk]))
        self.assertContains(respuesta, f"N.° {venta.pk}")
        self.assertContains(respuesta, "CAM-M")
        self.assertContains(respuesta, "100.000")
        self.assertContains(respuesta, "No equivale a factura electrónica")

    def test_comprobante_inexistente_da_404(self):
        self.assertEqual(self.client.get(reverse("ventas:comprobante", args=[9999])).status_code, 404)

    def test_historial_lista_y_busca(self):
        cliente = Cliente.objects.create(nombre="Ana Pérez")
        self._agregar(1)
        self._confirmar(cliente=cliente.pk)
        self.assertContains(self.client.get(reverse("ventas:lista")), "Ana Pérez")
        self.assertContains(self.client.get(reverse("ventas:lista"), {"q": "Ana"}), "Ana Pérez")
        self.assertNotContains(self.client.get(reverse("ventas:lista"), {"q": "Zoe"}), "Ana Pérez")

        