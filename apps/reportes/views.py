import csv
from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from apps.productos.models import Categoria
from apps.usuarios.permisos import solo_administradores

from . import services


@login_required
def inicio(request):
    return render(request, "reportes/inicio.html")


# ---------- utilidades ----------
def _celda(valor):
    """Prepara un valor para el CSV (formato de Excel en español y sin fórmulas)."""
    if isinstance(valor, Decimal):
        valor = valor.quantize(Decimal("0.01"))
        if valor == valor.to_integral_value():
            return int(valor)
        return str(valor).replace(".", ",")
    if isinstance(valor, str) and valor.startswith(("=", "+", "-", "@")):
        return "'" + valor
    return valor


def _csv(nombre_archivo, encabezados, filas):
    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = f'attachment; filename="{nombre_archivo}"'
    respuesta.write("\ufeff")  # para que Excel reconozca las tildes
    escritor = csv.writer(respuesta, delimiter=";")
    escritor.writerow(encabezados)
    for fila in filas:
        escritor.writerow([_celda(valor) for valor in fila])
    return respuesta


def _fecha(texto, por_defecto):
    try:
        return date.fromisoformat(texto)
    except (TypeError, ValueError):
        return por_defecto


def _hoy():
    return timezone.localdate().isoformat()


# ---------- pantallas ----------
@solo_administradores
def panel(request):
    return render(request, "reportes/dashboard.html", services.resumen_general())


@solo_administradores
def reporte_inventario(request):
    categoria_id = request.GET.get("categoria", "")
    busqueda = request.GET.get("q", "").strip()
    datos = services.inventario_actual(
        categoria_id if categoria_id.isdigit() else None, busqueda
    )

    if request.GET.get("formato") == "csv":
        filas = [
            (
                f["variante"].producto.nombre,
                f["variante"].producto.marca,
                f["variante"].producto.categoria.nombre,
                f["variante"].talla,
                f["variante"].color,
                f["variante"].sku,
                f["variante"].producto.precio_venta,
                f["variante"].stock,
                f["valor"],
            )
            for f in datos["filas"]
        ]
        return _csv(
            f"inventario_actual_{_hoy()}.csv",
            ["Producto", "Marca", "Categoría", "Talla o medida", "Color", "SKU",
             "Precio", "Existencias", "Valor"],
            filas,
        )

    contexto = {
        **datos,
        "categorias": Categoria.objects.filter(activa=True),
        "categoria_id": categoria_id,
        "busqueda": busqueda,
    }
    return render(request, "reportes/inventario.html", contexto)


@solo_administradores
def reporte_bajo_stock(request):
    filas = services.bajo_stock()

    if request.GET.get("formato") == "csv":
        return _csv(
            f"bajo_stock_{_hoy()}.csv",
            ["Producto", "Marca", "Categoría", "Talla o medida", "Color", "SKU",
             "Existencias", "Stock mínimo", "Faltante", "Estado"],
            [
                (
                    f["variante"].producto.nombre,
                    f["variante"].producto.marca,
                    f["variante"].producto.categoria.nombre,
                    f["variante"].talla,
                    f["variante"].color,
                    f["variante"].sku,
                    f["variante"].stock,
                    f["variante"].stock_minimo,
                    f["faltante"],
                    "Agotado" if f["agotado"] else "Stock bajo",
                )
                for f in filas
            ],
        )

    return render(request, "reportes/bajo_stock.html", {"filas": filas})


@solo_administradores
def reporte_ventas(request):
    desde_defecto, hasta_defecto = services.rango_por_defecto()
    desde = _fecha(request.GET.get("desde"), desde_defecto)
    hasta = _fecha(request.GET.get("hasta"), hasta_defecto)

    if desde > hasta:
        messages.error(
            request,
            "La fecha inicial no puede ser posterior a la final. "
            "Se muestran los últimos 30 días.",
        )
        desde, hasta = desde_defecto, hasta_defecto

    datos = services.reporte_ventas(desde, hasta)

    if request.GET.get("formato") == "csv":
        filas = [
            (
                venta.pk,
                timezone.localtime(venta.fecha).strftime("%d/%m/%Y %H:%M"),
                venta.vendedor.get_full_name() or venta.vendedor.username,
                venta.cliente.nombre if venta.cliente else "Mostrador",
                venta.get_metodo_pago_display(),
                venta.total,
            )
            for venta in datos["ventas"]
        ]
        return _csv(
            f"ventas_{desde.isoformat()}_a_{hasta.isoformat()}.csv",
            ["N.º de venta", "Fecha", "Vendedor", "Cliente", "Método de pago", "Total"],
            filas,
        )

    return render(request, "reportes/ventas.html", {**datos, "desde": desde, "hasta": hasta})
