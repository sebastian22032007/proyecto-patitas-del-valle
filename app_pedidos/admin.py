from django.contrib import admin

from .models import DetallePedido, Pedido


class DetallePedidoInline(admin.TabularInline):
    model = DetallePedido
    extra = 0
    readonly_fields = ("producto", "nombre_producto", "precio_unitario", "cantidad")
    can_delete = False


class PedidoAdmin(admin.ModelAdmin):
    list_display = ("id", "cliente", "creado_en", "metodo_pago", "total", "estado")
    list_filter = ("estado", "metodo_pago")
    search_fields = ("id", "cliente__username", "direccion_entrega")
    list_editable = ("estado",)
    readonly_fields = ("total",)
    inlines = [DetallePedidoInline]


admin.site.register(Pedido, PedidoAdmin)