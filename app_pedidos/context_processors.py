from .carrito import cantidad_total, detallar


def datos_carrito(request):
    _, total = detallar(request)
    return {"carrito_cantidad": cantidad_total(request), "carrito_total": total}