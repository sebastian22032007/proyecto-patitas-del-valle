from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
import re

from .models import Mascota, Perfil
from .permisos import crear_roles

CAMPOS_REGISTRO = ("username", "first_name", "last_name", "email", "telefono", "direccion", "barrio")

# Patrones reutilizados por las validaciones de registro
PATRON_NOMBRE = re.compile(r"[A-Za-zÁÉÍÓÚÑÜáéíóúñü]+( [A-Za-zÁÉÍÓÚÑÜáéíóúñü]+)*")
PATRON_APELLIDO = re.compile(r"[A-Za-zÁÉÍÓÚÑÜáéíóúñü'\- ]+")
PATRON_USUARIO = re.compile(r"[A-Za-z0-9_]+")
PATRON_BARRIO = re.compile(r"[A-Za-z0-9ÁÉÍÓÚÑÜáéíóúñü\- ]+")
PATRON_DIRECCION = re.compile(r"[A-Za-z0-9ÁÉÍÓÚÑÜáéíóúñü#°\-\.,/ ]+")


def validar_registro(datos, password, password2):
    """Devuelve una lista con los mensajes de error (vacía si todo está bien)."""
    errores = []

    username = datos["username"]
    if not username:
        errores.append("El nombre de usuario es obligatorio.")
    elif not (5 <= len(username) <= 20):
        errores.append("El nombre de usuario debe tener entre 5 y 20 caracteres.")
    elif " " in username:
        errores.append("El nombre de usuario no puede contener espacios.")
    elif not PATRON_USUARIO.fullmatch(username):
        errores.append("El nombre de usuario solo puede contener letras, números y guion bajo.")
    elif User.objects.filter(username__iexact=username).exists():
        errores.append("Ese nombre de usuario ya está en uso.")

    nombre = datos["first_name"]
    if not nombre:
        errores.append("El nombre es obligatorio.")
    elif len(nombre) < 2:
        errores.append("El nombre debe tener al menos 2 letras.")
    elif len(nombre) > 50:
        errores.append("El nombre no puede superar los 50 caracteres.")
    elif not PATRON_NOMBRE.fullmatch(nombre):
        errores.append("El nombre solo puede contener letras y espacios entre nombres (sin números ni símbolos).")

    apellido = datos["last_name"]
    if not apellido:
        errores.append("El apellido es obligatorio.")
    elif not (2 <= len(apellido) <= 50):
        errores.append("El apellido debe tener entre 2 y 50 caracteres.")
    elif not PATRON_APELLIDO.fullmatch(apellido):
        errores.append("El apellido solo puede contener letras, espacios, guiones y apóstrofos.")

    correo = datos["email"]
    if not correo:
        errores.append("El correo electrónico es obligatorio.")
    elif " " in correo:
        errores.append("El correo electrónico no puede contener espacios.")
    elif len(correo) > 254:
        errores.append("El correo electrónico no puede superar los 254 caracteres.")
    else:
        try:
            validate_email(correo)
        except ValidationError:
            errores.append("El correo electrónico no es válido.")
        else:
            if User.objects.filter(email__iexact=correo).exists():
                errores.append("Ya existe una cuenta con ese correo electrónico.")

    telefono = datos["telefono"]
    if not telefono:
        errores.append("El teléfono es obligatorio.")
    elif not telefono.isdigit():
        errores.append("El teléfono debe contener solo números.")
    elif len(telefono) != 10:
        errores.append("El teléfono debe tener 10 dígitos.")
    elif not telefono.startswith("3"):
        errores.append("El teléfono debe ser un celular colombiano válido (debe comenzar por 3).")

    barrio = datos["barrio"]
    if not barrio:
        errores.append("El barrio es obligatorio.")
    elif not (3 <= len(barrio) <= 80):
        errores.append("El barrio debe tener entre 3 y 80 caracteres.")
    elif not PATRON_BARRIO.fullmatch(barrio):
        errores.append("El barrio solo puede contener letras, números, espacios y guiones.")
    elif barrio.replace(" ", "").replace("-", "").isdigit():
        errores.append("El barrio no puede contener únicamente números.")

    direccion = datos["direccion"]
    if not direccion:
        errores.append("La dirección es obligatoria.")
    elif not (5 <= len(direccion) <= 150):
        errores.append("La dirección debe tener entre 5 y 150 caracteres.")
    elif not PATRON_DIRECCION.fullmatch(direccion):
        errores.append("La dirección contiene caracteres no permitidos.")
    else:
        solo_numeros = direccion.replace(" ", "").isdigit()
        sin_letras_ni_numeros = not re.search(r"[A-Za-zÁÉÍÓÚÑÜáéíóúñü0-9]", direccion)
        if solo_numeros or sin_letras_ni_numeros:
            errores.append("La dirección no puede contener únicamente números o símbolos.")

    if not password:
        errores.append("La contraseña es obligatoria.")
    elif not (8 <= len(password) <= 128):
        errores.append("La contraseña debe tener entre 8 y 128 caracteres.")
    else:
        # Se arma un usuario temporal (sin guardar) para que Django pueda comparar
        # la contraseña contra el nombre, apellido, usuario y correo ingresados.
        usuario_temporal = User(
            username=username,
            email=correo,
            first_name=nombre,
            last_name=apellido,
        )
        try:
            validate_password(password, user=usuario_temporal)
        except ValidationError as error:
            errores.extend(error.messages)

    if not password2:
        errores.append("Debe repetir la contraseña.")
    elif password != password2:
        errores.append("Las contraseñas no coinciden.")

    return errores


def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    errores = []
    datos = {}

    if request.method == "POST":
        datos = {campo: request.POST.get(campo, "").strip() for campo in CAMPOS_REGISTRO}
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")
        errores = validar_registro(datos, password, password2)

        if not errores:
            usuario = User.objects.create_user(
                username=datos["username"],
                email=datos["email"],
                password=password,
                first_name=datos["first_name"],
                last_name=datos["last_name"],
            )
            Perfil.objects.create(
                usuario=usuario,
                telefono=datos["telefono"],
                direccion=datos["direccion"],
                barrio=datos["barrio"],
            )
            cliente, _ = crear_roles()
            usuario.groups.add(cliente)

            login(request, usuario)
            messages.success(request, f"¡Bienvenido(a), {usuario.first_name} {usuario.last_name}! Su cuenta fue creada correctamente.")
            return redirect("inicio")

    return render(request, "app_usuarios/registro.html", {"errores": errores, "datos": datos})


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    siguiente = request.POST.get("next") or request.GET.get("next", "")
    error = None

    if request.method == "POST":
        usuario = authenticate(
            request,
            username=request.POST.get("username", "").strip(),
            password=request.POST.get("password", ""),
        )
        if usuario is not None:
            login(request, usuario)
            messages.success(request, f"Hola de nuevo, {usuario.first_name or usuario.username}.")
            destino_seguro = url_has_allowed_host_and_scheme(
                siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            )
            if siguiente and destino_seguro:
                return redirect(siguiente)
            return redirect("inicio")
        error = "Usuario o contraseña incorrectos."

    return render(request, "app_usuarios/login.html", {"error": error, "siguiente": siguiente})


@require_POST
def cerrar_sesion(request):
    logout(request)
    messages.info(request, "Su sesión se cerró correctamente.")
    return redirect("inicio")


@login_required
def perfil(request):
    perfil_cliente, _ = Perfil.objects.get_or_create(usuario=request.user)
    mascotas = Mascota.objects.filter(propietario=request.user)
    return render(request, "app_usuarios/perfil.html", {"perfil": perfil_cliente, "mascotas": mascotas})


@login_required
def nueva_mascota(request):
    errores = []
    datos = {}

    if request.method == "POST":
        datos = {campo: request.POST.get(campo, "").strip() for campo in ("nombre", "especie", "raza", "edad_anios")}
        especies_validas = [codigo for codigo, _ in Mascota.ESPECIES]

        if not datos["nombre"]:
            errores.append("El nombre de la mascota es obligatorio.")
        if datos["especie"] not in especies_validas:
            errores.append("Seleccione una especie válida.")
        if not datos["edad_anios"].isdigit() or int(datos["edad_anios"]) > 40:
            errores.append("La edad debe ser un número entero entre 0 y 40.")

        if not errores:
            Mascota.objects.create(
                propietario=request.user,
                nombre=datos["nombre"],
                especie=datos["especie"],
                raza=datos["raza"],
                edad_anios=int(datos["edad_anios"]),
            )
            messages.success(request, f"{datos['nombre']} fue registrado(a) correctamente.")
            return redirect("perfil")

    return render(
        request,
        "app_usuarios/mascota_form.html",
        {"errores": errores, "datos": datos, "especies": Mascota.ESPECIES},
    )