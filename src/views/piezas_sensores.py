"""VISTA: piezas que se repiten en varias pantallas.

    tema(color)             -> estilo común de toda la aplicación (letra, esquinas, botones, ventanas)
    pantalla_acceso(...)    -> fondo de bienvenida del login y del registro
    cabecera(...)           -> foto, título, quién ha entrado, última medida y botones
    seccion(...)            -> tarjeta compacta con un título y lo que se le pase dentro
    dos_columnas(...)       -> reparte secciones en dos columnas sin dejar huecos
    fila_cifras(...)        -> casillas con una cifra grande (lo importante de un vistazo)
    pestanas(app, ...)      -> pestañas: barra con los nombres y el contenido de la elegida
    separados(...)          -> pone una raya fina entre los elementos de una lista
    anchos_sin_huecos(n)    -> ancho de n tarjetas para que la última fila quede llena
    avatar(...)           -> foto de perfil redonda (o las iniciales si no tiene)
    desplegable(...)        -> lista desplegable con sus opciones
    selector_periodo(app)   -> elegir el periodo de los gráficos (hora, 5 horas, día o mes)
    icono_semaforo(color)   -> circulito verde, amarillo o rojo con el estado del bar
    etiqueta_cerrado()      -> cartel "CERRADO TEMPORALMENTE"
    led(color, encendido)   -> un diodo LED (encendido = color vivo; apagado = gris)
    fila_leds(...)          -> los 3 LEDs del bar y los aparatos que están encendidos
    valores_actuales(...)   -> valor de AHORA de cada sensor de un bar (sin historial)
    campo_fecha(...) y campo_hora(...) -> caja para la fecha u hora con calendario o reloj
    confirmar(...)          -> ventanita "¿Seguro que...?" antes de borrar algo
    grafico_lineas(...)     -> cómo ha ido cambiando un sensor, con la hora en el eje
    grafico_barras(...)     -> compara el valor actual de varios bares
    tarjeta_sensor(...)     -> valor, gráfico y estadísticas de un sensor
    tarjetas_sensores(...)  -> las 5 tarjetas de un bar, repartidas sin huecos
    tabla(...) y tabla_incidencias(...) -> tablas de datos y log de incidencias
    pruebas_cierre(...)     -> historial de sensores adjunto a un cierre
    boton_descargar(...)    -> guarda una tabla en un CSV en Descargas
    elegir_imagen(app)      -> abre el explorador para elegir una foto
    ventana(...) y ventana_texto(...) -> ventanitas para escribir (ancho_ventana: su ancho)
    pedir_cierre, pedir_reapertura y pedir_emergencia -> ventanitas de policía y emergencias
    ventana_emergencia(...) -> AVISO DE EMERGENCIA del propietario (bar cerrado o medidas peligrosas)
"""
# "datetime" sirve para leer las fechas de las medidas.
from datetime import datetime, time

# Flet es la librería que dibuja la interfaz gráfica; "canvas" es su lienzo de dibujo.
import flet as ft
import flet.canvas as cv

# MVC: las vistas solo hablan con los CONTROLADORES (nunca importan nada de src/models).
# Nombres y unidades de cada tipo de sensor, periodos de los gráficos y la descarga en CSV.
from src.controllers.sensor_controller import (
    FORMATO_FECHA,
    NOMBRE_SENSOR,
    PERIODOS,
    TIPOS_SENSOR,
    UNIDAD_SENSOR,
    descargar_csv,
)
from src.controllers.vigilancia_controller import (
    CATEGORIA_AUTOMATICA,
    CATEGORIA_OTRO,
    CATEGORIAS_CIERRE,
    CATEGORIAS_EMERGENCIA,
)

# Color de Flet para cada color del semáforo.
COLOR_FLET = {"verde": ft.Colors.GREEN, "amarillo": ft.Colors.AMBER, "rojo": ft.Colors.RED}

# Qué significa cada color del semáforo.
SIGNIFICADO = {"verde": "Todo correcto", "amarillo": "Precaución", "rojo": "Nivel peligroso"}

# Color de Flet para cada LED.
COLOR_LED = {"rojo": ft.Colors.RED, "azul": ft.Colors.BLUE, "verde": ft.Colors.GREEN}

# Color de cada paleta que puede elegir el usuario (ver PALETAS en models/usuario.py).
COLOR_PALETA = {
    "Azul": ft.Colors.BLUE,
    "Verde": ft.Colors.GREEN,
    "Morado": ft.Colors.DEEP_PURPLE,
    "Naranja": ft.Colors.ORANGE,
    "Rosa": ft.Colors.PINK,
    "Turquesa": ft.Colors.TEAL,
}

# Colores que cambian solos con el tema (claro u oscuro) y la paleta del usuario.
COLOR_GRAFICO = ft.Colors.PRIMARY
COLOR_SUAVE = ft.Colors.ON_SURFACE_VARIANT

# Icono de cada tipo de sensor.
ICONO_SENSOR = {
    "temperatura": ft.Icons.THERMOSTAT,
    "humedad": ft.Icons.WATER_DROP,
    "calidad_aire": ft.Icons.AIR,
    "ruido": ft.Icons.VOLUME_UP,
    "aforo": ft.Icons.GROUPS,
}

# Cuántas medidas salen en las tablas de las tarjetas y cuántos puntos como mucho en un gráfico.
MEDIDAS_EN_TABLA = 8
MAXIMO_PUNTOS = 120


# Lo que se cuenta en la pantalla de bienvenida (login y registro): (icono, texto).
VENTAJAS = [
    (ft.Icons.SENSORS, "Sensores de ruido, aforo, aire, temperatura y humedad en tiempo real"),
    (ft.Icons.LOCAL_POLICE, "Avisos a la policía y verificación de los locales nuevos"),
    (ft.Icons.FORUM, "Foro del barrio, planes y reservas en los bares"),
]

# Con la ventana más estrecha que esto, la bienvenida enseña solo el formulario (móvil).
ANCHO_BIENVENIDA = 800


# ----------------------------------------------------------------------
# ESTILO GENERAL
# ----------------------------------------------------------------------
def tema(color):
    """El estilo de toda la aplicación: colores calculados a partir de "color", esquinas
    redondeadas en tarjetas, botones y ventanas, y avisos flotantes. Lo usa App.aplicar_aspecto()."""
    redondo = ft.RoundedRectangleBorder(radius=12)
    botones = ft.ButtonStyle(shape=redondo, padding=ft.Padding.symmetric(horizontal=18, vertical=12),
                             text_style=ft.TextStyle(size=14, weight=ft.FontWeight.W_600))
    return ft.Theme(
        # Flet calcula todos los colores a partir de uno.
        color_scheme_seed=color,
        # Letra: "Segoe UI" en Windows (las demás usan la suya). Tiene negrita de verdad y se lee muy bien.
        font_family="Segoe UI",
        # COMPACT: botones y cajas más pequeños, caben más cosas en pantalla.
        visual_density=ft.VisualDensity.COMPACT,
        card_theme=ft.CardTheme(elevation=1, shape=ft.RoundedRectangleBorder(radius=16)),
        dialog_theme=ft.DialogTheme(shape=ft.RoundedRectangleBorder(radius=20)),
        filled_button_theme=ft.FilledButtonTheme(style=botones),
        outlined_button_theme=ft.OutlinedButtonTheme(style=botones),
        snackbar_theme=ft.SnackBarTheme(behavior=ft.SnackBarBehavior.FLOATING, shape=redondo),
        # Rayas de separación finas y del color suave de la paleta.
        divider_theme=ft.DividerTheme(color=ft.Colors.OUTLINE_VARIANT, thickness=1, space=12),
    )


def separados(controles):
    """Pone una raya fina entre cada control de la lista (para listas de avisos, alertas...)."""
    resultado = []
    for posicion, control in enumerate(controles):
        if posicion > 0:
            resultado.append(ft.Divider(height=1))
        resultado.append(control)
    return resultado


def pantalla_acceso(app, formulario):
    """Login y registro: a la izquierda la bienvenida (color de la marca) y a la derecha el formulario.

    En ventanas estrechas (móvil) solo sale el formulario.
    """
    tarjeta = ft.Card(
        elevation=4,
        content=ft.Container(padding=28, width=380, content=formulario),
    )
    lado_formulario = ft.Container(expand=True, alignment=ft.Alignment.CENTER, padding=16, content=tarjeta)
    if (app.page.width or 1000) < ANCHO_BIENVENIDA:
        return lado_formulario
    ventajas = []
    for icono, texto in VENTAJAS:
        ventajas.append(
            ft.Row(
                spacing=12,
                controls=[
                    ft.Container(
                        width=40, height=40, border_radius=20, alignment=ft.Alignment.CENTER,
                        bgcolor=ft.Colors.with_opacity(0.18, ft.Colors.WHITE),
                        content=ft.Icon(icono, color=ft.Colors.WHITE, size=22),
                    ),
                    ft.Text(texto, color=ft.Colors.WHITE, size=15, expand=True),
                ],
            )
        )
    bienvenida = ft.Container(
        expand=True,
        padding=48,
        # Degradado con los colores de la paleta: se ve bien en claro y en oscuro.
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=[ft.Colors.PRIMARY, ft.Colors.TERTIARY],
        ),
        content=ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=18,
            controls=[
                ft.Icon(ft.Icons.SENSORS, size=56, color=ft.Colors.WHITE),
                ft.Text("Bajos de Argüelles", size=34, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                ft.Text("Monitorización ambiental del barrio: un ocio seguro para los bares y "
                        "un descanso tranquilo para los vecinos.", size=16, color=ft.Colors.WHITE),
                ft.Container(height=8),
            ] + ventajas,
        ),
    )
    return ft.Row(expand=True, spacing=0, vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                  controls=[bienvenida, lado_formulario])


# ----------------------------------------------------------------------
# PIEZAS GENERALES
# ----------------------------------------------------------------------
def avatar(foto, nombre, radio=20):
    """Foto de perfil redonda. Si no hay foto, salen las iniciales del nombre."""
    iniciales = ""
    for palabra in nombre.split()[:2]:
        iniciales = iniciales + palabra[0].upper()
    return ft.CircleAvatar(
        radius=radio,
        foreground_image_src=foto or None,
        bgcolor=ft.Colors.PRIMARY_CONTAINER,
        color=ft.Colors.ON_PRIMARY_CONTAINER,
        content=ft.Text(iniciales, size=radio * 0.7),
    )


def cabecera(app, titulo, botones):
    """Parte de arriba de las pantallas: foto, título, quién ha entrado, última medida y botones."""
    usuario = app.usuario
    quien = f"{usuario.nombre} · {usuario.rol}"
    # Cada rol tiene solo uno de estos tres datos; los otros están vacíos.
    for dato in (usuario.codigo_negocio, usuario.id_policial, usuario.calle):
        if dato:
            quien = f"{quien} · {dato}"
    botones = list(botones)
    if usuario.rol in ("Vecino", "Propietario"):
        botones.append(
            ft.FilledButton(
                "Emergencia",
                icon=ft.Icons.SOS,
                style=ft.ButtonStyle(bgcolor=ft.Colors.RED, color=ft.Colors.WHITE),
                on_click=lambda evento: pedir_emergencia(app),
            )
        )
    # Hora de la última medida: en una "pastilla" a la derecha (o debajo del nombre en el móvil).
    hora = ft.Row(tight=True, spacing=6, controls=[ft.Icon(ft.Icons.SCHEDULE, size=14, color=COLOR_SUAVE),
                                                   ft.Text(app.texto_actualizacion(), size=12, color=COLOR_SUAVE)])
    textos = [
        ft.Text(titulo, size=22, weight=ft.FontWeight.BOLD, color=ft.Colors.ON_PRIMARY_CONTAINER),
        ft.Text(quien, size=13, color=COLOR_SUAVE),
    ]
    fila = [avatar(usuario.foto, usuario.nombre, 24), ft.Column(spacing=0, expand=True, controls=textos)]
    if (app.page.width or 1000) < ANCHO_BIENVENIDA:
        textos.append(hora)
    else:
        fila.append(ft.Container(padding=ft.Padding.symmetric(horizontal=10, vertical=6), border_radius=20,
                                 bgcolor=ft.Colors.SURFACE, content=hora))
    # Franja de arriba con un degradado suave de la paleta del usuario.
    franja = ft.Container(
        padding=ft.Padding.symmetric(horizontal=16, vertical=12),
        border_radius=18,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.CENTER_LEFT,
            end=ft.Alignment.CENTER_RIGHT,
            colors=[ft.Colors.PRIMARY_CONTAINER, ft.Colors.SURFACE_CONTAINER_LOW],
        ),
        content=ft.Row(controls=fila),
    )
    return ft.Column(
        spacing=8,
        controls=[
            franja,
            # wrap=True baja los botones a otra línea si no caben (móvil).
            # CENTER: los botones y los desplegables quedan alineados por el centro.
            ft.Row(wrap=True, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=botones),
        ],
    )


def dos_columnas(izquierda, derecha, ancho_izquierda=6):
    """Reparte secciones en DOS columnas que no dependen la una de la otra.

    Así una sección corta no deja un hueco al lado de una larga: cada columna
    va apilando sus secciones. En pantallas estrechas (móvil) quedan una debajo de otra.
    "ancho_izquierda" son las partes (de 12) de la columna izquierda: 6 = mitad y mitad.
    """
    return ft.ResponsiveRow(
        vertical_alignment=ft.CrossAxisAlignment.START,
        controls=[
            ft.Column(col={"xs": 12, "lg": ancho_izquierda}, spacing=0, controls=izquierda),
            ft.Column(col={"xs": 12, "lg": 12 - ancho_izquierda}, spacing=0, controls=derecha),
        ],
    )



def anchos_sin_huecos(cantidad):
    """El ancho ("col") de cada tarjeta de una lista para que NO quede ningún hueco al final.

    Una fila tiene 12 partes:
        pantalla grande -> 3 tarjetas por fila (4 partes cada una)
        tablet          -> 2 por fila (6 partes)
        móvil           -> 1 por fila (12 partes)
    Las tarjetas que se quedan solas en la última fila se ensanchan hasta llenarla.
    Ejemplo con 5: en pantalla grande, 3 arriba y 2 más anchas abajo.
    """
    anchos = []
    # % da el resto de la división: cuántas tarjetas sobran en la última fila.
    sobran_grande = cantidad % 3
    sobran_tablet = cantidad % 2
    for posicion in range(cantidad):
        grande = 4
        if sobran_grande > 0 and posicion >= cantidad - sobran_grande:
            # 1 sola -> 12 partes; 2 -> 6 partes cada una.
            grande = 12 // sobran_grande
        tablet = 6
        if sobran_tablet > 0 and posicion == cantidad - 1:
            tablet = 12
        anchos.append({"xs": 12, "md": tablet, "lg": grande})
    return anchos


def seccion(titulo, controles, icono, col=None):
    """Tarjeta compacta con un título y lo que se le pase dentro.

    "titulo" puede ser un texto o un ft.Text (para poder cambiarlo después).
    "col" es el ancho dentro de un ResponsiveRow (ejemplo {"md": 6}: media pantalla).
    """
    if isinstance(titulo, str):
        titulo = ft.Text(titulo, size=17, weight=ft.FontWeight.BOLD, expand=True)
    # El icono va dentro de un circulito del color de la paleta.
    circulo = ft.Container(
        width=36, height=36, border_radius=18, alignment=ft.Alignment.CENTER,
        bgcolor=ft.Colors.PRIMARY_CONTAINER,
        content=ft.Icon(icono, size=19, color=ft.Colors.ON_PRIMARY_CONTAINER),
    )
    titulo_con_icono = ft.Row(spacing=12, controls=[circulo, titulo])
    # Una raya separa el título de lo de dentro.
    return ft.Card(
        col=col,
        margin=ft.Margin.all(6),
        content=ft.Container(
            padding=ft.Padding.symmetric(horizontal=18, vertical=16),
            content=ft.Column(spacing=12, controls=[titulo_con_icono, ft.Divider(height=4)] + controles),
        ),
    )



def fila_cifras(cifras):
    """Fila de casillas con una CIFRA GRANDE cada una (lo más importante de un vistazo).

    "cifras" es una lista de (título, cifra, icono, color, detalle). Ejemplo:
    ("Aforo", "32 / 80", ft.Icons.GROUPS, ft.Colors.PRIMARY, "40 % ocupado").
    En pantalla grande van todas en una fila; en tablet de 2 o 3 por fila y en el móvil de 2 en 2.
    """
    cantidad = len(cifras)
    # Tablet: 2 por fila si son 4 (así no sobra ninguna), y 3 por fila si no.
    tablet = 6 if cantidad == 4 else 4
    casillas = []
    for titulo, cifra, icono, color, detalle in cifras:
        casillas.append(
            ft.Container(
                col={"xs": 6, "md": tablet, "lg": 12 // cantidad},
                padding=ft.Padding.symmetric(horizontal=16, vertical=14),
                border_radius=16,
                bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
                border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                content=ft.Column(
                    spacing=4,
                    controls=[
                        ft.Row(spacing=8, controls=[
                            # Circulito suave del color de la casilla, con su icono.
                            ft.Container(width=30, height=30, border_radius=15, alignment=ft.Alignment.CENTER,
                                         bgcolor=ft.Colors.with_opacity(0.15, color),
                                         content=ft.Icon(icono, size=17, color=color)),
                            # Hasta 2 líneas para que no se corte; si aun así no cabe, el tooltip lo enseña entero.
                            ft.Text(titulo, size=13, color=COLOR_SUAVE, expand=True,
                                    max_lines=2, overflow=ft.TextOverflow.ELLIPSIS, tooltip=titulo),
                        ]),
                        ft.Text(cifra, size=24, weight=ft.FontWeight.BOLD, max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS, tooltip=cifra),
                        ft.Text(detalle, size=12, color=COLOR_SUAVE, max_lines=2,
                                overflow=ft.TextOverflow.ELLIPSIS, tooltip=detalle),
                    ],
                ),
            )
        )
    return ft.ResponsiveRow(spacing=10, run_spacing=10, controls=casillas)


def pestanas(app, opciones):
    """Pestañas: una barra con los nombres y, debajo, lo de la pestaña elegida a todo el ancho.

    "opciones" es una lista de (clave, texto, icono, controles). Se construyen TODAS y solo se
    enseña la elegida, así cambiar de pestaña es instantáneo y no se pierde lo escrito.
    La elegida se guarda en app.pestana para que siga igual al recargar (cada 5 minutos).
    """
    claves = [opcion[0] for opcion in opciones]
    if app.pestana not in claves:
        app.pestana = claves[0]
    botones = []
    cuerpos = []

    def pintar():
        """Resalta la pestaña elegida (raya de color debajo) y enseña solo su contenido."""
        for posicion, clave in enumerate(claves):
            elegida = clave == app.pestana
            boton = botones[posicion]
            boton.border = ft.Border.only(bottom=ft.BorderSide(3, ft.Colors.PRIMARY if elegida
                                                               else ft.Colors.TRANSPARENT))
            icono, texto = boton.content.controls
            icono.color = ft.Colors.PRIMARY if elegida else COLOR_SUAVE
            texto.color = ft.Colors.PRIMARY if elegida else COLOR_SUAVE
            texto.weight = ft.FontWeight.BOLD if elegida else ft.FontWeight.W_500
            cuerpos[posicion].visible = elegida

    def elegir(clave):
        app.pestana = clave
        pintar()
        app.page.update()

    for clave, texto, icono, controles in opciones:
        botones.append(
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=16, vertical=12),
                ink=True,
                # "clave=clave" guarda la clave de ESTA pestaña (si no, todas abrirían la última).
                on_click=lambda evento, clave=clave: elegir(clave),
                content=ft.Row(tight=True, spacing=8, controls=[ft.Icon(icono, size=18), ft.Text(texto, size=14)]),
            )
        )
        cuerpos.append(ft.Column(spacing=12, controls=controles))
    pintar()
    barra = ft.Container(
        border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
        # scroll: en el móvil, si no caben, la barra se desliza de lado.
        content=ft.Row(spacing=0, scroll=ft.ScrollMode.AUTO, controls=botones),
    )
    return ft.Column(spacing=14, controls=[barra] + cuerpos)


def desplegable(titulo, opciones, elegida, al_elegir=None, ancho=240):
    """Desplegable. "opciones" es un diccionario {valor: texto que se ve}."""
    lista = []
    for valor in opciones:
        lista.append(ft.DropdownOption(key=valor, text=opciones[valor]))
    return ft.Dropdown(label=titulo, width=ancho, dense=True, options=lista, value=elegida, on_select=al_elegir)


def opciones_locales(app, con_ninguno=None):
    """Opciones {código: nombre} con todos los locales, para un desplegable."""
    opciones = {}
    if con_ninguno:
        opciones[""] = con_ninguno
    for local in app.local_controller.listar():
        opciones[local.codigo] = f"{local.nombre} ({local.codigo})"
    return opciones


def selector_periodo(app):
    """Desplegable para elegir el periodo de TODOS los gráficos de la pantalla."""
    opciones = {}
    for clave in PERIODOS:
        opciones[clave] = PERIODOS[clave][0]

    def cambiar(evento):
        app.periodo = evento.control.value
        app.recargar()

    return desplegable("Periodo de los gráficos", opciones, app.periodo, cambiar, 220)


def icono_semaforo(color, tamano=24):
    """Circulito del color del estado del bar. Al pasar el ratón explica qué significa."""
    return ft.Icon(ft.Icons.CIRCLE, color=COLOR_FLET[color], size=tamano, tooltip=SIGNIFICADO[color])


def etiqueta_cerrado():
    """Cartel que se pone en los bares cerrados por la policía."""
    return ft.Container(
        bgcolor=ft.Colors.BLACK,
        padding=6,
        border_radius=6,
        content=ft.Row(
            tight=True,
            controls=[
                ft.Icon(ft.Icons.LOCK, color=ft.Colors.WHITE, size=16),
                ft.Text("CERRADO TEMPORALMENTE", color=ft.Colors.WHITE, size=13, weight=ft.FontWeight.BOLD),
            ],
        ),
    )


def estado_bar(app, codigo):
    """Semáforo del bar, qué significa y, si está cerrado, el cartel."""
    color = app.sensor_controller.color_bar(codigo)
    controles = [icono_semaforo(color), ft.Text(SIGNIFICADO[color])]
    if app.vigilancia_controller.cierre_activo(codigo):
        controles.append(etiqueta_cerrado())
    return ft.Row(wrap=True, controls=controles)


def led(color, encendido, tamano=30):
    """Un diodo LED redondo."""
    if encendido:
        relleno = COLOR_LED[color]
        # La sombra del mismo color hace que parezca que brilla.
        brillo = ft.BoxShadow(blur_radius=14, spread_radius=1, color=COLOR_LED[color])
    else:
        relleno = ft.Colors.OUTLINE_VARIANT
        brillo = None
    return ft.Container(
        width=tamano,
        height=tamano,
        border_radius=tamano / 2,
        bgcolor=relleno,
        shadow=brillo,
        border=ft.Border.all(2, COLOR_LED[color]),
    )


def fila_leds(app, codigo, tamano):
    """Los 3 LEDs de un bar y, debajo, los aparatos que están encendidos ahora."""
    leds = app.sensor_controller.leds(codigo)
    controles = []
    for color, nombre in (("rojo", "Temperatura"), ("azul", "Humedad"), ("verde", "Aire")):
        controles.append(ft.Row(tight=True, controls=[led(color, leds[color], tamano), ft.Text(nombre, size=13)]))
    encendidos = app.sensor_controller.aparatos_encendidos(codigo)
    if encendidos:
        aparatos = ft.Text("Encendidos: " + ", ".join(encendidos), weight=ft.FontWeight.BOLD, size=13)
    else:
        aparatos = ft.Text("Ningún aparato encendido.", color=COLOR_SUAVE, size=13)
    return ft.Column(spacing=4, controls=[ft.Row(wrap=True, controls=controles), aparatos])


def valores_actuales(app, codigo, grande=False):
    """El valor de AHORA de cada sensor de un bar, con su semáforo (sin gráficos ni historial).

    Es lo que ven los vecinos.
        grande=False -> una lista de 5 líneas (icono, nombre, valor y semáforo) que ocupa
                        todo el ancho de la tarjeta (para las tarjetas pequeñas de los bares).
        grande=True  -> 5 casillas grandes en una fila (2 por fila en el móvil).
    """
    sensores = app.sensor_controller
    if not grande:
        lineas = []
        for tipo in TIPOS_SENSOR:
            valor = sensores.valor(codigo, tipo)
            color = sensores.color_sensor(codigo, tipo, valor)
            lineas.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=8, vertical=5),
                    border_radius=8,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    tooltip=SIGNIFICADO[color],
                    content=ft.Row(
                        spacing=8,
                        controls=[
                            ft.Icon(ICONO_SENSOR[tipo], size=16, color=ft.Colors.PRIMARY),
                            # expand=True: el nombre ocupa el sitio libre y empuja el valor a la derecha.
                            ft.Text(NOMBRE_SENSOR[tipo], size=13, expand=True),
                            ft.Text(f"{valor} {UNIDAD_SENSOR[tipo]}", size=13, weight=ft.FontWeight.BOLD),
                            icono_semaforo(color, 12),
                        ],
                    ),
                )
            )
        return ft.Column(spacing=4, controls=lineas)
    casillas = []
    for tipo in TIPOS_SENSOR:
        valor = sensores.valor(codigo, tipo)
        color = sensores.color_sensor(codigo, tipo, valor)
        casillas.append(
            ft.Container(
                # La fila tiene 10 partes: 5 casillas de 2 partes en pantalla ancha y 2 por fila en el móvil.
                col={"xs": 5, "md": 2},
                padding=10,
                border_radius=10,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Column(
                    spacing=2,
                    controls=[
                        ft.Row(
                            spacing=4,
                            controls=[
                                ft.Icon(ICONO_SENSOR[tipo], size=18, color=ft.Colors.PRIMARY),
                                ft.Text(NOMBRE_SENSOR[tipo], size=13, expand=True),
                                icono_semaforo(color, 14),
                            ],
                        ),
                        ft.Text(f"{valor} {UNIDAD_SENSOR[tipo]}", size=20, weight=ft.FontWeight.BOLD),
                        ft.Text(SIGNIFICADO[color], size=12, color=COLOR_SUAVE),
                    ],
                ),
            )
        )
    return ft.ResponsiveRow(columns=10, spacing=6, run_spacing=6, controls=casillas)


def aviso(app, texto):
    """Mensaje corto que aparece abajo unos segundos."""
    app.page.show_dialog(ft.SnackBar(ft.Text(texto)))


# ----------------------------------------------------------------------
# GRÁFICOS
# ----------------------------------------------------------------------
def leer_fecha(texto):
    return datetime.strptime(texto, FORMATO_FECHA)


def grafico_lineas(medidas, limites):
    """Línea con las medidas de un sensor (nos las dan de la más nueva a la más antigua).

    El eje horizontal es el TIEMPO: cada punto se coloca según su fecha, y debajo
    salen 5 marcas con la hora (o el día, si el gráfico abarca más de 2 días).
    """
    if len(medidas) < 2:
        return ft.Text("Todavía no hay medidas suficientes para el gráfico.")
    medidas = list(reversed(medidas))
    # Si hay muchas (el último mes), nos quedamos con unas MAXIMO_PUNTOS repartidas y la última.
    if len(medidas) > MAXIMO_PUNTOS:
        paso = len(medidas) / MAXIMO_PUNTOS
        medidas = [medidas[int(i * paso)] for i in range(MAXIMO_PUNTOS)] + [medidas[-1]]
    valores = []
    momentos = []
    for medida in medidas:
        valores.append(medida["valor"])
        momentos.append(leer_fecha(medida["fecha"]))
    # La altura del gráfico va del menor al mayor, contando también los límites.
    menor = min(valores + list(limites.values()))
    mayor = max(valores + list(limites.values()))
    if mayor == menor:
        mayor = menor + 1
    # Segundos entre la primera y la última medida.
    total = (momentos[-1] - momentos[0]).total_seconds()

    def posicion(i):
        """De 0 (primera medida) a 1 (última), según su hora. Si todas tienen la misma hora, en orden."""
        if total == 0:
            return i / (len(valores) - 1)
        return (momentos[i] - momentos[0]).total_seconds() / total

    def dibujar(ancho, alto):
        """Devuelve las líneas del gráfico para ese tamaño."""

        # Pasa un valor a su altura en el dibujo (en pantalla, y=0 está arriba).
        def altura(valor):
            return 6 + (alto - 12) * (mayor - valor) / (mayor - menor)

        def x(i):
            return 6 + (ancho - 12) * posicion(i)

        formas = []
        # 1. Los límites: líneas discontinuas.
        for nombre in limites:
            color = COLOR_FLET["rojo"] if nombre.startswith("peligro") else COLOR_FLET["amarillo"]
            lapiz = ft.Paint(color=color, stroke_width=1.5, stroke_dash_pattern=[6, 4])
            formas.append(cv.Line(0, altura(limites[nombre]), ancho, altura(limites[nombre]), paint=lapiz))
        # 2. Las medidas: un trocito de línea entre cada una y la siguiente.
        lapiz = ft.Paint(color=COLOR_GRAFICO, stroke_width=2, stroke_cap=ft.StrokeCap.ROUND)
        for i in range(len(valores) - 1):
            formas.append(cv.Line(x(i), altura(valores[i]), x(i + 1), altura(valores[i + 1]), paint=lapiz))
        # 3. Un punto en la última medida.
        formas.append(cv.Circle(x(len(valores) - 1), altura(valores[-1]), 4, paint=ft.Paint(color=COLOR_GRAFICO)))
        return formas

    def cambiar_tamano(evento):
        # Flet avisa del tamaño real del lienzo: lo volvemos a dibujar a esa medida.
        lienzo.shapes = dibujar(evento.width, evento.height)
        lienzo.update()

    # 5 marcas de tiempo repartidas por igual entre la primera y la última medida.
    formato = "%H:%M" if total <= 2 * 24 * 3600 else "%d/%m"
    marcas = []
    for parte in range(5):
        momento = momentos[0] + (momentos[-1] - momentos[0]) * parte / 4
        marcas.append(ft.Text(momento.strftime(formato), size=11, color=COLOR_SUAVE))

    lienzo = cv.Canvas(shapes=dibujar(260, 120), on_resize=cambiar_tamano, expand=True)
    return ft.Column(
        spacing=2,
        controls=[
            ft.Row(
                height=120,
                controls=[
                    # Números de la izquierda: el mayor arriba y el menor abajo.
                    ft.Column(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[ft.Text(f"{mayor:g}", size=11), ft.Text(f"{menor:g}", size=11)],
                    ),
                    lienzo,
                ],
            ),
            # Horas (o días) debajo del gráfico.
            ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=marcas),
            ft.Text(f"Última medida: {medidas[-1]['fecha'][8:10]}/{medidas[-1]['fecha'][5:7]} a las "
                    f"{medidas[-1]['fecha'][11:]}", size=11, color=COLOR_SUAVE),
        ],
    )


def grafico_barras(filas, unidad="", limites=None):
    """Una barra por bar, del color de su semáforo. Cada fila es (nombre, valor, color del semáforo).

    Si se dan los límites, las barras se miden contra el nivel de peligro (una barra
    llena = peligro) y debajo salen los límites y la media de la zona.
    """
    mayor = 0
    total = 0
    for nombre, valor, color in filas:
        mayor = max(mayor, valor)
        total = total + valor
    if limites:
        mayor = max(mayor, limites["peligro"])
    barras = []
    for nombre, valor, color in filas:
        barras.append(
            ft.Row(
                controls=[
                    icono_semaforo(color, 14),
                    ft.Text(nombre, width=110, size=13, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
                            tooltip=nombre),
                    # value va de 0 (vacía) a 1 (llena). Si todos valen 0, queda vacía.
                    ft.ProgressBar(
                        value=valor / mayor if mayor else 0,
                        color=COLOR_FLET[color],
                        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                        bar_height=14,
                        border_radius=7,
                        expand=True,
                    ),
                    ft.Text(f"{valor:g} {unidad}", width=90, size=13, weight=ft.FontWeight.BOLD),
                ]
            )
        )
    if filas and limites:
        barras.append(
            ft.Text(
                f"Media de la zona: {round(total / len(filas), 1):g} {unidad} · "
                f"Precaución: más de {limites['precaucion']:g} · Peligro: más de {limites['peligro']:g} "
                "(barra llena = nivel de peligro)",
                size=12,
                color=COLOR_SUAVE,
            )
        )
    return ft.Column(spacing=4, controls=barras)


# ----------------------------------------------------------------------
# PIEZAS CON DATOS
# ----------------------------------------------------------------------
def tarjetas_sensores(app, codigo, con_tabla=False):
    """Las 5 tarjetas de los sensores de un bar, sin huecos (ver anchos_sin_huecos)."""
    anchos = anchos_sin_huecos(len(TIPOS_SENSOR))
    tarjetas = []
    # enumerate() da la posición (0, 1, 2...) de cada tipo de sensor.
    for posicion, tipo in enumerate(TIPOS_SENSOR):
        tarjetas.append(tarjeta_sensor(app, codigo, tipo, con_tabla, anchos[posicion]))
    return ft.ResponsiveRow(spacing=0, run_spacing=0, controls=tarjetas)


def tarjeta_sensor(app, codigo, tipo, con_tabla=False, col=None):
    """Un sensor: valor actual, gráfico del periodo elegido, estadísticas y, si se pide, tabla."""
    sensores = app.sensor_controller
    unidad = UNIDAD_SENSOR[tipo]
    valor = sensores.valor(codigo, tipo)
    color = sensores.color_sensor(codigo, tipo, valor)
    limites = sensores.limites(codigo, tipo)
    medidas = sensores.medidas_periodo(app.periodo, codigo, tipo)

    estado = SIGNIFICADO[color]
    if tipo == "calidad_aire":
        estado = f"{estado} (calidad {sensores.calidad_aire(valor)})"
    controles = [
        ft.Row(
            controls=[
                ft.Icon(ICONO_SENSOR[tipo], color=ft.Colors.PRIMARY),
                ft.Text(NOMBRE_SENSOR[tipo], weight=ft.FontWeight.BOLD, expand=True),
                icono_semaforo(color, 18),
            ]
        ),
        ft.Row(
            wrap=True,
            controls=[ft.Text(f"{valor} {unidad}", size=24, weight=ft.FontWeight.BOLD), ft.Text(estado, size=13)],
        ),
        ft.Divider(height=4),
        grafico_lineas(medidas, limites),
    ]
    resumen = sensores.estadisticas(medidas)
    if resumen:
        minimo, media, maximo = resumen
        controles.append(ft.Divider(height=4))
        controles.append(ft.Text(f"Mínimo {minimo} · Media {media} · Máximo {maximo}", size=13,
                                 weight=ft.FontWeight.W_600))
    # Explicación de las líneas discontinuas.
    precaucion = f"más de {limites['precaucion']:g}"
    peligro = f"más de {limites['peligro']:g}"
    if "peligro_minimo" in limites:
        precaucion = f"{precaucion} o menos de {limites['precaucion_minima']:g}"
        peligro = f"{peligro} o menos de {limites['peligro_minimo']:g}"
    controles.append(
        ft.Text(
            f"{PERIODOS[app.periodo][0]}: {len(medidas)} medidas. Amarillo, precaución: {precaucion}. "
            f"Rojo, peligro: {peligro}.",
            size=12,
            color=COLOR_SUAVE,
        )
    )
    if con_tabla:
        filas = []
        for medida in medidas[:MEDIDAS_EN_TABLA]:
            color_medida = sensores.color_sensor(codigo, tipo, medida["valor"])
            filas.append([medida["fecha"], f"{medida['valor']} {unidad}", SIGNIFICADO[color_medida]])
        controles.append(tabla(["Fecha", "Valor", "Estado"], filas))
    if col is None:
        # 1 tarjeta por fila en móvil, 2 en tablet, 3 en pantalla grande.
        col = {"xs": 12, "md": 6, "lg": 4}
    return ft.Card(
        col=col,
        margin=ft.Margin.all(5),
        content=ft.Container(padding=14, content=ft.Column(spacing=8, controls=controles)),
    )


def tabla(titulos, filas):
    """Tabla de textos que ocupa TODO el ancho de su tarjeta (sin huecos a la derecha).

    Cada columna es más o menos ancha según lo largos que sean sus textos;
    los textos que no caben bajan a la línea siguiente.
    """
    # 1. Peso de cada columna (de 2 a 6): cuanto más largos sus textos, más ancha.
    #    Ejemplo: una fecha "2026-12-04 18:01" (16 letras) pesa 4; una descripción larga, 6.
    pesos = []
    for columna in range(len(titulos)):
        largo = len(titulos[columna])
        # Basta con mirar las 50 primeras filas.
        for fila in filas[:50]:
            largo = max(largo, len(str(fila[columna])))
        pesos.append(min(6, 2 + largo // 8))

    # 2. Una línea de la tabla: un texto por columna y una raya debajo.
    def linea(textos, es_titulo):
        celdas = []
        for columna in range(len(textos)):
            celdas.append(
                ft.Text(
                    str(textos[columna]),
                    size=13,
                    # expand=peso: la columna se lleva esa parte del ancho.
                    expand=pesos[columna],
                    weight=ft.FontWeight.BOLD if es_titulo else None,
                )
            )
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=8, vertical=8),
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST if es_titulo else None,
            border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
            content=ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.START, controls=celdas),
        )

    # 3. La fila de títulos y después una línea por fila.
    lineas = [linea(titulos, True)]
    for fila in filas:
        lineas.append(linea(fila, False))
    return ft.Column(spacing=0, controls=lineas)


def filas_incidencias(app, incidencias):
    """Las incidencias como filas de texto (para la tabla y para el CSV)."""
    filas = []
    for incidencia in incidencias:
        filas.append(
            [
                incidencia["fecha"],
                app.local_controller.nombre_de(incidencia["local"]),
                incidencia["tipo"],
                incidencia["autor"],
                incidencia["descripcion"],
            ]
        )
    return filas


TITULOS_INCIDENCIAS = ["Fecha", "Local", "Tipo", "Autor", "Descripción"]


def tabla_incidencias(app, incidencias):
    """Log de incidencias (de un bar o de toda la zona)."""
    if not incidencias:
        return ft.Text("No hay incidencias.")
    return tabla(TITULOS_INCIDENCIAS, filas_incidencias(app, incidencias))


def pruebas_cierre(app, cierre):
    """Historial de los sensores que la policía adjuntó a un cierre (gráfico y estadísticas)."""
    controles = []
    pruebas = app.vigilancia_controller.evidencia(cierre)
    for posicion, prueba in enumerate(pruebas):
        tipo = prueba["tipo"]
        medidas = prueba["medidas"]
        limites = app.sensor_controller.limites(cierre["local"], tipo)
        resumen = app.sensor_controller.estadisticas(medidas)
        texto = f"{NOMBRE_SENSOR[tipo]} ({UNIDAD_SENSOR[tipo]})"
        if resumen:
            texto = f"{texto} · mínimo {resumen[0]} · media {resumen[1]} · máximo {resumen[2]}"
        # Dos gráficos por fila; si el último se queda solo, ocupa todo el ancho (sin hueco al lado).
        ultimo_solo = posicion == len(pruebas) - 1 and len(pruebas) % 2 == 1
        controles.append(
            ft.Container(
                col={"xs": 12, "md": 12 if ultimo_solo else 6},
                padding=8,
                border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                border_radius=8,
                content=ft.Column(
                    spacing=4,
                    controls=[ft.Text(texto, size=13, weight=ft.FontWeight.BOLD), grafico_lineas(medidas, limites)],
                ),
            )
        )
    if not controles:
        return []
    return [
        ft.Text("Pruebas adjuntas por la policía (historial de sensores):", weight=ft.FontWeight.BOLD),
        ft.ResponsiveRow(controls=controles),
    ]


def boton_descargar(app, texto, nombre, titulos, sacar_filas):
    """Botón que guarda una tabla en un CSV (carpeta Descargas). sacar_filas() devuelve las filas."""

    def descargar(evento):
        # Guardar el archivo es trabajo del controlador; la vista solo avisa de dónde ha quedado.
        ruta = descargar_csv(nombre, titulos, sacar_filas())
        aviso(app, f"Descargado en {ruta}")

    return ft.OutlinedButton(texto, icon=ft.Icons.DOWNLOAD, on_click=descargar)


async def elegir_imagen(app):
    """Abre el explorador de archivos para elegir una imagen. Devuelve sus bytes o None."""
    # Se guarda en app para que no se pierda mientras el explorador está abierto.
    app.selector_archivos = ft.FilePicker()
    archivos = await app.selector_archivos.pick_files(
        dialog_title="Elige una imagen", file_type=ft.FilePickerFileType.IMAGE, with_data=True
    )
    if not archivos:
        return None
    archivo = archivos[0]
    if archivo.bytes:
        return archivo.bytes
    if archivo.path:
        with open(archivo.path, "rb") as datos:
            return datos.read()
    return None


def campo_fecha(app, etiqueta, ancho=190):
    """Caja para un día "dd/mm/aaaa" con un botón que abre el CALENDARIO.

    Devuelve la caja (para leer su .value) y la fila con la caja y el botón (para ponerla en pantalla).
    """
    caja = ft.TextField(label=etiqueta, width=ancho, dense=True, hint_text="dd/mm/aaaa")

    def elegido(evento):
        # El calendario devuelve una fecha; la escribimos en la caja como dd/mm/aaaa.
        if evento.control.value:
            caja.value = evento.control.value.strftime("%d/%m/%Y")
            app.page.update()

    def abrir(evento):
        app.page.show_dialog(ft.DatePicker(first_date=datetime.now(), on_change=elegido,
                                           help_text=etiqueta, cancel_text="Cancelar", confirm_text="Aceptar"))

    boton = ft.IconButton(ft.Icons.CALENDAR_MONTH, tooltip="Elegir en el calendario", on_click=abrir)
    return caja, ft.Row(tight=True, spacing=0, controls=[caja, boton])


def campo_hora(app, etiqueta, ancho=130):
    """Caja para una hora "hh:mm" con un botón que abre el RELOJ. Devuelve la caja y la fila."""
    caja = ft.TextField(label=etiqueta, width=ancho, dense=True, hint_text="hh:mm")

    def elegida(evento):
        if evento.control.value:
            caja.value = evento.control.value.strftime("%H:%M")
            app.page.update()

    def abrir(evento):
        app.page.show_dialog(ft.TimePicker(value=time(21, 0), on_change=elegida, help_text=etiqueta,
                                           cancel_text="Cancelar", confirm_text="Aceptar"))

    boton = ft.IconButton(ft.Icons.SCHEDULE, tooltip="Elegir en el reloj", on_click=abrir)
    return caja, ft.Row(tight=True, spacing=0, controls=[caja, boton])


# ----------------------------------------------------------------------
# VENTANITAS
# ----------------------------------------------------------------------
def confirmar(app, titulo, texto, texto_boton, al_aceptar):
    """Pregunta "¿Seguro...?" antes de hacer algo que no se puede deshacer.

    "al_aceptar" es una función sin datos que hace la acción y devuelve "" o el error.
    """
    ventana(app, titulo, [ft.Text(texto)], texto_boton, al_aceptar)


def ancho_ventana(app):
    """Ancho de lo de dentro de las ventanitas: 460, o menos si la ventana es más estrecha (móvil)."""
    return min(460, (app.page.width or 460) - 80)


def ventana(app, titulo, controles, texto_boton, al_aceptar):
    """Abre una ventanita con los controles que se le pasen.

    "al_aceptar" es una función sin datos que devuelve "" si todo ha ido bien, o
    un mensaje de error. Si hay error, se muestra y la ventana sigue abierta.
    Si va bien, la ventana se cierra y la pantalla se vuelve a dibujar.
    """
    texto_error = ft.Text(color=ft.Colors.ERROR)

    # Esta función se ejecuta al pulsar el botón principal de la ventana.
    def aceptar(evento):
        error = al_aceptar()
        if error:
            texto_error.value = error
            app.page.update()
        else:
            app.page.pop_dialog()
            app.recargar()

    ancho = ancho_ventana(app)
    dialogo = ft.AlertDialog(
        # scrollable=True: la ventana mide lo justo para lo que tiene dentro y, solo si no
        # cabe en la pantalla, deja bajar con la rueda. (Una Column con "scroll" dentro de la
        # ventana la estiraba hasta ocupar toda la altura.)
        scrollable=True,
        # El título tiene el mismo ancho: si es largo baja de línea en vez de ensanchar la ventana.
        title=ft.Text(titulo, width=ancho),
        content=ft.Column(
            tight=True,
            width=ancho,
            spacing=14,
            # STRETCH: las cajas para escribir ocupan todo el ancho de la ventana.
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=controles + [texto_error],
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=lambda evento: app.page.pop_dialog()),
            ft.FilledButton(texto_boton, on_click=aceptar),
        ],
    )
    app.page.show_dialog(dialogo)


def ventana_texto(app, titulo, explicacion, texto_boton, al_aceptar):
    """Ventanita con una caja para escribir. "al_aceptar" recibe lo escrito y devuelve "" o el error."""
    caja = ft.TextField(label="Escribe aquí", multiline=True, min_lines=2, max_lines=6)
    ventana(app, titulo, [ft.Text(explicacion), caja], texto_boton, lambda: al_aceptar(caja.value or ""))


def pedir_cierre(app, local, categoria=None, motivo=""):
    """(Autoridad) Elige la categoría, escribe el motivo y cierra el bar."""
    if categoria is None:
        en_rojo = app.sensor_controller.tipos_en_peligro(local.codigo)
        categoria = CATEGORIA_AUTOMATICA if en_rojo else CATEGORIA_OTRO
    opciones = {}
    for nombre in CATEGORIAS_CIERRE:
        opciones[nombre] = nombre
    elegida = desplegable("Categoría del cierre", opciones, categoria, ancho=ancho_ventana(app))
    caja = ft.TextField(label="Motivo", value=motivo, multiline=True, min_lines=2, max_lines=6)

    def al_aceptar():
        # El controlador cierra el bar (y lo deja vacío: sus sensores vuelven a lo normal).
        return app.vigilancia_controller.cerrar_local(
            app.usuario, local.codigo, caja.value or "", elegida.value, app.sensor_controller
        )

    ventana(
        app,
        f"Cerrar temporalmente {local.nombre}",
        [
            ft.Text(
                "Elige por qué se cierra. Se adjuntará el historial de los sensores de esa categoría "
                "para que el propietario vea las pruebas. Con la categoría automática el motivo lo "
                "escribe el sistema con los sensores que están en rojo (puedes añadir algo más).",
                size=13,
            ),
            elegida,
            caja,
        ],
        "Cerrar local",
        al_aceptar,
    )


def pedir_reapertura(app, codigo):
    """(Autoridad) Reabre un bar, con una nota opcional."""
    ventana_texto(
        app,
        f"Reabrir {app.local_controller.nombre_de(codigo)}",
        "Puedes escribir una nota para el propietario (opcional).",
        "Reabrir",
        lambda nota: app.vigilancia_controller.reabrir_local(app.usuario, codigo, nota),
    )


def pedir_emergencia(app):
    """(Vecino y Propietario) Avisa a la policía de una emergencia."""
    opciones = {}
    for nombre in CATEGORIAS_EMERGENCIA:
        opciones[nombre] = nombre
    # Los desplegables ocupan todo el ancho de la ventanita.
    tipo = desplegable("Qué pasa", opciones, None, ancho=ancho_ventana(app))
    lugar = desplegable("Dónde (opcional)", opciones_locales(app, "En la calle / otro sitio"), "",
                        ancho=ancho_ventana(app))
    if app.usuario.rol == "Propietario":
        lugar.value = app.usuario.codigo_negocio
    caja = ft.TextField(label="Explica brevemente qué pasa y dónde", multiline=True, min_lines=2, max_lines=5)

    def al_aceptar():
        return app.vigilancia_controller.alertar_emergencia(
            app.usuario, lugar.value or "", tipo.value, caja.value or ""
        )

    ventana(
        app,
        "Alertar a la policía (emergencia)",
        [
            ft.Text("Si hay peligro para alguien, llama también al 112.", color=ft.Colors.RED, weight=ft.FontWeight.BOLD),
            tipo,
            lugar,
            caja,
        ],
        "Enviar aviso",
        al_aceptar,
    )


def ventana_emergencia(app, alerta):
    """(Propietario) AVISO DE EMERGENCIA: ventana roja que aparece sola si la policía cierra su bar
    o si sus sensores llegan a niveles peligrosos. "alerta" viene de
    VigilanciaController.emergencia_propietario(). No se cierra pulsando fuera: hay que leerla."""
    cierre = alerta["tipo"] == "cierre"
    lineas = []
    for detalle in alerta["detalles"]:
        lineas.append(
            ft.Container(
                padding=10,
                border_radius=10,
                bgcolor=ft.Colors.ERROR_CONTAINER,
                content=ft.Text(detalle, size=13, color=ft.Colors.ON_ERROR_CONTAINER),
            )
        )
    # Botón principal: adonde ir para solucionarlo.
    if cierre:
        texto_ir, icono_ir, destino = "Ver mi local y reclamar", ft.Icons.GAVEL, app.ir_a_principal
    else:
        texto_ir, icono_ir, destino = "Ir a mis dispositivos", ft.Icons.SETTINGS_REMOTE, app.ir_a_dispositivos

    def ir(evento):
        app.page.pop_dialog()
        destino()

    ancho = ancho_ventana(app)
    dialogo = ft.AlertDialog(
        modal=True,
        # Igual que en ventana(): mide lo justo y solo deja bajar si no cabe.
        scrollable=True,
        icon=ft.Icon(ft.Icons.LOCK if cierre else ft.Icons.WARNING_AMBER, size=52, color=ft.Colors.RED),
        title=ft.Text(alerta["titulo"], width=ancho, color=ft.Colors.RED, text_align=ft.TextAlign.CENTER),
        content=ft.Column(
            tight=True,
            width=ancho,
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[ft.Divider(height=1), ft.Text(alerta["mensaje"], size=14)] + lineas,
        ),
        actions=[
            ft.TextButton("Entendido", on_click=lambda evento: app.page.pop_dialog()),
            ft.FilledButton(texto_ir, icon=icono_ir, on_click=ir,
                            style=ft.ButtonStyle(bgcolor=ft.Colors.RED, color=ft.Colors.WHITE)),
        ],
    )
    app.page.show_dialog(dialogo)
