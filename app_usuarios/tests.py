from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from .models import Perfil
from .permisos import ROL_ADMINISTRADOR, ROL_CLIENTE, crear_roles, es_administrador

DATOS_VALIDOS = {
    "first_name": "Laura",
    "last_name": "Gómez",
    "username": "laura",
    "email": "laura@correo.example",
    "telefono": "3001234567",
    "barrio": "San Fernando",
    "direccion": "Calle 5 # 38-20",
    "password": "ClaveSegura#2026",
    "password2": "ClaveSegura#2026",
}


class RegistroTests(TestCase):
    def test_registro_valido_crea_usuario_perfil_rol_y_sesion(self):
        respuesta = self.client.post(reverse("registro"), DATOS_VALIDOS)

        self.assertRedirects(respuesta, reverse("inicio"))
        usuario = User.objects.get(username="laura")
        self.assertTrue(Perfil.objects.filter(usuario=usuario, barrio="San Fernando").exists())
        self.assertTrue(usuario.groups.filter(name=ROL_CLIENTE).exists())
        # Quedó con la sesión iniciada: puede entrar a una página protegida
        self.assertEqual(self.client.get(reverse("perfil")).status_code, 200)

    def test_contrasenas_distintas_no_crean_usuario(self):
        datos = {**DATOS_VALIDOS, "password2": "otra-clave"}
        respuesta = self.client.post(reverse("registro"), datos)

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Las contraseñas no coinciden.")
        self.assertFalse(User.objects.filter(username="laura").exists())

    def test_usuario_duplicado_es_rechazado(self):
        User.objects.create_user("laura", "otro@correo.example", "ClaveSegura#2026")
        respuesta = self.client.post(reverse("registro"), DATOS_VALIDOS)

        self.assertContains(respuesta, "Ese nombre de usuario ya está en uso.")
        self.assertEqual(User.objects.filter(username="laura").count(), 1)

#    def test_correo_invalido_es_rechazado(self):
        respuesta = self.client.post(reverse("registro"), {**DATOS_VALIDOS, "email": "sin-arroba"})
        self.assertContains(respuesta, "El correo electrónico no es válido.")

    def test_contrasena_muy_comun_es_rechazada(self):
        datos = {**DATOS_VALIDOS, "password": "12345678", "password2": "12345678"}
        respuesta = self.client.post(reverse("registro"), datos)
        self.assertFalse(User.objects.filter(username="laura").exists())
        self.assertEqual(respuesta.status_code, 200)


class SesionTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user("carlos", "carlos@correo.example", "ClaveSegura#2026")

    def test_login_correcto(self):
        respuesta = self.client.post(reverse("login"), {"username": "carlos", "password": "ClaveSegura#2026"})
        self.assertRedirects(respuesta, reverse("inicio"))

    def test_login_incorrecto_muestra_error(self):
        respuesta = self.client.post(reverse("login"), {"username": "carlos", "password": "mala"})
        self.assertContains(respuesta, "Usuario o contraseña incorrectos.")

    def test_pagina_protegida_redirige_al_login_con_next(self):
        respuesta = self.client.get(reverse("perfil"))
        self.assertRedirects(respuesta, f"{reverse('login')}?next={reverse('perfil')}")

    def test_login_vuelve_a_la_pagina_solicitada(self):
        destino = reverse("perfil")
        respuesta = self.client.post(
            reverse("login"), {"username": "carlos", "password": "ClaveSegura#2026", "next": destino}
        )
        self.assertRedirects(respuesta, destino)

    def test_login_no_redirige_a_sitios_externos(self):
        respuesta = self.client.post(
            reverse("login"),
            {"username": "carlos", "password": "ClaveSegura#2026", "next": "https://sitio-malicioso.example/"},
        )
        self.assertRedirects(respuesta, reverse("inicio"))

    def test_logout_solo_acepta_post(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        respuesta = self.client.post(reverse("logout"))
        self.assertRedirects(respuesta, reverse("inicio"))
        self.assertEqual(self.client.get(reverse("perfil")).status_code, 302)


class RolesTests(TestCase):
    def setUp(self):
        self.cliente_rol, self.admin_rol = crear_roles()
        self.cliente = User.objects.create_user("cliente", "c@correo.example", "ClaveSegura#2026")
        self.cliente.groups.add(self.cliente_rol)
        self.admin = User.objects.create_user("admin1", "a@correo.example", "ClaveSegura#2026", is_staff=True)
        self.admin.groups.add(self.admin_rol)

    def test_crear_roles_es_idempotente(self):
        crear_roles()
        crear_roles()
        self.assertEqual(Group.objects.filter(name__in=[ROL_CLIENTE, ROL_ADMINISTRADOR]).count(), 2)

    def test_es_administrador(self):
        self.assertTrue(es_administrador(self.admin))
        self.assertFalse(es_administrador(self.cliente))

    def test_cliente_no_puede_inicializar_datos(self):
        self.client.force_login(self.cliente)
        respuesta = self.client.get(reverse("inicializar"))
        self.assertRedirects(respuesta, reverse("inicio"))

    def test_administrador_si_puede_inicializar_datos(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(reverse("inicializar"))
        self.assertRedirects(respuesta, reverse("lista_productos"))

    def test_cliente_no_entra_al_panel_de_administracion(self):
        self.client.force_login(self.cliente)
        respuesta = self.client.get("/admin/app_catalogo/producto/")
        self.assertEqual(respuesta.status_code, 302)

    def test_administrador_gestiona_inventario_en_el_panel(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get("/admin/app_catalogo/producto/")
        self.assertEqual(respuesta.status_code, 200)