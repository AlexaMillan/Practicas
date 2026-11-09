from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class MovimientoInventario(models.Model):
    class Tipo(models.TextChoices):
        ENTRADA = "ENTRADA", "Entrada"
        VENTA = "VENTA", "Salida por venta"
        DEVOLUCION = "DEVOLUCION", "Devolución"
        AJUSTE = "AJUSTE", "Ajuste"

    variante = models.ForeignKey(
        "productos.Variante",
        on_delete=models.PROTECT,
        related_name="movimientos",
        verbose_name="variante",
    )
    tipo = models.CharField("tipo", max_length=20, choices=Tipo.choices)
    cantidad = models.IntegerField("cantidad")
    nota = models.CharField("nota", max_length=200, blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="movimientos_inventario",
        verbose_name="registrado por",
    )
    venta = models.ForeignKey(
        "ventas.Venta",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movimientos",
        verbose_name="venta",
    )
    fecha = models.DateTimeField("fecha", auto_now_add=True)

    class Meta:
        verbose_name = "movimiento de inventario"
        verbose_name_plural = "movimientos de inventario"
        ordering = ["-fecha", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(cantidad=0),
                name="movimiento_cantidad_no_cero",
            )
        ]

    def clean(self):
        super().clean()
        if self.cantidad is None:
            return
        if self.cantidad == 0:
            raise ValidationError({"cantidad": "La cantidad no puede ser 0."})
        if self.tipo in (self.Tipo.ENTRADA, self.Tipo.DEVOLUCION) and self.cantidad < 0:
            raise ValidationError(
                {"cantidad": "Las entradas y devoluciones deben ser positivas."}
            )
        if self.tipo == self.Tipo.VENTA and self.cantidad > 0:
            raise ValidationError(
                {"cantidad": "Las salidas por venta deben ser negativas."}
            )

    def __str__(self):
        return f"{self.get_tipo_display()} {self.cantidad:+d} - {self.variante}"
