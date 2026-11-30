from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import RegistroUsuarioForm
from .models import Usuario
from .permisos import solo_administradores


@solo_administradores
def lista_usuarios(request):
    usuarios = Usuario.objects.order_by("username")
    return render(request, "usuarios/lista.html", {"usuarios": usuarios})


@solo_administradores
def crear_usuario(request):
    if request.method == "POST":
        form = RegistroUsuarioForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            rol = "administrador" if usuario.is_staff else "vendedor"
            messages.success(
                request,
                f"El usuario «{usuario.username}» se registró como {rol}.",
            )
            return redirect("usuarios:lista")
    else:
        form = RegistroUsuarioForm()
    return render(request, "usuarios/form.html", {"form": form})


@solo_administradores
@require_POST
def cambiar_estado(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk)
    if usuario.pk == request.user.pk:
        messages.error(request, "No puedes desactivar tu propia cuenta.")
    else:
        usuario.is_active = not usuario.is_active
        usuario.save(update_fields=["is_active"])
        accion = "activado" if usuario.is_active else "desactivado"
        messages.success(request, f"El usuario «{usuario.username}» fue {accion}.")
    return redirect("usuarios:lista")
