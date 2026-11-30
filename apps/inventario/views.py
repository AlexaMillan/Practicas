from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.productos.models import Producto, Variante

from apps.usuarios.permisos import solo_administradores

from .forms import ProductoInventarioForm, VarianteInventarioForm
from .models import MovimientoInventario
from .services import con_stock, stock_actual

MENSAJE_PRESENTACION_REPETIDA = (
    "Este producto ya tiene una presentación con la misma talla o medida "
    "y el mismo color (puede estar retirada del inventario)."
)


def _presentacion_repetida(producto, talla, color, excluir_pk=None):
    """Indica si el producto ya tiene una variante con esa talla o medida y color."""
    existentes = Variante.objects.filter(producto=producto, talla=talla, color=color)
    if excluir_pk:
        existentes = existentes.exclude(pk=excluir_pk)
    return existentes.exists()


@login_required
def lista_inventario(request):
    variantes = con_stock(
        Variante.objects.select_related(
            "producto",
            "producto__categoria",
        ).filter(
            activa=True,
            producto__activo=True,
        )
    ).order_by(
        "producto__nombre",
        "talla",
        "color",
    )

    busqueda = request.GET.get("q", "").strip()

    if busqueda:
        variantes = variantes.filter(
            Q(sku__icontains=busqueda)
            | Q(producto__nombre__icontains=busqueda)
            | Q(producto__marca__icontains=busqueda)
        )

    return render(
        request,
        "inventario/lista.html",
        {
            "variantes": variantes,
            "busqueda": busqueda,
        },
    )


@solo_administradores
@transaction.atomic
def agregar_producto(request):
    if request.method == "POST":
        producto_form = ProductoInventarioForm(request.POST, request.FILES)
        variante_form = VarianteInventarioForm(request.POST)
        cantidad = request.POST.get("cantidad_inicial", "0").strip()

        cantidad_valida = cantidad.isdigit()

        if (
            producto_form.is_valid()
            and variante_form.is_valid()
            and cantidad_valida
        ):
            datos = producto_form.cleaned_data
            talla = variante_form.cleaned_data["talla"]
            color = variante_form.cleaned_data["color"]

            # Si el producto ya existe (mismo nombre, marca y categoría), la nueva
            # talla o color se agrega como una variante más, sin duplicar el producto.
            existente = Producto.objects.filter(
                nombre__iexact=datos["nombre"],
                marca__iexact=datos["marca"],
                categoria=datos["categoria"],
            ).first()

            if existente and _presentacion_repetida(existente, talla, color):
                variante_form.add_error("talla", MENSAJE_PRESENTACION_REPETIDA)
            else:
                if existente:
                    producto = existente
                    if not producto.activo:
                        producto.activo = True
                        producto.save(update_fields=["activo"])
                    if datos.get("imagen") and not producto.imagen:
                        producto.imagen = datos["imagen"]
                        producto.save(update_fields=["imagen"])
                else:
                    producto = producto_form.save()

                variante = variante_form.save(commit=False)
                variante.producto = producto
                variante.save()

                cantidad = int(cantidad)

                if cantidad > 0:
                    MovimientoInventario.objects.create(
                        variante=variante,
                        tipo=MovimientoInventario.Tipo.ENTRADA,
                        cantidad=cantidad,
                        nota="Existencias iniciales",
                        usuario=request.user,
                    )

                if existente:
                    messages.success(
                        request,
                        f"Se agregó una nueva presentación al producto "
                        f"«{producto.nombre}». Su precio no cambia; para "
                        f"actualizarlo usa la opción Modificar.",
                    )
                else:
                    messages.success(
                        request,
                        "El producto se registró correctamente.",
                    )
                return redirect("inventario:lista")

        if not cantidad_valida:
            messages.error(
                request,
                "La cantidad inicial debe ser un número entero igual o mayor que cero.",
            )
    else:
        producto_form = ProductoInventarioForm()
        variante_form = VarianteInventarioForm()

    return render(
        request,
        "inventario/formulario.html",
        {
            "producto_form": producto_form,
            "variante_form": variante_form,
            "titulo": "Agregar producto",
            "accion": "Guardar producto",
            "cantidad_inicial": request.POST.get(
                "cantidad_inicial", "0"
            ) if request.method == "POST" else "0",
        },
    )


@solo_administradores
@transaction.atomic
def modificar_producto(request, variante_id):
    # select_for_update bloquea la variante mientras se ajusta, para que dos
    # personas no cambien las existencias al mismo tiempo.
    variante = get_object_or_404(
        Variante.objects.select_related("producto").select_for_update(of=("self",)),
        pk=variante_id,
        activa=True,
    )
    producto = variante.producto

    if request.method == "POST":
        producto_form = ProductoInventarioForm(
            request.POST,
            request.FILES,
            instance=producto,
        )
        variante_form = VarianteInventarioForm(
            request.POST,
            instance=variante,
        )
        cantidad_nueva = request.POST.get("cantidad", "").strip()

        if (
            producto_form.is_valid()
            and variante_form.is_valid()
            and cantidad_nueva.isdigit()
        ):
            talla = variante_form.cleaned_data["talla"]
            color = variante_form.cleaned_data["color"]

            if _presentacion_repetida(
                producto, talla, color, excluir_pk=variante.pk
            ):
                variante_form.add_error("talla", MENSAJE_PRESENTACION_REPETIDA)
            else:
                cantidad_nueva = int(cantidad_nueva)
                cantidad_anterior = stock_actual(variante)

                producto_form.save()
                variante_form.save()

                diferencia = cantidad_nueva - cantidad_anterior

                if diferencia != 0:
                    MovimientoInventario.objects.create(
                        variante=variante,
                        tipo=MovimientoInventario.Tipo.AJUSTE,
                        cantidad=diferencia,
                        nota="Ajuste desde el módulo de inventario",
                        usuario=request.user,
                    )

                messages.success(
                    request,
                    "El producto se actualizó correctamente.",
                )
                return redirect("inventario:lista")

        if not cantidad_nueva.isdigit():
            messages.error(
                request,
                "La cantidad debe ser un número entero igual o mayor que cero.",
            )
    else:
        producto_form = ProductoInventarioForm(instance=producto)
        variante_form = VarianteInventarioForm(instance=variante)
        cantidad_nueva = str(stock_actual(variante))

    return render(
        request,
        "inventario/formulario.html",
        {
            "producto_form": producto_form,
            "variante_form": variante_form,
            "titulo": "Modificar producto",
            "accion": "Guardar cambios",
            "cantidad_inicial": cantidad_nueva,
            "variante": variante,
            "producto": producto,
        },
    )


@solo_administradores
def eliminar_producto(request, variante_id):
    variante = get_object_or_404(
        Variante.objects.select_related("producto"),
        pk=variante_id,
        activa=True,
    )

    if request.method == "POST":
        producto = variante.producto
        variante.activa = False
        variante.save(update_fields=["activa"])

        if not producto.variantes.filter(activa=True).exists():
            producto.activo = False
            producto.save(update_fields=["activo"])

        messages.success(
            request,
            "El producto se retiró del inventario.",
        )
        return redirect("inventario:lista")

    return render(
        request,
        "inventario/confirmar_eliminacion.html",
        {
            "variante": variante,
        },
    )
