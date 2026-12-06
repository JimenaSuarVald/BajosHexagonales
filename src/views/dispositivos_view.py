"""VISTA: DISPOSITIVOS del bar (menú "Dispositivos", solo para el propietario).

    - Componentes electrónicos: los 3 LEDs (avisan) y los 4 aparatos (corrigen:
      ventilador, control de humedad, limitador de sonido y control de acceso).
      Cada uno se puede dejar en "Automático" (se enciende solo cuando su sensor
      sale del verde) o forzar a "Encendido" / "Apagado".
    - Estabilización: cuántas lecturas lleva encendido cada aparato. A las
      LECTURAS_PARA_ESTABILIZAR, su sensor empieza a volver a valores normales.
    - Historial de activaciones: cada encendido y apagado, con el motivo (se puede descargar).
    - Simulador de sensores: el propietario elige si los sensores simulados de
      SU bar van a valores normales o de alerta, y puede tomar una lectura ya.
Cada cambio manual queda apuntado en el log de incidencias del bar.
"""
import flet as ft

from src.controllers.sensor_controller import APARATOS, COMPONENTES, LECTURAS_PARA_ESTABILIZAR, LEDS, MODOS
from src.views.piezas_sensores import (
    COLOR_SUAVE,
    boton_descargar,
    cabecera,
    dos_columnas,
    estado_bar,
    led,
    seccion,
    tabla,
    valores_actuales,
)

# Icono de cada aparato.
ICONO_APARATO = {
    "ventilador": ft.Icons.WIND_POWER,
    "deshumidificador": ft.Icons.WATER_DROP,
    "limitador": ft.Icons.VOLUME_DOWN,
    "puerta": ft.Icons.DOOR_SLIDING,
}

# Columnas del historial de activaciones (en pantalla y en el CSV).
TITULOS_ACTIVACIONES = ["Fecha", "Componente", "Estado", "Origen", "Motivo"]

# Cuántas filas del historial se enseñan en pantalla (el CSV lleva todas).
FILAS_EN_PANTALLA = 20


class DispositivosView:
    def __init__(self, app):
        self.app = app
        self.usuario = app.usuario
        self.sensores = app.sensor_controller
        self.codigo = self.usuario.codigo_negocio

    def cambiar_modo(self, componente, evento):
        modo = evento.control.selected[0]
        self.sensores.cambiar_modo(self.usuario, self.codigo, componente, modo)
        self.app.recargar()

    def dibujo(self, componente, encendido):
        """El dibujo de un componente: un LED de color o el icono del aparato."""
        if componente in LEDS:
            return led(componente, encendido, 26)
        return ft.Icon(ICONO_APARATO[componente], size=30,
                       color=ft.Colors.PRIMARY if encendido else ft.Colors.OUTLINE)

    def fila_componente(self, componente, modo, encendido):
        """Un componente: su dibujo, si está encendido, la estabilización y los tres botones de modo."""
        textos = [
            ft.Text(COMPONENTES[componente], weight=ft.FontWeight.BOLD),
            ft.Text("Encendido" if encendido else "Apagado", size=12,
                    color=ft.Colors.PRIMARY if encendido else COLOR_SUAVE,
                    weight=ft.FontWeight.BOLD if encendido else None),
        ]
        # Los aparatos encendidos dicen cuánto les falta para estabilizar su sensor.
        if componente in APARATOS and encendido:
            lecturas = self.sensores.lecturas_de(self.codigo, componente)
            if lecturas >= LECTURAS_PARA_ESTABILIZAR:
                textos.append(ft.Text("Estabilizando: los valores están volviendo a lo normal.", size=11))
            else:
                textos.append(
                    ft.Text(f"Lleva {lecturas} de {LECTURAS_PARA_ESTABILIZAR} lecturas para estabilizar.", size=11)
                )
        segmentos = []
        for clave in MODOS:
            segmentos.append(ft.Segment(value=clave, label=ft.Text(MODOS[clave], size=12)))
        # A la izquierda el dibujo y los textos; a la derecha los botones de modo.
        # En el móvil los botones bajan debajo (cada mitad ocupa entonces toda la fila).
        return ft.ResponsiveRow(
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Row(
                    col={"xs": 12, "md": 4},
                    controls=[
                        ft.Container(width=36, alignment=ft.Alignment.CENTER,
                                     content=self.dibujo(componente, encendido)),
                        ft.Column(spacing=0, expand=True, controls=textos),
                    ],
                ),
                ft.Container(
                    col={"xs": 12, "md": 8},
                    alignment=ft.Alignment.CENTER_RIGHT,
                    content=ft.SegmentedButton(
                        segments=segmentos,
                        selected=[modo],
                        on_change=lambda evento: self.cambiar_modo(componente, evento),
                    ),
                ),
            ],
        )

    def simular(self, evento):
        self.sensores.simular(self.usuario, self.codigo, evento.control.selected[0])
        self.app.medir_y_recargar()

    def filas_historial(self):
        """El historial de activaciones como filas de texto (para la tabla y para el CSV)."""
        filas = []
        for fila in self.sensores.historial_activaciones(self.codigo, 5000):
            filas.append([fila["fecha"], COMPONENTES.get(fila["componente"], fila["componente"]),
                          "Encendido" if fila["encendido"] else "Apagado", fila["origen"], fila["motivo"]])
        return filas

    def seccion_historial(self):
        filas = self.filas_historial()
        if filas:
            contenido = tabla(TITULOS_ACTIVACIONES, filas[:FILAS_EN_PANTALLA])
        else:
            contenido = ft.Text("Todavía no se ha encendido ningún componente.", color=COLOR_SUAVE)
        return seccion(
            "Historial de activaciones",
            [
                ft.Text("Cada vez que un componente se enciende o se apaga (solo o a mano) queda apuntado aquí.",
                        size=12, color=COLOR_SUAVE),
                boton_descargar(self.app, "Descargar CSV", "activaciones", TITULOS_ACTIVACIONES,
                                self.filas_historial),
                contenido,
            ],
            ft.Icons.HISTORY,
        )

    def construir(self):
        local = self.app.local_controller.buscar(self.codigo)
        if local is None or not self.sensores.puede_controlar(self.usuario, self.codigo):
            return ft.Text("No tienes ningún local registrado.")
        modos = self.sensores.modos(self.codigo)
        estado = self.sensores.estado_componentes(self.codigo)
        componentes = [
            ft.Text("En \"Automático\" cada componente se enciende solo en cuanto su sensor sale del verde y se "
                    "apaga al volver a lo normal. Los LEDs solo avisan; los aparatos corrigen el problema: tras "
                    f"{LECTURAS_PARA_ESTABILIZAR} lecturas encendidos, su sensor vuelve poco a poco a valores "
                    "normales.", size=12, color=COLOR_SUAVE),
            ft.Text("Avisos (LEDs)", weight=ft.FontWeight.BOLD),
        ]
        for componente in LEDS:
            componentes.append(self.fila_componente(componente, modos[componente], estado[componente]))
        componentes.append(ft.Divider(height=1))
        componentes.append(ft.Text("Aparatos", weight=ft.FontWeight.BOLD))
        for componente in APARATOS:
            componentes.append(self.fila_componente(componente, modos[componente], estado[componente]))

        simulador = [
            ft.Text("Tus sensores son simulados. Elige hacia qué valores van las próximas lecturas:", size=12),
            ft.SegmentedButton(
                segments=[
                    ft.Segment(value="normal", label=ft.Text("Situación normal"), icon=ft.Icon(ft.Icons.CHECK_CIRCLE)),
                    ft.Segment(value="alerta", label=ft.Text("Forzar alerta"), icon=ft.Icon(ft.Icons.WARNING)),
                ],
                selected=[self.sensores.escenario(self.codigo)],
                on_change=self.simular,
            ),
            ft.Text("Los valores cambian poco a poco con cada lectura (cada 5 minutos o al pulsar el botón).",
                    size=11, color=COLOR_SUAVE),
        ]
        botones = [
            ft.FilledButton(
                "Leer sensores ahora",
                icon=ft.Icons.REFRESH,
                tooltip="Toma una lectura nueva de los sensores sin esperar a la automática (cada 5 minutos)",
                on_click=self.app.medir_y_recargar,
            )
        ]
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                cabecera(self.app, f"Dispositivos de {local.nombre}", botones),
                estado_bar(self.app, self.codigo),
                # Dos columnas independientes: los componentes a la izquierda; a la derecha
                # el simulador y lo que miden ahora los sensores (para ver el efecto de cada botón).
                dos_columnas(
                    [seccion("Componentes electrónicos", componentes, ft.Icons.SETTINGS_REMOTE)],
                    [
                        seccion("Simulador de sensores", simulador, ft.Icons.SCIENCE),
                        seccion("Sensores ahora", [valores_actuales(self.app, self.codigo)], ft.Icons.SENSORS),
                    ],
                    # Los componentes (con sus botones) necesitan más sitio: 7 partes de 12.
                    ancho_izquierda=7,
                ),
                # El historial es una tabla ancha: debajo, a todo el ancho.
                self.seccion_historial(),
            ],
        )
