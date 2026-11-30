from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Usuario


class RegistroUsuarioForm(UserCreationForm):
    ROL_VENDEDOR = "vendedor"
    ROL_ADMINISTRADOR = "administrador"
    ROLES = [
        (ROL_VENDEDOR, "Vendedor"),
        (ROL_ADMINISTRADOR, "Administrador"),
    ]

    rol = forms.ChoiceField(
        label="Rol",
        choices=ROLES,
        initial=ROL_VENDEDOR,
        help_text=(
            "El vendedor registra ventas y consulta productos e inventario. "
            "El administrador además gestiona productos, reportes y usuarios."
        ),
    )

    class Meta:
        model = Usuario
        fields = ["username", "first_name", "last_name", "email", "telefono"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Usuario"
        self.fields["first_name"].label = "Nombres"
        self.fields["last_name"].label = "Apellidos"
        self.fields["email"].label = "Correo electrónico"
        self.fields["telefono"].label = "Teléfono"
        self.fields["password1"].label = "Contraseña"
        self.fields["password2"].label = "Confirmar contraseña"
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True

        for campo in self.fields.values():
            clase = "form-select" if isinstance(campo.widget, forms.Select) else "form-control"
            campo.widget.attrs["class"] = clase

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.is_staff = self.cleaned_data["rol"] == self.ROL_ADMINISTRADOR
        usuario.is_active = True
        if commit:
            usuario.save()
        return usuario
