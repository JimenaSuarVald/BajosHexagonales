"""CONTROLADOR de la comunidad: reservas, foro, planes, mensajes privados,
amistades e historial de interacciones de cada usuario.

QUIÉN PUEDE HACER QUÉ
    Vecino:
        - reserva mesa en un bar abierto y puede cancelar sus reservas
        - escribe en el foro (muro general del barrio o el de un bar) y borra sus mensajes
        - crea PLANES (día, hora, lugar y plazas) y se APUNTA a los de otros vecinos o bares
        - escribe mensajes privados a otros vecinos
    Propietario:
        - confirma o rechaza las reservas de SU bar
        - escribe en el foro y crea planes en nombre de su bar ("Plan del bar")
    Vecinos y propietarios:
        - piden, aceptan o quitan AMISTADES
Las funciones que cambian algo devuelven "" si todo ha ido bien, o el error.
"""
from datetime import datetime

from src.models import comunidad as datos
from src.models.local import buscar_local
from src.models.usuario import buscar_usuario, usuarios_con_rol
from src.models.vigilancia import cierre_activo, demandas, guardar_notificacion, incidencias_de_autor

from src.controllers.sensor_controller import FORMATO_FECHA, fecha_actual

# Cuántos mensajes del foro se enseñan como máximo.
MAXIMO_FORO = 40

# Largo máximo de un mensaje y del título de un plan.
MAXIMO_LETRAS = 500
MAXIMO_TITULO = 80

# Quién puede usar la parte social (foro, planes y amistades).
ROLES_COMUNIDAD = ("Vecino", "Propietario")

# Relación entre dos usuarios (ver relacion()).
AMIGOS = "amigos"
ENVIADA = "enviada"
RECIBIDA = "recibida"


def leer_fecha(dia, hora):
    """Convierte "dd/mm/aaaa" y "hh:mm" en un datetime, o None si no son válidos."""
    try:
        return datetime.strptime(f"{dia.strip()} {hora.strip()}", "%d/%m/%Y %H:%M")
    except ValueError:
        return None


def revisar_texto(texto):
    """Devuelve el texto limpio y "" o el error."""
    texto = texto.strip()
    if not texto:
        return texto, "Escribe un mensaje."
    if len(texto) > MAXIMO_LETRAS:
        return texto, f"El mensaje es demasiado largo (máximo {MAXIMO_LETRAS} letras)."
    return texto, ""


class ComunidadController:
    # ------------------------------------------------------------------
    # RESERVAS
    # ------------------------------------------------------------------
    def reservar(self, usuario, codigo, dia, hora, personas):
        """Un vecino reserva mesa. dia "dd/mm/aaaa", hora "hh:mm" y personas un texto con un número."""
        if usuario.rol != "Vecino":
            return "Solo los vecinos pueden reservar."
        local = buscar_local(codigo or "")
        if local is None:
            return "Elige el bar."
        if cierre_activo(local.codigo):
            return "Ese bar está cerrado temporalmente por la policía."
        momento = leer_fecha(dia, hora)
        if momento is None:
            return "Escribe el día como dd/mm/aaaa y la hora como hh:mm."
        if momento < datetime.now():
            return "La reserva tiene que ser para más adelante."
        personas = personas.strip()
        if not personas.isdigit() or int(personas) == 0:
            return "Indica cuántas personas sois."
        if int(personas) > local.aforo:
            return f"El aforo del bar es de {local.aforo} personas."
        datos.guardar_reserva(
            {"local": local.codigo, "usuario": usuario.email, "dia": momento.strftime("%Y-%m-%d"),
             "hora": momento.strftime("%H:%M"), "personas": int(personas), "fecha": fecha_actual()}
        )
        return ""

    def reservas_de(self, usuario):
        """El vecino ve las suyas; el propietario las de su bar."""
        if usuario.rol == "Vecino":
            return list(datos.reservas(usuario=usuario.email))
        if usuario.rol == "Propietario" and usuario.codigo_negocio:
            return list(datos.reservas(codigo=usuario.codigo_negocio))
        return []

    def cambiar_reserva(self, usuario, id_reserva, estado):
        """El propietario confirma o rechaza; el vecino cancela la suya."""
        reserva = datos.buscar_reserva(id_reserva)
        if reserva is None:
            return "Esa reserva ya no existe."
        es_dueno = usuario.rol == "Propietario" and usuario.codigo_negocio == reserva["local"]
        es_suya = usuario.email == reserva["usuario"]
        if estado in ("Confirmada", "Rechazada") and not es_dueno:
            return "Solo el propietario del bar puede confirmar o rechazar reservas."
        if estado == "Cancelada" and not es_suya:
            return "Solo puedes cancelar tus reservas."
        if estado not in ("Confirmada", "Rechazada", "Cancelada"):
            return "Ese estado no existe."
        datos.cambiar_estado_reserva(id_reserva, estado)
        return ""

    # ------------------------------------------------------------------
    # FORO DE QUEDADAS
    # ------------------------------------------------------------------
    def mensajes_foro(self, codigo, filtro=""):
        """Mensajes del muro general (codigo None o "") o del foro de un bar.

        filtro: "" todos, "planes" solo planes, "mensajes" solo mensajes normales.
        """
        return list(datos.mensajes_foro(codigo or None, MAXIMO_FORO, filtro))

    def publicar(self, usuario, codigo, texto, dia="", hora=""):
        """Escribe en el foro. Si se da día y hora, el mensaje propone una quedada."""
        if usuario.rol not in ("Vecino", "Propietario"):
            return "Solo vecinos y propietarios escriben en el foro."
        texto, error = revisar_texto(texto)
        if error:
            return error
        if codigo and buscar_local(codigo) is None:
            return "Ese bar no existe."
        quedada = ""
        if dia.strip() or hora.strip():
            momento = leer_fecha(dia, hora)
            if momento is None:
                return "Escribe el día de la quedada como dd/mm/aaaa y la hora como hh:mm."
            if momento < datetime.now():
                return "La quedada tiene que ser para más adelante."
            quedada = momento.strftime(FORMATO_FECHA)
        datos.guardar_mensaje_foro(codigo or None, usuario.email, fecha_actual(), quedada, texto)
        return ""

    # ------------------------------------------------------------------
    # PLANES (mensajes del foro con día y hora a los que la gente se apunta)
    # ------------------------------------------------------------------
    def crear_plan(self, usuario, codigo, titulo, texto, dia, hora, lugar="", plazas=""):
        """Crea un plan. dia "dd/mm/aaaa", hora "hh:mm"; plazas vacío o 0 = sin límite."""
        if usuario.rol not in ROLES_COMUNIDAD:
            return "Solo vecinos y propietarios crean planes."
        titulo = titulo.strip()
        if not titulo:
            return "Ponle un título al plan."
        if len(titulo) > MAXIMO_TITULO:
            return f"El título es demasiado largo (máximo {MAXIMO_TITULO} letras)."
        texto, error = revisar_texto(texto)
        if error:
            return "Explica en qué consiste el plan."
        if codigo and buscar_local(codigo) is None:
            return "Ese bar no existe."
        momento = leer_fecha(dia, hora)
        if momento is None:
            return "Elige el día (dd/mm/aaaa) y la hora (hh:mm) del plan."
        if momento < datetime.now():
            return "El plan tiene que ser para más adelante."
        plazas = plazas.strip()
        if plazas and not plazas.isdigit():
            return "Las plazas tienen que ser un número (o déjalo vacío si no hay límite)."
        # Si no se dice el lugar y el plan es del foro de un bar, el lugar es ese bar.
        lugar = lugar.strip()
        if not lugar and codigo:
            lugar = buscar_local(codigo).nombre
        datos.guardar_mensaje_foro(
            codigo or None, usuario.email, fecha_actual(), momento.strftime(FORMATO_FECHA), texto,
            titulo, lugar, int(plazas or 0),
        )
        return ""

    def apuntados_a(self, id_plan):
        """Quién va a un plan: lista de diccionarios con usuario (correo), nombre y foto."""
        return list(datos.apuntados_a(id_plan))

    def esta_apuntado(self, usuario, id_plan):
        """True si el usuario se ha apuntado a ese plan."""
        for apuntado in datos.apuntados_a(id_plan):
            if apuntado["usuario"] == usuario.email:
                return True
        return False

    def apuntarse(self, usuario, id_plan):
        """Un vecino se apunta a un plan. Al creador del plan le llega un aviso."""
        if usuario.rol != "Vecino":
            return "Solo los vecinos se apuntan a los planes."
        plan = datos.buscar_mensaje_foro(id_plan)
        if plan is None or not plan["quedada"]:
            return "Ese plan ya no existe."
        if plan["usuario"] == usuario.email:
            return "Es tu plan: ya cuentas como organizador."
        if plan["quedada"] < fecha_actual():
            return "Ese plan ya ha pasado."
        if self.esta_apuntado(usuario, id_plan):
            return "Ya estás apuntado."
        # plazas 0 = sin límite.
        if plan["plazas"] and plan["apuntados"] >= plan["plazas"]:
            return "El plan está completo."
        datos.apuntar(id_plan, usuario.email, fecha_actual())
        guardar_notificacion(
            None, fecha_actual(), "Nuevo apuntado a tu plan",
            f"{usuario.nombre} se ha apuntado a «{plan['titulo'] or 'Quedada'}».", plan["usuario"],
        )
        return ""

    def desapuntarse(self, usuario, id_plan):
        """Un vecino deja de ir a un plan."""
        if not self.esta_apuntado(usuario, id_plan):
            return "No estabas apuntado a ese plan."
        datos.desapuntar(id_plan, usuario.email)
        return ""

    def borrar_del_foro(self, usuario, id_mensaje):
        if datos.borrar_mensaje_foro(id_mensaje, usuario.email) == 0:
            return "Solo puedes borrar tus mensajes."
        return ""

    # ------------------------------------------------------------------
    # MENSAJES PRIVADOS ENTRE VECINOS
    # ------------------------------------------------------------------
    def vecinos(self, usuario):
        """Los demás vecinos (con quien se puede hablar)."""
        return [vecino for vecino in usuarios_con_rol("Vecino") if vecino.email != usuario.email]

    def conversacion(self, usuario, otro_email):
        """Mensajes con otro vecino (del más antiguo al más nuevo). Al abrirla se marcan como leídos."""
        datos.marcar_conversacion_leida(usuario.email, otro_email)
        return list(datos.conversacion(usuario.email, otro_email))

    def sin_leer(self, usuario):
        """Mensajes privados sin leer de cada vecino. Ejemplo: {"ana@x.es": 2}."""
        return datos.sin_leer_por_remitente(usuario.email)

    def enviar(self, usuario, otro_email, texto):
        """Manda un mensaje privado a otro vecino."""
        if usuario.rol != "Vecino":
            return "Los mensajes privados son solo entre vecinos."
        otro = buscar_usuario("email", otro_email or "")
        if otro is None or otro.rol != "Vecino" or otro.email == usuario.email:
            return "Elige a otro vecino."
        texto, error = revisar_texto(texto)
        if error:
            return error
        datos.guardar_mensaje(usuario.email, otro.email, fecha_actual(), texto)
        return ""

    # ------------------------------------------------------------------
    # AMISTADES
    # ------------------------------------------------------------------
    def relacion(self, usuario, otro_email):
        """Cómo se relaciona el usuario con otro: AMIGOS, ENVIADA (solicitud mandada),
        RECIBIDA (solicitud que tiene que contestar) o "" (nada)."""
        fila = datos.amistad_entre(usuario.email, otro_email)
        if fila is None:
            return ""
        if fila["estado"] == "Aceptada":
            return AMIGOS
        if fila["de"] == usuario.email:
            return ENVIADA
        return RECIBIDA

    def pedir_amistad(self, usuario, otro_email):
        """Manda una solicitud de amistad. A la otra persona le llega un aviso."""
        otro = buscar_usuario("email", otro_email or "")
        if usuario.rol not in ROLES_COMUNIDAD or otro is None or otro.rol not in ROLES_COMUNIDAD:
            return "Las amistades son entre vecinos y propietarios."
        if otro.email == usuario.email:
            return "No puedes ser tu propio amigo."
        if self.relacion(usuario, otro.email):
            return "Ya sois amigos o hay una solicitud pendiente."
        datos.pedir_amistad(usuario.email, otro.email, fecha_actual())
        guardar_notificacion(
            None, fecha_actual(), "Solicitud de amistad",
            f"{usuario.nombre} quiere ser tu amigo. Contesta en tu perfil.", otro.email,
        )
        return ""

    def responder_amistad(self, usuario, otro_email, aceptar):
        """Acepta (aceptar=True) o rechaza una solicitud que le ha llegado al usuario."""
        if self.relacion(usuario, otro_email) != RECIBIDA:
            return "No tienes ninguna solicitud de esa persona."
        if aceptar:
            datos.aceptar_amistad(otro_email, usuario.email, fecha_actual())
            guardar_notificacion(
                None, fecha_actual(), "Amistad aceptada", f"{usuario.nombre} ha aceptado tu solicitud.", otro_email
            )
        else:
            datos.borrar_amistad(usuario.email, otro_email)
        return ""

    def quitar_amistad(self, usuario, otro_email):
        """Deja de ser amigo (o retira la solicitud que había mandado)."""
        if not self.relacion(usuario, otro_email):
            return "No sois amigos."
        datos.borrar_amistad(usuario.email, otro_email)
        return ""

    def amigos(self, usuario):
        """Amigos del usuario: lista de diccionarios con otro (correo), nombre, foto y fecha."""
        return list(datos.amistades_de(usuario.email, "Aceptada"))

    def solicitudes(self, usuario):
        """Solicitudes de amistad que le han llegado al usuario y aún no ha contestado."""
        recibidas = []
        for fila in datos.amistades_de(usuario.email, "Pendiente"):
            if fila["para"] == usuario.email:
                recibidas.append(fila)
        return recibidas

    def perfil_de(self, email):
        """El usuario con ese correo (para ver su perfil), o None."""
        return buscar_usuario("email", email or "")

    # ------------------------------------------------------------------
    # HISTORIAL DE INTERACCIONES (perfil)
    # ------------------------------------------------------------------
    def historial(self, usuario, cantidad=60):
        """Lo que ha hecho el usuario en la aplicación, de lo más nuevo a lo más antiguo.

        Cada elemento es (fecha, tipo, texto). Ejemplo: ("2026-12-04 21:30", "Plan", "Has creado...").
        """
        filas = []
        for mensaje in datos.mensajes_foro_de(usuario.email):
            if mensaje["quedada"]:
                filas.append((mensaje["fecha"], "Plan", f"Has creado el plan «{mensaje['titulo'] or 'Quedada'}»."))
            else:
                filas.append((mensaje["fecha"], "Foro", f"Has escrito en el foro: {mensaje['texto'][:80]}"))
        for plan in datos.planes_apuntado(usuario.email):
            filas.append((plan["apuntado"], "Plan", f"Te has apuntado a «{plan['titulo'] or 'Quedada'}»."))
        for reserva in datos.reservas(usuario=usuario.email):
            nombre = buscar_local(reserva["local"]).nombre if buscar_local(reserva["local"]) else reserva["local"]
            filas.append((reserva["fecha"], "Reserva",
                          f"Reserva en {nombre} para {reserva['personas']} ({reserva['estado']})."))
        for mensaje in datos.mensajes_enviados(usuario.email):
            filas.append((mensaje["fecha"], "Mensaje", f"Mensaje a {mensaje['nombre']}: {mensaje['texto'][:60]}"))
        for amigo in self.amigos(usuario):
            filas.append((amigo["fecha"], "Amistad", f"Ahora eres amigo de {amigo['nombre']}."))
        for demanda in demandas(autor=usuario.email):
            filas.append((demanda["fecha"], demanda["tipo"], f"{demanda['categoria']} ({demanda['estado']})."))
        if usuario.rol == "Autoridad":
            # La policía firma sus acciones como "Nombre (POL-0001)" en el log de los bares.
            for incidencia in incidencias_de_autor(f"{usuario.nombre} ({usuario.id_policial})"):
                filas.append((incidencia["fecha"], incidencia["tipo"],
                              f"{incidencia['local']}: {incidencia['descripcion'][:80]}"))
        # Ordenamos por fecha (lo primero de cada fila), de la más nueva a la más antigua.
        filas.sort(key=lambda fila: fila[0], reverse=True)
        return filas[:cantidad]
