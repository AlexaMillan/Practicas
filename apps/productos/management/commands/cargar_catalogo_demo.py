"""Carga productos de ejemplo de Serom SB (con fotos) para probar y mostrar el sistema."""
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from apps.inventario.models import MovimientoInventario
from apps.productos.models import Categoria, Producto, Variante

EXISTENCIAS_INICIALES = 10
STOCK_MINIMO = 3

# Precios tomados de las publicaciones de la marca. La foto se toma de static/img.
CATALOGO = [
    {
        "nombre": "Beanie Serom", "marca": "Serom", "categoria": "Gorros",
        "precio": 30000, "prefijo": "BEA", "imagen": "login-beanies.jpg",
        "tallas": ["Única"], "colores": ["Negro", "Blanco", "Turquesa", "Amarillo", "Rosa"],
    },
    {
        "nombre": "Bucket Hat Serom", "marca": "Serom", "categoria": "Gorros",
        "precio": 30000, "prefijo": "BUC", "imagen": "login-gorros.jpg",
        "tallas": ["Única"], "colores": ["Negro", "Amarillo", "Naranja", "Turquesa", "Rosa"],
    },
    {
        "nombre": "Chaqueta Black & White", "marca": "Serom", "categoria": "Ropa",
        "precio": 110000, "prefijo": "CHA", "imagen": "",
        "tallas": ["S", "M", "L"], "colores": ["Negro"],
    },
    {
        "nombre": "Gafas", "marca": "", "categoria": "Accesorios",
        "precio": 40000, "prefijo": "GAF", "imagen": "",
        "tallas": ["Única"], "colores": ["Morado", "Amarillo", "Rojo"],
    },
    {
        "nombre": "Medias Tie Dye", "marca": "Nike", "categoria": "Accesorios",
        "precio": 25000, "prefijo": "MED", "imagen": "",
        "tallas": ["Única"], "colores": ["Rosa"],
    },
    {
        "nombre": "Air Jordan 1 Retro High OG", "marca": "Nike", "categoria": "Calzado",
        "precio": 200000, "prefijo": "AJ1", "imagen": "",
        "tallas": ["38", "39", "40", "41", "42"], "colores": ["Negro y rosa"],
    },
]


class Command(BaseCommand):
    help = "Carga productos de ejemplo con sus variantes, existencias iniciales y fotos."

    @transaction.atomic
    def handle(self, *args, **opciones):
        usuario = (
            get_user_model()
            .objects.filter(is_staff=True, is_active=True)
            .order_by("pk")
            .first()
        )
        if usuario is None:
            raise CommandError(
                "Primero crea un administrador con: python manage.py createsuperuser"
            )

        productos_nuevos = variantes_nuevas = fotos = 0
        for datos in CATALOGO:
            categoria, _ = Categoria.objects.get_or_create(nombre=datos["categoria"])
            producto, creado = Producto.objects.get_or_create(
                nombre=datos["nombre"],
                marca=datos["marca"],
                categoria=categoria,
                defaults={"precio_venta": datos["precio"]},
            )
            productos_nuevos += creado

            if datos["imagen"] and not producto.imagen:
                ruta = Path(settings.BASE_DIR) / "static" / "img" / datos["imagen"]
                if ruta.exists():
                    with ruta.open("rb") as archivo:
                        producto.imagen.save(datos["imagen"], File(archivo), save=True)
                    fotos += 1

            for talla in datos["tallas"]:
                for color in datos["colores"]:
                    sku = slugify(f"{datos['prefijo']}-{talla}-{color}").upper()
                    variante, nueva = Variante.objects.get_or_create(
                        sku=sku,
                        defaults={
                            "producto": producto,
                            "talla": talla,
                            "color": color,
                            "stock_minimo": STOCK_MINIMO,
                        },
                    )
                    if nueva:
                        variantes_nuevas += 1
                        MovimientoInventario.objects.create(
                            variante=variante,
                            tipo=MovimientoInventario.Tipo.ENTRADA,
                            cantidad=EXISTENCIAS_INICIALES,
                            nota="Existencias de ejemplo (catálogo demo)",
                            usuario=usuario,
                        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Listo: {productos_nuevos} productos nuevos, "
                f"{variantes_nuevas} variantes nuevas y {fotos} fotos agregadas."
            )
        )
