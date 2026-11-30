import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.inventario.models import MovimientoInventario
from apps.productos.models import Categoria, Producto, Variante
from apps.ventas.models import Venta
from apps.ventas.services import registrar_venta

from . import services

Usuario = get_user_model()
URLS = ("reportes_panel", "reportes_inventario", "reportes_bajo_stock", "reportes_ventas")


class ReportesBase(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            username="admin", password="clave12345", is_staff=True
        )
        self.vendedor = Usuario.objects.create_user(
            username="vendedor", password="clave12345", first_name="Vera", last_name="Soto"
        )
        self.camisetas = Categoria.objects.create(nombre="Camisetas")
        self.gorros = Categoria.objects.create(nombre="Gorros")
        self.camiseta = self.crear_variante(
            "Camiseta básica", "CAM-M", "M", 50000, self.camisetas, stock=10, minimo=2
        )
        self.gorro = self.crear_variante(
            "Gorro beanie", "GOR-U", "Única", 30000, self.gorros, stock=3, minimo=5
        )
        self.client.force_login(self.admin)

    def crear_variante(self, nombre, sku, talla, precio, categoria, stock, minimo):
        producto = Producto.objects.create(
            nombre=nombre, marca="Serom", categoria=categoria, precio_venta=Decimal(precio)
        )
        variante = Variante.objects.create(
            producto=producto, sku=sku, talla=talla, color="Negro", stock_minimo=minimo
        )
        if stock:
            MovimientoInventario.objects.create(
                variante=variante,
                tipo=MovimientoInventario.Tipo.ENTRADA,
                cantidad=stock,
                usuario=self.admin,
            )
        return variante

    def vender(self, items, **extra):
        return registrar_venta(vendedor=self.vendedor, items=items, **extra)

    def filas_csv(self, respuesta):
        texto = respuesta.content.decode("utf-8")
        return list(csv.reader(io.StringIO(texto.lstrip("\ufeff")), delimiter=";"))


class AccesoReportesTests(ReportesBase):
    def test_sin_sesion_se_redirige_al_login(self):
        self.client.logout()
        for nombre in URLS:
            respuesta = self.client.get(reverse(nombre))
            self.assertEqual(respuesta.status_code, 302, nombre)
            self.assertIn("/cuentas/login/", respuesta.url)

    def test_un_vendedor_recibe_acceso_denegado(self):
        self.client.force_login(self.vendedor)
        for nombre in URLS:
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 403, nombre)

    def test_el_administrador_ve_todos_los_reportes(self):
        for nombre in URLS:
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 200, nombre)


class InventarioActualTests(ReportesBase):
    def test_calcula_unidades_y_valor_del_inventario(self):
        datos = services.inventario_actual()
        self.assertEqual(datos["unidades"], 13)
        self.assertEqual(datos["valor_total"], Decimal("590000"))

    def test_la_pantalla_muestra_los_totales_en_pesos(self):
        respuesta = self.client.get(reverse("reportes_inventario"))
        self.assertContains(respuesta, "590.000")

    def test_filtra_por_categoria_y_por_texto(self):
        respuesta = self.client.get(
            reverse("reportes_inventario"), {"categoria": self.gorros.pk}
        )
        self.assertContains(respuesta, "Gorro beanie")
        self.assertNotContains(respuesta, "Camiseta básica")
        respuesta = self.client.get(reverse("reportes_inventario"), {"q": "CAM-M"})
        self.assertContains(respuesta, "Camiseta básica")
        self.assertNotContains(respuesta, "Gorro beanie")

    def test_las_ventas_descuentan_del_inventario(self):
        self.vender([(self.camiseta, 4)])
        self.assertEqual(services.inventario_actual()["unidades"], 9)

    def test_no_incluye_productos_retirados(self):
        self.gorro.activa = False
        self.gorro.save()
        self.assertEqual(services.inventario_actual()["unidades"], 10)

    def test_exporta_a_csv_para_excel(self):
        respuesta = self.client.get(reverse("reportes_inventario"), {"formato": "csv"})
        self.assertEqual(respuesta["Content-Type"], "text/csv; charset=utf-8")
        self.assertTrue(respuesta.content.decode("utf-8").startswith("\ufeff"))
        filas = self.filas_csv(respuesta)
        self.assertEqual(filas[0][0], "Producto")
        self.assertEqual(len(filas), 3)
        self.assertIn("500000", filas[1] + filas[2])

    def test_el_csv_neutraliza_formulas(self):
        self.camiseta.producto.nombre = "=SUMA(1;1)"
        self.camiseta.producto.save()
        respuesta = self.client.get(reverse("reportes_inventario"), {"formato": "csv"})
        self.assertIn("'=SUMA(1;1)", respuesta.content.decode("utf-8"))


class BajoStockTests(ReportesBase):
    def test_lista_solo_lo_que_esta_en_o_bajo_el_minimo(self):
        filas = services.bajo_stock()
        self.assertEqual([f["variante"] for f in filas], [self.gorro])
        self.assertEqual(filas[0]["faltante"], 2)
        self.assertFalse(filas[0]["agotado"])

    def test_marca_los_agotados_y_los_ordena_primero(self):
        agotado = self.crear_variante(
            "Medias", "MED-U", "Única", 25000, self.camisetas, stock=0, minimo=1
        )
        filas = services.bajo_stock()
        self.assertEqual(filas[0]["variante"], agotado)
        self.assertTrue(filas[0]["agotado"])
        respuesta = self.client.get(reverse("reportes_bajo_stock"))
        self.assertContains(respuesta, "Agotado")
        self.assertContains(respuesta, "Stock bajo")

    def test_una_venta_puede_dejar_un_producto_en_bajo_stock(self):
        self.vender([(self.camiseta, 8)])
        self.assertIn(self.camiseta, [f["variante"] for f in services.bajo_stock()])

    def test_sin_alertas_muestra_un_mensaje_positivo(self):
        self.gorro.stock_minimo = 1
        self.gorro.save()
        respuesta = self.client.get(reverse("reportes_bajo_stock"))
        self.assertContains(respuesta, "Todo en orden")

    def test_exporta_a_csv(self):
        respuesta = self.client.get(reverse("reportes_bajo_stock"), {"formato": "csv"})
        filas = self.filas_csv(respuesta)
        self.assertEqual(filas[0][-1], "Estado")
        self.assertEqual(filas[1][-1], "Stock bajo")


class ReporteVentasTests(ReportesBase):
    def test_totales_ticket_promedio_y_metodos_de_pago(self):
        self.vender([(self.camiseta, 2), (self.gorro, 1)])
        self.vender([(self.camiseta, 1)], metodo_pago=Venta.MetodoPago.TARJETA)
        desde, hasta = services.rango_por_defecto()
        datos = services.reporte_ventas(desde, hasta)
        self.assertEqual(datos["total"], Decimal("180000"))
        self.assertEqual(datos["cantidad"], 2)
        self.assertEqual(datos["ticket_promedio"], Decimal("90000"))
        metodos = {f["metodo_pago"]: f["total"] for f in datos["por_metodo"]}
        self.assertEqual(metodos["EFECTIVO"], Decimal("130000"))
        self.assertEqual(metodos["TARJETA"], Decimal("50000"))

    def test_excluye_ventas_anuladas_y_fuera_del_rango(self):
        valida = self.vender([(self.camiseta, 1)])
        anulada = self.vender([(self.camiseta, 1)])
        antigua = self.vender([(self.camiseta, 1)])
        Venta.objects.filter(pk=anulada.pk).update(estado=Venta.Estado.ANULADA)
        Venta.objects.filter(pk=antigua.pk).update(
            fecha=timezone.now() - timedelta(days=60)
        )
        desde, hasta = services.rango_por_defecto()
        datos = services.reporte_ventas(desde, hasta)
        self.assertEqual(datos["cantidad"], 1)
        self.assertEqual(list(datos["ventas"]), [valida])

    def test_un_rango_amplio_incluye_las_ventas_antiguas(self):
        antigua = self.vender([(self.camiseta, 1)])
        Venta.objects.filter(pk=antigua.pk).update(
            fecha=timezone.now() - timedelta(days=60)
        )
        hoy = timezone.localdate()
        datos = services.reporte_ventas(hoy - timedelta(days=90), hoy)
        self.assertEqual(datos["cantidad"], 1)

    def test_productos_mas_vendidos_ordenados_por_unidades(self):
        self.vender([(self.gorro, 3), (self.camiseta, 1)])
        desde, hasta = services.rango_por_defecto()
        top = services.reporte_ventas(desde, hasta)["mas_vendidos"]
        self.assertEqual(top[0]["variante__sku"], "GOR-U")
        self.assertEqual(top[0]["unidades"], 3)
        self.assertEqual(top[0]["monto"], Decimal("90000"))

    def test_agrupa_por_vendedor(self):
        self.vender([(self.camiseta, 1)])
        desde, hasta = services.rango_por_defecto()
        vendedores = services.reporte_ventas(desde, hasta)["por_vendedor"]
        self.assertEqual(vendedores[0]["nombre"], "Vera Soto")

    def test_la_pantalla_muestra_los_resultados(self):
        self.vender([(self.camiseta, 2)])
        respuesta = self.client.get(reverse("reportes_ventas"))
        self.assertContains(respuesta, "100.000")
        self.assertContains(respuesta, "Camiseta básica")

    def test_un_rango_invalido_avisa_y_usa_los_ultimos_30_dias(self):
        respuesta = self.client.get(
            reverse("reportes_ventas"), {"desde": "2030-01-02", "hasta": "2030-01-01"}
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "La fecha inicial no puede ser posterior")

    def test_fechas_mal_escritas_usan_el_rango_por_defecto(self):
        respuesta = self.client.get(
            reverse("reportes_ventas"), {"desde": "ayer", "hasta": "hoy"}
        )
        self.assertEqual(respuesta.status_code, 200)

    def test_exporta_a_csv(self):
        self.vender([(self.camiseta, 2), (self.gorro, 1)])
        respuesta = self.client.get(reverse("reportes_ventas"), {"formato": "csv"})
        filas = self.filas_csv(respuesta)
        self.assertEqual(filas[0][0], "N.º de venta")
        self.assertEqual(filas[1][3], "Mostrador")
        self.assertEqual(filas[1][-1], "130000")


class PanelReportesTests(ReportesBase):
    def test_resume_ventas_e_inventario(self):
        self.vender([(self.camiseta, 2)])
        resumen = services.resumen_general()
        self.assertEqual(resumen["total_ventas"], Decimal("100000"))
        self.assertEqual(resumen["cantidad_ventas"], 1)
        self.assertEqual(resumen["ticket_promedio"], Decimal("100000"))
        self.assertEqual(resumen["unidades_inventario"], 11)
        self.assertEqual(resumen["cantidad_bajo_stock"], 1)

    def test_sin_ventas_no_falla(self):
        resumen = services.resumen_general()
        self.assertEqual(resumen["ticket_promedio"], 0)
        respuesta = self.client.get(reverse("reportes_panel"))
        self.assertContains(respuesta, "Todavía no hay ventas registradas")

    def test_muestra_las_ultimas_ventas(self):
        venta = self.vender([(self.camiseta, 1)])
        respuesta = self.client.get(reverse("reportes_panel"))
        self.assertContains(respuesta, reverse("ventas:comprobante", args=[venta.pk]))
