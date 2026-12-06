"""CONTROLADOR de sensores: crea los sensores de cada bar, toma medidas y
decide el color de cada bar (semáforo), los LEDs y el ventilador.

REGLAS (los números están en UMBRALES, en models/sensor.py)
    Semáforo de cada sensor:
        verde    -> todo bien
        amarillo -> precaución (se acerca al límite)
        rojo     -> PELIGRO
    Semáforo del bar = el peor color de sus sensores.

COMPONENTES ELECTRÓNICOS (ver COMPONENTES en models/sensor.py)
    Cada componente se ENCIENDE SOLO en cuanto uno de sus sensores sale del
    verde (amarillo o rojo) y se APAGA SOLO cuando vuelven al verde:
        LED rojo -> temperatura      Ventilador          -> temperatura o aire
        LED azul -> humedad          Control de humedad  -> humedad
        LED verde -> aire            Limitador de sonido -> ruido
                                     Control de acceso   -> aforo
    Cada encendido y apagado se guarda en el HISTORIAL DE ACTIVACIONES.
    El propietario puede forzar cada componente a "encendido" o "apagado"
    desde su menú "Dispositivos"; en "automatico" mandan las reglas de arriba.

ESTABILIZACIÓN (simulada)
    Los aparatos (ventilador, control de humedad, limitador y puerta) corrigen
    el problema: cuando un aparato lleva LECTURAS_PARA_ESTABILIZAR lecturas
    encendido, las medidas de su sensor van hacia valores normales. Al volver
    al verde, el aparato se apaga solo.

HISTORIAL
    Cada sensor nuevo recibe 30 días de medidas inventadas: una por hora y, en
    las últimas 5 horas, una cada 5 minutos (lo mismo que tarda la aplicación en
    tomar una medida nueva ella sola).
"""
# "datetime" da la fecha y hora; "timedelta" sirve para sumar y restar tiempo.
from datetime import datetime, timedelta

# La base de datos y los locales que ya existen (del CRUD de locales).
from src.models.base_datos import guardar_csv, transaccion
from src.models.local import buscar_local, cargar_locales

# Datos y umbrales de los sensores. Los nombres, unidades, componentes y modos
# también los usan las vistas: las vistas los piden a ESTE controlador, nunca al modelo (MVC).
from src.models.sensor import (
    APARATO_SENSOR,
    APARATOS,
    CALIDAD_AIRE,
    COMPONENTES,
    LEDS,
    MODOS,
    NOMBRE_SENSOR,
    SENSORES_COMPONENTE,
    TIPOS_SENSOR,
    UMBRALES,
    UNIDAD_SENSOR,
    activaciones_de,
    guardar_activacion,
    guardar_modo,
    ultimos_estados,
    historial_de,
    insertar_medida,
    insertar_sensor,
    medidas_desde,
    modos_dispositivos,
    extremos_historial,
    huecos_historial,
    sensores_actuales,
)

# El simulador que se inventa las medidas.
from src.models.simulador_sensores import siguiente_valor, valor_al_azar

# Para apuntar en el log del bar los cambios que hace el propietario.
from src.models.vigilancia import guardar_incidencia

# Colores del semáforo, del mejor al peor (la posición sirve para compararlos).
COLORES = ["verde", "amarillo", "rojo"]

# Formato de todas las fechas del programa. Ejemplo: "2026-11-13 21:30".
FORMATO_FECHA = "%Y-%m-%d %H:%M"

# Cada cuánto se toma una medida nueva automáticamente (en minutos).
MINUTOS_ENTRE_MEDIDAS = 5

# Cuántas lecturas tiene que llevar encendido un aparato para que su sensor
# empiece a volver a valores normales (3 lecturas = 15 minutos).
LECTURAS_PARA_ESTABILIZAR = 3

# Días de historial que se inventan para un sensor nuevo.
DIAS_HISTORIAL = 30

# Periodos que se pueden elegir en los gráficos: clave -> (texto, cuánto tiempo hacia atrás).
PERIODOS = {
    "hora": ("Última hora", timedelta(hours=1)),
    "5horas": ("Últimas 5 horas", timedelta(hours=5)),
    "dia": ("Último día", timedelta(days=1)),
    "mes": ("Último mes", timedelta(days=30)),
}

# Tipos de incidencia que apunta este controlador en el log del bar.
TIPO_DISPOSITIVO = "Control de dispositivos"
TIPO_SIMULACION = "Simulación"


def fecha_actual():
    """Fecha y hora de ahora como texto. Ejemplo: "2026-11-13 21:30"."""
    return datetime.now().strftime(FORMATO_FECHA)


def descargar_csv(nombre, titulos, filas):
    """Guarda una tabla en un CSV (carpeta Descargas) con la fecha en el nombre. Devuelve la ruta.

    Ejemplo: descargar_csv("medidas", [...], [...]) -> ".../Downloads/medidas_2026-12-04_18-01.csv".
    """
    fecha = fecha_actual().replace(":", "-").replace(" ", "_")
    return guardar_csv(f"{nombre}_{fecha}.csv", titulos, filas)


def fecha_desde(periodo):
    """Fecha (texto) del principio de un periodo. Ejemplo: la de hace 1 hora."""
    return (datetime.now() - PERIODOS[periodo][1]).strftime(FORMATO_FECHA)


def momentos_historial(hasta=None, desde=None):
    """Momentos del historial inventado: uno por hora y uno cada 5 minutos en las últimas 5 horas.

    Si se da "hasta" (texto con una fecha), solo se devuelven los anteriores a ella;
    si se da "desde", solo los posteriores (para rellenar el hueco hasta ahora).
    """
    ahora = datetime.now().replace(second=0, microsecond=0)
    momento = ahora - timedelta(days=DIAS_HISTORIAL)
    momentos = []
    while momento <= ahora:
        texto = momento.strftime(FORMATO_FECHA)
        if hasta is not None and texto >= hasta:
            break
        if desde is None or texto > desde:
            momentos.append(momento)
        if ahora - momento > timedelta(hours=5):
            momento = momento + timedelta(hours=1)
        else:
            momento = momento + timedelta(minutes=MINUTOS_ENTRE_MEDIDAS)
    return momentos


def crear_historial(local, tipo, id_sensor, hasta=None, desde=None):
    """Inventa el historial de un sensor (ver momentos_historial).

    Entre las 23:00 y la 01:59 el bar está lleno, así que esas horas se
    inventan con el escenario "alerta" (y salen alertas en el historial).
    """
    for momento in momentos_historial(hasta, desde):
        if momento.hour >= 23 or momento.hour <= 1:
            escenario = "alerta"
        else:
            escenario = "normal"
        valor = valor_al_azar(tipo, escenario, local.aforo)
        insertar_medida(id_sensor, valor, momento.strftime(FORMATO_FECHA))


def preparar_sensores():
    """Da a cada bar los sensores que le falten (con su historial).

    Si un sensor tiene menos de un mes de historial (bases de datos del Sprint 2),
    se completa hacia atrás. Y si la aplicación ha estado cerrada, se rellenan los
    huecos de más de 2 horas (también el que llega hasta ahora), como si los
    sensores hubieran seguido midiendo. Se usa al arrancar, al crear un local y antes de cada medida.
    """
    # Sensores que ya existen, los que tienen poco historial y los que tienen un hueco hasta ahora.
    existentes = []
    cortos = []
    con_hueco = []
    limite = (datetime.now() - timedelta(days=DIAS_HISTORIAL - 1)).strftime(FORMATO_FECHA)
    hace_una_hora = (datetime.now() - timedelta(hours=1)).strftime(FORMATO_FECHA)
    for sensor in extremos_historial():
        # Los que no tienen medidas en la última hora: hueco hasta ahora.
        existentes.append((sensor["local"], sensor["tipo"]))
        if sensor["primera"] > limite:
            cortos.append(sensor)
        if sensor["ultima"] < hace_una_hora:
            con_hueco.append(sensor)
    # Todo en una transacción: no puede quedar un sensor sin medidas.
    with transaccion():
        locales = {}
        for local in cargar_locales():
            locales[local.codigo] = local
            for tipo in TIPOS_SENSOR:
                if (local.codigo, tipo) not in existentes:
                    crear_historial(local, tipo, insertar_sensor(local.codigo, tipo))
        for sensor in cortos:
            crear_historial(locales[sensor["local"]], sensor["tipo"], sensor["id"], hasta=sensor["primera"])
        for sensor in con_hueco:
            crear_historial(locales[sensor["local"]], sensor["tipo"], sensor["id"], desde=sensor["ultima"])
        hace_un_mes = (datetime.now() - timedelta(days=DIAS_HISTORIAL)).strftime(FORMATO_FECHA)
        for hueco in huecos_historial(hace_un_mes, 2):
            crear_historial(
                locales[hueco["local"]], hueco["tipo"], hueco["id"], hasta=hueco["despues"], desde=hueco["antes"]
            )


class SensorController:
    def __init__(self):
        # Escenario de cada bar: "normal" o "alerta". Ejemplo: {"NEG-001": "alerta"}.
        # Si un bar no aparece aquí, está en "normal".
        self.escenarios = {}
        # Cuántas lecturas lleva encendido cada aparato. Ejemplo: {("NEG-001", "ventilador"): 2}.
        self.lecturas_encendido = {}
        # Sensores que ya ha estabilizado su aparato: sus medidas siguen en valores
        # normales hasta que se vuelva a forzar una alerta. Ejemplo: [("NEG-001", "ruido")].
        self.estabilizados = []
        # Nos aseguramos de que todos los bares tienen sus sensores.
        preparar_sensores()

    # ------------------------------------------------------------------
    # CONSULTAR
    # ------------------------------------------------------------------
    def sensores_de(self, codigo):
        """Los sensores de un bar."""
        return sensores_actuales(codigo)

    def valor(self, codigo, tipo):
        """El último valor de un sensor concreto de un bar (0 si no existe)."""
        sensor = self.sensores_de(codigo).buscar(lambda sensor: sensor["tipo"] == tipo)
        if sensor is None:
            return 0
        return sensor["valor"]

    def historial_de(self, codigo, tipo, cantidad):
        """Las últimas "cantidad" medidas de un sensor, de la más nueva a la más antigua."""
        # list() la pasa a lista normal, que es lo que usan los gráficos.
        return list(historial_de(codigo, tipo, cantidad))

    def medidas_periodo(self, periodo, codigo="", tipo=""):
        """Medidas de un periodo ("hora", "5horas", "dia" o "mes"), de la más nueva a la más antigua.

        codigo="" son todos los bares y tipo="" todos los sensores.
        """
        return list(medidas_desde(fecha_desde(periodo), codigo, tipo))

    def medidas_con_estado(self, periodo, codigo="", tipo=""):
        """Las medidas de un periodo con el nombre del bar y el color del semáforo de cada una.

        Es lo que enseña la tabla de "Datos". Cada medida es un diccionario con:
        fecha, local (código), nombre (del bar), tipo, valor y color.
        """
        nombres = {}
        for local in cargar_locales():
            nombres[local.codigo] = local.nombre
        # Límites de cada (bar, sensor), calculados una sola vez (las tablas pueden ser muy largas).
        limites = {}
        resultado = []
        for medida in self.medidas_periodo(periodo, codigo, tipo):
            clave = (medida["local"], medida["tipo"])
            if clave not in limites:
                limites[clave] = self.limites(medida["local"], medida["tipo"])
            resultado.append({
                "fecha": medida["fecha"],
                "local": medida["local"],
                "nombre": nombres.get(medida["local"], medida["local"]),
                "tipo": medida["tipo"],
                "valor": medida["valor"],
                "color": self.color_sensor(medida["local"], medida["tipo"], medida["valor"], limites[clave]),
            })
        return resultado

    def estadisticas(self, medidas):
        """Mínimo, media y máximo de unas medidas (None si no hay ninguna)."""
        if not medidas:
            return None
        valores = []
        for medida in medidas:
            valores.append(medida["valor"])
        return min(valores), round(sum(valores) / len(valores), 1), max(valores)

    def texto_valores(self, codigo, tipos=TIPOS_SENSOR):
        """Los valores actuales en una línea. Ejemplo: "Temperatura: 23.4 °C · Humedad: 50 %"."""
        partes = []
        for tipo in tipos:
            partes.append(f"{NOMBRE_SENSOR[tipo]}: {self.valor(codigo, tipo)} {UNIDAD_SENSOR[tipo]}")
        return " · ".join(partes)

    def tipos_en_peligro(self, codigo):
        """Los tipos de sensor que están ahora en rojo en un bar."""
        tipos = []
        for sensor in self.sensores_de(codigo):
            if self.color_sensor(codigo, sensor["tipo"], sensor["valor"]) == "rojo":
                tipos.append(sensor["tipo"])
        return tipos

    # ------------------------------------------------------------------
    # REGLAS (semáforo, LEDs y ventilador)
    # ------------------------------------------------------------------
    def limites(self, codigo, tipo):
        """Los umbrales de un sensor. Los del aforo se pasan de % a personas de ESE local."""
        umbrales = UMBRALES[tipo]
        if tipo != "aforo":
            return umbrales
        local = buscar_local(codigo)
        resultado = {}
        for nombre in umbrales:
            # Si el local ya no existe contamos 100 personas.
            resultado[nombre] = umbrales[nombre] * (local.aforo if local else 100) / 100
        return resultado

    def color_sensor(self, codigo, tipo, valor, limites=None):
        """Semáforo de UN sensor: "verde", "amarillo" o "rojo".

        Se pueden pasar los límites ya calculados (más rápido en tablas muy largas).
        """
        if limites is None:
            limites = self.limites(codigo, tipo)
        # limites.get("x", valor) devuelve el propio valor si ese límite no existe:
        # así la comparación sale False y no cuenta.
        if valor > limites["peligro"] or valor < limites.get("peligro_minimo", valor):
            return "rojo"
        if valor > limites["precaucion"] or valor < limites.get("precaucion_minima", valor):
            return "amarillo"
        return "verde"

    def calidad_aire(self, ppm):
        """Convierte los ppm de CO2 en "Buena", "Moderada" o "Mala"."""
        return CALIDAD_AIRE[self.color_sensor("", "calidad_aire", ppm)]

    def color_bar(self, codigo):
        """Semáforo del BAR: el peor color de sus sensores."""
        peor = "verde"
        for sensor in self.sensores_de(codigo):
            color = self.color_sensor(codigo, sensor["tipo"], sensor["valor"])
            # index() da la posición en COLORES: cuanto mayor, peor.
            if COLORES.index(color) > COLORES.index(peor):
                peor = color
        return peor

    # ------------------------------------------------------------------
    # TODA LA ZONA (lo que enseñan el panel y el inicio)
    # ------------------------------------------------------------------
    def contar_colores(self, locales):
        """Cuántos bares hay de cada color. Ejemplo: {"verde": 3, "amarillo": 1, "rojo": 0}."""
        cuenta = {"verde": 0, "amarillo": 0, "rojo": 0}
        for local in locales:
            color = self.color_bar(local.codigo)
            cuenta[color] = cuenta[color] + 1
        return cuenta

    def ordenar_por_peligro(self, locales):
        """Los bares del más peligroso (rojo) al menos peligroso (verde)."""
        # sorted() ordena según lo que devuelve "key" (la posición del color); reverse=True, de mayor a menor.
        return sorted(locales, key=lambda local: COLORES.index(self.color_bar(local.codigo)), reverse=True)

    def comparar(self, locales, tipo):
        """Valor ACTUAL de un sensor en todos los bares, de mayor a menor.

        Devuelve las filas (nombre, valor, color) y los límites (None para el aforo,
        porque el aforo depende de cada local).
        """
        filas = []
        for local in locales:
            valor = self.valor(local.codigo, tipo)
            filas.append((local.nombre, valor, self.color_sensor(local.codigo, tipo, valor)))
        # fila[1] es el valor.
        filas.sort(key=lambda fila: fila[1], reverse=True)
        limites = None
        if tipo != "aforo":
            limites = UMBRALES[tipo]
        return filas, limites

    def estado_componentes(self, codigo):
        """Si cada componente está encendido, contando los cambios manuales del propietario.

        Un componente se enciende solo si ALGUNO de sus sensores no está en verde.
        Ejemplo: {"rojo": True, "azul": False, "verde": False, "ventilador": True, ...}.
        """
        # Color de cada sensor del bar. Ejemplo: {"temperatura": "rojo", "ruido": "verde"}.
        colores = {}
        for sensor in self.sensores_de(codigo):
            colores[sensor["tipo"]] = self.color_sensor(codigo, sensor["tipo"], sensor["valor"])
        estado = {}
        for componente in COMPONENTES:
            estado[componente] = False
            for tipo in SENSORES_COMPONENTE[componente]:
                if colores.get(tipo, "verde") != "verde":
                    estado[componente] = True
        # Lo que el propietario haya puesto a mano manda sobre las reglas.
        for componente, modo in modos_dispositivos(codigo).items():
            if modo != "automatico":
                estado[componente] = modo == "encendido"
        return estado

    def leds(self, codigo):
        """Qué LEDs están encendidos en un bar. Ejemplo: {"rojo": True, "azul": False, "verde": True}."""
        estado = self.estado_componentes(codigo)
        return {"rojo": estado["rojo"], "azul": estado["azul"], "verde": estado["verde"]}

    def ventilador(self, codigo):
        """True si el ventilador del bar está encendido."""
        return self.estado_componentes(codigo)["ventilador"]

    def aparatos_encendidos(self, codigo):
        """Nombres de los aparatos (no LEDs) que están encendidos. Ejemplo: ["Ventilador (temperatura y aire)"]."""
        nombres = []
        for componente, encendido in self.estado_componentes(codigo).items():
            if encendido and componente not in LEDS:
                nombres.append(COMPONENTES[componente])
        return nombres

    # ------------------------------------------------------------------
    # HISTORIAL DE ACTIVACIONES
    # ------------------------------------------------------------------
    def motivo_componente(self, codigo, componente, encendido):
        """Por qué se ha encendido o apagado. Ejemplo: "Temperatura: 31.5 °C (Nivel peligroso)"."""
        if not encendido:
            return "Sus sensores han vuelto a valores normales."
        partes = []
        for tipo in SENSORES_COMPONENTE[componente]:
            valor = self.valor(codigo, tipo)
            color = self.color_sensor(codigo, tipo, valor)
            if color != "verde":
                texto_color = "Nivel peligroso" if color == "rojo" else "Precaución"
                partes.append(f"{NOMBRE_SENSOR[tipo]}: {valor} {UNIDAD_SENSOR[tipo]} ({texto_color})")
        return " · ".join(partes)

    def revisar_componentes(self, codigo, origen="Automático"):
        """Compara el estado de cada componente con el último apuntado y apunta los cambios.

        También cuenta cuántas lecturas lleva encendido cada aparato (para la estabilización).
        """
        antes = ultimos_estados(codigo)
        ahora = self.estado_componentes(codigo)
        modos = modos_dispositivos(codigo)
        fecha = fecha_actual()
        for componente in COMPONENTES:
            encendido = ahora[componente]
            # get(componente, False): si nunca se ha apuntado, estaba apagado.
            if encendido != antes.get(componente, False):
                # Si el propietario lo ha forzado a mano, el cambio no es automático.
                quien = origen
                if modos[componente] != "automatico" and origen == "Automático":
                    quien = "Manual"
                guardar_activacion(
                    codigo, fecha, componente, encendido, quien, self.motivo_componente(codigo, componente, encendido)
                )
            # Contador de lecturas de cada aparato encendido (el que se apaga vuelve a 0).
            if encendido:
                self.lecturas_encendido[(codigo, componente)] = self.lecturas_encendido.get((codigo, componente), 0)
            else:
                self.lecturas_encendido.pop((codigo, componente), None)

    def historial_activaciones(self, codigo, cantidad=100):
        """Historial de encendidos y apagados de un bar, del más nuevo al más antiguo."""
        return list(activaciones_de(codigo, cantidad))

    def lecturas_de(self, codigo, componente):
        """Cuántas lecturas lleva encendido un aparato (0 si está apagado)."""
        return self.lecturas_encendido.get((codigo, componente), 0)

    # ------------------------------------------------------------------
    # DISPOSITIVOS (solo el propietario de ese bar)
    # ------------------------------------------------------------------
    def puede_controlar(self, usuario, codigo):
        """Solo el propietario del bar puede encender o apagar sus componentes."""
        return usuario.rol == "Propietario" and usuario.codigo_negocio == codigo

    def modos(self, codigo):
        """Modo de cada componente: "automatico", "encendido" o "apagado"."""
        return modos_dispositivos(codigo)

    def cambiar_modo(self, usuario, codigo, componente, modo):
        """El propietario cambia el modo de un componente. Devuelve "" o el error."""
        if not self.puede_controlar(usuario, codigo):
            return "Solo el propietario del local puede controlar sus dispositivos."
        if componente not in COMPONENTES or modo not in MODOS:
            return "Ese componente o modo no existe."
        # El cambio, su línea en el log del bar y en el historial de activaciones: todo o nada.
        with transaccion():
            guardar_modo(codigo, componente, modo)
            guardar_incidencia(
                codigo, fecha_actual(), TIPO_DISPOSITIVO, usuario.nombre, f"{COMPONENTES[componente]}: {MODOS[modo]}."
            )
            self.revisar_componentes(codigo, f"Manual ({usuario.nombre})")
        return ""

    # ------------------------------------------------------------------
    # SIMULAR MEDIDAS
    # ------------------------------------------------------------------
    def puede_simular(self, usuario, codigo):
        """El simulador solo lo usa el propietario, en su bar (la Autoridad no cambia nada de un bar)."""
        return self.puede_controlar(usuario, codigo)

    def escenario(self, codigo):
        """Escenario del bar: "alerta" si se ha forzado, si no "normal"."""
        return self.escenarios.get(codigo, "normal")

    def simular(self, usuario, codigo, escenario):
        """Cambia el escenario de un bar: sus próximas medidas irán hacia esos valores."""
        if not self.puede_simular(usuario, codigo):
            return "Solo el propietario del local puede usar el simulador."
        if self.escenario(codigo) != escenario:
            # Queda en el log del bar que el propietario ha cambiado la simulación.
            guardar_incidencia(
                codigo, fecha_actual(), TIPO_SIMULACION, usuario.nombre, f"Simulación en modo {escenario}."
            )
        self.poner_escenario(codigo, escenario)
        return ""

    def vaciar(self, codigo):
        """El bar se queda vacío (lo usa el cierre de la policía): sus medidas vuelven a lo normal."""
        self.poner_escenario(codigo, "normal")

    def poner_escenario(self, codigo, escenario):
        """Guarda hacia qué valores van las próximas medidas del bar ("normal" o "alerta")."""
        self.escenarios[codigo] = escenario
        # Escenario nuevo: los sensores de este bar dejan de estar "estabilizados".
        nuevos = []
        for bar, tipo in self.estabilizados:
            if bar != codigo:
                nuevos.append((bar, tipo))
        self.estabilizados = nuevos

    def escenario_sensor(self, codigo, tipo):
        """Hacia qué valores va la próxima medida de UN sensor: "normal" o "alerta".

        Si su aparato lleva encendido LECTURAS_PARA_ESTABILIZAR lecturas o más, el
        sensor se estabiliza (va hacia valores normales) y se queda así.
        """
        if self.lecturas_de(codigo, APARATO_SENSOR[tipo]) >= LECTURAS_PARA_ESTABILIZAR:
            if (codigo, tipo) not in self.estabilizados:
                self.estabilizados.append((codigo, tipo))
        if (codigo, tipo) in self.estabilizados:
            return "normal"
        return self.escenario(codigo)

    def medir_todos(self):
        """Toma una medida nueva de TODOS los sensores de TODOS los bares.

        Después revisa los componentes de cada bar: los enciende o apaga y lo apunta.
        """
        preparar_sensores()
        # Aforo máximo de cada local. Ejemplo: {"NEG-001": 80}.
        aforos = {}
        for local in cargar_locales():
            aforos[local.codigo] = local.aforo

        fecha = fecha_actual()
        # Una sola transacción para todas las medidas: es mucho más rápido.
        with transaccion():
            for sensor in sensores_actuales():
                codigo = sensor["local"]
                escenario = self.escenario_sensor(codigo, sensor["tipo"])
                valor = siguiente_valor(sensor["tipo"], sensor["valor"], escenario, aforos[codigo])
                insertar_medida(sensor["id"], valor, fecha)
            for codigo in aforos:
                # Cada aparato encendido suma una lectura más.
                for componente in COMPONENTES:
                    if (codigo, componente) in self.lecturas_encendido:
                        self.lecturas_encendido[(codigo, componente)] += 1
                self.revisar_componentes(codigo)
