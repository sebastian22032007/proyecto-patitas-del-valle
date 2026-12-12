from django.urls import path

from . import views

urlpatterns = [
    path('agendar/<int:servicio_id>/', views.agendar, name='agendar'),
    path('mis-citas/', views.mis_citas, name='mis_citas'),
    path('cancelar/<int:id>/', views.cancelar_cita, name='cancelar_cita'),
]