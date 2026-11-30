from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models

from .validators import validar_tamano_imagen


class Categoria(models.Model):
    nombre = models.CharField("nombre", max_length=100, unique=True)
    descripcion = models.TextField("descripción", blank=True)
    activa = models.BooleanField("activa", default=True)
    creado_en = models.DateTimeField("creado en", auto_now_add=True)

    class Meta:
        verbose_name = "categoría"
        verbose_name_plural = "categorías"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    nombre = models.CharField("nombre", max_length=150)
    marca = models.CharField("marca", max_length=80, blank=True)
    descripcion = models.TextField("descripción", blank=True)
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="productos",
        verbose_name="categoría",
    )
    precio_venta = models.DecimalField(
        "precio de venta",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    imagen = models.ImageField(
        "imagen",
        upload_to="productos/%Y/%m/",
        blank=True,
        validators=[
            FileExtensionValidator(["jpg", "jpeg", "png", "webp"]),
            validar_tamano_imagen,
        ],
        help_text="Formatos JPG, PNG o WEBP. Máximo 5 MB.",
    )
    activo = models.BooleanField("activo", default=True)
    creado_en = models.DateTimeField("creado en", auto_now_add=True)
    actualizado_en = models.DateTimeField("actualizado en", auto_now=True)

    class Meta:
        verbose_name = "producto"
        verbose_name_plural = "productos"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Variante(models.Model):
    producto = models.ForeignKey(
        Producto,
        on_delete=models.PROTECT,
        related_name="variantes",
        verbose_name="producto",
    )
    sku = models.CharField("código SKU", max_length=50, unique=True)
    talla = models.CharField("talla o medida", max_length=20)
    color = models.CharField("color", max_length=50, blank=True)
    stock_minimo = models.PositiveIntegerField("stock mínimo", default=0)
    activa = models.BooleanField("activa", default=True)

    class Meta:
        verbose_name = "variante"
        verbose_name_plural = "variantes"
        ordering = ["producto__nombre", "talla", "color"]
        constraints = [
            models.UniqueConstraint(
                fields=["producto", "talla", "color"],
                name="variante_unica_por_producto",
            )
        ]

    def __str__(self):
        partes = [self.producto.nombre, self.talla, self.color]
        return " - ".join(p for p in partes if p)
    