from functools import wraps

from django.contrib import messages
from django.contrib.auth.models import Group, Permission
from django.shortcuts import redirect

ROL_CLIENTE = "Cliente"
ROL_ADMINISTRADOR = "Administrador"


def crear_roles():
    """Crea (si no existen) los grupos Cliente y Administrador y devuelve ambos."""
    cliente, _ = Group.objects.get_or_create(name=ROL_CLIENTE)
    administrador, _ = Group.objects.get_or_create(name=ROL_ADMINISTRADOR)

    # El grupo Administrador recibe todos los permisos (add, change, delete, view)
    # de los modelos del negocio. El grupo Cliente no recibe ninguno.
    permisos = Permission.objects.filter(
        content_type__app_label__in=["app_usuarios", "app_catalogo", "app_pedidos", "app_agenda"]
    )
    administrador.permissions.set(permisos)
    return cliente, administrador


def es_administrador(usuario):
    """True si el usuario es superusuario o pertenece al grupo Administrador."""
    if not usuario.is_authenticated:
        return False
    return usuario.is_superuser or usuario.groups.filter(name=ROL_ADMINISTRADOR).exists()


def solo_administradores(vista):
    """Decorador: deja pasar solo a los administradores; a los demás los envía al inicio."""

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not es_administrador(request.user):
            messages.error(request, "Esta sección es solo para administradores.")
            return redirect("inicio")
        return vista(request, *args, **kwargs)

    return envoltura