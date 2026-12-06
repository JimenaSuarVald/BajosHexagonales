"""MODELO: datos de los SENSORES y su HISTORIAL.

Cada local (bar) tiene 5 sensores. Son dos tablas de la base de datos:

    sensores -> qué sensores tiene cada local (local y tipo)
    medidas  -> TODAS las medidas de cada sensor (valor y fecha). La más reciente es su valor actual.

Y dos tablas para los componentes electrónicos:

    dispositivos -> modo de cada componente de un local, si el propietario
                    lo ha cambiado a mano ("encendido" o "apagado").
                    Si no aparece, el componente va en "automatico" (lo deciden los sensores).
    activaciones -> historial: cada vez que un componente se enciende o se apaga.

Las fechas son textos "AAAA-MM-DD HH:MM", así que ordenarlas como texto es
lo mismo que ordenarlas por tiempo.
"""
# Las funciones de la base de datos que usa todo el proyecto.
from src.models.base_datos import consultar, ejecutar, insertar

# Los tipos de sensor. Para añadir otro: ponerlo aquí, en las tablas de abajo,
# en RANGOS (simulador_sensores.py) y en ICONO_SENSOR (piezas_sensores.py).
TIPOS_SENSOR = ["temperatura", "humedad", "calidad_aire", "ruido", "aforo"]

# Los que interesan a los vecinos de la calle.
TIPOS_VECINO = ["ruido", "aforo"]

# Nombre que se ve en pantalla para cada tipo.
NOMBRE_SENSOR = {
    "temperatura": "Temperatura",
    "humedad": "Humedad",
    "calidad_aire": "Calidad del aire",
    "ruido": "Ruido",
    "aforo": "Aforo",
}

# Unidad de medida de cada tipo.
UNIDAD_SENSOR = {
    "temperatura": "°C",
    "humedad": "%",
    "calidad_aire": "ppm",
    "ruido": "dB",
    "aforo": "personas",
}

# ----------------------------------------------------------------------
# UMBRALES: a partir de qué valor hay PRECAUCIÓN (amarillo) o PELIGRO (rojo).
# Si hay que cambiar algún número, solo se cambia aquí.
#   "precaucion" y "peligro"                -> se supera si el valor es MAYOR.
#   "precaucion_minima" y "peligro_minimo"  -> se supera si el valor es MENOR.
# El aforo va en % del aforo máximo de cada local.
# El CO2 no tiene decimales: "más de 799" es lo mismo que "desde 800".
# ----------------------------------------------------------------------
UMBRALES = {
    "temperatura": {"precaucion": 27, "peligro": 30},
    "humedad": {"precaucion": 65, "peligro": 70, "precaucion_minima": 35, "peligro_minimo": 30},
    "calidad_aire": {"precaucion": 799, "peligro": 1199},
    "ruido": {"precaucion": 65, "peligro": 80},
    "aforo": {"precaucion": 80, "peligro": 100},
}

# Nombre de la calidad del aire según el color de su semáforo.
CALIDAD_AIRE = {"verde": "Buena", "amarillo": "Moderada", "rojo": "Mala"}

# ----------------------------------------------------------------------
# COMPONENTES ELECTRÓNICOS de cada local.
#   Los LEDs solo AVISAN (se encienden cuando su sensor no está en verde).
#   Los demás son APARATOS que CORRIGEN el problema: mientras están encendidos,
#   su sensor vuelve poco a poco a valores normales (ver sensor_controller.py).
# ----------------------------------------------------------------------
COMPONENTES = {
    "rojo": "LED rojo (temperatura)",
    "azul": "LED azul (humedad)",
    "verde": "LED verde (aire)",
    "ventilador": "Ventilador (temperatura y aire)",
    "deshumidificador": "Control de humedad",
    "limitador": "Limitador de sonido (ruido)",
    "puerta": "Control de acceso en la puerta (aforo)",
}

# Qué sensores encienden cada componente (se enciende si ALGUNO no está en verde).
SENSORES_COMPONENTE = {
    "rojo": ["temperatura"],
    "azul": ["humedad"],
    "verde": ["calidad_aire"],
    "ventilador": ["temperatura", "calidad_aire"],
    "deshumidificador": ["humedad"],
    "limitador": ["ruido"],
    "puerta": ["aforo"],
}

# El aparato que corrige cada sensor.
APARATO_SENSOR = {
    "temperatura": "ventilador",
    "calidad_aire": "ventilador",
    "humedad": "deshumidificador",
    "ruido": "limitador",
    "aforo": "puerta",
}

# Los LEDs (solo avisan) y los aparatos (corrigen).
LEDS = ["rojo", "azul", "verde"]
APARATOS = ["ventilador", "deshumidificador", "limitador", "puerta"]

MODOS = {"automatico": "Automático", "encendido": "Encendido", "apagado": "Apagado"}


def sensores_actuales(codigo=""):
    """Los sensores de un local (o de todos) con su última medida: id, local, tipo, valor y fecha."""
    return consultar(
        """
        SELECT s.id, s.local, s.tipo, m.valor, m.fecha
        FROM sensores s
        JOIN medidas m ON m.id = (
            SELECT id FROM medidas WHERE sensor = s.id ORDER BY fecha DESC, id DESC LIMIT 1
        )
        WHERE ? IN ('', s.local)
        ORDER BY s.id
        """,
        (codigo,),
    )


def historial_de(codigo, tipo, cantidad):
    """Las últimas medidas de un sensor, de la más nueva a la más antigua."""
    return consultar(
        """
        SELECT m.valor, m.fecha
        FROM medidas m JOIN sensores s ON s.id = m.sensor
        WHERE s.local = ? AND s.tipo = ?
        ORDER BY m.fecha DESC, m.id DESC LIMIT ?
        """,
        (codigo, tipo, cantidad),
    )


def medidas_desde(desde, codigo="", tipo=""):
    """Medidas desde una fecha, de la más nueva a la más antigua: local, tipo, valor y fecha.

    codigo="" son todos los locales y tipo="" todos los sensores.
    """
    return consultar(
        """
        SELECT s.local, s.tipo, m.valor, m.fecha
        FROM medidas m JOIN sensores s ON s.id = m.sensor
        WHERE m.fecha >= ? AND ? IN ('', s.local) AND ? IN ('', s.tipo)
        ORDER BY m.fecha DESC, m.id DESC
        """,
        (desde, codigo, tipo),
    )


def extremos_historial():
    """Fecha de la medida más antigua y de la más nueva de cada sensor: id, local, tipo, primera y ultima."""
    return consultar(
        """
        SELECT s.id, s.local, s.tipo, MIN(m.fecha) AS primera, MAX(m.fecha) AS ultima
        FROM sensores s JOIN medidas m ON m.sensor = s.id
        GROUP BY s.id
        """
    )


def insertar_sensor(codigo, tipo):
    """Da un sensor nuevo a un local y devuelve su id."""
    return insertar("sensores", {"local": codigo, "tipo": tipo})


def insertar_medida(id_sensor, valor, fecha):
    """Guarda una medida de un sensor."""
    insertar("medidas", {"sensor": id_sensor, "valor": valor, "fecha": fecha})


def huecos_historial(desde, horas):
    """Huecos de más de "horas" horas entre dos medidas seguidas de un sensor (desde una fecha).

    Devuelve id, local, tipo, antes (medida de antes del hueco) y despues (la de después).
    LAG() es una "función de ventana": da la fecha de la medida anterior del mismo sensor.
    julianday() pasa una fecha a días, así la resta da la diferencia en días.
    """
    return consultar(
        """
        SELECT s.id, s.local, s.tipo, h.antes, h.despues
        FROM (
            SELECT sensor, fecha AS despues,
                   LAG(fecha) OVER (PARTITION BY sensor ORDER BY fecha) AS antes
            FROM medidas WHERE fecha >= ?
        ) h JOIN sensores s ON s.id = h.sensor
        WHERE (julianday(h.despues) - julianday(h.antes)) * 24 > ?
        """,
        (desde, horas),
    )


def modos_dispositivos(codigo):
    """Modo de cada componente del local. Ejemplo: {"rojo": "encendido", "ventilador": "automatico", ...}."""
    modos = {}
    for componente in COMPONENTES:
        modos[componente] = "automatico"
    for fila in consultar("SELECT componente, modo FROM dispositivos WHERE local = ?", (codigo,)):
        modos[fila["componente"]] = fila["modo"]
    return modos


# ----------------------------------------------------------------------
# HISTORIAL DE ACTIVACIONES (tabla activaciones): cada vez que un componente
# se enciende o se apaga queda una fila con la fecha, el motivo y quién lo hizo.
# ----------------------------------------------------------------------
def guardar_activacion(codigo, fecha, componente, encendido, origen, motivo):
    """Apunta que un componente se ha encendido (encendido=True) o apagado (False)."""
    insertar(
        "activaciones",
        {"local": codigo, "fecha": fecha, "componente": componente, "encendido": int(encendido),
         "origen": origen, "motivo": motivo},
    )


def ultimos_estados(codigo):
    """Último estado apuntado de cada componente del local. Ejemplo: {"ventilador": True}.

    Los componentes que nunca se han encendido no aparecen (se entienden apagados).
    """
    estados = {}
    # Van de la más antigua a la más nueva: al final queda la última de cada componente.
    for fila in consultar("SELECT componente, encendido FROM activaciones WHERE local = ? ORDER BY id", (codigo,)):
        estados[fila["componente"]] = fila["encendido"] == 1
    return estados


def activaciones_de(codigo, cantidad):
    """El historial de activaciones de un local, de la más nueva a la más antigua."""
    return consultar("SELECT * FROM activaciones WHERE local = ? ORDER BY id DESC LIMIT ?", (codigo, cantidad))


def guardar_modo(codigo, componente, modo):
    """Cambia el modo de un componente ("automatico" borra el cambio manual)."""
    if modo == "automatico":
        ejecutar("DELETE FROM dispositivos WHERE local = ? AND componente = ?", (codigo, componente))
    else:
        ejecutar(
            "INSERT OR REPLACE INTO dispositivos (local, componente, modo) VALUES (?, ?, ?)",
            (codigo, componente, modo),
        )
