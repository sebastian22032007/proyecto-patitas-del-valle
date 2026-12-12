from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota

from .models import Cita


def proxima_fecha(dia_semana, hora=10, minuto=0):
    """Próxima fecha futura (mínimo mañana) en el día de la semana pedido (lunes=0 ... domingo=6)."""
    ahora = timezone.localtime()
    dias = (dia_semana - ahora.weekday()) % 7 or 7
    fecha = ahora + timedelta(days=dias)
    return fecha.replace(hour=hora, minute=minuto, second=0, microsecond=0)


def como_texto(fecha):
    return fecha.strftime("%Y-%m-%dT%H:%M")


class AgendaTests(TestCase):
    def setUp(self):
        self.servicio = Servicio.objects.create(nombre="Baño y corte", tipo="PELUQUERIA", precio=65000)
        self.usuario = User.objects.create_user("marta", "marta@correo.example", "ClaveSegura#2026")
        self.otro = User.objects.create_user("jorge", "jorge@correo.example", "ClaveSegura#2026")
        self.mascota = Mascota.objects.create(propietario=self.usuario, nombre="Rocky", especie="PERRO")
        self.url = reverse("agendar", args=[self.servicio.id])

    def solicitar(self, fecha_texto, mascota=None):
        mascota = mascota or self.mascota
        return self.client.post(self.url, {"mascota": mascota.id, "fecha_hora": fecha_texto, "observaciones": ""})

    def test_agendar_exige_iniciar_sesion(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("login"), respuesta.url)

    def test_sin_mascotas_se_envia_a_registrar_una(self):
        self.client.force_login(self.otro)
        respuesta = self.client.get(self.url)
        self.assertRedirects(respuesta, reverse("nueva_mascota"))

    def test_cita_valida_queda_solicitada(self):
        self.client.force_login(self.usuario)
        respuesta = self.solicitar(como_texto(proxima_fecha(dia_semana=1)))  # martes 10:00
        self.assertRedirects(respuesta, reverse("mis_citas"))
        cita = Cita.objects.get()
        self.assertEqual(cita.estado, "SOLICITADA")
        self.assertEqual(cita.cliente, self.usuario)

    def test_domingo_es_rechazado(self):
        self.client.force_login(self.usuario)
        respuesta = self.solicitar(como_texto(proxima_fecha(dia_semana=6)))
        self.assertContains(respuesta, "No atendemos los domingos.")
        self.assertEqual(Cita.objects.count(), 0)

    def test_fuera_de_horario_es_rechazado(self):
        self.client.force_login(self.usuario)
        respuesta = self.solicitar(como_texto(proxima_fecha(dia_semana=2, hora=19)))
        self.assertContains(respuesta, "El horario de atención es de 8:00 a.m. a 5:00 p.m.")

    def test_minutos_distintos_de_cero_o_treinta_son_rechazados(self):
        self.client.force_login(self.usuario)
        respuesta = self.solicitar(como_texto(proxima_fecha(dia_semana=2, hora=10, minuto=15)))
        self.assertContains(respuesta, "en punto o y media")

    def test_fecha_pasada_es_rechazada(self):
        self.client.force_login(self.usuario)
        ayer = timezone.localtime() - timedelta(days=1)
        respuesta = self.solicitar(como_texto(ayer))
        self.assertContains(respuesta, "al menos una hora de anticipación")

    def test_fecha_con_formato_invalido(self):
        self.client.force_login(self.usuario)
        respuesta = self.solicitar("mañana a las tres")
        self.assertContains(respuesta, "Indique una fecha y hora válidas.")

    def test_el_mismo_horario_no_se_puede_reservar_dos_veces(self):
        fecha = como_texto(proxima_fecha(dia_semana=3))
        self.client.force_login(self.usuario)
        self.solicitar(fecha)

        otra_mascota = Mascota.objects.create(propietario=self.otro, nombre="Luna", especie="GATO")
        self.client.force_login(self.otro)
        respuesta = self.solicitar(fecha, mascota=otra_mascota)

        self.assertContains(respuesta, "Ese horario ya está reservado")
        self.assertEqual(Cita.objects.count(), 1)

    def test_un_horario_cancelado_vuelve_a_quedar_libre(self):
        fecha = como_texto(proxima_fecha(dia_semana=4))
        self.client.force_login(self.usuario)
        self.solicitar(fecha)
        cita = Cita.objects.get()
        self.client.post(reverse("cancelar_cita", args=[cita.id]))

        otra_mascota = Mascota.objects.create(propietario=self.otro, nombre="Luna", especie="GATO")
        self.client.force_login(self.otro)
        self.solicitar(fecha, mascota=otra_mascota)
        self.assertEqual(Cita.objects.exclude(estado="CANCELADA").count(), 1)

    def test_no_se_puede_agendar_con_la_mascota_de_otro_cliente(self):
        self.client.force_login(self.otro)
        Mascota.objects.create(propietario=self.otro, nombre="Luna", especie="GATO")
        respuesta = self.solicitar(como_texto(proxima_fecha(dia_semana=1)), mascota=self.mascota)
        self.assertContains(respuesta, "Seleccione una de sus mascotas.")
        self.assertEqual(Cita.objects.count(), 0)

    def test_cancelar_cita_ajena_da_404(self):
        self.client.force_login(self.usuario)
        self.solicitar(como_texto(proxima_fecha(dia_semana=1)))
        cita = Cita.objects.get()

        self.client.force_login(self.otro)
        self.assertEqual(self.client.post(reverse("cancelar_cita", args=[cita.id])).status_code, 404)