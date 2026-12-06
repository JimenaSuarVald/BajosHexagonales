"""VISTA: DEMANDAS (menú "Demandas").

    Vecino    -> presenta una demanda contra un bar de la lista (con foto y su DNI),
                 por ejemplo si cree que un sensor se está usando de forma ilegítima.
                 Al elegir el bar ve sus sensores EN TIEMPO REAL (no su historial)
                 y sus incidencias públicas, para comprobarlo antes.
                 Abajo ve sus demandas y emergencias y cómo van.
    Autoridad -> VERIFICA los locales nuevos: revisa sus medidas y los aprueba o los rechaza.
                 Revisa las demandas y emergencias, las marca y, si hace falta,
                 cierra el local con la categoría "Uso ilegítimo de los sensores".
"""
import flet as ft

from src.controllers.sensor_controller import NOMBRE_SENSOR, UNIDAD_SENSOR
from src.controllers.vigilancia_controller import CATEGORIAS_DEMANDA, ESTADOS_DEMANDA
from src.views.piezas_sensores import (
    COLOR_SUAVE,
    SIGNIFICADO,
    cabecera,
    confirmar,
    desplegable,
    elegir_imagen,
    icono_semaforo,
    opciones_locales,
    pedir_cierre,
    seccion,
    tabla,
    tabla_incidencias,
    valores_actuales,
    ventana_texto,
)


class DemandasView:
    def __init__(self, app):
        self.app = app
        self.usuario = app.usuario
        self.vigilancia = app.vigilancia_controller
        self.foto = None

    # ------------------------------------------------------------------
    # VECINO
    # ------------------------------------------------------------------
    def log_del_bar(self, evento=None):
        """Sensores en tiempo real del bar elegido (sin historial) y sus incidencias públicas."""
        codigo = self.bar.value
        if not codigo:
            self.log.controls = [ft.Text("Elige un bar para ver sus sensores ahora mismo.", color=COLOR_SUAVE)]
        else:
            incidencias = self.vigilancia.incidencias_visibles(self.usuario, codigo, 10)
            self.log.controls = [
                ft.Text(f"Sensores de {self.app.local_controller.nombre_de(codigo)} ahora mismo",
                        weight=ft.FontWeight.BOLD),
                valores_actuales(self.app, codigo, grande=True),
                ft.Text(self.app.texto_actualizacion(), size=11, color=COLOR_SUAVE),
                ft.Text("Incidencias del bar", weight=ft.FontWeight.BOLD),
                tabla_incidencias(self.app, incidencias),
            ]
        if evento:
            self.app.page.update()

    async def elegir_foto(self, evento):
        datos = await elegir_imagen(self.app)
        if datos:
            self.foto = datos
            self.vista_foto.controls = [ft.Image(src=datos, height=120, fit=ft.BoxFit.COVER, border_radius=8)]
            self.app.page.update()

    def enviar(self, evento):
        error = self.vigilancia.presentar_demanda(
            self.usuario, self.bar.value, self.categoria.value, self.descripcion.value or "",
            self.dni.value or "", self.foto,
        )
        if error:
            self.error.value = error
            self.app.page.update()
        else:
            self.app.recargar()

    def seccion_nueva(self):
        self.bar = desplegable("Bar", opciones_locales(self.app), None, self.log_del_bar, 300)
        opciones = {}
        for nombre in CATEGORIAS_DEMANDA:
            opciones[nombre] = nombre
        self.categoria = desplegable("Motivo", opciones, None, ancho=300)
        self.descripcion = ft.TextField(label="Qué has visto (día, hora, qué pasa...)", multiline=True,
                                        min_lines=2, max_lines=5)
        self.dni = ft.TextField(label="Tu DNI o NIE (identificación)", width=240, dense=True)
        self.vista_foto = ft.Column(controls=[ft.Text("Sin foto todavía.", size=12, color=COLOR_SUAVE)])
        self.error = ft.Text(color=ft.Colors.ERROR)
        self.log = ft.Column()
        self.log_del_bar()
        formulario = seccion(
            "Presentar una demanda",
            [
                ft.Text("La demanda llega a la policía con tu identificación. Úsala, por ejemplo, si crees "
                        "que un sensor está tapado, apagado o manipulado.", size=12, color=COLOR_SUAVE),
                self.bar,
                self.categoria,
                self.descripcion,
                self.dni,
                ft.OutlinedButton("Adjuntar foto (obligatoria)", icon=ft.Icons.PHOTO_CAMERA, on_click=self.elegir_foto),
                self.vista_foto,
                self.error,
                ft.FilledButton("Enviar a la policía", icon=ft.Icons.SEND, on_click=self.enviar),
            ],
            ft.Icons.REPORT,
            {"xs": 12, "lg": 5},
        )
        return ft.ResponsiveRow(
            controls=[formulario, seccion("Sensores en tiempo real", [self.log], ft.Icons.SENSORS, {"xs": 12, "lg": 7})]
        )

    def seccion_mias(self):
        filas = []
        for demanda in self.vigilancia.demandas_de(self.usuario):
            lugar = self.app.local_controller.nombre_de(demanda["local"]) if demanda["local"] else "En la calle"
            filas.append([demanda["fecha"], demanda["tipo"], lugar, demanda["categoria"], demanda["estado"],
                          demanda["respuesta"] or "-"])
        contenido = tabla(["Fecha", "Tipo", "Lugar", "Motivo", "Estado", "Respuesta de la policía"], filas)
        if not filas:
            contenido = ft.Text("Todavía no has presentado ninguna.", color=COLOR_SUAVE)
        return seccion("Mis demandas y emergencias", [contenido], ft.Icons.HISTORY)

    # ------------------------------------------------------------------
    # AUTORIDAD
    # ------------------------------------------------------------------
    def tarjeta_demanda(self, demanda):
        """Una demanda o emergencia con su foto y los botones para gestionarla."""
        local = self.app.local_controller.buscar(demanda["local"]) if demanda["local"] else None
        lugar = f"{local.nombre} ({local.codigo})" if local else "En la calle"
        es_emergencia = demanda["tipo"] == "Emergencia"
        identificacion = f"{demanda['nombre']} · {demanda['autor']}"
        if demanda["dni"]:
            identificacion = f"{identificacion} · DNI/NIE {demanda['dni']}"
        textos = ft.Column(
            spacing=2,
            expand=True,
            controls=[
                ft.Text(f"{demanda['tipo']} · {demanda['categoria']} · {lugar}", weight=ft.FontWeight.BOLD,
                        color=ft.Colors.RED if es_emergencia else None),
                ft.Text(f"{demanda['fecha']} · Estado: {demanda['estado']}", size=12, color=COLOR_SUAVE),
                ft.Text(identificacion, size=12),
                ft.Text(demanda["descripcion"], size=13),
            ],
        )
        if demanda["respuesta"]:
            textos.controls.append(ft.Text(f"Respuesta: {demanda['respuesta']}", size=12, italic=True))
        fila = [textos]
        if demanda["foto"]:
            fila.insert(0, ft.Image(src=demanda["foto"], width=110, height=90, fit=ft.BoxFit.COVER, border_radius=6))
        botones = []
        for estado in ESTADOS_DEMANDA[1:]:
            if estado != demanda["estado"]:
                botones.append(
                    ft.TextButton(estado, on_click=lambda evento, estado=estado: self.pedir_estado(demanda, estado))
                )
        if local and not self.vigilancia.cierre_activo(local.codigo):
            botones.append(
                ft.FilledTonalButton(
                    "Cerrar el local",
                    icon=ft.Icons.LOCK,
                    on_click=lambda evento: pedir_cierre(
                        self.app, local, "Uso ilegítimo de los sensores",
                        f"Demanda vecinal del {demanda['fecha']}: {demanda['descripcion']}",
                    ),
                )
            )
        return ft.Container(
            padding=10,
            border=ft.Border.all(1, ft.Colors.RED if es_emergencia else ft.Colors.OUTLINE_VARIANT),
            border_radius=8,
            content=ft.Column(spacing=4, controls=[ft.Row(vertical_alignment=ft.CrossAxisAlignment.START,
                                                          controls=fila), ft.Row(wrap=True, controls=botones)]),
        )

    def pedir_estado(self, demanda, estado):
        ventana_texto(
            self.app,
            f"Marcar como {estado}",
            "Respuesta para quien la presentó (opcional).",
            "Guardar",
            lambda respuesta: self.vigilancia.resolver_demanda(self.usuario, demanda["id"], estado, respuesta),
        )

    def filtrar(self, evento=None):
        demandas = self.vigilancia.demandas_de(self.usuario, self.tipo.value or "", self.estado.value or "")
        self.lista.controls = [self.tarjeta_demanda(demanda) for demanda in demandas]
        if not demandas:
            self.lista.controls = [ft.Text("No hay ninguna con ese filtro.", color=COLOR_SUAVE)]
        if evento:
            self.app.page.update()

    def seccion_policia(self):
        self.tipo = desplegable("Tipo", {"": "Todas", "Demanda": "Demandas", "Emergencia": "Emergencias"}, "",
                                self.filtrar, 200)
        estados = {"": "Todos"}
        for estado in ESTADOS_DEMANDA:
            estados[estado] = estado
        self.estado = desplegable("Estado", estados, "Pendiente", self.filtrar, 200)
        self.lista = ft.Column(spacing=8)
        self.filtrar()
        return seccion(
            "Demandas y emergencias recibidas",
            [ft.Row(wrap=True, controls=[self.tipo, self.estado]), self.lista],
            ft.Icons.GAVEL,
        )

    # ------------------------------------------------------------------
    # AUTORIDAD: VERIFICACIÓN DE LOS LOCALES NUEVOS
    # ------------------------------------------------------------------
    def tarjeta_solicitud(self, local):
        """Un local nuevo: sus datos, la revisión de cada medida y los botones para aprobarlo o rechazarlo."""
        if local.imagen:
            foto = ft.Image(src=local.imagen, width=120, height=100, fit=ft.BoxFit.COVER, border_radius=8)
        else:
            foto = ft.Container(width=120, height=100, border_radius=8, alignment=ft.Alignment.CENTER,
                                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                                content=ft.Icon(ft.Icons.STOREFRONT, size=36, color=COLOR_SUAVE))
        alta = "Alta completa (pin e imagen)" if local.en_el_mapa() else "Falta el pin en el mapa o la imagen"
        datos = ft.Column(
            spacing=2,
            expand=True,
            controls=[
                ft.Text(f"{local.nombre} ({local.codigo})", size=16, weight=ft.FontWeight.BOLD),
                ft.Text(f"{local.tipo} · aforo máximo {local.aforo} personas · {local.direccion}", size=13),
                ft.Text(alta, size=12, color=COLOR_SUAVE if local.en_el_mapa() else ft.Colors.ERROR),
            ],
        )
        # Revisión de las medidas: cada sensor con su valor y su semáforo.
        medidas = []
        for tipo, valor, color in self.vigilancia.revision_medidas(local.codigo, self.app.sensor_controller):
            medidas.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                    border_radius=20,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    tooltip=SIGNIFICADO[color],
                    content=ft.Row(tight=True, spacing=6, controls=[
                        icono_semaforo(color, 12),
                        ft.Text(f"{NOMBRE_SENSOR[tipo]}: {valor} {UNIDAD_SENSOR[tipo]}", size=12),
                    ]),
                )
            )
        botones = ft.Row(
            wrap=True,
            controls=[
                ft.FilledButton("Aprobar", icon=ft.Icons.VERIFIED, on_click=lambda evento: self.pedir_aprobar(local)),
                ft.OutlinedButton("Rechazar", icon=ft.Icons.CANCEL,
                                  on_click=lambda evento: self.pedir_rechazo(local)),
                ft.TextButton("Ver historial de sensores", icon=ft.Icons.SHOW_CHART,
                              on_click=lambda evento: self.app.ir_a_bar(local)),
            ],
        )
        return ft.Container(
            padding=12,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=12,
            content=ft.Column(
                spacing=8,
                controls=[
                    ft.Row(vertical_alignment=ft.CrossAxisAlignment.START, controls=[foto, datos]),
                    ft.Text("Revisión de las medidas", weight=ft.FontWeight.BOLD, size=13),
                    ft.Row(wrap=True, spacing=6, run_spacing=6, controls=medidas),
                    botones,
                ],
            ),
        )

    def pedir_aprobar(self, local):
        confirmar(
            self.app,
            f"Aprobar {local.nombre}",
            "Confirmas que has revisado sus medidas y que el local puede funcionar. "
            "No se puede aprobar si alguna medida está en rojo.",
            "Aprobar",
            lambda: self.vigilancia.aprobar_local(self.usuario, local.codigo, self.app.sensor_controller),
        )

    def pedir_rechazo(self, local):
        ventana_texto(
            self.app,
            f"Rechazar {local.nombre}",
            "Explica al propietario qué tiene que corregir (por ejemplo, el aforo o el aislamiento del ruido).",
            "Rechazar",
            lambda motivo: self.vigilancia.rechazar_local(self.usuario, local.codigo, motivo),
        )

    def seccion_verificacion(self):
        pendientes = list(self.app.local_controller.por_verificar())
        controles = [ft.Text("Los locales nuevos no aparecen en la aplicación hasta que los apruebas. "
                             "Revisa sus medidas antes de decidir.", size=12, color=COLOR_SUAVE)]
        for local in pendientes:
            controles.append(self.tarjeta_solicitud(local))
        if not pendientes:
            controles.append(ft.Text("No hay ningún local esperando la verificación."))
        return seccion(f"Locales por verificar ({len(pendientes)})", controles, ft.Icons.FACT_CHECK)

    def construir(self):
        if self.usuario.rol == "Autoridad":
            partes = [self.seccion_verificacion(), self.seccion_policia()]
        else:
            partes = [self.seccion_nueva(), self.seccion_mias()]
        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[cabecera(self.app, "Demandas", [])] + partes,
        )
