"""MODELO: datos de la COMUNIDAD de vecinos (la parte de "red social").

Son estas tablas de la base de datos (ver ESQUEMA en base_datos.py):

    reservas  -> mesas que reservan los vecinos en un bar
                 estado: "Pendiente", "Confirmada", "Rechazada" o "Cancelada"
    foro      -> mensajes públicos y PLANES
                 local: el bar del que se habla, o NULL para el muro general del barrio
                 quedada: fecha y hora del plan ("" si es un mensaje normal, no un plan)
                 titulo, lugar y plazas: datos del plan (plazas 0 = sin límite)
    apuntados -> quién se ha apuntado a cada plan
    mensajes  -> mensajes privados entre dos vecinos (leido: 0 hasta que el otro los abre)
    amistades -> solicitudes de amistad: "de" la manda, "para" la recibe;
                 estado: "Pendiente" hasta que la acepta (entonces "Aceptada")
"""
from src.models.base_datos import consultar, ejecutar, insertar


# ----------------------------------------------------------------------
# RESERVAS
# ----------------------------------------------------------------------
def guardar_reserva(reserva):
    """Guarda una reserva (diccionario con las columnas de la tabla)."""
    return insertar("reservas", reserva)


def reservas(codigo="", usuario=""):
    """Reservas de un bar y/o de un usuario ("" = todos), de la más próxima a la más lejana."""
    return consultar(
        """
        SELECT r.*, u.nombre FROM reservas r JOIN usuarios u ON u.email = r.usuario
        WHERE ? IN ('', r.local) AND ? IN ('', r.usuario)
        ORDER BY r.dia, r.hora
        """,
        (codigo, usuario),
    )


def cambiar_estado_reserva(id_reserva, estado):
    ejecutar("UPDATE reservas SET estado = ? WHERE id = ?", (estado, id_reserva))


def buscar_reserva(id_reserva):
    for fila in consultar("SELECT * FROM reservas WHERE id = ?", (id_reserva,)):
        return fila
    return None


# ----------------------------------------------------------------------
# FORO DE QUEDADAS
# ----------------------------------------------------------------------
def guardar_mensaje_foro(codigo, usuario, fecha, quedada, texto, titulo="", lugar="", plazas=0):
    """Guarda un mensaje del foro. Si lleva "quedada" (fecha y hora), es un PLAN."""
    return insertar(
        "foro",
        {"local": codigo, "usuario": usuario, "fecha": fecha, "quedada": quedada, "texto": texto,
         "titulo": titulo, "lugar": lugar, "plazas": plazas},
    )


# Columnas que se leen de cada mensaje del foro: sus datos, quién lo escribió y cuántos se han apuntado.
COLUMNAS_FORO = """
    f.*, u.nombre, u.foto, u.rol, u.codigo_negocio,
    (SELECT COUNT(*) FROM apuntados a WHERE a.plan = f.id) AS apuntados
    FROM foro f JOIN usuarios u ON u.email = f.usuario
"""


def mensajes_foro(codigo, cantidad, filtro=""):
    """Mensajes de un bar (o del muro general si codigo es None), del más nuevo al más antiguo.

    filtro: "" todos, "planes" solo planes, "mensajes" solo mensajes normales.
    Trae también el nombre, la foto y el rol de quien lo escribió y cuántos se han apuntado.
    """
    return consultar(
        f"""
        SELECT {COLUMNAS_FORO}
        WHERE f.local IS ?
          AND (? = '' OR (? = 'planes' AND f.quedada != '') OR (? = 'mensajes' AND f.quedada = ''))
        ORDER BY f.id DESC LIMIT ?
        """,
        (codigo, filtro, filtro, filtro, cantidad),
    )


def buscar_mensaje_foro(id_mensaje):
    """Un mensaje (o plan) del foro, o None si no existe."""
    for fila in consultar(f"SELECT {COLUMNAS_FORO} WHERE f.id = ?", (id_mensaje,)):
        return fila
    return None


def mensajes_foro_de(email):
    """Los mensajes y planes que ha escrito un usuario (para su historial)."""
    return consultar("SELECT * FROM foro WHERE usuario = ? ORDER BY id DESC", (email,))


# ----------------------------------------------------------------------
# APUNTADOS A LOS PLANES
# ----------------------------------------------------------------------
def apuntar(id_plan, email, fecha):
    insertar("apuntados", {"plan": id_plan, "usuario": email, "fecha": fecha})


def desapuntar(id_plan, email):
    ejecutar("DELETE FROM apuntados WHERE plan = ? AND usuario = ?", (id_plan, email))


def apuntados_a(id_plan):
    """Quién va a un plan (correo, nombre y foto), por orden de llegada."""
    return consultar(
        """
        SELECT a.usuario, a.fecha, u.nombre, u.foto FROM apuntados a JOIN usuarios u ON u.email = a.usuario
        WHERE a.plan = ? ORDER BY a.fecha
        """,
        (id_plan,),
    )


def planes_apuntado(email):
    """Los planes a los que se ha apuntado un usuario (para su historial)."""
    return consultar(
        """
        SELECT a.fecha AS apuntado, f.* FROM apuntados a JOIN foro f ON f.id = a.plan
        WHERE a.usuario = ? ORDER BY a.fecha DESC
        """,
        (email,),
    )


def borrar_mensaje_foro(id_mensaje, usuario):
    """Borra un mensaje del foro, solo si lo escribió ese usuario. Devuelve cuántos ha borrado."""
    suyo = consultar("SELECT id FROM foro WHERE id = ? AND usuario = ?", (id_mensaje, usuario))
    if not suyo:
        return 0
    ejecutar("DELETE FROM foro WHERE id = ?", (id_mensaje,))
    return 1


# ----------------------------------------------------------------------
# MENSAJES PRIVADOS
# ----------------------------------------------------------------------
def guardar_mensaje(de, para, fecha, texto):
    insertar("mensajes", {"de": de, "para": para, "fecha": fecha, "texto": texto})


def conversacion(uno, otro):
    """Mensajes entre dos usuarios, del más antiguo al más nuevo (como en un chat)."""
    return consultar(
        """
        SELECT * FROM mensajes
        WHERE (de = ? AND para = ?) OR (de = ? AND para = ?)
        ORDER BY id
        """,
        (uno, otro, otro, uno),
    )


def marcar_conversacion_leida(lector, otro):
    """Marca como leídos los mensajes que "otro" le ha mandado a "lector"."""
    ejecutar("UPDATE mensajes SET leido = 1 WHERE para = ? AND de = ?", (lector, otro))


def sin_leer_por_remitente(email):
    """Cuántos mensajes sin leer tiene un usuario de cada remitente. Ejemplo: {"ana@x.es": 2}."""
    cuenta = {}
    for fila in consultar(
        "SELECT de, COUNT(*) AS total FROM mensajes WHERE para = ? AND leido = 0 GROUP BY de", (email,)
    ):
        cuenta[fila["de"]] = fila["total"]
    return cuenta


def mensajes_enviados(email):
    """Mensajes privados que ha mandado un usuario, con el nombre de quien los recibe (para su historial)."""
    return consultar(
        """
        SELECT m.*, u.nombre FROM mensajes m JOIN usuarios u ON u.email = m.para
        WHERE m.de = ? ORDER BY m.id DESC
        """,
        (email,),
    )


# ----------------------------------------------------------------------
# AMISTADES
# ----------------------------------------------------------------------
def pedir_amistad(de, para, fecha):
    insertar("amistades", {"de": de, "para": para, "fecha": fecha})


def amistad_entre(uno, otro):
    """La solicitud o amistad entre dos usuarios (la mande quien la mande), o None."""
    for fila in consultar(
        "SELECT * FROM amistades WHERE (de = ? AND para = ?) OR (de = ? AND para = ?)", (uno, otro, otro, uno)
    ):
        return fila
    return None


def aceptar_amistad(de, para, fecha):
    """Acepta la solicitud que "de" le mandó a "para". La fecha pasa a ser la de la amistad."""
    ejecutar("UPDATE amistades SET estado = 'Aceptada', fecha = ? WHERE de = ? AND para = ?", (fecha, de, para))


def borrar_amistad(uno, otro):
    """Borra la solicitud o la amistad entre dos usuarios."""
    ejecutar("DELETE FROM amistades WHERE (de = ? AND para = ?) OR (de = ? AND para = ?)", (uno, otro, otro, uno))


def amistades_de(email, estado):
    """Amistades ("Aceptada") o solicitudes ("Pendiente") de un usuario, con los datos de la otra persona.

    "otro" es el correo de la otra persona; "nombre" y "foto", los suyos.
    """
    return consultar(
        """
        SELECT a.*, u.email AS otro, u.nombre, u.foto, u.rol FROM amistades a
        JOIN usuarios u ON u.email = CASE WHEN a.de = ? THEN a.para ELSE a.de END
        WHERE (a.de = ? OR a.para = ?) AND a.estado = ?
        ORDER BY u.nombre
        """,
        (email, email, email, estado),
    )
