from decimal import Decimal

from app_catalogo.models import Producto

CLAVE_SESION = "carrito"


def leer(request):
    return request.session.get(CLAVE_SESION, {})


def guardar(request, carrito):
    request.session[CLAVE_SESION] = carrito
    request.session.modified = True


def cantidad_de(request, producto_id):
    return leer(request).get(str(producto_id), 0)


def agregar(request, producto_id, cantidad=1):
    carrito = leer(request)
    clave = str(producto_id)
    carrito[clave] = carrito.get(clave, 0) + cantidad
    guardar(request, carrito)


def fijar(request, producto_id, cantidad):
    """Deja el producto con exactamente 'cantidad' unidades (0 lo elimina)."""
    carrito = leer(request)
    clave = str(producto_id)
    if cantidad <= 0:
        carrito.pop(clave, None)
    else:
        carrito[clave] = cantidad
    guardar(request, carrito)


def quitar(request, producto_id):
    fijar(request, producto_id, 0)


def vaciar(request):
    guardar(request, {})


def cantidad_total(request):
    return sum(leer(request).values())


def detallar(request):
    """Devuelve (items, total) consultando los productos reales en la base de datos."""
    carrito = leer(request)
    ids = [int(clave) for clave in carrito]
    productos = Producto.objects.filter(id__in=ids)

    items = []
    total = Decimal("0")
    for producto in productos:
        cantidad = carrito[str(producto.id)]
        subtotal = producto.precio * cantidad
        items.append({"producto": producto, "cantidad": cantidad, "subtotal": subtotal})
        total += subtotal
    return items, total


def entero(valor, defecto=1):
    """Convierte a entero un dato recibido del formulario; si no es válido devuelve 'defecto'."""
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto