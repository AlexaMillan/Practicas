from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def es_administrador(usuario):
    """Administrador = usuario activo con is_staff (los superusuarios también lo son)."""
    return usuario.is_authenticated and usuario.is_active and usuario.is_staff


def solo_administradores(vista):
    """Exige iniciar sesión; si el usuario no es administrador responde 403."""

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not es_administrador(request.user):
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return login_required(envoltura)
