"""VISTA: DATOS e HISTÓRICOS (menú "Datos"). Todo se puede ver en una tabla y DESCARGAR en CSV.

    Medidas de los sensores -> lista con TODA la información (fecha, bar, sensor, valor,
                               unidad y estado), filtrada por bar, sensor y periodo.
                               (Propietario y Autoridad: los vecinos ven los sensores en
                               tiempo real en el panel, pero no su historial.)
    Registro de eventos     -> log de incidencias de los bares.
    Cierres y reclamaciones -> histórico de cierres con su categoría y reclamación
                               (Autoridad: todos; Propietario: los de su bar).
    Demandas y emergencias  -> (Autoridad: todas; los demás: las suyas).

Los CSV se guardan en la carpeta Descargas del ordenador.
"""
import flet as ft

from src.controllers.sensor_controller import NOMBRE_SENSOR, PERIODOS, TIPOS_SENSOR, UNIDAD_SENSOR
from src.views.piezas_sensores import (
    COLOR_SUAVE,
    SIGNIFICADO,
    TITULOS_INCIDENCIAS,
    boton_descargar,
    cabecera,
    desplegable,
    filas_incidencias,
    opciones_locales,
    seccion,
    tabla,
)

# Cuántas filas se enseñan en pantalla (el CSV lleva todas).
MAXIMO_EN_PANTALLA = 200

# Cuántas incidencias se descargan como máximo.
MAXIMO_EVENTOS = 5000

TITULOS_MEDIDAS = ["Fecha", "Local", "Código", "Sensor", "Valor", "Unidad", "Estado"]
TITULOS_CIERRES = ["Fecha", "Local", "Categoría", "Policía", "Motivo", "Activo", "Reclamación",
                   "Estado de la reclamación", "Respuesta"]
TITULOS_DEMANDAS = ["Fecha", "Tipo", "Lugar", "Motivo", "Quién", "DNI/NIE", "Descripción", "Estado", "Respuesta"]


class DatosView:
    def __init__(self, app):
        self.app = app
        self.usuario = app.usuario
        self.vigilancia = app.vigilancia_controller

    # ------------------------------------------------------------------
    # FILAS DE CADA TABLA (las mismas para la pantalla y para el CSV)
    # ------------------------------------------------------------------
    def filas_medidas(self):
        # El controlador da las medidas ya con el nombre del bar y su color; aquí solo se ponen en texto.
        medidas = self.app.sensor_controller.medidas_con_estado(
            self.periodo.value, self.bar.value or "", self.sensor.value or ""
        )
        filas = []
        for medida in medidas:
            tipo = medida["tipo"]
            filas.append([medida["fecha"], medida["nombre"], medida["local"], NOMBRE_SENSOR[tipo],
                          medida["valor"], UNIDAD_SENSOR[tipo], SIGNIFICADO[medida["color"]]])
        return filas

    def filas_eventos(self):
        incidencias = self.vigilancia.incidencias_visibles(self.usuario, self.bar.value or "", MAXIMO_EVENTOS)
        return filas_incidencias(self.app, incidencias)

    def filas_cierres(self):
        filas = []
        for cierre in self.vigilancia.historico_cierres(self.usuario):
            if self.bar.value and cierre["local"] != self.bar.value:
                continue
            filas.append([cierre["fecha"], self.app.local_controller.nombre_de(cierre["local"]), cierre["categoria"],
                          cierre["policia"], cierre["motivo"], "Sí" if cierre["activo"] else "No",
                          cierre["reclamacion"] or "-", cierre["estado_reclamacion"] or "-",
                          cierre["respuesta"] or "-"])
        return filas

    def filas_demandas(self):
        filas = []
        for demanda in self.vigilancia.demandas_de(self.usuario):
            if self.bar.value and demanda["local"] != self.bar.value:
                continue
            lugar = self.app.local_controller.nombre_de(demanda["local"]) if demanda["local"] else "En la calle"
            filas.append([demanda["fecha"], demanda["tipo"], lugar, demanda["categoria"], demanda["nombre"],
                          demanda["dni"] or "-", demanda["descripcion"], demanda["estado"], demanda["respuesta"] or "-"])
        return filas

    def tablas(self):
        """Qué se puede ver: clave -> (texto, títulos, función que da las filas, nombre del CSV)."""
        opciones = {}
        # El historial de medidas no lo ven los vecinos (ellos ven el valor de ahora en el panel).
        if self.usuario.rol != "Vecino":
            opciones["medidas"] = ("Medidas de los sensores", TITULOS_MEDIDAS, self.filas_medidas, "historial_sensores")
        opciones["eventos"] = ("Registro de eventos de los bares", TITULOS_INCIDENCIAS, self.filas_eventos,
                               "eventos_bares")
        if self.usuario.rol in ("Autoridad", "Propietario"):
            opciones["cierres"] = ("Cierres y reclamaciones", TITULOS_CIERRES, self.filas_cierres, "cierres_reclamaciones")
        opciones["demandas"] = ("Demandas y emergencias", TITULOS_DEMANDAS, self.filas_demandas, "demandas")
        return opciones

    # ------------------------------------------------------------------
    # PANTALLA
    # ------------------------------------------------------------------
    def mostrar_tabla(self, evento=None):
        texto, titulos, sacar_filas, nombre = self.tablas()[self.que.value]
        # Los filtros de sensor y periodo solo tienen sentido con las medidas.
        self.sensor.visible = self.periodo.visible = self.que.value == "medidas"
        filas = sacar_filas()
        if filas:
            contenido = tabla(titulos, filas[:MAXIMO_EN_PANTALLA])
        else:
            contenido = ft.Text("No hay datos con estos filtros.", color=COLOR_SUAVE)
        aviso = f"{len(filas)} filas."
        if len(filas) > MAXIMO_EN_PANTALLA:
            aviso = f"{len(filas)} filas: se ven las {MAXIMO_EN_PANTALLA} más recientes; el CSV lleva todas."
        self.resultado.controls = [
            ft.Row(
                wrap=True,
                controls=[
                    ft.Text(aviso, size=12, color=COLOR_SUAVE),
                    boton_descargar(self.app, "Descargar CSV", nombre, titulos, sacar_filas),
                ],
            ),
            contenido,
        ]
        if evento:
            self.app.page.update()

    def construir(self):
        que = {}
        for clave, (texto, titulos, sacar_filas, nombre) in self.tablas().items():
            que[clave] = texto
        # Al abrir se ve la primera opción de la lista (list(que)[0] es su clave).
        self.que = desplegable("Qué quieres ver", que, list(que)[0], self.mostrar_tabla, 280)
        # El propietario solo tiene su bar en los eventos y cierres, pero puede mirar las medidas de todos.
        self.bar = desplegable("Bar", opciones_locales(self.app, "Todos los bares"), "", self.mostrar_tabla, 260)
        sensores = {"": "Todos los sensores"}
        for tipo in TIPOS_SENSOR:
            sensores[tipo] = NOMBRE_SENSOR[tipo]
        self.sensor = desplegable("Sensor", sensores, "", self.mostrar_tabla, 200)
        periodos = {}
        for clave in PERIODOS:
            periodos[clave] = PERIODOS[clave][0]
        self.periodo = desplegable("Periodo", periodos, "dia", self.mostrar_tabla, 180)
        self.resultado = ft.Column()
        self.mostrar_tabla()
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                cabecera(self.app, "Datos e históricos", []),
                seccion(
                    "Lista de datos",
                    [ft.Row(wrap=True, controls=[self.que, self.bar, self.sensor, self.periodo]), self.resultado],
                    ft.Icons.TABLE_CHART,
                ),
            ],
        )
