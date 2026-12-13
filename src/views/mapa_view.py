"""VISTA: MAPA de la zona con un pin por cada bar. Lo ven todos los usuarios.

El mapa es un dibujo VECTORIAL (SVG) de la zona de los bajos de Argüelles, entre
la Calle de Gaztambide y la Calle de Andrés Mellado, guardado en
src/assets/mapa_arguelles.svg. Está hecho a mano a partir de una captura de la zona,
sin iconos ni nombres de negocios: solo manzanas, aceras, pasajes, pasos de peatones
y los nombres de las calles. Se ve nítido a cualquier tamaño y no necesita internet.

La posición de cada pin se guarda de 0 a 1 (0 = izquierda/arriba, 1 = derecha/abajo),
así no depende del tamaño con el que se dibuje el mapa.

La función plano() también la usa el formulario del local para que el
propietario ponga su pin pulsando sobre el mapa.
"""
# "os" sirve para construir la ruta del archivo de la imagen.
import os

import flet as ft

from src.views.piezas_sensores import (
    COLOR_FLET,
    COLOR_SUAVE,
    ancho_ventana,
    cabecera,
    estado_bar,
    seccion,
    valores_actuales,
)

# Mapa: se lee una sola vez, al arrancar (son los bytes del SVG; Flet los dibuja como imagen).
# os.path.dirname(__file__) es la carpeta de este archivo (src/views); ".." sube a src.
RUTA_MAPA = os.path.join(os.path.dirname(__file__), "..", "assets", "mapa_arguelles.svg")
with open(RUTA_MAPA, "rb") as archivo:
    IMAGEN_MAPA = archivo.read()

# Tamaño con el que se dibuja el mapa (el del SVG, igual que la captura original:
# así los pines guardados antes siguen en el mismo sitio).
ANCHO = 559
ALTO = 709


def fondo():
    """El mapa vectorial, del tamaño exacto del dibujo."""
    return ft.Image(src=IMAGEN_MAPA, width=ANCHO, height=ALTO, fit=ft.BoxFit.FILL)


def color_pin(app, local):
    """Color del pin de un bar: el de su semáforo, o negro si está cerrado."""
    if app.vigilancia_controller.cierre_activo(local.codigo):
        return ft.Colors.BLACK
    return COLOR_FLET[app.sensor_controller.color_bar(local.codigo)]


def marcador(app, local):
    """Pin de un bar, del color de su semáforo (negro si está cerrado). Al pulsarlo sale su ficha."""
    color = color_pin(app, local)
    return ft.Container(
        left=local.pin_x * ANCHO - 17,
        top=local.pin_y * ALTO - 34,
        tooltip=local.nombre,
        on_click=lambda evento: ficha(app, local),
        content=ft.Icon(ft.Icons.LOCATION_ON, color=color, size=34),
    )


def plano(app, locales, al_tocar=None, pin=None):
    """El mapa con los pines de esos locales.

    al_tocar(x, y): si se da, se llama al pulsar sobre el mapa (x e y de 0 a 1).
    pin: (x, y) de un pin nuevo que se está colocando (sale con otro icono).
    """
    capas = [fondo()]
    for local in locales:
        if local.pin_x is not None:
            capas.append(marcador(app, local))
    if pin is not None:
        capas.append(
            ft.Container(
                left=pin[0] * ANCHO - 18,
                top=pin[1] * ALTO - 36,
                content=ft.Icon(ft.Icons.ADD_LOCATION_ALT, color=ft.Colors.PRIMARY, size=36),
            )
        )
    contenido = ft.Stack(width=ANCHO, height=ALTO, controls=capas)
    if al_tocar is not None:
        contenido = ft.GestureDetector(
            content=contenido,
            mouse_cursor=ft.MouseCursor.PRECISE,
            on_tap_down=lambda evento: al_tocar(
                min(1, max(0, evento.local_position.x / ANCHO)), min(1, max(0, evento.local_position.y / ALTO))
            ),
        )
    # Scroll horizontal por si la ventana es más estrecha que el mapa (móvil).
    return ft.Row(
        scroll=ft.ScrollMode.AUTO,
        controls=[
            ft.Container(
                border_radius=12,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                content=contenido,
            )
        ],
    )


def ficha(app, local):
    """Ventanita con la foto, la dirección y el estado de un bar."""
    controles = []
    if local.imagen:
        controles.append(ft.Image(src=local.imagen, height=170, fit=ft.BoxFit.COVER, border_radius=8))
    controles = controles + [
        ft.Text(f"{local.tipo} · {local.direccion}"),
        ft.Text(f"Aforo máximo: {local.aforo} personas", size=13),
        estado_bar(app, local.codigo),
        valores_actuales(app, local.codigo),
    ]
    acciones = [ft.TextButton("Cerrar", on_click=lambda evento: app.page.pop_dialog())]

    def ir(destino):
        app.page.pop_dialog()
        destino()

    if app.usuario.rol in ("Vecino", "Propietario"):
        acciones.insert(
            0,
            ft.TextButton("Foro y reservas", icon=ft.Icons.FORUM,
                          on_click=lambda evento: ir(lambda: app.ir_a_comunidad(codigo=local.codigo))),
        )
    if app.local_controller.puede_ver_sensores(app.usuario, local):
        acciones.insert(
            0, ft.TextButton("Ver sensores", icon=ft.Icons.SENSORS, on_click=lambda evento: ir(lambda: app.ir_a_bar(local)))
        )
    app.page.show_dialog(
        ft.AlertDialog(
            # scrollable=True: mide lo justo y solo deja bajar si no cabe (ver ventana() en piezas_sensores).
            scrollable=True,
            title=ft.Text(local.nombre),
            content=ft.Column(tight=True, spacing=10, width=ancho_ventana(app),
                              controls=[ft.Divider(height=1)] + controles),
            actions=acciones,
        )
    )


# Con la ventana más ancha que esto, la lista de bares sale a la DERECHA del mapa
# (si no, debajo). Así no queda un hueco vacío al lado del mapa.
ANCHO_LISTA_AL_LADO = 1150


class MapaView:
    def __init__(self, app):
        self.app = app

    def fila_bar(self, local):
        """Un bar de la lista: su pin de color, nombre, estado y dirección. Al pulsar sale su ficha."""
        if local.pin_x is None:
            donde = f"{local.direccion} · aún sin ubicar en el mapa"
        else:
            donde = local.direccion
        return ft.Container(
            padding=10,
            border_radius=10,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            ink=True,
            tooltip="Ver su ficha",
            on_click=lambda evento: ficha(self.app, local),
            content=ft.Row(
                controls=[
                    ft.Icon(ft.Icons.LOCATION_ON, color=color_pin(self.app, local), size=30),
                    ft.Column(
                        spacing=2,
                        expand=True,
                        controls=[
                            ft.Text(local.nombre, size=15, weight=ft.FontWeight.BOLD),
                            estado_bar(self.app, local.codigo),
                            ft.Text(donde, size=13, color=COLOR_SUAVE),
                        ],
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, color=COLOR_SUAVE),
                ]
            ),
        )

    def lista_bares(self, locales):
        """Todos los bares, del más peligroso al menos, para encontrarlos sin buscar en el mapa."""
        filas = []
        for local in self.app.sensor_controller.ordenar_por_peligro(locales):
            filas.append(self.fila_bar(local))
        if not filas:
            filas.append(ft.Text("Todavía no hay locales registrados."))
        return seccion(f"Bares de la zona ({len(filas)})", filas, ft.Icons.LIST)

    def construir(self):
        locales = list(self.app.local_controller.listar())
        leyenda = ft.Row(
            wrap=True,
            controls=[
                ft.Icon(ft.Icons.LOCATION_ON, color=COLOR_FLET["verde"], size=18), ft.Text("Correcto", size=12),
                ft.Icon(ft.Icons.LOCATION_ON, color=COLOR_FLET["amarillo"], size=18), ft.Text("Precaución", size=12),
                ft.Icon(ft.Icons.LOCATION_ON, color=COLOR_FLET["rojo"], size=18), ft.Text("Peligro", size=12),
                ft.Icon(ft.Icons.LOCATION_ON, color=ft.Colors.BLACK, size=18), ft.Text("Cerrado", size=12),
            ],
        )
        controles = [
            ft.Text("Entre la Calle de Gaztambide y la Calle de Andrés Mellado. Pulsa un pin\n"
                    "(o un bar de la lista) para ver su foto, su estado y sus sensores.", size=13, color=COLOR_SUAVE),
            leyenda,
            plano(self.app, locales),
        ]
        mapa = seccion("Mapa de los bajos de Argüelles", controles, ft.Icons.MAP)
        lista = self.lista_bares(locales)
        if (self.app.page.width or 0) >= ANCHO_LISTA_AL_LADO:
            # Ventana ancha: el mapa (de ancho fijo) a la izquierda y la lista ocupando el resto.
            contenido = ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.START,
                # El mapa mide ANCHO; 40 más para los bordes de su tarjeta.
                controls=[ft.Container(width=ANCHO + 40, content=mapa), ft.Column(expand=True, controls=[lista])],
            )
        else:
            # Ventana estrecha (móvil): la lista debajo del mapa.
            contenido = ft.Column(controls=[mapa, lista])
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[cabecera(self.app, "Mapa de la zona", []), contenido],
        )
