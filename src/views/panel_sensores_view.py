"""VISTA: panel principal (dashboard).

Arriba, unas CIFRAS GRANDES con lo más importante; debajo, PESTAÑAS con el detalle
(cada una a todo el ancho, sin columnas que se descuadren). Lo que se ve depende del rol:

    Vecino       -> sus avisos y el valor de AHORA de los sensores de los bares de
                    SU calle (tiempo real, sin gráficos ni historial).
    Propietario  -> estado de SU local (con la opción de reclamar un cierre), sus avisos,
                    sus sensores y su log de incidencias.
    Autoridad    -> resumen de la zona, emergencias, notificaciones, alertas, reclamaciones,
                    bares cerrados, valor actual de un sensor en todos los bares y log de toda la zona.
    Todos        -> la lista de bares con su semáforo y sus valores actuales, del más al menos peligroso.

Las cuentas (cuántos bares hay de cada color, cuáles están en alerta...) las hace
el controlador; esta vista solo las dibuja (MVC).
"""
# Flet es la librería que dibuja la interfaz gráfica.
import flet as ft

# Colores del semáforo (del mejor al peor) y nombres y unidades de los sensores.
from src.controllers.sensor_controller import COLORES, NOMBRE_SENSOR, TIPOS_SENSOR, UNIDAD_SENSOR
from src.controllers.vigilancia_controller import TIPOS_INCIDENCIA

# Piezas que se repiten en varias pantallas.
from src.views.piezas_sensores import (
    COLOR_FLET,
    COLOR_SUAVE,
    SIGNIFICADO,
    anchos_sin_huecos,
    cabecera,
    desplegable,
    estado_bar,
    etiqueta_cerrado,
    fila_cifras,
    fila_leds,
    grafico_barras,
    icono_semaforo,
    pedir_cierre,
    pedir_reapertura,
    pestanas,
    pruebas_cierre,
    seccion,
    selector_periodo,
    separados,
    tabla_incidencias,
    tarjetas_sensores,
    valores_actuales,
    ventana_texto,
)

def boton_leer(app):
    """Botón que toma una lectura nueva de todos los sensores (sin esperar a la automática)."""
    return ft.FilledButton(
        "Leer sensores ahora",
        icon=ft.Icons.REFRESH,
        tooltip="Pide una lectura nueva a los sensores de todos los bares sin esperar a la automática (cada 5 min)",
        on_click=app.medir_y_recargar,
    )


# Cuántas notificaciones e incidencias se enseñan como máximo.
MAXIMO_AVISOS = 5
MAXIMO_INCIDENCIAS = 15


class PanelSensoresView:
    def __init__(self, app):
        self.app = app
        self.usuario = app.usuario
        # Atajos para no escribir "self.app." todo el rato.
        self.sensores = app.sensor_controller
        self.vigilancia = app.vigilancia_controller
        self.locales = app.local_controller

    # ------------------------------------------------------------------
    # PARA TODOS
    # ------------------------------------------------------------------
    def tarjeta_bar(self, local, col):
        """Tarjeta pequeña de un bar ("col" es su ancho). Los LEDs solo salen si el usuario puede verlos."""
        controles = [
            ft.Text(local.nombre, size=17, weight=ft.FontWeight.BOLD),
            ft.Text(f"{local.codigo} · {local.direccion}", size=13, color=COLOR_SUAVE),
            ft.Divider(height=4),
            estado_bar(self.app, local.codigo),
            # Los valores de AHORA los ven todos (también los vecinos).
            valores_actuales(self.app, local.codigo),
        ]
        if self.locales.puede_ver_sensores(self.usuario, local):
            controles = controles + [
                ft.Divider(height=4),
                fila_leds(self.app, local.codigo, 18),
                ft.TextButton(
                    "Ver sensores e incidencias",
                    icon=ft.Icons.SENSORS,
                    # Al pulsar se abre la pantalla de detalle de ESTE bar.
                    on_click=lambda evento: self.app.ir_a_bar(local),
                ),
            ]
        return ft.Card(
            col=col,
            margin=ft.Margin.all(4),
            content=ft.Container(padding=14, content=ft.Column(spacing=8, controls=controles)),
        )

    def filtrar_bares(self, evento=None):
        """Vuelve a llenar la lista de bares según el buscador y el filtro de estado."""
        texto = (self.buscador.value or "").lower()
        elegidos = []
        # El controlador nos los da del más peligroso al menos peligroso.
        for local in self.sensores.ordenar_por_peligro(self.locales.listar()):
            coincide = texto in local.nombre.lower() or texto in local.codigo.lower()
            if self.estado.value == "cerrado":
                del_estado = self.vigilancia.cierre_activo(local.codigo) is not None
            else:
                del_estado = self.estado.value in ("todos", self.sensores.color_bar(local.codigo))
            if coincide and del_estado:
                elegidos.append(local)
        # Una tarjeta por bar, con el ancho justo para no dejar huecos.
        anchos = anchos_sin_huecos(len(elegidos))
        tarjetas = []
        for posicion, local in enumerate(elegidos):
            tarjetas.append(self.tarjeta_bar(local, anchos[posicion]))
        if not tarjetas:
            tarjetas.append(ft.Text("No hay ningún local que mostrar."))
        self.lista_bares.controls = tarjetas
        # Si viene de un evento (alguien ha escrito o elegido algo), refrescamos la pantalla.
        if evento:
            self.app.page.update()

    def seccion_bares(self):
        """Todos los bares de la zona con su semáforo, con buscador y filtro."""
        self.buscador = ft.TextField(label="Nombre o código", width=240, dense=True, on_change=self.filtrar_bares)
        # Opciones del filtro: todos + los 3 colores + cerrados.
        opciones = {"todos": "Todos"}
        for color in COLORES:
            opciones[color] = SIGNIFICADO[color]
        opciones["cerrado"] = "Cerrados"
        self.estado = desplegable("Estado", opciones, "todos", self.filtrar_bares)
        self.lista_bares = ft.ResponsiveRow()
        self.filtrar_bares()
        return [
            ft.Text("Del más al menos peligroso. Busca por nombre o código, o filtra por estado.",
                    size=13, color=COLOR_SUAVE),
            ft.Row(wrap=True, controls=[self.buscador, self.estado]),
            self.lista_bares,
        ]

    def seccion_notificaciones(self):
        """Avisos del usuario (los más nuevos); los no leídos salen en negrita."""
        avisos = self.vigilancia.notificaciones_de(self.usuario)
        sin_leer = self.vigilancia.sin_leer(self.usuario)
        controles = []
        if not avisos:
            controles.append(ft.Text("No tienes notificaciones."))
        # avisos[:5] son los 5 primeros (los más nuevos).
        lista = []
        for aviso in avisos[:MAXIMO_AVISOS]:
            grosor = ft.FontWeight.NORMAL if aviso["leida"] else ft.FontWeight.BOLD
            color = ft.Colors.RED if aviso["titulo"].startswith("EMERGENCIA") else None
            lista.append(ft.Column(spacing=2, controls=[
                ft.Text(aviso["titulo"], weight=grosor, color=color, size=14),
                # Como mucho 2 líneas de mensaje; el texto entero sale al pasar el ratón.
                ft.Text(aviso["mensaje"], size=13, color=COLOR_SUAVE, max_lines=2,
                        overflow=ft.TextOverflow.ELLIPSIS, tooltip=aviso["mensaje"]),
                ft.Text(aviso["fecha"], size=12, color=COLOR_SUAVE),
            ]))
        controles = controles + separados(lista)
        if len(avisos) > MAXIMO_AVISOS:
            controles.append(ft.Text(f"Y {len(avisos) - MAXIMO_AVISOS} más antiguas.", size=13, color=COLOR_SUAVE))
        if sin_leer > 0:
            controles.append(ft.TextButton("Marcar como leídas", icon=ft.Icons.DONE_ALL, on_click=self.marcar_leidas))
        return seccion(f"Notificaciones ({sin_leer} sin leer)", controles, ft.Icons.NOTIFICATIONS)

    # ------------------------------------------------------------------
    # VECINO
    # ------------------------------------------------------------------
    def seccion_mi_calle(self):
        """Valor de AHORA de los sensores de los bares de la calle del vecino (sin historial)."""
        calle = self.usuario.calle
        controles = [
            ft.TextButton("Cambiar mi calle", icon=ft.Icons.EDIT_LOCATION, on_click=self.pedir_calle),
        ]
        bares = self.locales.de_calle(calle)
        if not calle:
            controles.append(ft.Text("Todavía no has indicado tu calle."))
        elif not bares:
            controles.append(ft.Text("No hay locales registrados en tu calle."))
        for local in bares:
            controles.append(ft.Divider(height=8))
            controles.append(ft.Text(f"{local.nombre} · {local.direccion}", size=16, weight=ft.FontWeight.BOLD))
            controles.append(estado_bar(self.app, local.codigo))
            controles.append(valores_actuales(self.app, local.codigo, grande=True))
        if bares:
            controles.append(ft.Text(f"Valores en tiempo real: {self.app.texto_actualizacion()}.",
                                     size=13, color=COLOR_SUAVE))
        return seccion(f"Mi calle: {calle or 'sin indicar'}", controles, ft.Icons.HOME)

    # ------------------------------------------------------------------
    # PROPIETARIO
    # ------------------------------------------------------------------
    def seccion_mi_local(self, local):
        """Estado del local, aforo y, si está cerrado, la opción de reclamar."""
        codigo = local.codigo
        personas = self.sensores.valor(codigo, "aforo")
        controles = [
            estado_bar(self.app, codigo),
            ft.Text(f"Aforo: {personas} de {local.aforo} personas"),
            # La barra se llena como máximo hasta 1 (aforo completo).
            ft.ProgressBar(value=min(1, personas / local.aforo), bar_height=12),
            fila_leds(self.app, codigo, 22),
            ft.TextButton(
                "Editar mi local", icon=ft.Icons.EDIT, on_click=lambda evento: self.app.ir_a_editar_local(local)
            ),
        ]
        cierre = self.vigilancia.cierre_activo(codigo)
        if cierre:
            # Los datos del cierre van juntos en un recuadro rojo suave (letra oscura: se lee bien).
            letra = ft.Colors.ON_ERROR_CONTAINER
            datos = [
                ft.Text(f"Cerrado el {cierre['fecha']} por {cierre['policia']}.", color=letra),
                ft.Text(f"Categoría: {cierre['categoria']}", weight=ft.FontWeight.BOLD, color=letra),
                ft.Text(f"Incidencia escrita por la policía: {cierre['motivo']}", color=letra),
            ]
            if cierre["estado_reclamacion"] != "":
                datos.append(ft.Divider(height=6))
                datos.append(ft.Text(f"Tu reclamación: {cierre['reclamacion']}", color=letra))
                datos.append(ft.Text(f"Estado: {cierre['estado_reclamacion']}", weight=ft.FontWeight.BOLD,
                                     color=letra))
                if cierre["respuesta"]:
                    datos.append(ft.Text(f"Respuesta de la policía: {cierre['respuesta']}", color=letra))
            controles.append(ft.Container(padding=14, border_radius=12, bgcolor=ft.Colors.ERROR_CONTAINER,
                                          content=ft.Column(spacing=6, controls=datos)))
            if cierre["estado_reclamacion"] == "":
                # Aún no ha reclamado: le damos la opción.
                controles.append(
                    ft.Row(controls=[ft.FilledButton(
                        "Presentar reclamación",
                        icon=ft.Icons.REPORT,
                        on_click=lambda evento: self.pedir_reclamacion(codigo),
                    )])
                )
            controles = controles + pruebas_cierre(self.app, cierre)
        # Si la última reclamación se resolvió a su favor, también se lo enseñamos.
        ultimo = self.vigilancia.ultimo_cierre(codigo)
        if not cierre and ultimo and ultimo["estado_reclamacion"] == "No justificado":
            controles.append(ft.Text(f"Tu última reclamación fue aceptada: {ultimo['respuesta']}"))
        return seccion(f"Mi local: {local.nombre}", controles, ft.Icons.STOREFRONT)

    def cifras_propietario(self, local):
        """Cifras grandes del propietario: estado, aforo, avisos sin leer y si está abierto o cerrado."""
        codigo = local.codigo
        color = self.sensores.color_bar(codigo)
        personas = self.sensores.valor(codigo, "aforo")
        sin_leer = self.vigilancia.sin_leer(self.usuario)
        cierre = self.vigilancia.cierre_activo(codigo)
        if cierre:
            situacion = ("Situación", "Cerrado", ft.Icons.LOCK, ft.Colors.RED,
                         f"Reclamación: {cierre['estado_reclamacion'] or 'sin presentar'}")
        else:
            situacion = ("Situación", "Abierto", ft.Icons.LOCK_OPEN, ft.Colors.GREEN, "Puede atender clientes")
        return fila_cifras([
            ("Estado de los sensores", SIGNIFICADO[color], ft.Icons.CIRCLE, COLOR_FLET[color],
             "Semáforo del peor sensor"),
            ("Aforo", f"{personas} / {local.aforo}", ft.Icons.GROUPS, ft.Colors.PRIMARY,
             f"{round(100 * personas / local.aforo)} % ocupado"),
            ("Avisos", str(sin_leer), ft.Icons.NOTIFICATIONS, ft.Colors.PRIMARY,
             "sin leer" if sin_leer != 1 else "sin leer (1)"),
            situacion,
        ])

    def panel_propietario(self):
        """Propietario: cifras de su local y pestañas (su local, sensores, avisos, incidencias y bares)."""
        local = self.locales.buscar(self.usuario.codigo_negocio)
        if local is None:
            return [ft.Text("Tu local ya no está registrado. Contacta con la Autoridad."),
                    self.seccion_notificaciones()]
        # El log incluye también sus cierres y reclamaciones anteriores.
        incidencias = self.vigilancia.incidencias_de(local.codigo)[:MAXIMO_INCIDENCIAS]
        resumen = []
        if not local.en_el_mapa():
            resumen.append(ft.Row(controls=[ft.FilledTonalButton(
                "Tu bar aún no sale en el mapa: pon su pin y su imagen",
                icon=ft.Icons.ADD_LOCATION_ALT,
                on_click=lambda evento: self.app.ir_a_editar_local(local),
            )]))
        resumen.append(self.seccion_mi_local(local))
        sensores = [
            # El periodo solo afecta a los gráficos: va dentro de su pestaña.
            ft.Row(wrap=True, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                selector_periodo(self.app),
                ft.Text("Las rayas discontinuas marcan los límites de precaución (amarillo) y peligro (rojo).",
                        size=13, color=COLOR_SUAVE, expand=True),
            ]),
            tarjetas_sensores(self.app, local.codigo),
        ]
        return [
            self.cifras_propietario(local),
            pestanas(self.app, [
                ("local", "Mi local", ft.Icons.STOREFRONT, resumen),
                ("sensores", "Sensores", ft.Icons.SHOW_CHART, sensores),
                ("avisos", "Avisos", ft.Icons.NOTIFICATIONS, [self.seccion_notificaciones()]),
                ("incidencias", "Incidencias", ft.Icons.HISTORY,
                 [seccion("Incidencias de mi local", [tabla_incidencias(self.app, incidencias)], ft.Icons.HISTORY)]),
                ("bares", "Bares de la zona", ft.Icons.MAP, self.seccion_bares()),
            ]),
        ]

    # ------------------------------------------------------------------
    # AUTORIDAD
    # ------------------------------------------------------------------
    def cifras_autoridad(self):
        """Cifras grandes de la zona: bares de cada color, cerrados, reclamaciones y demandas."""
        # El controlador cuenta los bares de cada color. Ejemplo: {"verde": 3, "amarillo": 1, "rojo": 0}.
        cuenta = self.sensores.contar_colores(self.locales.listar())
        cifras = []
        for color in COLORES:
            cifras.append((SIGNIFICADO[color], str(cuenta[color]), ft.Icons.CIRCLE, COLOR_FLET[color], "bares"))
        cifras.append(("Cerrados", str(len(self.vigilancia.cerrados())), ft.Icons.LOCK, ft.Colors.PRIMARY,
                       "temporalmente"))
        cifras.append(("Reclamaciones", str(len(self.vigilancia.reclamaciones_pendientes())), ft.Icons.GAVEL,
                       ft.Colors.PRIMARY, "por valorar"))
        cifras.append(("Demandas y emergencias", str(len(self.vigilancia.demandas_de(self.usuario, estado="Pendiente"))),
                       ft.Icons.REPORT, ft.Colors.PRIMARY, "pendientes"))
        return ft.Column(spacing=8, controls=[
            ft.Text("Resumen de la zona", size=15, weight=ft.FontWeight.BOLD),
            fila_cifras(cifras),
        ])

    def seccion_comparacion(self):
        """Gráfico con el valor ACTUAL de un sensor en todos los bares (por defecto, la temperatura)."""
        self.grafico = ft.Column()
        self.titulo_comparacion = ft.Text(size=15, weight=ft.FontWeight.BOLD, expand=True)
        self.tipo = desplegable("Sensor", NOMBRE_SENSOR, TIPOS_SENSOR[0], self.comparar)
        self.comparar()
        return seccion(self.titulo_comparacion, [self.tipo, self.grafico], ft.Icons.BAR_CHART)

    def comparar(self, evento=None):
        """Vuelve a dibujar el gráfico con el sensor elegido."""
        tipo = self.tipo.value
        # El título dice qué se compara. Ejemplo: "Temperatura actual".
        self.titulo_comparacion.value = f"{NOMBRE_SENSOR[tipo]} actual"
        # El controlador nos da una fila (nombre, valor, color) por bar, de mayor a menor, y los límites.
        filas, limites = self.sensores.comparar(self.locales.listar(), tipo)
        self.grafico.controls = [grafico_barras(filas, UNIDAD_SENSOR[tipo], limites)]
        if evento:
            self.app.page.update()

    def fila_alerta(self, local):
        """Una línea de alerta: bar en rojo + botón para cerrarlo."""
        return ft.Row(
            wrap=True,
            controls=[
                icono_semaforo("rojo"),
                ft.Text(f"{local.nombre} ({local.codigo})", weight=ft.FontWeight.BOLD),
                ft.Text(self.sensores.texto_valores(local.codigo)),
                ft.FilledButton(
                    "Cerrar temporalmente",
                    icon=ft.Icons.LOCK,
                    on_click=lambda evento: pedir_cierre(self.app, local),
                ),
            ],
        )

    def seccion_alertas(self):
        """Bares abiertos que están ahora mismo en ROJO."""
        controles = []
        # El controlador sabe qué bares abiertos están en rojo.
        for local in self.vigilancia.bares_en_alerta(self.sensores):
            controles.append(self.fila_alerta(local))
        if not controles:
            controles.append(ft.Text("Ningún bar abierto tiene niveles peligrosos ahora mismo."))
        return seccion("Alertas de niveles peligrosos", separados(controles), ft.Icons.WARNING)

    def seccion_emergencias(self):
        """Emergencias que aún no se han atendido (las manda cualquier vecino o propietario)."""
        controles = []
        for emergencia in self.vigilancia.demandas_de(self.usuario, "Emergencia", "Pendiente"):
            lugar = self.locales.nombre_de(emergencia["local"]) if emergencia["local"] else "En la calle"
            controles.append(
                ft.Row(
                    wrap=True,
                    controls=[
                        ft.Icon(ft.Icons.SOS, color=ft.Colors.RED),
                        ft.Text(f"{emergencia['fecha']} · {emergencia['categoria']} · {lugar}",
                                weight=ft.FontWeight.BOLD),
                        ft.Text(f"{emergencia['nombre']}: {emergencia['descripcion']}", size=13),
                        ft.FilledButton(
                            "Atendida",
                            icon=ft.Icons.CHECK,
                            on_click=lambda evento, id_demanda=emergencia["id"]: self.atender(id_demanda),
                        ),
                    ],
                )
            )
        if not controles:
            return None
        return seccion("Emergencias sin atender", separados(controles), ft.Icons.SOS)

    def atender(self, id_demanda):
        self.vigilancia.resolver_demanda(self.usuario, id_demanda, "Atendida", "")
        self.app.recargar()

    def fila_reclamacion(self, cierre):
        """Una reclamación con los dos botones para valorarla."""
        codigo = cierre["local"]
        return ft.Column(
            controls=[
                ft.Text(f"{self.locales.nombre_de(codigo)} ({codigo})", weight=ft.FontWeight.BOLD),
                ft.Text(f"[{cierre['categoria']}] Motivo del cierre ({cierre['policia']}): {cierre['motivo']}", size=13),
                ft.Text(f"Reclamación del propietario: {cierre['reclamacion']}", size=13),
                ft.Row(
                    wrap=True,
                    controls=[
                        ft.OutlinedButton(
                            "Justificado (sigue cerrado)",
                            on_click=lambda evento: self.pedir_resolucion(codigo, True),
                        ),
                        ft.FilledButton(
                            "No justificado (reabrir)",
                            on_click=lambda evento: self.pedir_resolucion(codigo, False),
                        ),
                    ],
                ),
            ]
        )

    def seccion_reclamaciones(self):
        """Reclamaciones de propietarios que hay que valorar."""
        controles = []
        for cierre in self.vigilancia.reclamaciones_pendientes():
            controles.append(self.fila_reclamacion(cierre))
        if not controles:
            controles.append(ft.Text("No hay reclamaciones pendientes."))
        return seccion("Reclamaciones pendientes", separados(controles), ft.Icons.GAVEL)

    def fila_cerrado(self, cierre):
        """Un bar cerrado con el botón para reabrirlo."""
        codigo = cierre["local"]
        return ft.Row(
            wrap=True,
            controls=[
                etiqueta_cerrado(),
                ft.Text(f"{self.locales.nombre_de(codigo)} ({codigo}) · desde {cierre['fecha']}"),
                ft.TextButton(
                    "Reabrir",
                    icon=ft.Icons.LOCK_OPEN,
                    on_click=lambda evento: pedir_reapertura(self.app, codigo),
                ),
            ],
        )

    def seccion_cerrados(self):
        """Bares cerrados ahora mismo, con el botón para reabrirlos."""
        controles = []
        for cierre in self.vigilancia.cerrados():
            controles.append(self.fila_cerrado(cierre))
        if not controles:
            controles.append(ft.Text("No hay bares cerrados."))
        return seccion("Bares cerrados temporalmente", separados(controles), ft.Icons.LOCK)

    def seccion_incidencias(self):
        """Log de incidencias de toda la zona, con filtro por tipo."""
        opciones = {"": "Todas"}
        for tipo in TIPOS_INCIDENCIA:
            opciones[tipo] = tipo
        self.log = ft.Column()
        self.tipo_incidencia = desplegable("Tipo", opciones, "", self.filtrar_incidencias)
        self.filtrar_incidencias()
        return seccion("Incidencias de la zona", [self.tipo_incidencia, self.log], ft.Icons.HISTORY)

    def filtrar_incidencias(self, evento=None):
        """Vuelve a llenar el log con el tipo elegido."""
        incidencias = self.vigilancia.todas_las_incidencias(self.tipo_incidencia.value or "", MAXIMO_INCIDENCIAS)
        self.log.controls = [tabla_incidencias(self.app, incidencias)]
        if evento:
            self.app.page.update()

    # ------------------------------------------------------------------
    # ACCIONES DE LOS BOTONES
    # ------------------------------------------------------------------
    def marcar_leidas(self, evento):
        self.vigilancia.marcar_leidas(self.usuario)
        self.app.recargar()

    def pedir_calle(self, evento):
        """(Vecino) Pide el nombre de su calle."""
        ventana_texto(
            self.app,
            "Cambiar mi calle",
            "Escribe el nombre de tu calle, sin el número. Ejemplo: Calle Ferraz.",
            "Guardar",
            lambda calle: self.app.user_controller.cambiar_calle(self.usuario, calle),
        )

    def pedir_resolucion(self, codigo, justificado):
        """(Autoridad) Valora una reclamación con una respuesta para el propietario."""
        if justificado:
            titulo = "El cierre está justificado"
        else:
            titulo = "El cierre NO está justificado (se reabrirá el local)"
        ventana_texto(
            self.app,
            titulo,
            "Escribe la respuesta para el propietario.",
            "Enviar",
            lambda respuesta: self.vigilancia.resolver_reclamacion(self.usuario, codigo, justificado, respuesta),
        )

    def pedir_reclamacion(self, codigo):
        """(Propietario) Escribe una reclamación contra el cierre de su bar."""
        ventana_texto(
            self.app,
            "Presentar reclamación",
            "Explica por qué crees que el cierre no está justificado. La policía la valorará.",
            "Enviar reclamación",
            lambda texto: self.vigilancia.reclamar(self.usuario, codigo, texto),
        )

    # ------------------------------------------------------------------
    # PANTALLA COMPLETA
    # ------------------------------------------------------------------
    def panel_vecino(self):
        """Vecino: cifras de su calle y pestañas (su calle, sus avisos y los bares de la zona)."""
        bares = self.locales.de_calle(self.usuario.calle)
        # El peor color de los bares de su calle (COLORES va del mejor al peor).
        peor = "verde"
        for local in bares:
            color = self.sensores.color_bar(local.codigo)
            if COLORES.index(color) > COLORES.index(peor):
                peor = color
        en_peligro = self.sensores.contar_colores(self.locales.listar())["rojo"]
        sin_leer = self.vigilancia.sin_leer(self.usuario)
        cifras = fila_cifras([
            ("Mi calle", self.usuario.calle or "Sin indicar", ft.Icons.HOME, ft.Colors.PRIMARY,
             f"{len(bares)} bares en tu calle"),
            ("Estado de mi calle", SIGNIFICADO[peor] if bares else "Sin bares", ft.Icons.CIRCLE,
             COLOR_FLET[peor], "El bar más ruidoso o lleno manda"),
            ("Avisos", str(sin_leer), ft.Icons.NOTIFICATIONS, ft.Colors.PRIMARY, "sin leer"),
            ("Bares en peligro", str(en_peligro), ft.Icons.WARNING, ft.Colors.RED, "en toda la zona"),
        ])
        return [
            cifras,
            pestanas(self.app, [
                ("calle", "Mi calle", ft.Icons.HOME, [self.seccion_mi_calle()]),
                ("avisos", "Avisos", ft.Icons.NOTIFICATIONS, [self.seccion_notificaciones()]),
                ("bares", "Bares de la zona", ft.Icons.MAP, self.seccion_bares()),
            ]),
        ]

    def panel_autoridad(self):
        """Autoridad: emergencias (si las hay), cifras de la zona y pestañas con todo lo demás."""
        controles = []
        emergencias = self.seccion_emergencias()
        # Las emergencias van fuera de las pestañas: no se pueden pasar por alto.
        if emergencias:
            controles.append(emergencias)
        alertas = len(self.vigilancia.bares_en_alerta(self.sensores))
        reclamaciones = len(self.vigilancia.reclamaciones_pendientes())
        controles.append(self.cifras_autoridad())
        controles.append(
            pestanas(self.app, [
                ("alertas", f"Alertas ({alertas})" if alertas else "Alertas", ft.Icons.WARNING,
                 [self.seccion_alertas(), self.seccion_cerrados()]),
                ("comparar", "Comparar bares", ft.Icons.BAR_CHART, [self.seccion_comparacion()]),
                ("reclamaciones", f"Reclamaciones ({reclamaciones})" if reclamaciones else "Reclamaciones",
                 ft.Icons.GAVEL, [self.seccion_reclamaciones()]),
                ("avisos", "Avisos", ft.Icons.NOTIFICATIONS, [self.seccion_notificaciones()]),
                ("incidencias", "Incidencias", ft.Icons.HISTORY, [self.seccion_incidencias()]),
                ("bares", "Bares de la zona", ft.Icons.MAP, self.seccion_bares()),
            ])
        )
        return controles

    def construir(self):
        rol = self.usuario.rol
        controles = [cabecera(self.app, f"¡Hola, {self.usuario.nombre}!", [boton_leer(self.app)])]
        if rol == "Vecino":
            controles = controles + self.panel_vecino()
        if rol == "Propietario":
            controles = controles + self.panel_propietario()
        if rol == "Autoridad":
            controles = controles + self.panel_autoridad()
        return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=16, controls=controles)
