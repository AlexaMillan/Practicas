import io

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image


def imagen_de_prueba(nombre="foto.png", formato="PNG", tamano=(40, 50), color=(60, 203, 181)):
    """Crea una imagen real y pequeña en memoria para subirla en las pruebas."""
    buffer = io.BytesIO()
    Image.new("RGB", tamano, color).save(buffer, formato)
    return SimpleUploadedFile(nombre, buffer.getvalue(), content_type=f"image/{formato.lower()}")
