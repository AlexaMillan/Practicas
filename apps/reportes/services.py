"""Consultas de los reportes: viven aquí para que las pantallas y las pruebas las reutilicen."""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.utils import timezone

from apps.inventario.services import con_stock
from apps.productos.models import Variante
from apps.ventas.models import DetalleVenta, Venta

CERO = Decimal("0")


def _variantes_activas_con_stock():
    return con_stock(
        Variante.objects.select_related("producto", "producto__categoria").filter(
            activa=True, producto__activo=True
        )
    )


def inventario_actual(categoria_id=None, busqueda=""):
    """Existencias y valor (a precio de venta) de cada variante activa."""
    variantes = _variantes_activas_con_stock()
    if busqueda:
        variantes = variantes.filter(
            Q(sku__icontains=busqueda)
            | Q(producto__nombre__icontains=busqueda)
            | Q(producto__marca__icontains=busqueda)
        )
    if categoria_id:
        variantes = variantes.filter(producto__categoria_id=categoria_id)
    variantes = variantes.order_by("producto__nombre", "talla", "color")

    filas = []
    unidades = 0
    valor_total = CERO
    for variante in variantes:
        valor = variante.stock * variante.producto.precio_venta
        filas.append({"variante": variante, "valor": valor})
        unidades += variante.stock
        valor_total += valor
    return {"filas": filas, "unidades": unidades, "valor_total": valor_total}


def bajo_stock():
    """Variantes con existencias iguales o menores a su stock mínimo."""
    variantes = (
        _variantes_activas_con_stock()
        .filter(stock__lte=F("stock_minimo"))
        .order_by("stock", "producto__nombre", "talla", "color")
    )
    return [
        {
            "variante": v,
            "faltante": max(v.stock_minimo - v.stock, 0),
            "agotado": v.stock <= 0,
        }
        for v in variantes
    ]


def rango_por_defecto():
    """Últimos 30 días, contando hoy."""
    hasta = timezone.localdate()
    return hasta - timedelta(days=29), hasta


def reporte_ventas(desde, hasta):
    """Resumen de las ventas completadas entre dos fechas (ambas incluidas)."""
    ventas = Venta.objects.filter(
        estado=Venta.Estado.COMPLETADA,
        fecha__date__gte=desde,
        fecha__date__lte=hasta,
    )
    resumen = ventas.aggregate(total=Sum("total"), cantidad=Count("id"))
    total = resumen["total"] or CERO
    cantidad = resumen["cantidad"] or 0
    ticket_promedio = (total / cantidad) if cantidad else CERO

    nombres_pago = dict(Venta.MetodoPago.choices)
    por_metodo = list(
        ventas.values("metodo_pago")
        .annotate(cantidad=Count("id"), total=Sum("total"))
        .order_by("-total")
    )
    for fila in por_metodo:
        fila["nombre"] = nombres_pago.get(fila["metodo_pago"], fila["metodo_pago"])
        fila["porcentaje"] = int(fila["total"] * 100 / total) if total else 0

    por_vendedor = list(
        ventas.values("vendedor__username", "vendedor__first_name", "vendedor__last_name")
        .annotate(cantidad=Count("id"), total=Sum("total"))
        .order_by("-total")
    )
    for fila in por_vendedor:
        nombre = f"{fila['vendedor__first_name']} {fila['vendedor__last_name']}".strip()
        fila["nombre"] = nombre or fila["vendedor__username"]

    importe = ExpressionWrapper(
        F("cantidad") * F("precio_unitario"),
        output_field=DecimalField(max_digits=14, decimal_places=2),
    )
    mas_vendidos = list(
        DetalleVenta.objects.filter(venta__in=ventas)
        .values(
            "variante_id",
            "variante__sku",
            "variante__producto__nombre",
            "variante__talla",
            "variante__color",
        )
        .annotate(unidades=Sum("cantidad"), monto=Sum(importe))
        .order_by("-unidades", "-monto")[:10]
    )

    listado = ventas.select_related("vendedor", "cliente").order_by("-fecha")
    return {
        "total": total,
        "cantidad": cantidad,
        "ticket_promedio": ticket_promedio,
        "por_metodo": por_metodo,
        "por_vendedor": por_vendedor,
        "mas_vendidos": mas_vendidos,
        "ventas": listado,
    }


def resumen_general():
    """Cifras del panel principal de reportes."""
    completadas = Venta.objects.filter(estado=Venta.Estado.COMPLETADA)
    datos = completadas.aggregate(total=Sum("total"), cantidad=Count("id"))
    total = datos["total"] or CERO
    cantidad = datos["cantidad"] or 0
    inventario = inventario_actual()
    return {
        "total_ventas": total,
        "cantidad_ventas": cantidad,
        "ticket_promedio": (total / cantidad) if cantidad else CERO,
        "unidades_inventario": inventario["unidades"],
        "valor_inventario": inventario["valor_total"],
        "cantidad_bajo_stock": len(bajo_stock()),
        "ventas_recientes": Venta.objects.select_related("vendedor").order_by("-fecha")[:5],
    }
