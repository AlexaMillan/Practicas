from django.db import models


class Cliente(models.Model):
    nombre = models.CharField("nombre", max_length=150)
    documento = models.CharField(
        "documento",
        max_length=20,
        unique=True,
        null=True,
        blank=True,
    )
    telefono = models.CharField("teléfono", max_length=20, blank=True)
    correo = models.EmailField("correo electrónico", blank=True)
    activo = models.BooleanField("activo", default=True)
    creado_en = models.DateTimeField("creado en", auto_now_add=True)

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre
