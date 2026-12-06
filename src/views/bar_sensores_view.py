"""VISTA: detalle de UN bar: sus sensores, LEDs, ventilador, historial y log de incidencias.

Solo la ven la Autoridad y el Propietario de ese bar (lo comprueba App.ir_a_bar).
La Autoridad tiene además el botón de cerrar o reabrir el bar. La Autoridad
NO puede cambiar nada del bar (ni sus datos ni sus sensores): el simulador de
sensores es solo del propietario, en su menú "Dispositivos".
"""
# Flet es la librería que dibuja la interfaz gráfica.
import flet as ft

# Botón "Leer sensores ahora" (es el mismo que el del panel).
from src.views.panel_sensores_view import boton_leer

# Piezas que se repiten en varias pantallas.
from src.views.piezas_sensores import (
    cabecera,
    estado_bar,
    fila_leds,
    pedir_cierre,
    pedir_reapertura,
    pruebas_cierre,
    seccion,
    selector_periodo,
    tabla_incidencias,
    tarjetas_sensores,
)


class BarSensoresView:
    def __init__(self, app, local):
        self.app = app
        # El bar que estamos viendo.
        self.local = local
        self.codigo = local.codigo
        self.sensores = app.sensor_controller
        self.vigilancia = app.vigilancia_controller

    def boton_policia(self):
        """(Autoridad) Botón para cerrar o reabrir este bar."""
        if self.vigilancia.cierre_activo(self.codigo):
            return ft.OutlinedButton(
                "Reabrir local",
                icon=ft.Icons.LOCK_OPEN,
                on_click=lambda evento: pedir_reapertura(self.app, self.codigo),
            )
        return ft.FilledButton(
            "Cerrar temporalmente", icon=ft.Icons.LOCK, on_click=lambda evento: pedir_cierre(self.app, self.local)
        )

    def construir(self):
        es_autoridad = self.app.usuario.rol == "Autoridad"
        botones = [
            ft.OutlinedButton("Volver", icon=ft.Icons.ARROW_BACK, on_click=self.app.ir_a_principal),
            boton_leer(self.app),
            selector_periodo(self.app),
        ]
        if es_autoridad:
            botones.append(self.boton_policia())

        incidencias = tabla_incidencias(self.app, self.vigilancia.incidencias_de(self.codigo))
        controles = [
            cabecera(self.app, self.local.nombre, botones),
            ft.Text(f"{self.codigo} · {self.local.tipo} · {self.local.direccion}"),
            estado_bar(self.app, self.codigo),
            seccion("Avisos (LEDs) y aparatos encendidos", [fila_leds(self.app, self.codigo, 26)], ft.Icons.LIGHTBULB),
        ]
        cierre = self.vigilancia.cierre_activo(self.codigo)
        if cierre:
            controles.append(
                seccion(
                    f"Cierre activo · {cierre['categoria']}",
                    [ft.Text(f"{cierre['fecha']} · {cierre['policia']}: {cierre['motivo']}")]
                    + pruebas_cierre(self.app, cierre),
                    ft.Icons.LOCK,
                )
            )
        controles = controles + [
            # Las 5 tarjetas de los sensores, con su gráfico y su tabla.
            tarjetas_sensores(self.app, self.codigo, con_tabla=True),
            seccion("Log de incidencias", [incidencias], ft.Icons.HISTORY),
        ]
        return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, controls=controles)
