"""VISTA: COMUNIDAD, la parte de "red social" del barrio (menú "Comunidad").

    Foro      -> muro general del barrio o el foro de un bar concreto.
                 Se puede escribir un MENSAJE o crear un PLAN (título, día, hora,
                 lugar y plazas). Los vecinos se APUNTAN a los planes de otros
                 vecinos o de los bares. Filtro: todo / solo planes / solo mensajes.
    Mensajes  -> (solo vecinos) chat privado con otro vecino.
    Reservas  -> el vecino reserva mesa y ve las suyas; el propietario
                 confirma o rechaza las de su bar.
Al pulsar la foto o el nombre de alguien se abre su perfil (ver perfil_view.py).
"""
import flet as ft

from src.controllers.sensor_controller import fecha_actual
from src.views.perfil_view import ficha_usuario
from src.views.piezas_sensores import (
    COLOR_SUAVE,
    aviso,
    avatar,
    cabecera,
    campo_fecha,
    campo_hora,
    confirmar,
    desplegable,
    opciones_locales,
    seccion,
)

# Colores de cada estado de una reserva.
COLOR_RESERVA = {
    "Pendiente": ft.Colors.AMBER,
    "Confirmada": ft.Colors.GREEN,
    "Rechazada": ft.Colors.RED,
    "Cancelada": ft.Colors.GREY,
}

# Filtros del foro: clave -> texto del botón.
FILTROS_FORO = {"": "Todo", "planes": "Planes", "mensajes": "Mensajes"}


def fecha_bonita(texto):
    """"2026-11-27 21:30" -> "27/11 21:30"."""
    return f"{texto[8:10]}/{texto[5:7]} {texto[11:16]}"


def dato(icono, texto):
    """Un dato pequeño con su icono. Ejemplo: 📅 27/11 21:30."""
    return ft.Row(
        tight=True,
        spacing=4,
        controls=[ft.Icon(icono, size=18, color=ft.Colors.PRIMARY), ft.Text(texto, size=14)],
    )


class ComunidadView:
    def __init__(self, app, codigo="", vecino=""):
        self.app = app
        self.usuario = app.usuario
        self.comunidad = app.comunidad_controller
        # Foro que se está viendo ("" = muro general) y vecino con el que se habla ("" = ninguno).
        self.foro_de = codigo
        self.hablando_con = vecino

    def hacer(self, accion, mensaje_error, texto_bien=""):
        """Ejecuta una acción del controlador: si va bien recarga (y avisa); si no, enseña el error."""
        error = accion()
        if error:
            mensaje_error.value = error
            self.app.page.update()
        else:
            self.app.recargar()
            if texto_bien:
                aviso(self.app, texto_bien)

    def hacer_y_avisar(self, accion, texto_bien):
        """Como hacer(), pero el error sale en un aviso abajo (para los botones de las tarjetas)."""
        error = accion()
        self.app.recargar()
        aviso(self.app, error or texto_bien)

    # ------------------------------------------------------------------
    # FORO: escribir
    # ------------------------------------------------------------------
    def cambiar_foro(self, evento):
        self.foro_de = evento.control.value or ""
        self.app.recargar()

    def cambiar_filtro(self, evento):
        # El filtro se guarda en la aplicación para que no se pierda al recargar.
        self.app.filtro_foro = evento.control.selected[0]
        self.app.recargar()

    def cambiar_modo(self, evento):
        """Mensaje o Plan: enseña u oculta los datos del plan."""
        es_plan = evento.control.selected[0] == "plan"
        self.datos_plan.visible = es_plan
        self.boton_publicar.content = "Crear plan" if es_plan else "Publicar mensaje"
        self.texto.label = "Explica el plan (qué, con quién...)" if es_plan else "Escribe algo para tus vecinos"
        self.app.page.update()

    def publicar(self, evento):
        if self.datos_plan.visible:
            accion = lambda: self.comunidad.crear_plan(
                self.usuario, self.foro_de, self.titulo.value or "", self.texto.value or "",
                self.dia.value or "", self.hora.value or "", self.lugar.value or "", self.plazas.value or "",
            )
            self.hacer(accion, self.error, "Plan creado. Tus vecinos ya pueden apuntarse.")
        else:
            accion = lambda: self.comunidad.publicar(self.usuario, self.foro_de, self.texto.value or "")
            self.hacer(accion, self.error, "Mensaje publicado.")

    def caja_publicar(self):
        """Recuadro para escribir un mensaje o crear un plan."""
        self.texto = ft.TextField(label="Escribe algo para tus vecinos", multiline=True, min_lines=3, max_lines=6,
                                  text_size=15, expand=True)
        self.titulo = ft.TextField(label="Título del plan (ej. Partido del Madrid)", dense=True, width=320)
        self.dia, fila_dia = campo_fecha(self.app, "Día")
        self.hora, fila_hora = campo_hora(self.app, "Hora")
        self.lugar = ft.TextField(label="Lugar (opcional)", dense=True, width=240)
        self.plazas = ft.TextField(label="Plazas (vacío = sin límite)", dense=True, width=200,
                                   keyboard_type=ft.KeyboardType.NUMBER)
        self.datos_plan = ft.Column(
            visible=False,
            controls=[self.titulo, ft.Row(wrap=True, controls=[fila_dia, fila_hora, self.lugar, self.plazas])],
        )
        self.error = ft.Text(color=ft.Colors.ERROR, size=13)
        self.boton_publicar = ft.FilledButton("Publicar mensaje", icon=ft.Icons.SEND, on_click=self.publicar)
        return ft.Container(
            padding=12,
            border_radius=12,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
            content=ft.Column(
                spacing=8,
                controls=[
                    ft.SegmentedButton(
                        segments=[
                            ft.Segment(value="mensaje", label=ft.Text("Mensaje"), icon=ft.Icon(ft.Icons.CHAT)),
                            ft.Segment(value="plan", label=ft.Text("Plan"), icon=ft.Icon(ft.Icons.EVENT)),
                        ],
                        selected=["mensaje"],
                        on_change=self.cambiar_modo,
                    ),
                    self.datos_plan,
                    # Dentro de una fila con expand=True, la caja ocupa todo el ancho.
                    ft.Row(controls=[self.texto]),
                    self.error,
                    self.boton_publicar,
                ],
            ),
        )

    # ------------------------------------------------------------------
    # FORO: tarjetas de mensajes y planes
    # ------------------------------------------------------------------
    def autor(self, mensaje):
        """Foto, nombre y fecha de quien escribió. Al pulsarlo se abre su perfil."""
        etiquetas = [ft.Text(mensaje["nombre"], weight=ft.FontWeight.BOLD, size=15)]
        if mensaje["rol"] == "Propietario":
            etiquetas.append(
                ft.Container(
                    bgcolor=ft.Colors.TERTIARY_CONTAINER,
                    border_radius=10,
                    padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                    content=ft.Text("Bar", size=11, color=ft.Colors.ON_TERTIARY_CONTAINER),
                )
            )
        return ft.Container(
            expand=True,
            tooltip="Ver su perfil",
            on_click=lambda evento: ficha_usuario(self.app, mensaje["usuario"]),
            content=ft.Row(
                controls=[
                    avatar(mensaje["foto"], mensaje["nombre"], 22),
                    ft.Column(
                        spacing=0,
                        controls=[
                            ft.Row(wrap=True, spacing=6, controls=etiquetas),
                            ft.Text(fecha_bonita(mensaje["fecha"]), size=12, color=COLOR_SUAVE),
                        ],
                    ),
                ]
            ),
        )

    def boton_borrar(self, mensaje):
        """Papelera para borrar mi mensaje (pregunta antes)."""
        return ft.IconButton(
            ft.Icons.DELETE_OUTLINE,
            tooltip="Borrar mi mensaje",
            on_click=lambda evento: confirmar(
                self.app, "Borrar mensaje", "¿Seguro que quieres borrarlo? Si es un plan, se borran también "
                "los apuntados.", "Borrar", lambda: self.comunidad.borrar_del_foro(self.usuario, mensaje["id"]),
            ),
        )

    def parte_plan(self, mensaje):
        """Lo que solo tienen los planes: título, día, lugar, plazas, la explicación, quién va y el botón."""
        apuntados = self.comunidad.apuntados_a(mensaje["id"])
        if mensaje["plazas"]:
            libres = mensaje["plazas"] - len(apuntados)
            plazas = f"{len(apuntados)} apuntados · quedan {max(0, libres)} de {mensaje['plazas']} plazas"
        else:
            libres = None
            plazas = f"{len(apuntados)} apuntados · sin límite de plazas"
        etiqueta = "PLAN DEL BAR" if mensaje["rol"] == "Propietario" else "PLAN"
        controles = [
            ft.Row(
                wrap=True,
                controls=[
                    ft.Container(
                        bgcolor=ft.Colors.PRIMARY,
                        border_radius=10,
                        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                        content=ft.Text(etiqueta, size=11, color=ft.Colors.ON_PRIMARY, weight=ft.FontWeight.BOLD),
                    ),
                    ft.Text(mensaje["titulo"] or "Quedada", size=19, weight=ft.FontWeight.BOLD),
                ],
            ),
            ft.Row(
                wrap=True,
                spacing=16,
                controls=[
                    dato(ft.Icons.EVENT, fecha_bonita(mensaje["quedada"])),
                    dato(ft.Icons.PLACE, mensaje["lugar"] or "Por decidir"),
                    dato(ft.Icons.GROUPS, plazas),
                ],
            ),
            ft.Text(mensaje["texto"], size=15, selectable=True),
        ]
        # Quién va: sus fotos y nombres.
        if apuntados:
            personas = []
            for apuntado in apuntados:
                personas.append(
                    ft.Container(
                        tooltip=f"Ver el perfil de {apuntado['nombre']}",
                        on_click=lambda evento, email=apuntado["usuario"]: ficha_usuario(self.app, email),
                        content=ft.Row(tight=True, spacing=4,
                                       controls=[avatar(apuntado["foto"], apuntado["nombre"], 12),
                                                 ft.Text(apuntado["nombre"], size=12)]),
                    )
                )
            controles.append(ft.Row(wrap=True, spacing=10, controls=[ft.Text("Van:", size=12)] + personas))
        # Botón para apuntarse (solo vecinos que no lo han creado y si el plan no ha pasado).
        if self.usuario.rol == "Vecino" and mensaje["usuario"] != self.usuario.email:
            if mensaje["quedada"] < fecha_actual():
                controles.append(ft.Text("Este plan ya ha pasado.", color=COLOR_SUAVE))
            elif self.comunidad.esta_apuntado(self.usuario, mensaje["id"]):
                controles.append(
                    ft.OutlinedButton(
                        "Ya no voy",
                        icon=ft.Icons.EVENT_BUSY,
                        on_click=lambda evento: self.hacer_y_avisar(
                            lambda: self.comunidad.desapuntarse(self.usuario, mensaje["id"]),
                            "Ya no estás apuntado.",
                        ),
                    )
                )
            elif libres is not None and libres <= 0:
                controles.append(ft.FilledButton("Completo", icon=ft.Icons.BLOCK, disabled=True))
            else:
                controles.append(
                    ft.FilledButton(
                        "Apuntarme",
                        icon=ft.Icons.EVENT_AVAILABLE,
                        on_click=lambda evento: self.hacer_y_avisar(
                            lambda: self.comunidad.apuntarse(self.usuario, mensaje["id"]),
                            "¡Apuntado! El organizador ha recibido un aviso.",
                        ),
                    )
                )
        return controles

    def tarjeta(self, mensaje):
        """Un mensaje o plan del foro, en grande."""
        cabeza = [self.autor(mensaje)]
        if mensaje["usuario"] == self.usuario.email:
            cabeza.append(self.boton_borrar(mensaje))
        controles = [ft.Row(vertical_alignment=ft.CrossAxisAlignment.START, controls=cabeza)]
        if mensaje["quedada"]:
            # Un plan: título, datos, explicación, quién va y el botón de apuntarse.
            controles = controles + self.parte_plan(mensaje)
        else:
            # Un mensaje normal: solo el texto, en grande.
            controles.append(ft.Text(mensaje["texto"], size=15, selectable=True))
        return ft.Card(
            margin=ft.Margin.symmetric(vertical=4),
            content=ft.Container(padding=16, content=ft.Column(spacing=10, controls=controles)),
        )

    def seccion_foro(self):
        foros = opciones_locales(self.app, "Muro general del barrio")
        elegido = desplegable("Foro", foros, self.foro_de, self.cambiar_foro, 300)
        filtros = []
        for clave in FILTROS_FORO:
            filtros.append(ft.Segment(value=clave, label=ft.Text(FILTROS_FORO[clave])))
        filtro = ft.SegmentedButton(
            segments=filtros, selected=[self.app.filtro_foro], on_change=self.cambiar_filtro
        )
        tarjetas = []
        for mensaje in self.comunidad.mensajes_foro(self.foro_de, self.app.filtro_foro):
            tarjetas.append(self.tarjeta(mensaje))
        if not tarjetas:
            tarjetas.append(ft.Text("Todavía no hay nada aquí. ¡Propón el primer plan!", color=COLOR_SUAVE, size=15))
        return seccion(
            "Foro y planes del barrio",
            [
                ft.Row(wrap=True, controls=[elegido, filtro]),
                self.caja_publicar(),
            ]
            + tarjetas,
            ft.Icons.FORUM,
            {"xs": 12, "lg": 7},
        )

    # ------------------------------------------------------------------
    # MENSAJES PRIVADOS (solo vecinos)
    # ------------------------------------------------------------------
    def abrir_chat(self, email):
        self.hablando_con = email
        self.app.recargar()

    def burbuja(self, mensaje):
        """Un mensaje del chat: los míos a la derecha, de otro color y con "Enviado" o "Leído"."""
        mio = mensaje["de"] == self.usuario.email
        pie = fecha_bonita(mensaje["fecha"])
        if mio:
            pie = f"{pie} · {'Leído ✓✓' if mensaje['leido'] else 'Enviado ✓'}"
        return ft.Row(
            alignment=ft.MainAxisAlignment.END if mio else ft.MainAxisAlignment.START,
            controls=[
                ft.Container(
                    bgcolor=ft.Colors.PRIMARY_CONTAINER if mio else ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    border_radius=12,
                    padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                    content=ft.Column(
                        spacing=2,
                        tight=True,
                        controls=[
                            ft.Text(mensaje["texto"], size=14, width=min(320, max(80, len(mensaje["texto"]) * 8))),
                            ft.Text(pie, size=11, color=COLOR_SUAVE),
                        ],
                    ),
                )
            ],
        )

    def seccion_mensajes(self):
        vecinos = self.comunidad.vecinos(self.usuario)
        sin_leer = self.comunidad.sin_leer(self.usuario)
        lista = []
        for vecino in vecinos:
            nuevos = sin_leer.get(vecino.email, 0)
            lista.append(
                ft.ListTile(
                    dense=True,
                    selected=vecino.email == self.hablando_con,
                    leading=avatar(vecino.foto, vecino.nombre, 16),
                    title=ft.Text(vecino.nombre, weight=ft.FontWeight.BOLD if nuevos else None),
                    subtitle=ft.Text(f"{vecino.calle}{f' · {nuevos} nuevos' if nuevos else ''}", size=11),
                    on_click=lambda evento, email=vecino.email: self.abrir_chat(email),
                )
            )
        if not lista:
            lista.append(ft.Text("Todavía no hay más vecinos registrados.", color=COLOR_SUAVE))

        chat = []
        if self.hablando_con:
            otro = next((vecino for vecino in vecinos if vecino.email == self.hablando_con), None)
            if otro is not None:
                for mensaje in self.comunidad.conversacion(self.usuario, otro.email):
                    chat.append(self.burbuja(mensaje))
                if not chat:
                    chat.append(ft.Text(f"Saluda a {otro.nombre}.", color=COLOR_SUAVE))
                caja = ft.TextField(label=f"Mensaje para {otro.nombre}", expand=True, dense=True)
                error = ft.Text(color=ft.Colors.ERROR, size=12)

                def enviar(evento):
                    self.hacer(lambda: self.comunidad.enviar(self.usuario, otro.email, caja.value or ""), error)

                caja.on_submit = enviar
                chat = [
                    ft.Row(
                        controls=[
                            ft.Text(f"Conversación con {otro.nombre}", weight=ft.FontWeight.BOLD, expand=True),
                            ft.TextButton("Ver perfil", icon=ft.Icons.PERSON,
                                          on_click=lambda evento: ficha_usuario(self.app, otro.email)),
                        ]
                    ),
                    ft.Container(
                        height=280,
                        content=ft.Column(scroll=ft.ScrollMode.AUTO, auto_scroll=True, controls=chat),
                    ),
                    ft.Row(controls=[caja, ft.IconButton(ft.Icons.SEND, tooltip="Enviar", on_click=enviar)]),
                    error,
                ]
        if not chat:
            chat.append(ft.Text("Elige un vecino para escribirle.", color=COLOR_SUAVE))
        return seccion(
            "Mensajes entre vecinos",
            [
                ft.ResponsiveRow(
                    controls=[
                        ft.Column(col={"xs": 12, "md": 5}, spacing=0, controls=lista),
                        ft.Column(col={"xs": 12, "md": 7}, controls=chat),
                    ]
                )
            ],
            ft.Icons.CHAT,
        )

    # ------------------------------------------------------------------
    # RESERVAS
    # ------------------------------------------------------------------
    def fila_reserva(self, reserva):
        estado = reserva["estado"]
        texto = (f"{reserva['dia'][8:10]}/{reserva['dia'][5:7]}/{reserva['dia'][:4]} a las {reserva['hora']} · "
                 f"{reserva['personas']} personas")
        if self.usuario.rol == "Propietario":
            texto = f"{reserva['nombre']} · {texto}"
        else:
            texto = f"{self.app.local_controller.nombre_de(reserva['local'])} · {texto}"
        controles = [
            ft.Icon(ft.Icons.CIRCLE, size=12, color=COLOR_RESERVA[estado]),
            ft.Text(f"{texto} · {estado}", size=13),
        ]
        acciones = []
        if self.usuario.rol == "Propietario" and estado == "Pendiente":
            acciones = [("Confirmar", "Confirmada"), ("Rechazar", "Rechazada")]
        if self.usuario.rol == "Vecino" and estado in ("Pendiente", "Confirmada"):
            acciones = [("Cancelar", "Cancelada")]
        for texto_boton, nuevo in acciones:
            controles.append(
                ft.TextButton(
                    texto_boton,
                    on_click=lambda evento, id_reserva=reserva["id"], nuevo=nuevo, texto_boton=texto_boton: confirmar(
                        self.app, f"{texto_boton} reserva", f"¿Seguro que quieres {texto_boton.lower()} esta reserva?",
                        texto_boton, lambda: self.comunidad.cambiar_reserva(self.usuario, id_reserva, nuevo),
                    ),
                )
            )
        return ft.Row(wrap=True, controls=controles)

    def seccion_reservas(self):
        controles = []
        if self.usuario.rol == "Vecino":
            bar = desplegable("Bar", opciones_locales(self.app), self.foro_de or None, ancho=260)
            dia, fila_dia = campo_fecha(self.app, "Día")
            hora, fila_hora = campo_hora(self.app, "Hora")
            personas = ft.TextField(label="Personas", width=100, dense=True, keyboard_type=ft.KeyboardType.NUMBER)
            error = ft.Text(color=ft.Colors.ERROR, size=12)
            reservar = ft.FilledButton(
                "Reservar",
                icon=ft.Icons.EVENT_AVAILABLE,
                on_click=lambda evento: self.hacer(
                    lambda: self.comunidad.reservar(
                        self.usuario, bar.value, dia.value or "", hora.value or "", personas.value or ""
                    ),
                    error,
                    "Reserva enviada. El bar te la confirmará.",
                ),
            )
            controles = [ft.Row(wrap=True, controls=[bar, fila_dia, fila_hora, personas, reservar]), error]
            titulo = "Mis reservas"
        else:
            titulo = "Reservas de mi bar"
        reservas = self.comunidad.reservas_de(self.usuario)
        for reserva in reservas:
            controles.append(self.fila_reserva(reserva))
        if not reservas:
            controles.append(ft.Text("No hay reservas.", color=COLOR_SUAVE))
        return seccion(titulo, controles, ft.Icons.EVENT_SEAT)

    def construir(self):
        # A la derecha (debajo en el móvil): mensajes privados (solo vecinos) y reservas.
        lado = []
        if self.usuario.rol == "Vecino":
            lado.append(self.seccion_mensajes())
        lado.append(self.seccion_reservas())
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                cabecera(self.app, "Comunidad del barrio", []),
                ft.ResponsiveRow(
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[self.seccion_foro(), ft.Column(col={"xs": 12, "lg": 5}, controls=lado)],
                ),
            ],
        )
