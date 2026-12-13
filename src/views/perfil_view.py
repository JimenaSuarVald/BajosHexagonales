"""VISTA: PERFIL del usuario (menú "Perfil").

    - Foto de perfil: se ve en la cabecera, en el foro y en los mensajes.
    - Sobre mí: una descripción que ven los demás al abrir tu perfil.
    - Amistades: solicitudes que te han llegado (aceptar o rechazar) y tus amigos.
    - Historial de interacciones: lo que has hecho (mensajes, planes, reservas...).
    - Aspecto: modo oscuro y paleta de colores preferida (se guarda en su cuenta).
    - Vecinos: su calle.

Además, ficha_usuario(app, email) abre el perfil de OTRA persona (desde el foro o
los mensajes), con el botón para pedirle amistad.
"""
import flet as ft

from src.controllers.comunidad_controller import AMIGOS, ENVIADA, RECIBIDA, ROLES_COMUNIDAD
from src.controllers.user_controller import PALETAS
from src.views.piezas_sensores import (
    COLOR_PALETA,
    COLOR_SUAVE,
    aviso,
    avatar,
    ancho_ventana,
    cabecera,
    dos_columnas,
    elegir_imagen,
    seccion,
    tabla,
)


# ----------------------------------------------------------------------
# PERFIL DE OTRA PERSONA (ventanita)
# ----------------------------------------------------------------------
def boton_amistad(app, otro_email, al_terminar):
    """Botón según la relación con esa persona: pedir amistad, aceptar, quitar...

    al_terminar() se llama después de pulsar (para cerrar la ventanita o recargar).
    """
    comunidad = app.comunidad_controller
    usuario = app.usuario
    if usuario.rol not in ROLES_COMUNIDAD:
        return None

    def hacer(accion, texto_bien):
        error = accion()
        al_terminar()
        aviso(app, error or texto_bien)

    relacion = comunidad.relacion(usuario, otro_email)
    if relacion == AMIGOS:
        return ft.OutlinedButton(
            "Sois amigos · Quitar", icon=ft.Icons.PERSON_REMOVE,
            on_click=lambda evento: hacer(lambda: comunidad.quitar_amistad(usuario, otro_email), "Amistad quitada."),
        )
    if relacion == ENVIADA:
        return ft.OutlinedButton(
            "Solicitud enviada · Retirar", icon=ft.Icons.HOURGLASS_TOP,
            on_click=lambda evento: hacer(lambda: comunidad.quitar_amistad(usuario, otro_email), "Solicitud retirada."),
        )
    if relacion == RECIBIDA:
        return ft.FilledButton(
            "Aceptar su solicitud", icon=ft.Icons.PERSON_ADD,
            on_click=lambda evento: hacer(
                lambda: comunidad.responder_amistad(usuario, otro_email, True), "¡Ahora sois amigos!"
            ),
        )
    return ft.FilledButton(
        "Pedir amistad", icon=ft.Icons.PERSON_ADD,
        on_click=lambda evento: hacer(lambda: comunidad.pedir_amistad(usuario, otro_email), "Solicitud enviada."),
    )


def ficha_usuario(app, email):
    """Abre una ventanita con el perfil de otra persona: foto, rol, descripción y amistad."""
    otro = app.comunidad_controller.perfil_de(email)
    if otro is None:
        return
    # Si es uno mismo, se va a su propio perfil.
    if otro.email == app.usuario.email:
        app.ir_a_perfil()
        return
    datos = otro.rol
    if otro.rol == "Vecino" and otro.calle:
        datos = f"{datos} · {otro.calle}"
    if otro.rol == "Propietario" and otro.codigo_negocio:
        datos = f"{datos} · {app.local_controller.nombre_de(otro.codigo_negocio)}"
    controles = [
        ft.Row(
            controls=[
                avatar(otro.foto, otro.nombre, 32),
                ft.Column(spacing=0, controls=[ft.Text(otro.nombre, size=18, weight=ft.FontWeight.BOLD),
                                               ft.Text(datos, size=13, color=COLOR_SUAVE)]),
            ]
        ),
        ft.Text(otro.descripcion or "Todavía no ha escrito nada sobre sí mismo.", size=14,
                italic=not otro.descripcion),
    ]

    def cerrar():
        app.page.pop_dialog()
        app.recargar()

    acciones = [ft.TextButton("Cerrar", on_click=lambda evento: app.page.pop_dialog())]
    boton = boton_amistad(app, otro.email, cerrar)
    if boton is not None:
        acciones.insert(0, boton)
    app.page.show_dialog(
        ft.AlertDialog(
            title=ft.Text("Perfil"),
            scrollable=True,
            content=ft.Column(tight=True, spacing=10, width=ancho_ventana(app),
                              controls=[ft.Divider(height=1)] + controles),
            actions=acciones,
        )
    )


# ----------------------------------------------------------------------
# MI PERFIL (pantalla)
# ----------------------------------------------------------------------
class PerfilView:
    def __init__(self, app):
        self.app = app
        self.usuario = app.usuario
        self.users = app.user_controller
        self.comunidad = app.comunidad_controller

    async def cambiar_foto(self, evento):
        datos = await elegir_imagen(self.app)
        if datos is None:
            return
        error = self.users.cambiar_foto(self.usuario, datos)
        if error:
            aviso(self.app, error)
        else:
            self.app.recargar()

    def quitar_foto(self, evento):
        self.users.cambiar_foto(self.usuario, None)
        self.app.recargar()

    def cambiar_aspecto(self, tema, paleta):
        """Guarda el tema y la paleta y vuelve a pintar la aplicación con ellos."""
        self.users.cambiar_aspecto(self.usuario, tema, paleta)
        self.app.aplicar_aspecto()
        self.app.recargar()

    def muestra_paleta(self, paleta):
        """Circulito de color para elegir una paleta (con borde si es la elegida)."""
        elegida = paleta == self.usuario.paleta
        return ft.Container(
            width=40,
            height=40,
            border_radius=20,
            bgcolor=COLOR_PALETA[paleta],
            border=ft.Border.all(3, ft.Colors.ON_SURFACE) if elegida else None,
            tooltip=paleta,
            content=ft.Icon(ft.Icons.CHECK, color=ft.Colors.WHITE) if elegida else None,
            on_click=lambda evento: self.cambiar_aspecto(self.usuario.tema, paleta),
        )

    def guardar_calle(self, evento):
        error = self.users.cambiar_calle(self.usuario, self.calle.value or "")
        if error:
            aviso(self.app, error)
        else:
            self.app.recargar()
            aviso(self.app, "Calle guardada.")

    def guardar_descripcion(self, evento):
        error = self.users.cambiar_descripcion(self.usuario, self.descripcion.value or "")
        if error:
            aviso(self.app, error)
        else:
            self.app.recargar()
            aviso(self.app, "Descripción guardada.")

    # ------------------------------------------------------------------
    # SECCIONES
    # ------------------------------------------------------------------
    def seccion_foto(self):
        return seccion(
            "Foto de perfil",
            [
                ft.Row(
                    controls=[
                        avatar(self.usuario.foto, self.usuario.nombre, 48),
                        ft.Column(
                            controls=[
                                ft.FilledButton("Cambiar foto", icon=ft.Icons.PHOTO_CAMERA, on_click=self.cambiar_foto),
                                ft.TextButton("Quitar foto", on_click=self.quitar_foto,
                                              disabled=not self.usuario.foto),
                            ]
                        ),
                    ]
                ),
                ft.Text("PNG, JPG, GIF o WEBP de hasta 3 MB. Tus vecinos la verán en el foro y en los mensajes.",
                        size=13, color=COLOR_SUAVE),
            ],
            ft.Icons.ACCOUNT_CIRCLE,
        )

    def seccion_sobre_mi(self):
        self.descripcion = ft.TextField(
            label="Cuéntales algo a tus vecinos (gustos, a qué te dedicas...)",
            value=self.usuario.descripcion,
            multiline=True,
            min_lines=3,
            max_lines=5,
            max_length=300,
        )
        return seccion(
            "Sobre mí",
            [self.descripcion, ft.FilledButton("Guardar descripción", icon=ft.Icons.SAVE,
                                               on_click=self.guardar_descripcion)],
            ft.Icons.BADGE,
        )

    def seccion_aspecto(self):
        oscuro = self.usuario.tema == "oscuro"
        return seccion(
            "Aspecto",
            [
                ft.Switch(
                    label="Modo oscuro",
                    value=oscuro,
                    on_change=lambda evento: self.cambiar_aspecto(
                        "oscuro" if evento.control.value else "claro", self.usuario.paleta
                    ),
                ),
                ft.Text("Paleta de colores", weight=ft.FontWeight.BOLD),
                ft.Row(wrap=True, controls=[self.muestra_paleta(paleta) for paleta in PALETAS]),
                ft.Text(f"Elegida: {self.usuario.paleta}", size=13, color=COLOR_SUAVE),
            ],
            ft.Icons.PALETTE,
        )

    def fila_persona(self, fila, botones):
        """Una persona (foto y nombre) con sus botones. Al pulsar la foto o el nombre se abre su perfil."""
        return ft.Row(
            wrap=True,
            controls=[
                ft.Container(
                    tooltip="Ver su perfil",
                    on_click=lambda evento: ficha_usuario(self.app, fila["otro"]),
                    content=ft.Row(tight=True, controls=[avatar(fila["foto"], fila["nombre"], 16),
                                                         ft.Text(fila["nombre"], weight=ft.FontWeight.BOLD)]),
                ),
                ft.Text(fila["rol"], size=13, color=COLOR_SUAVE),
            ]
            + botones,
        )

    def responder(self, email, aceptar):
        self.comunidad.responder_amistad(self.usuario, email, aceptar)
        self.app.recargar()
        aviso(self.app, "¡Ahora sois amigos!" if aceptar else "Solicitud rechazada.")

    def seccion_amistades(self):
        controles = []
        solicitudes = self.comunidad.solicitudes(self.usuario)
        if solicitudes:
            controles.append(ft.Text(f"Solicitudes recibidas ({len(solicitudes)})", weight=ft.FontWeight.BOLD))
        for fila in solicitudes:
            controles.append(
                self.fila_persona(
                    fila,
                    [
                        ft.FilledButton("Aceptar", on_click=lambda evento, email=fila["otro"]: self.responder(email, True)),
                        ft.TextButton("Rechazar", on_click=lambda evento, email=fila["otro"]: self.responder(email, False)),
                    ],
                )
            )
        amigos = self.comunidad.amigos(self.usuario)
        controles.append(ft.Text(f"Mis amigos ({len(amigos)})", weight=ft.FontWeight.BOLD))
        for fila in amigos:
            controles.append(self.fila_persona(fila, [ft.Text(f"desde {fila['fecha'][:10]}", size=13,
                                                              color=COLOR_SUAVE)]))
        if not amigos:
            controles.append(ft.Text("Todavía no tienes amigos. Pulsa la foto de alguien en el foro para ver su "
                                     "perfil y pedirle amistad.", size=13, color=COLOR_SUAVE))
        return seccion("Amistades", controles, ft.Icons.PEOPLE)

    def seccion_historial(self):
        filas = []
        for fecha, tipo, texto in self.comunidad.historial(self.usuario):
            filas.append([fecha, tipo, texto])
        if filas:
            contenido = tabla(["Fecha", "Tipo", "Qué has hecho"], filas)
        else:
            contenido = ft.Text("Todavía no has hecho nada en la aplicación.", color=COLOR_SUAVE)
        return seccion("Historial de interacciones", [contenido], ft.Icons.HISTORY)

    def construir(self):
        # Dos columnas independientes: a la izquierda quién eres, a la derecha tus ajustes.
        izquierda = [self.seccion_foto()]
        derecha = [self.seccion_sobre_mi(), self.seccion_aspecto()]
        if self.usuario.rol in ROLES_COMUNIDAD:
            izquierda.append(self.seccion_amistades())
        if self.usuario.rol == "Vecino":
            self.calle = ft.TextField(label="Mi calle (sin número)", value=self.usuario.calle, dense=True,
                                      expand=True)
            izquierda.append(
                seccion(
                    "Mi calle",
                    [ft.Row(controls=[self.calle, ft.FilledButton("Guardar", on_click=self.guardar_calle)])],
                    ft.Icons.HOME,
                )
            )
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[cabecera(self.app, "Mi perfil", []), dos_columnas(izquierda, derecha),
                      self.seccion_historial()],
        )
