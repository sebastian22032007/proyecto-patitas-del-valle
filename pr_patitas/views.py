from django.shortcuts import render

from app_catalogo.models import Producto, Servicio


def inicio(request):
    contexto = {
        "destacados": Producto.objects.filter(disponible=True, stock__gt=0)[:4],
        "servicios": Servicio.objects.filter(activo=True)[:3],
    }
    return render(request, "inicio.html", contexto)