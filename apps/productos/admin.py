from django.contrib import admin

from apps.inventario.services import con_stock

from .models import Categoria, Producto, Variante


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "activa")
    list_filter = ("activa",)
    search_fields = ("nombre",)


class VarianteInline(admin.TabularInline):
    model = Variante
    extra = 1


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "categoria", "precio_venta", "activo")
    list_filter = ("categoria", "activo")
    search_fields = ("nombre",)
    inlines = [VarianteInline]


@admin.register(Variante)
class VarianteAdmin(admin.ModelAdmin):
    list_display = (
        "sku",
        "producto",
        "talla",
        "color",
        "stock",
        "stock_minimo",
        "stock_suficiente",
        "activa",
    )
    list_filter = ("activa", "talla")
    search_fields = ("sku", "producto__nombre")

    def get_queryset(self, request):
        return con_stock(super().get_queryset(request))

    @admin.display(description="Stock", ordering="stock")
    def stock(self, obj):
        return obj.stock

    @admin.display(description="Stock suficiente", boolean=True)
    def stock_suficiente(self, obj):
        return obj.stock > obj.stock_minimo

    