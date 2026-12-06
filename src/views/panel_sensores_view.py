"""VISTA: panel principal (dashboard). Lo que se ve depende del rol:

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
    COLOR_SUAVE,
    SIGNIFICADO,
    anchos_sin_huecos,
    cabecera,
    desplegable,
    dos_columnas,
    estado_bar,
    etiqueta_cerrado,
    fila_leds,
    grafico_barras,
    icono_semaforo,
    pedir_cierre,
    pedir_reapertura,
    pruebas_cierre,
    seccion,
    selector_periodo,
    tabla_incidencias,
    tarjetas_sensores,
    valores_actuales,
    ventana_texto,
)

# Frase que explica a cada rol qué puede hacer.
DESCRIPCION_ROL = {
    "Vecino": "Puedes consultar en tiempo real los sensores de los bares de tu calle y el estado de la zona.",
    "Propietario": "Puedes ver los sensores de tu local y mantener actualizados sus datos.",
    "Autoridad": "Puedes supervisar los sensores de toda la zona y cerrar o reabrir bares "
                 "(los datos de cada bar solo los cambia su propietario).",
}

# Qué hace el botón "Leer sensores ahora" (antes "Actualizar medidas").
EXPLICACION_LEER = ("Los sensores se leen solos cada 5 minutos; con \"Leer sensores ahora\" pides una "
                    "lectura nueva de todos los bares sin esperar.")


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
            ft.Text(local.nombre, size=16, weight=ft.FontWeight.BOLD),
            ft.Text(f"{local.codigo} · {local.direccion}", size=12),
            estado_bar(self.app, local.codigo),
            # Los valores de AHORA los ven todos (también los vecinos).
            valores_actuales(self.app, local.codigo),
        ]
        if self.locales.puede_ver_sensores(self.usuario, local):
            controles = controles + [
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
            content=ft.Container(padding=12, content=ft.Column(spacing=6, controls=controles)),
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
        return ft.Column(
            controls=[
                ft.Text("Bares de la zona", size=17, weight=ft.FontWeight.BOLD),
                ft.Row(wrap=True, controls=[self.buscador, self.estado]),
                self.lista_bares,
            ]
        )

    def seccion_notificaciones(self):
        """Avisos del usuario (los más nuevos); los no leídos salen en negrita."""
        avisos = self.vigilancia.notificaciones_de(self.usuario)
        sin_leer = self.vigilancia.sin_leer(self.usuario)
        controles = []
        if not avisos:
            controles.append(ft.Text("No tienes notificaciones."))
        # avisos[:5] son los 5 primeros (los más nuevos).
        for aviso in avisos[:MAXIMO_AVISOS]:
            grosor = ft.FontWeight.NORMAL if aviso["leida"] else ft.FontWeight.BOLD
            color = ft.Colors.RED if aviso["titulo"].startswith("EMERGENCIA") else None
            controles.append(ft.Text(f"{aviso['fecha']} · {aviso['titulo']}", weight=grosor, color=color, size=13))
            # Como mucho 2 líneas de mensaje; el texto entero sale al pasar el ratón.
            controles.append(ft.Text(aviso["mensaje"], size=12, color=COLOR_SUAVE, max_lines=2,
                                     overflow=ft.TextOverflow.ELLIPSIS, tooltip=aviso["mensaje"]))
        if len(avisos) > MAXIMO_AVISOS:
            controles.append(ft.Text(f"Y {len(avisos) - MAXIMO_AVISOS} más antiguas.", size=12, color=COLOR_SUAVE))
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
            controles.append(ft.Text(f"{local.nombre} · {local.direccion}", size=16, weight=ft.FontWeight.BOLD))
            controles.append(estado_bar(self.app, local.codigo))
            controles.append(valores_actuales(self.app, local.codigo, grande=True))
        if bares:
            controles.append(ft.Text(f"Valores en tiempo real: {self.app.texto_actualizacion()}.",
                                     size=12, color=COLOR_SUAVE))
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
            controles.append(ft.Text(f"Cerrado el {cierre['fecha']} por {cierre['policia']}."))
            controles.append(ft.Text(f"Categoría: {cierre['categoria']}", weight=ft.FontWeight.BOLD))
            controles.append(ft.Text(f"Incidencia escrita por la policía: {cierre['motivo']}"))
            if cierre["estado_reclamacion"] == "":
                # Aún no ha reclamado: le damos la opción.
                controles.append(
                    ft.FilledButton(
                        "Presentar reclamación",
                        icon=ft.Icons.REPORT,
                        on_click=lambda evento: self.pedir_reclamacion(codigo),
                    )
                )
            else:
                controles.append(ft.Text(f"Tu reclamación: {cierre['reclamacion']}"))
                controles.append(ft.Text(f"Estado: {cierre['estado_reclamacion']}", weight=ft.FontWeight.BOLD))
                if cierre["respuesta"]:
                    controles.append(ft.Text(f"Respuesta de la policía: {cierre['respuesta']}"))
            controles = controles + pruebas_cierre(self.app, cierre)
        # Si la última reclamación se resolvió a su favor, también se lo enseñamos.
        ultimo = self.vigilancia.ultimo_cierre(codigo)
        if not cierre and ultimo and ultimo["estado_reclamacion"] == "No justificado":
            controles.append(ft.Text(f"Tu última reclamación fue aceptada: {ultimo['respuesta']}"))
        return seccion(f"Mi local: {local.nombre}", controles, ft.Icons.STOREFRONT)

    def secciones_propietario(self):
        """Todo lo que ve el propietario de su local: su local y sus avisos (en dos columnas),
        sus 5 sensores y su log de incidencias."""
        local = self.locales.buscar(self.usuario.codigo_negocio)
        if local is None:
            return [self.seccion_notificaciones(),
                    ft.Text("Tu local ya no está registrado. Contacta con la Autoridad.")]
        # El log incluye también sus cierres y reclamaciones anteriores.
        incidencias = self.vigilancia.incidencias_de(local.codigo)[:MAXIMO_INCIDENCIAS]
        avisos = []
        if not local.en_el_mapa():
            avisos.append(
                ft.FilledTonalButton(
                    "Tu bar aún no sale en el mapa: pon su pin y su imagen",
                    icon=ft.Icons.ADD_LOCATION_ALT,
                    on_click=lambda evento: self.app.ir_a_editar_local(local),
                )
            )
        return avisos + [
            # Izquierda: su local (y el cierre, si lo hay). Derecha: sus avisos y su log.
            dos_columnas(
                [self.seccion_mi_local(local)],
                [
                    self.seccion_notificaciones(),
                    seccion("Incidencias de mi local", [tabla_incidencias(self.app, incidencias)], ft.Icons.HISTORY),
                ],
            ),
            tarjetas_sensores(self.app, local.codigo),
        ]

    # ------------------------------------------------------------------
    # AUTORIDAD
    # ------------------------------------------------------------------
    def seccion_resumen(self):
        """Cuántos bares hay de cada color, cuántos cerrados y cuántas reclamaciones."""
        # El controlador cuenta los bares de cada color. Ejemplo: {"verde": 3, "amarillo": 1, "rojo": 0}.
        cuenta = self.sensores.contar_colores(self.locales.listar())
        # (número, texto, icono) de cada casilla.
        casillas = []
        for color in COLORES:
            casillas.append((cuenta[color], SIGNIFICADO[color], icono_semaforo(color, 20)))
        casillas.append((len(self.vigilancia.cerrados()), "Cerrados", ft.Icon(ft.Icons.LOCK, size=20)))
        casillas.append(
            (len(self.vigilancia.reclamaciones_pendientes()), "Reclamaciones", ft.Icon(ft.Icons.GAVEL, size=20))
        )
        casillas.append(
            (len(self.vigilancia.demandas_de(self.usuario, estado="Pendiente")), "Demandas y emergencias",
             ft.Icon(ft.Icons.REPORT, size=20))
        )
        controles = []
        for numero, texto, icono in casillas:
            controles.append(
                ft.Column(
                    col={"xs": 6, "sm": 4, "md": 2},
                    spacing=0,
                    controls=[
                        ft.Text(str(numero), size=24, weight=ft.FontWeight.BOLD),
                        ft.Row(wrap=True, spacing=4, controls=[icono, ft.Text(texto, size=12)]),
                    ],
                )
            )
        return seccion("Resumen de la zona", [ft.ResponsiveRow(controls=controles)], ft.Icons.DASHBOARD)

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
        return seccion("Alertas de niveles peligrosos", controles, ft.Icons.WARNING)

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
        return seccion("Emergencias sin atender", controles, ft.Icons.SOS)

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
        return seccion("Reclamaciones pendientes", controles, ft.Icons.GAVEL)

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
        return seccion("Bares cerrados temporalmente", controles, ft.Icons.LOCK)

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
    def construir(self):
        rol = self.usuario.rol
        botones = [boton_leer(self.app)]
        if rol == "Propietario":
            # Solo el propietario ve gráficos de líneas en su panel (sus sensores).
            botones.append(selector_periodo(self.app))
        controles = [
            cabecera(self.app, f"¡Hola, {self.usuario.nombre}!", botones),
            ft.Text(DESCRIPCION_ROL[rol] + " " + EXPLICACION_LEER, size=13, color=COLOR_SUAVE),
        ]
        if rol == "Vecino":
            controles.append(self.seccion_notificaciones())
            controles.append(self.seccion_mi_calle())
        if rol == "Propietario":
            controles = controles + self.secciones_propietario()
        if rol == "Autoridad":
            emergencias = self.seccion_emergencias()
            if emergencias:
                controles.append(emergencias)
            controles.append(self.seccion_resumen())
            # Dos columnas independientes en pantallas grandes: sin huecos entre secciones.
            controles.append(
                dos_columnas(
                    [self.seccion_alertas(), self.seccion_comparacion(), self.seccion_cerrados()],
                    [self.seccion_notificaciones(), self.seccion_reclamaciones()],
                )
            )
            # El log de la zona es una tabla ancha: va debajo, a todo el ancho.
            controles.append(self.seccion_incidencias())
        controles.append(self.seccion_bares())
        return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, controls=controles)
