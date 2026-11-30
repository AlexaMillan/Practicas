from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.inventario.services import con_stock
from apps.usuarios.permisos import solo_administradores

from .forms import CategoriaForm
from .models import Categoria, Producto, Variante


@login_required
def lista_productos(request):
    presentaciones = con_stock(
        Variante.objects.filter(activa=True)
    ).order_by("talla", "color")

    productos = (
        Producto.objects.select_related("categoria")
        .filter(activo=True, variantes__activa=True)
        .distinct()
        .prefetch_related(
            Prefetch("variantes", queryset=presentaciones, to_attr="presentaciones")
        )
    )

    busqueda = request.GET.get("q", "").strip()
    categoria_id = request.GET.get("categoria", "")

    if busqueda:
        productos = productos.filter(
            Q(nombre__icontains=busqueda)
            | Q(marca__icontains=busqueda)
            | Q(variantes__sku__icontains=busqueda)
        ).distinct()
    if categoria_id.isdigit():
        productos = productos.filter(categoria_id=categoria_id)

    productos = list(productos)
    for producto in productos:
        producto.disponible = any(p.stock > 0 for p in producto.presentaciones)

    contexto = {
        "productos": productos,
        "categorias": Categoria.objects.filter(activa=True),
        "busqueda": busqueda,
        "categoria_id": categoria_id,
    }
    return render(request, "productos/lista.html", contexto)


@solo_administradores
def categorias_lista(request):
    categorias = Categoria.objects.annotate(total_productos=Count("productos"))
    return render(request, "productos/categorias_lista.html", {"categorias": categorias})


@solo_administradores
def categoria_crear(request):
    if request.method == "POST":
        form = CategoriaForm(request.POST)
        if form.is_valid():
            categoria = form.save()
            messages.success(request, f"La categoría «{categoria.nombre}» se creó correctamente.")
            return redirect("categorias_lista")
    else:
        form = CategoriaForm()
    return render(
        request,
        "productos/categoria_form.html",
        {"form": form, "titulo": "Nueva categoría", "accion": "Guardar categoría"},
    )


@solo_administradores
def categoria_editar(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    if request.method == "POST":
        form = CategoriaForm(request.POST, instance=categoria)
        if form.is_valid():
            form.save()
            messages.success(request, f"La categoría «{categoria.nombre}» se actualizó.")
            return redirect("categorias_lista")
    else:
        form = CategoriaForm(instance=categoria)
    return render(
        request,
        "productos/categoria_form.html",
        {"form": form, "titulo": "Editar categoría", "accion": "Guardar cambios"},
    )


@solo_administradores
@require_POST
def categoria_estado(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    categoria.activa = not categoria.activa
    categoria.save(update_fields=["activa"])
    estado = "activada" if categoria.activa else "desactivada"
    messages.success(request, f"La categoría «{categoria.nombre}» fue {estado}.")
    return redirect("categorias_lista")
