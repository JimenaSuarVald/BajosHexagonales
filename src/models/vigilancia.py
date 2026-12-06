"""MODELO: datos de VIGILANCIA (incidencias, cierres, notificaciones y demandas).

Son cuatro tablas de la base de datos (ver ESQUEMA en base_datos.py):

    incidencias    -> el LOG (registro) de incidencias de cada bar
    cierres        -> los cierres temporales que ha hecho la policía
                      activo: 1 mientras el local siga cerrado
                      estado_reclamacion: "", "Pendiente", "Justificado" o "No justificado"
                      categoria: por qué se cierra (ver CATEGORIAS_CIERRE en el controlador)
                      evidencia: historial de sensores adjunto (JSON) que justifica el cierre
    notificaciones -> avisos que ve cada usuario en su panel
                      local: el código del local (lo ve su propietario) o NULL
                      (lo ven todos los policías)
                      usuario: si tiene un correo, el aviso es solo para esa persona
    demandas       -> demandas y emergencias que mandan los vecinos (y propietarios) a la policía
                      tipo: "Demanda" o "Emergencia"; estado: "Pendiente", "Revisada",
                      "Atendida" o "Archivada"
"""
from src.models.base_datos import consultar, consultar_uno, ejecutar, insertar


# ----------------------------------------------------------------------
# INCIDENCIAS
# ----------------------------------------------------------------------
def guardar_incidencia(codigo, fecha, tipo, autor, descripcion):
    insertar(
        "incidencias",
        {"local": codigo, "fecha": fecha, "tipo": tipo, "autor": autor, "descripcion": descripcion},
    )


def incidencias_de(codigo):
    """Las de un local, de la más nueva a la más antigua."""
    return consultar("SELECT * FROM incidencias WHERE local = ? ORDER BY id DESC", (codigo,))


def incidencias_de_autor(autor):
    """Las que ha escrito una persona (por ejemplo un policía), de la más nueva a la más antigua."""
    return consultar("SELECT * FROM incidencias WHERE autor = ? ORDER BY id DESC", (autor,))


def ultimas_incidencias(tipo, cantidad, codigo=""):
    """Las últimas de todos los locales (o de uno). tipo="" significa todos los tipos."""
    return consultar(
        "SELECT * FROM incidencias WHERE ? IN ('', tipo) AND ? IN ('', local) ORDER BY id DESC LIMIT ?",
        (tipo, codigo, cantidad),
    )


# ----------------------------------------------------------------------
# CIERRES
# ----------------------------------------------------------------------
def guardar_cierre(codigo, fecha, policia, motivo, categoria, evidencia):
    insertar(
        "cierres",
        {"local": codigo, "fecha": fecha, "policia": policia, "motivo": motivo,
         "categoria": categoria, "evidencia": evidencia},
    )


def todos_los_cierres(codigo=""):
    """Histórico de cierres (con sus reclamaciones), del más nuevo al más antiguo."""
    return consultar("SELECT * FROM cierres WHERE ? IN ('', local) ORDER BY id DESC", (codigo,))


def cierre_activo(codigo):
    """El cierre que tiene ahora el local, o None si está abierto."""
    return consultar_uno("SELECT * FROM cierres WHERE local = ? AND activo = 1", (codigo,))


def ultimo_cierre(codigo):
    """El último cierre del local (activo o no), o None si nunca lo han cerrado."""
    return consultar_uno("SELECT * FROM cierres WHERE local = ? ORDER BY id DESC LIMIT 1", (codigo,))


def cierres_activos():
    return consultar("SELECT * FROM cierres WHERE activo = 1 ORDER BY id")


def cierres_con_reclamacion_pendiente(codigo=""):
    """Los de un local, o los de todos si codigo=""."""
    return consultar(
        "SELECT * FROM cierres WHERE estado_reclamacion = 'Pendiente' AND ? IN ('', local) ORDER BY id", (codigo,)
    )


def actualizar_cierre(cierre):
    """Guarda los cambios hechos en un cierre."""
    ejecutar(
        "UPDATE cierres SET activo = ?, reclamacion = ?, estado_reclamacion = ?, respuesta = ? WHERE id = ?",
        (
            cierre["activo"], cierre["reclamacion"], cierre["estado_reclamacion"], cierre["respuesta"], cierre["id"],
        ),
    )


# ----------------------------------------------------------------------
# NOTIFICACIONES (codigo=None son las de la Autoridad; "IS" también sirve para comparar con NULL)
# ----------------------------------------------------------------------
def guardar_notificacion(codigo, fecha, titulo, mensaje, usuario=None):
    """Guarda un aviso. Si se da "usuario" (un correo), el aviso es solo para esa persona."""
    insertar(
        "notificaciones",
        {"local": codigo, "fecha": fecha, "titulo": titulo, "mensaje": mensaje, "usuario": usuario},
    )


def notificaciones_de(codigo, email=""):
    """Avisos del local (o de la Autoridad si codigo es None) y los personales de ese correo.

    De la más nueva a la más antigua. Los vecinos pasan codigo="" (no tienen local).
    """
    return consultar(
        "SELECT * FROM notificaciones WHERE (usuario IS NULL AND local IS ?) OR usuario = ? ORDER BY id DESC",
        (codigo, email),
    )


def marcar_leidas(codigo, email=""):
    ejecutar(
        "UPDATE notificaciones SET leida = 1 WHERE (usuario IS NULL AND local IS ?) OR usuario = ?", (codigo, email)
    )


def marcar_leida(id_notificacion):
    """Marca como leído UN aviso."""
    ejecutar("UPDATE notificaciones SET leida = 1 WHERE id = ?", (id_notificacion,))


# ----------------------------------------------------------------------
# DEMANDAS Y EMERGENCIAS
# ----------------------------------------------------------------------
def guardar_demanda(demanda):
    """Guarda una demanda (diccionario con las columnas de la tabla) y devuelve su id."""
    return insertar("demandas", demanda)


def demandas(tipo="", estado="", autor="", codigo=""):
    """Demandas filtradas ("" = sin filtrar), de la más nueva a la más antigua."""
    return consultar(
        """
        SELECT * FROM demandas
        WHERE ? IN ('', tipo) AND ? IN ('', estado) AND ? IN ('', autor) AND ? IN ('', local)
        ORDER BY id DESC
        """,
        (tipo, estado, autor, codigo),
    )


def buscar_demanda(id_demanda):
    return consultar_uno("SELECT * FROM demandas WHERE id = ?", (id_demanda,))


def actualizar_demanda(id_demanda, estado, respuesta):
    ejecutar("UPDATE demandas SET estado = ?, respuesta = ? WHERE id = ?", (estado, respuesta, id_demanda))
