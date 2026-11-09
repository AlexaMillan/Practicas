from django.db.models import Sum
from django.db.models.functions import Coalesce

from .models import MovimientoInventario


def stock_actual(variante):
    """Devuelve el stock actual de una variante (suma de sus movimientos)."""
    total = MovimientoInventario.objects.filter(variante=variante).aggregate(
        total=Sum("cantidad")
    )["total"]
    return total or 0


def con_stock(queryset):
    """Agrega a un listado de variantes el campo `stock` calculado."""
    return queryset.annotate(stock=Coalesce(Sum("movimientos__cantidad"), 0))
