from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render

from apps.inventario.services import con_stock

from .models import Categoria, Variante


@login_required
def lista_variantes(request):
    variantes = con_stock(
        Variante.objects.select_related("producto", "producto__categoria").filter(
            activa=True, producto__activo=True
        )
    )

    busqueda = request.GET.get("q", "").strip()
    categoria_id = request.GET.get("categoria", "")

    if busqueda:
        variantes = variantes.filter(
            Q(sku__icontains=busqueda)
            | Q(producto__nombre__icontains=busqueda)
            | Q(producto__marca__icontains=busqueda)
        )
    if categoria_id.isdigit():
        variantes = variantes.filter(producto__categoria_id=categoria_id)

    contexto = {
        "variantes": variantes,
        "categorias": Categoria.objects.filter(activa=True),
        "busqueda": busqueda,
        "categoria_id": categoria_id,
    }
    return render(request, "productos/lista.html", contexto)
