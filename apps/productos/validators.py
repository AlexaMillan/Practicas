from django.core.exceptions import ValidationError

TAMANO_MAXIMO_MB = 5


def validar_tamano_imagen(archivo):
    """Limita el peso de las fotos para que el catálogo cargue rápido."""
    if archivo.size > TAMANO_MAXIMO_MB * 1024 * 1024:
        raise ValidationError(
            f"La imagen pesa demasiado. El máximo permitido es {TAMANO_MAXIMO_MB} MB."
        )
