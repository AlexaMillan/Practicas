from decimal import Decimal

from django.db import transaction

from apps.inventario.models import MovimientoInventario
from apps.inventario.services import stock_actual
from apps.productos.models import Variante

from .models import DetalleVenta, Venta


class VentaError(Exception):
    """Error de negocio al registrar una venta."""


class StockInsuficiente(VentaError):
    """No hay existencias suficientes de una variante."""


@transaction.atomic
def registrar_venta(
    *,
    vendedor,
    items,
    cliente=None,
    metodo_pago=Venta.MetodoPago.EFECTIVO,
    observaciones="",
):
    """
    Registra una venta completa.

    items: lista de tuplas (variante, cantidad). Ejemplo:
        [(variante_1, 2), (variante_2, 1)]
    """
    if not items:
        raise VentaError("La venta debe tener al menos un producto.")

    # Si una variante se repite, se suman sus cantidades.
    cantidades = {}
    for variante, cantidad in items:
        if cantidad < 1:
            raise VentaError("La cantidad debe ser al menos 1.")
        cantidades[variante.pk] = cantidades.get(variante.pk, 0) + cantidad

    venta = Venta.objects.create(
        vendedor=vendedor,
        cliente=cliente,
        metodo_pago=metodo_pago,
        observaciones=observaciones,
    )

    total = Decimal("0")
    # Se procesan en orden para evitar bloqueos cruzados entre ventas simultáneas.
    for pk in sorted(cantidades):
        cantidad = cantidades[pk]

        # select_for_update bloquea la fila mientras dura la transacción.
        variante = (
            Variante.objects.select_for_update()
            .select_related("producto")
            .get(pk=pk)
        )

        if not variante.activa or not variante.producto.activo:
            raise VentaError(f"{variante} no está disponible para la venta.")

        disponible = stock_actual(variante)
        if cantidad > disponible:
            raise StockInsuficiente(
                f"Stock insuficiente de {variante}: "
                f"disponible {disponible}, solicitado {cantidad}."
            )

        precio = variante.producto.precio_venta
        DetalleVenta.objects.create(
            venta=venta,
            variante=variante,
            cantidad=cantidad,
            precio_unitario=precio,
        )
        MovimientoInventario.objects.create(
            variante=variante,
            tipo=MovimientoInventario.Tipo.VENTA,
            cantidad=-cantidad,
            usuario=vendedor,
            venta=venta,
            nota=f"Venta #{venta.pk}",
        )
        total += precio * cantidad

    venta.total = total
    venta.save(update_fields=["total"])
    return venta
