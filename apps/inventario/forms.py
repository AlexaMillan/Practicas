
from django import forms

from apps.productos.models import Categoria, Producto, Variante


class ProductoInventarioForm(forms.ModelForm):
    class Meta:
        model = Producto
        fields = [
            "nombre",
            "marca",
            "descripcion",
            "categoria",
            "precio_venta",
            "activo",
        ]
        widgets = {
            "nombre": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "marca": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "descripcion": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
            "categoria": forms.Select(
                attrs={"class": "form-select"}
            ),
            "precio_venta": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "0",
                    "step": "0.01",
                }
            ),
            "activo": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["categoria"].queryset = Categoria.objects.filter(
            activa=True
        )


class VarianteInventarioForm(forms.ModelForm):
    class Meta:
        model = Variante
        fields = [
            "sku",
            "talla",
            "color",
            "stock_minimo",
            "activa",
        ]
        widgets = {
            "sku": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "talla": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "color": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "stock_minimo": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "0",
                    "step": "1",
                }
            ),
            "activa": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
        }

