"""Carrito de la venta en curso, guardado en la sesión del usuario."""
from decimal import Decimal

from apps.inventario.services import con_stock
from apps.productos.models import Variante

SESSION_KEY = "carrito_venta"


class Carrito:
    def __init__(self, session):
        self.session = session
        self._datos = dict(session.get(SESSION_KEY, {}))

    def _guardar(self):
        self.session[SESSION_KEY] = self._datos
        self.session.modified = True

    def __len__(self):
        return len(self._datos)

    def cantidad(self, variante_id):
        return self._datos.get(str(variante_id), 0)

    def agregar(self, variante_id, cantidad):
        clave = str(variante_id)
        self._datos[clave] = self._datos.get(clave, 0) + cantidad
        self._guardar()

    def quitar(self, variante_id):
        self._datos.pop(str(variante_id), None)
        self._guardar()

    def vaciar(self):
        self._datos = {}
        self._guardar()

    def items(self):
        """Lista de (variante_id, cantidad) para registrar la venta."""
        return [(int(k), v) for k, v in self._datos.items()]

    def lineas(self):
        """Devuelve (lineas, total). Descarta variantes que ya no existen o fueron retiradas."""
        ids = [int(k) for k in self._datos]
        variantes = con_stock(
            Variante.objects.select_related("producto").filter(
                pk__in=ids, activa=True, producto__activo=True
            )
        )
        por_id = {v.pk: v for v in variantes}

        lineas, total = [], Decimal("0")
        for variante_id, cantidad in self.items():
            variante = por_id.get(variante_id)
            if variante is None:
                self._datos.pop(str(variante_id), None)
                continue
            precio = variante.producto.precio_venta
            subtotal = precio * cantidad
            total += subtotal
            lineas.append(
                {
                    "variante": variante,
                    "cantidad": cantidad,
                    "precio": precio,
                    "subtotal": subtotal,
                    "sin_stock": cantidad > variante.stock,
                }
            )
        self._guardar()
        return lineas, total
    