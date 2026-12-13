"""VISTA: INICIO (la primera pantalla después de entrar).

    - "Ahora mismo": lo importante de hoy para cada rol (avisos sin leer,
      mensajes, solicitudes de amistad, bares en peligro...). Cada casilla
      lleva al apartado donde se atiende.
    - Una tarjeta por cada apartado del menú, con su DESCRIPCIÓN y un botón para entrar.
    - Propietario cuyo local aún NO ha aprobado la policía: en lugar de todo lo anterior,
      cómo va la VERIFICACIÓN de su local (pasos, motivo si lo han rechazado y sus medidas ahora).

Las descripciones (DESCRIPCIONES) también salen al pasar el ratón por el menú (app.py).
"""
import flet as ft

from src.views.piezas_sensores import COLOR_SUAVE, anchos_sin_huecos, cabecera, seccion, valores_actuales


# Qué hay en cada apartado (sale en la pantalla de Inicio y al pasar el ratón por el menú).
# Si cambia según el rol, hay un texto por rol; "todos" es el texto para los demás roles.
DESCRIPCIONES = {
    "inicio": {"todos": "Lo más importante de hoy y acceso rápido a todos los apartados."},
    "panel": {
        "Vecino": "Los sensores de los bares de tu calle en tiempo real y tus avisos.",
        "Propietario": "El estado de tu local, sus sensores, tus avisos y sus incidencias.",
        "Autoridad": "Alertas, emergencias, reclamaciones y bares cerrados de toda la zona.",
    },
    "mapa": {"todos": "Dónde está cada bar y en qué estado se encuentra ahora mismo."},
    "locales": {
        "Autoridad": "Todos los locales: mira sus datos y sus sensores o elimínalos.",
        "todos": "Todos los locales de la zona con sus sensores en tiempo real.",
    },
    "comunidad": {"todos": "Foro del barrio, planes a los que apuntarte, mensajes privados y reservas."},
    "demandas": {
        "Vecino": "Denuncia ante la policía a un bar (con foto) y sigue cómo van tus denuncias.",
        "Autoridad": "Verifica los locales nuevos y resuelve las demandas y emergencias de los vecinos.",
    },
    "dispositivos": {"todos": "LEDs y aparatos de tu bar, su historial de activaciones y el simulador."},
    "datos": {"todos": "Tablas con los datos e históricos para consultarlos y descargarlos en CSV."},
    "perfil": {"todos": "Tu foto, tu descripción, tus amistades, tu historial y el aspecto de la aplicación."},
}


def descripcion(clave, rol):
    """Texto que explica un apartado del menú para ese rol."""
    textos = DESCRIPCIONES[clave]
    if rol in textos:
        return textos[rol]
    return textos["todos"]


class InicioView:
    def __init__(self, app):
        self.app = app
        self.usuario = app.usuario

    def ir(self, clave):
        """Va al apartado del menú con esa clave (ejemplo: "mapa" -> app.ir_a_mapa())."""
        getattr(self.app, f"ir_a_{clave}")()

    # ------------------------------------------------------------------
    # AHORA MISMO
    # ------------------------------------------------------------------
    def casillas(self):
        """Lo importante de hoy: lista de (número, texto, icono, apartado al que lleva)."""
        app = self.app
        contadores = app.contadores()
        casillas = [(contadores["panel"], "avisos sin leer", ft.Icons.NOTIFICATIONS, "panel")]
        if self.usuario.rol in ("Vecino", "Propietario"):
            casillas.append((contadores["comunidad"], "mensajes sin leer", ft.Icons.CHAT, "comunidad"))
            casillas.append((contadores["perfil"], "solicitudes de amistad", ft.Icons.PERSON_ADD, "perfil"))
        if self.usuario.rol == "Autoridad":
            # El controlador cuenta los bares de cada color.
            en_rojo = app.sensor_controller.contar_colores(app.local_controller.listar())["rojo"]
            casillas.append((en_rojo, "bares en nivel peligroso", ft.Icons.WARNING, "panel"))
            pendientes = len(app.vigilancia_controller.demandas_de(self.usuario, estado="Pendiente"))
            casillas.append((pendientes, "demandas y emergencias pendientes", ft.Icons.GAVEL, "demandas"))
            casillas.append((len(app.local_controller.por_verificar()), "locales por verificar",
                             ft.Icons.FACT_CHECK, "demandas"))
            casillas.append((len(app.vigilancia_controller.reclamaciones_pendientes()), "reclamaciones pendientes",
                             ft.Icons.REPORT, "panel"))
        if self.usuario.rol == "Propietario":
            casillas.append((len(app.sensor_controller.aparatos_encendidos(self.usuario.codigo_negocio)),
                             "aparatos encendidos en tu bar", ft.Icons.SETTINGS_REMOTE, "dispositivos"))
        return casillas

    def seccion_ahora(self):
        casillas = self.casillas()
        # Todas las casillas en una fila en pantalla grande (3 casillas -> 4 partes cada una; 4 -> 3).
        ancho = 12 // len(casillas)
        tarjetas = []
        for numero, texto, icono, clave in casillas:
            # Si hay algo pendiente, la casilla sale de color para que se vea.
            importante = numero > 0
            tarjetas.append(
                ft.Container(
                    col={"xs": 6, "lg": ancho},
                    # Todas igual de altas y con sitio para 3 líneas de texto, así no se corta ninguno.
                    height=112,
                    padding=14,
                    border_radius=14,
                    bgcolor=ft.Colors.PRIMARY_CONTAINER if importante else ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    ink=True,
                    tooltip="Pulsa para ir",
                    on_click=lambda evento, clave=clave: self.ir(clave),
                    content=ft.Row(
                        controls=[
                            ft.Icon(icono, size=28, color=ft.Colors.PRIMARY),
                            ft.Column(
                                spacing=0,
                                expand=True,
                                controls=[
                                    ft.Text(str(numero), size=24, weight=ft.FontWeight.BOLD),
                                    ft.Text(texto, size=13, max_lines=3,
                                            overflow=ft.TextOverflow.ELLIPSIS, tooltip=texto),
                                ],
                            ),
                        ]
                    ),
                )
            )
        return ft.Column(
            controls=[
                ft.Text("Ahora mismo", size=18, weight=ft.FontWeight.BOLD),
                ft.ResponsiveRow(controls=tarjetas),
            ]
        )

    # ------------------------------------------------------------------
    # APARTADOS
    # ------------------------------------------------------------------
    def tarjeta_apartado(self, clave, texto, icono, col):
        """Tarjeta de un apartado: icono, nombre, descripción y botón "Entrar"."""
        return ft.Card(
            col=col,
            content=ft.Container(
                padding=16,
                ink=True,
                on_click=lambda evento: self.ir(clave),
                content=ft.Column(
                    spacing=8,
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Container(
                                    width=44,
                                    height=44,
                                    border_radius=12,
                                    bgcolor=ft.Colors.PRIMARY_CONTAINER,
                                    alignment=ft.Alignment.CENTER,
                                    content=ft.Icon(icono, color=ft.Colors.ON_PRIMARY_CONTAINER),
                                ),
                                ft.Text(texto, size=17, weight=ft.FontWeight.BOLD),
                            ]
                        ),
                        ft.Text(descripcion(clave, self.usuario.rol), size=14, color=COLOR_SUAVE),
                        ft.TextButton("Entrar", icon=ft.Icons.ARROW_FORWARD, on_click=lambda evento: self.ir(clave)),
                    ],
                ),
            ),
        )

    # ------------------------------------------------------------------
    # VERIFICACIÓN DEL LOCAL (propietario con el local sin aprobar)
    # ------------------------------------------------------------------
    def paso(self, numero, texto, hecho, actual):
        """Un paso del alta: número (o ✓ si ya está hecho), texto y si es el paso en el que está."""
        if hecho:
            circulo = ft.Icon(ft.Icons.CHECK, size=18, color=ft.Colors.ON_PRIMARY)
            fondo = ft.Colors.PRIMARY
        else:
            circulo = ft.Text(str(numero), weight=ft.FontWeight.BOLD)
            fondo = ft.Colors.TERTIARY_CONTAINER if actual else ft.Colors.SURFACE_CONTAINER_HIGHEST
        return ft.Row(
            controls=[
                ft.Container(width=32, height=32, border_radius=16, bgcolor=fondo,
                             alignment=ft.Alignment.CENTER, content=circulo),
                ft.Text(texto, size=14, weight=ft.FontWeight.BOLD if actual else None, expand=True),
            ]
        )

    def pantalla_verificacion(self, local):
        rechazado = local.verificacion == "Rechazado"
        if rechazado:
            color, fondo, icono = ft.Colors.ON_ERROR_CONTAINER, ft.Colors.ERROR_CONTAINER, ft.Icons.CANCEL
            titulo = "La policía ha rechazado tu local"
            texto = (f"{local.nota_verificacion}\nCorrige los datos de tu local y guárdalos: "
                     "la solicitud volverá a la policía.")
        else:
            color, fondo, icono = ft.Colors.ON_TERTIARY_CONTAINER, ft.Colors.TERTIARY_CONTAINER, ft.Icons.HOURGLASS_TOP
            titulo = "Tu local está pendiente de verificación"
            texto = ("La policía está revisando las medidas de tu local (ruido, aforo, aire, temperatura y "
                     "humedad). Te llegará un aviso cuando termine. Mientras tanto tu local no aparece "
                     "en la aplicación.")
        estado = ft.Container(
            padding=16,
            border_radius=16,
            bgcolor=fondo,
            content=ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=[
                    ft.Icon(icono, size=36, color=color),
                    ft.Column(spacing=4, expand=True, controls=[
                        ft.Text(titulo, size=18, weight=ft.FontWeight.BOLD, color=color),
                        ft.Text(texto, color=color),
                    ]),
                ],
            ),
        )
        completo = local.en_el_mapa()
        pasos = [
            self.paso(1, "Cuenta y datos del local registrados", True, False),
            self.paso(2, "Pin en el mapa e imagen del local", completo, not completo),
            self.paso(3, "Revisión de las medidas por la policía" + (" (rechazado)" if rechazado else ""),
                      False, completo),
            self.paso(4, "Local activo: aparece para vecinos y policía", False, False),
        ]
        boton = ft.FilledButton(
            "Corregir los datos de mi local" if rechazado else "Completar o revisar mi local",
            icon=ft.Icons.EDIT,
            on_click=lambda evento: self.app.ir_a_editar_local(local),
        )
        medidas = [
            valores_actuales(self.app, local.codigo, grande=True),
            ft.Text("La policía no puede aprobar tu local si alguna medida está en rojo.", size=13,
                    color=COLOR_SUAVE),
        ]
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=14,
            controls=[
                cabecera(self.app, f"Alta de {local.nombre}", []),
                estado,
                ft.ResponsiveRow(
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        seccion("Pasos del alta", pasos + [boton], ft.Icons.CHECKLIST, {"xs": 12, "lg": 5}),
                        seccion("Tus medidas ahora", medidas, ft.Icons.SENSORS, {"xs": 12, "lg": 7}),
                    ],
                ),
            ],
        )

    def construir(self):
        # Propietario con el local sin aprobar: solo ve cómo va la verificación.
        sin_verificar = self.app.local_controller.sin_verificar(self.usuario)
        if sin_verificar:
            return self.pantalla_verificacion(sin_verificar)
        # La propia pantalla de inicio no sale como tarjeta.
        apartados = []
        for clave, texto, icono, grupo in self.app.opciones_menu():
            if clave != "inicio":
                apartados.append((clave, texto, icono))
        # Ancho de cada tarjeta para que la última fila no deje huecos.
        anchos = anchos_sin_huecos(len(apartados))
        tarjetas = []
        for posicion, (clave, texto, icono) in enumerate(apartados):
            tarjetas.append(self.tarjeta_apartado(clave, texto, icono, anchos[posicion]))
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=14,
            controls=[
                cabecera(self.app, f"¡Hola, {self.usuario.nombre}!", []),
                self.seccion_ahora(),
                ft.Text("¿Qué quieres hacer?", size=18, weight=ft.FontWeight.BOLD),
                ft.ResponsiveRow(controls=tarjetas),
            ],
        )
