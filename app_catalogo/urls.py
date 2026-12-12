from django.urls import path

from . import views

urlpatterns = [
    path('', views.lista_productos, name='lista_productos'),
    path('producto/<int:id>/', views.detalle_producto, name='detalle_producto'),
    path('servicios/', views.lista_servicios, name='lista_servicios'),
    path('inicializar/', views.inicializar, name='inicializar'),
]