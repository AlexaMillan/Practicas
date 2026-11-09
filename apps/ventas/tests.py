from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.clientes.models import Cliente
from apps.inventario.models import MovimientoInventario
from apps.inventario.services import stock_actual
from apps.productos.models import Categoria, Producto, Variante

from .models import Venta
from .services import StockInsuficiente, VentaError, registrar_venta


class RegistrarVentaTests(TestCase):
    def setUp(self):
        self.vendedor = get_user_model().objects.create_user(
            username="vendedor", password="clave12345"
        )
        categoria = Categoria.objects.create(nombre="Camisetas")
        self.producto = Producto.objects.create(
            nombre="Camiseta básica",
            categoria=categoria,
            precio_venta=Decimal("50000"),
        )
        self.variante = Variante.objects.create(
            producto=self.producto, sku="CAM-M-AZUL", talla="M", color="Azul"
        )
        MovimientoInventario.objects.create(
            variante=self.variante,
            tipo=MovimientoInventario.Tipo.ENTRADA,
            cantidad=10,
            usuario=self.vendedor,
        )

    def test_venta_calcula_total_y_descuenta_stock(self):
        venta = registrar_venta(
            vendedor=self.vendedor, items=[(self.variante, 3)]
        )
        self.assertEqual(venta.total, Decimal("150000"))
        self.assertEqual(venta.estado, Venta.Estado.COMPLETADA)
        self.assertEqual(stock_actual(self.variante), 7)

    def test_venta_genera_movimiento_de_salida(self):
        venta = registrar_venta(
            vendedor=self.vendedor, items=[(self.variante, 3)]
        )
        movimiento = MovimientoInventario.objects.get(venta=venta)
        self.assertEqual(movimiento.tipo, MovimientoInventario.Tipo.VENTA)
        self.assertEqual(movimiento.cantidad, -3)

    def test_precio_se_conserva_si_el_producto_cambia(self):
        venta = registrar_venta(
            vendedor=self.vendedor, items=[(self.variante, 1)]
        )
        self.producto.precio_venta = Decimal("60000")
        self.producto.save()
        detalle = venta.detalles.get()
        self.assertEqual(detalle.precio_unitario, Decimal("50000"))

    def test_no_permite_vender_mas_del_stock(self):
        with self.assertRaises(StockInsuficiente):
            registrar_venta(
                vendedor=self.vendedor, items=[(self.variante, 11)]
            )
        self.assertEqual(Venta.objects.count(), 0)
        self.assertEqual(stock_actual(self.variante), 10)

    def test_si_una_linea_falla_no_se_guarda_nada(self):
        sin_stock = Variante.objects.create(
            producto=self.producto, sku="CAM-L-AZUL", talla="L", color="Azul"
        )
        with self.assertRaises(StockInsuficiente):
            registrar_venta(
                vendedor=self.vendedor,
                items=[(self.variante, 2), (sin_stock, 1)],
            )
        self.assertEqual(Venta.objects.count(), 0)
        self.assertEqual(stock_actual(self.variante), 10)

    def test_variantes_repetidas_se_suman(self):
        venta = registrar_venta(
            vendedor=self.vendedor,
            items=[(self.variante, 2), (self.variante, 3)],
        )
        self.assertEqual(venta.detalles.count(), 1)
        self.assertEqual(venta.detalles.get().cantidad, 5)
        self.assertEqual(stock_actual(self.variante), 5)

    def test_venta_sin_productos_es_rechazada(self):
        with self.assertRaises(VentaError):
            registrar_venta(vendedor=self.vendedor, items=[])

    def test_cantidad_cero_es_rechazada(self):
        with self.assertRaises(VentaError):
            registrar_venta(
                vendedor=self.vendedor, items=[(self.variante, 0)]
            )

    def test_variante_inactiva_no_se_puede_vender(self):
        self.variante.activa = False
        self.variante.save()
        with self.assertRaises(VentaError):
            registrar_venta(
                vendedor=self.vendedor, items=[(self.variante, 1)]
            )

    def test_venta_con_y_sin_cliente(self):
        cliente = Cliente.objects.create(nombre="María Pérez")
        con_cliente = registrar_venta(
            vendedor=self.vendedor,
            items=[(self.variante, 1)],
            cliente=cliente,
        )
        al_mostrador = registrar_venta(
            vendedor=self.vendedor, items=[(self.variante, 1)]
        )
        self.assertEqual(con_cliente.cliente, cliente)
        self.assertIsNone(al_mostrador.cliente)
