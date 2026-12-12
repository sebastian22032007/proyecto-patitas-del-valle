from django.contrib import admin

from .models import Cita


class CitaAdmin(admin.ModelAdmin):
    list_display = ("servicio", "mascota", "cliente", "fecha_hora", "estado")
    list_filter = ("estado", "servicio__tipo", "fecha_hora")
    search_fields = ("mascota__nombre", "cliente__username")
    list_editable = ("estado",)


admin.site.register(Cita, CitaAdmin)