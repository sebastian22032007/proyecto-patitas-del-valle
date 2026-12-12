from django.contrib import admin

from .models import Mascota, Perfil


class PerfilAdmin(admin.ModelAdmin):
    list_display = ("usuario", "telefono", "barrio")
    search_fields = ("usuario__username", "telefono", "barrio")


class MascotaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "especie", "raza", "edad_anios", "propietario")
    list_filter = ("especie",)
    search_fields = ("nombre", "propietario__username")


admin.site.register(Perfil, PerfilAdmin)
admin.site.register(Mascota, MascotaAdmin)