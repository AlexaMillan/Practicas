from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.inventario.services import con_stock, stock_actual
from apps.productos.models import Variante

from .carrito import Carrito
from .forms import ConfirmarVentaForm
from .models import Venta
from .services import VentaError, registrar_venta

LIMITE_RESULTADOS = 50


def _volver_a_nueva(request):
    """Regresa a la pantalla de venta conservando la búsqueda."""
    url = reverse("ventas:nueva")
    q = request.POST.get("q", "").strip()
    if q:
        url = f"{url}?{urlencode({'q': q})}"
    return redirect(url)


@login_required
def nueva_venta(request):
    carrito = Carrito(request.session)
    busqueda = request.GET.get("q", "").strip()

    variantes = (
        con_stock(
            Variante.objects.select_related("producto", "producto__categoria").filter(
                activa=True, producto__activo=True
            )
        )
        .filter(stock__gt=0)
        .order_by("producto__nombre", "talla", "color")
    )
    if busqueda:
        variantes = variantes.filter(
            Q(sku__icontains=busqueda)
            | Q(producto__nombre__icontains=busqueda)
            | Q(producto__marca__icontains=busqueda)
        )

    resultados = list(variantes[: LIMITE_RESULTADOS + 1])
    hay_mas = len(resultados) > LIMITE_RESULTADOS
    lineas, total = carrito.lineas()

    return render(
        request,
        "ventas/nueva.html",
        {
            "variantes": resultados[:LIMITE_RESULTADOS],
            "hay_mas": hay_mas,
            "limite": LIMITE_RESULTADOS,
            "busqueda": busqueda,
            "lineas": lineas,
            "total": total,
            "hay_sin_stock": any(l["sin_stock"] for l in lineas),
            "form": ConfirmarVentaForm(),
        },
    )


@login_required
@require_POST
def agregar_al_carrito(request):
    carrito = Carrito(request.session)
    cantidad_texto = request.POST.get("cantidad", "1").strip()

    if not cantidad_texto.isdigit() or int(cantidad_texto) < 1:
        messages.error(request, "La cantidad debe ser un número entero mayor que cero.")
        return _volver_a_nueva(request)

    cantidad = int(cantidad_texto)
    variante = get_object_or_404(
        Variante.objects.select_related("producto"),
        pk=request.POST.get("variante_id", 0),
        activa=True,
        producto__activo=True,
    )

    disponible = stock_actual(variante)
    if carrito.cantidad(variante.pk) + cantidad > disponible:
        messages.error(
            request,
            f"No hay suficiente stock de {variante}: disponible {disponible}, "
            f"en el carrito {carrito.cantidad(variante.pk)}.",
        )
    else:
        carrito.agregar(variante.pk, cantidad)
    return _volver_a_nueva(request)


@login_required
@require_POST
def quitar_del_carrito(request, variante_id):
    Carrito(request.session).quitar(variante_id)
    return _volver_a_nueva(request)


@login_required
@require_POST
def vaciar_carrito(request):
    Carrito(request.session).vaciar()
    messages.info(request, "Se vació el carrito.")
    return _volver_a_nueva(request)


@login_required
@require_POST
def confirmar_venta(request):
    carrito = Carrito(request.session)
    form = ConfirmarVentaForm(request.POST)

    if not len(carrito):
        messages.error(request, "El carrito está vacío: agrega al menos un producto.")
        return redirect("ventas:nueva")
    if not form.is_valid():
        messages.error(request, "Revisa los datos de la venta (cliente y método de pago).")
        return redirect("ventas:nueva")

    # Se vuelve a leer cada variante desde la base de datos al confirmar.
    por_id = {v.pk: v for v in Variante.objects.filter(pk__in=[i for i, _ in carrito.items()])}
    items = [(por_id[i], c) for i, c in carrito.items() if i in por_id]

    try:
        venta = registrar_venta(
            vendedor=request.user,
            items=items,
            cliente=form.cleaned_data["cliente"],
            metodo_pago=form.cleaned_data["metodo_pago"],
            observaciones=form.cleaned_data["observaciones"],
        )
    except VentaError as error:
        messages.error(request, str(error))
        return redirect("ventas:nueva")

    carrito.vaciar()
    messages.success(request, f"Venta #{venta.pk} registrada correctamente.")
    return redirect("ventas:comprobante", pk=venta.pk)


@login_required
def comprobante(request, pk):
    venta = get_object_or_404(Venta.objects.select_related("vendedor", "cliente"), pk=pk)
    detalles = venta.detalles.select_related("variante", "variante__producto")
    return render(request, "ventas/comprobante.html", {"venta": venta, "detalles": detalles})


@login_required
def lista_ventas(request):
    ventas = Venta.objects.select_related("vendedor", "cliente").order_by("-fecha")

    busqueda = request.GET.get("q", "").strip()
    if busqueda:
        if busqueda.isdigit():
            ventas = ventas.filter(pk=int(busqueda))
        else:
            ventas = ventas.filter(cliente__nombre__icontains=busqueda)

    pagina = Paginator(ventas, 25).get_page(request.GET.get("page"))
    return render(request, "ventas/lista.html", {"pagina": pagina, "busqueda": busqueda})
