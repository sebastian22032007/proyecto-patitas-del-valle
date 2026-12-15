from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from app_agenda.models import Cita
from app_catalogo.models import Producto
from app_usuarios.models import Perfil
from app_usuarios.permisos import es_administrador

from . import carrito
from .models import DetallePedido, Pedido


def citas_pendientes_de(request):
    """Citas del usuario que aún no se han pagado (no están ligadas a ningún pedido)."""
    if not request.user.is_authenticated:
        return Cita.objects.none()
    return (
        Cita.objects.filter(cliente=request.user, pedido__isnull=True, estado__in=["SOLICITADA", "CONFIRMADA"])
        .select_related("servicio", "mascota")
        .order_by("fecha_hora")
    )


def ver_carrito(request):
    items, total = carrito.detallar(request)
    citas = citas_pendientes_de(request)
    total_citas = sum((cita.servicio.precio for cita in citas), Decimal("0"))

    contexto = {
        "items": items,
        "total": total,
        "citas": citas,
        "total_citas": total_citas,
        "total_general": total + total_citas,
    }
    return render(request, "app_pedidos/carrito.html", contexto)


@require_POST
def agregar_al_carrito(request, id):
    producto = get_object_or_404(Producto, id=id, disponible=True)
    cantidad = max(1, carrito.entero(request.POST.get("cantidad"), 1))
    ya_en_carrito = carrito.cantidad_de(request, producto.id)

    if ya_en_carrito + cantidad > producto.stock:
        disponibles = max(0, producto.stock - ya_en_carrito)
        messages.error(
            request,
            f"No hay suficiente inventario de «{producto.nombre}». Puede agregar hasta {disponibles} unidad(es) más.",
        )
        return redirect("detalle_producto", id=producto.id)

    carrito.agregar(request, producto.id, cantidad)
    messages.success(request, f"«{producto.nombre}» se agregó al carrito.")
    return redirect("ver_carrito")


@require_POST
def actualizar_carrito(request, id):
    producto = get_object_or_404(Producto, id=id)
    cantidad = carrito.entero(request.POST.get("cantidad"), 1)

    if cantidad > producto.stock:
        messages.error(request, f"Solo hay {producto.stock} unidad(es) de «{producto.nombre}».")
    else:
        carrito.fijar(request, producto.id, cantidad)
        messages.info(request, "Carrito actualizado.")
    return redirect("ver_carrito")


@require_POST
def quitar_del_carrito(request, id):
    carrito.quitar(request, id)
    messages.info(request, "Producto retirado del carrito.")
    return redirect("ver_carrito")


@require_POST
def vaciar_carrito(request):
    carrito.vaciar(request)
    messages.info(request, "Su carrito quedó vacío.")
    return redirect("ver_carrito")


@login_required
def confirmar_pedido(request):
    items, total = carrito.detallar(request)
    citas = citas_pendientes_de(request)
    total_citas = sum((cita.servicio.precio for cita in citas), Decimal("0"))
    total_general = total + total_citas

    if not items and not citas:
        messages.warning(request, "Su carrito está vacío. Agregue productos o agende un servicio antes de confirmar.")
        return redirect("lista_productos")

    perfil = Perfil.objects.filter(usuario=request.user).first()
    datos = {
        "direccion_entrega": perfil.direccion if perfil else "",
        "metodo_pago": "CONTRAENTREGA",
        "notas": "",
    }
    errores = []

    if request.method == "POST":
        datos = {
            "direccion_entrega": request.POST.get("direccion_entrega", "").strip(),
            "metodo_pago": request.POST.get("metodo_pago", ""),
            "notas": request.POST.get("notas", "").strip(),
        }
        metodos_validos = [codigo for codigo, _ in Pedido.METODOS_PAGO]

        if not datos["direccion_entrega"]:
            errores.append("La dirección de entrega es obligatoria.")
        if datos["metodo_pago"] not in metodos_validos:
            errores.append("Seleccione un método de pago válido.")
        for item in items:
            producto = item["producto"]
            if not producto.disponible:
                errores.append(f"«{producto.nombre}» ya no está disponible.")
            elif item["cantidad"] > producto.stock:
                errores.append(f"Solo quedan {producto.stock} unidad(es) de «{producto.nombre}».")
        for cita in citas:
            if cita.estado == "CANCELADA":
                errores.append(f"La cita de «{cita.servicio.nombre}» fue cancelada y no se puede pagar.")

        if not errores:
            # transaction.atomic: o se guarda TODO el pedido (productos + citas), o no se guarda nada.
            with transaction.atomic():
                pedido = Pedido.objects.create(
                    cliente=request.user,
                    direccion_entrega=datos["direccion_entrega"],
                    metodo_pago=datos["metodo_pago"],
                    notas=datos["notas"],
                    total=total_general,
                )
                for item in items:
                    producto = item["producto"]
                    DetallePedido.objects.create(
                        pedido=pedido,
                        producto=producto,
                        nombre_producto=producto.nombre,
                        precio_unitario=producto.precio,
                        cantidad=item["cantidad"],
                    )
                    producto.stock -= item["cantidad"]
                    producto.save(update_fields=["stock"])

                for cita in citas:
                    cita.pedido = pedido
                    cita.save(update_fields=["pedido"])

            carrito.vaciar(request)
            messages.success(request, f"¡Gracias por su compra! Su pedido #{pedido.id} fue registrado.")
            return redirect("detalle_pedido", id=pedido.id)

    contexto = {
        "items": items,
        "total": total,
        "citas": citas,
        "total_citas": total_citas,
        "total_general": total_general,
        "datos": datos,
        "errores": errores,
        "metodos_pago": Pedido.METODOS_PAGO,
    }
    return render(request, "app_pedidos/confirmar.html", contexto)


@login_required
def mis_pedidos(request):
    pedidos = Pedido.objects.filter(cliente=request.user)
    return render(request, "app_pedidos/mis_pedidos.html", {"pedidos": pedidos})


@login_required
def detalle_pedido(request, id):
    if es_administrador(request.user):
        pedido = get_object_or_404(Pedido, id=id)
    else:
        pedido = get_object_or_404(Pedido, id=id, cliente=request.user)
    return render(request, "app_pedidos/pedido_detalle.html", {"pedido": pedido})