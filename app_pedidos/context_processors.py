from decimal import Decimal

from app_agenda.models import Cita

from .carrito import cantidad_total, detallar


def datos_carrito(request):
    _, total = detallar(request)

    citas_cantidad = 0
    total_citas = Decimal("0")
    if request.user.is_authenticated:
        citas = Cita.objects.filter(
            cliente=request.user, pedido__isnull=True, estado__in=["SOLICITADA", "CONFIRMADA"]
        )
        citas_cantidad = citas.count()
        total_citas = sum((cita.servicio.precio for cita in citas), Decimal("0"))

    return {
        "carrito_cantidad": cantidad_total(request) + citas_cantidad,
        "carrito_total": total + total_citas,
    }