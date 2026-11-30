from django import forms

from apps.productos.models import Categoria, Producto, Variante


class ProductoInventarioForm(forms.ModelForm):
    quitar_imagen = forms.BooleanField(
        required=False,
        label="Quitar la imagen actual",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    class Meta:
        model = Producto
        fields = [
            "nombre",
            "marca",
            "descripcion",
            "categoria",
            "precio_venta",
            "imagen",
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
            "imagen": forms.FileInput(
                attrs={"class": "form-control", "accept": "image/jpeg,image/png,image/webp"}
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
        # La opción de quitar la imagen solo tiene sentido al modificar un producto con foto.
        self._imagen_anterior = self.instance.imagen.name if self.instance.pk else ""
        if not self._imagen_anterior:
            del self.fields["quitar_imagen"]

    def save(self, commit=True):
        producto = super().save(commit=False)
        quitar = self.cleaned_data.get("quitar_imagen") and not self.files.get("imagen")
        if quitar:
            producto.imagen = ""
        if commit:
            producto.save()
            # Borra del disco la foto anterior si se reemplazó o se quitó.
            if self._imagen_anterior and self._imagen_anterior != producto.imagen.name:
                producto._meta.get_field("imagen").storage.delete(self._imagen_anterior)
        return producto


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
