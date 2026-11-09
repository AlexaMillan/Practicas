from django.contrib import admin

from .models import MovimientoInventario


@admin.register(MovimientoInventario)
class MovimientoInventarioAdmin(admin.ModelAdmin):
    list_display = ("fecha", "variante", "tipo", "cantidad", "usuario", "venta")
    list_filter = ("tipo", "fecha")
    search_fields = ("variante__sku", "variante__producto__nombre", "nota")
    date_hierarchy = "fecha"
    readonly_fields = ("usuario",)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.usuario = request.user
        super().save_model(request, obj, form, change)

    def has_change_permission(self, request, obj=None):
        return obj is None

    def has_delete_permission(self, request, obj=None):
        return False
