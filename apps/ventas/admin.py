from django.contrib import admin

from .models import DetalleVenta, Venta


class DetalleVentaInline(admin.TabularInline):
    model = DetalleVenta
    extra = 1


@admin.register(Venta)
class VentaAdmin(admin.ModelAdmin):
    list_display = ("id", "fecha", "vendedor", "cliente", "metodo_pago", "estado", "total")
    list_filter = ("estado", "metodo_pago", "fecha")
    search_fields = ("cliente__nombre", "cliente__documento", "vendedor__username")
    date_hierarchy = "fecha"
    inlines = [DetalleVentaInline]
