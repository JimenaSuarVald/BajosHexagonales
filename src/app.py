"""CONTROLADOR de la aplicación: decide qué pantalla se ve en cada momento.

También se encarga de:
    - el MENÚ lateral (cada rol ve sus opciones, agrupadas y con su descripción)
    - el ASPECTO (tema claro u oscuro y paleta de colores de cada usuario)
    - la ACTUALIZACIÓN AUTOMÁTICA: cada 5 minutos toma medidas nuevas y
      vuelve a dibujar la pantalla (si no se está escribiendo nada).
    - el AVISO DE EMERGENCIA del propietario: una ventana que aparece sola si
      cierran su bar o si sus sensores llegan a rojo (al entrar y tras cada medida).
"""
# "asyncio" permite esperar sin bloquear la aplicación; "datetime" da la hora.
import asyncio
from datetime import datetime

# Flet es la librería que dibuja la interfaz gráfica (ventanas, botones, textos...).
import flet as ft

# Controladores: contienen la lógica (comprobar datos, guardar, permisos...).
from src.controllers.comunidad_controller import ComunidadController
from src.controllers.local_controller import LocalController
from src.controllers.login_controller import LoginController
from src.controllers.sensor_controller import MINUTOS_ENTRE_MEDIDAS, SensorController
from src.controllers.vigilancia_controller import VigilanciaController

# La base de datos.
from src.models.base_datos import preparar

# Vistas: cada una dibuja una pantalla.
from src.views.bar_sensores_view import BarSensoresView
from src.views.comunidad_view import ComunidadView
from src.views.datos_view import DatosView
from src.views.demandas_view import DemandasView
from src.views.dispositivos_view import DispositivosView
from src.views.inicio_view import InicioView, descripcion
from src.views.local_form_view import LocalFormView
from src.views.locales_view import LocalesView
from src.views.login_view import LoginView
from src.views.mapa_view import MapaView
from src.views.panel_sensores_view import PanelSensoresView
from src.views.perfil_view import PerfilView
from src.views.piezas_sensores import COLOR_PALETA, avatar, aviso, tema, ventana_emergencia
from src.views.register_view import RegisterView

# Opciones del menú: (clave, texto, icono, roles que la ven, grupo del menú).
TODOS = ("Vecino", "Propietario", "Autoridad")
MENU = [
    ("inicio", "Inicio", ft.Icons.HOME, TODOS, "Mi zona"),
    ("panel", "Panel", ft.Icons.DASHBOARD, TODOS, "Mi zona"),
    ("mapa", "Mapa", ft.Icons.MAP, TODOS, "Mi zona"),
    ("locales", "Locales", ft.Icons.STOREFRONT, TODOS, "Mi zona"),
    ("comunidad", "Comunidad", ft.Icons.FORUM, ("Vecino", "Propietario"), "Participar"),
    ("demandas", "Demandas", ft.Icons.GAVEL, ("Vecino", "Autoridad"), "Participar"),
    ("dispositivos", "Dispositivos", ft.Icons.SETTINGS_REMOTE, ("Propietario",), "Gestión"),
    ("datos", "Datos", ft.Icons.TABLE_CHART, TODOS, "Gestión"),
    ("perfil", "Perfil", ft.Icons.ACCOUNT_CIRCLE, TODOS, "Mi cuenta"),
]

# Lo único que ve un propietario cuyo local aún no ha aprobado la policía.
MENU_SIN_VERIFICAR = ("inicio", "perfil")

# Con la ventana más estrecha que esto, el menú enseña solo los iconos (móvil).
ANCHO_MENU_COMPACTO = 800

# Colores del menú lateral: fondo casi negro (con un toque de la paleta encima) y letra clara.
FONDO_MENU = "#161B26"
LETRA_MENU = ft.Colors.WHITE
LETRA_MENU_SUAVE = ft.Colors.with_opacity(0.62, ft.Colors.WHITE)


class App:
    def __init__(self, page):
        # "page" es la ventana de la aplicación; la guardamos para usarla después.
        self.page = page
        # Texto que aparece en la barra de título de la ventana.
        self.page.title = "Bajos de Argüelles · Monitorización ambiental"
        # La primera vez se crea la base de datos con los datos iniciales.
        preparar()
        # Creamos los controladores una sola vez y los compartimos con las vistas.
        self.login_controller = LoginController()
        # El de usuarios (perfil, calle, aspecto) es el que ya tiene dentro el de login.
        self.user_controller = self.login_controller.users
        self.local_controller = LocalController()
        self.sensor_controller = SensorController()
        self.vigilancia_controller = VigilanciaController()
        self.comunidad_controller = ComunidadController()
        # Usuario que ha iniciado sesión. None significa "nadie".
        self.usuario = None
        # Función que vuelve a dibujar la pantalla que se está viendo (ver recargar()).
        self.pantalla_actual = self.ir_a_login
        # Si la actualización automática puede volver a dibujar la pantalla actual
        # (en los formularios no, para no borrar lo que se está escribiendo).
        self.recargar_solo = False
        # Periodo de los gráficos: "hora", "5horas", "dia" o "mes".
        self.periodo = "dia"
        # Hora de la última medida (para enseñarla en la cabecera).
        self.ultima_medida = None
        # Filtro del foro de la Comunidad: "" todo, "planes" o "mensajes" (se guarda al recargar).
        self.filtro_foro = ""
        # Pestaña elegida en el Panel (se guarda al recargar; ver pestanas() en piezas_sensores).
        self.pestana = ""
        # Situación del último aviso de emergencia enseñado (para no repetirlo cada 5 minutos).
        self.ultima_emergencia = ""
        self.aplicar_aspecto()
        # La actualización automática solo funciona con una ventana de verdad (no en las pruebas).
        if hasattr(self.page, "run_task"):
            self.page.run_task(self.actualizar_cada_5_minutos)

    # ------------------------------------------------------------------
    # ASPECTO
    # ------------------------------------------------------------------
    def aplicar_aspecto(self):
        """Pone el tema (claro u oscuro) y la paleta de colores del usuario."""
        paleta = "Azul"
        oscuro = False
        if self.usuario is not None:
            paleta = self.usuario.paleta
            oscuro = self.usuario.tema == "oscuro"
        # tema() (piezas_sensores.py) calcula todos los colores a partir del de la paleta
        # y pone el mismo estilo a tarjetas, botones, ventanas y avisos.
        self.page.theme = tema(COLOR_PALETA[paleta])
        self.page.dark_theme = tema(COLOR_PALETA[paleta])
        self.page.theme_mode = ft.ThemeMode.DARK if oscuro else ft.ThemeMode.LIGHT

    # ------------------------------------------------------------------
    # MOSTRAR PANTALLAS
    # ------------------------------------------------------------------
    def opciones_menu(self):
        """Las opciones del menú que ve el usuario: lista de (clave, texto, icono, grupo)."""
        opciones = []
        # Mientras la policía no apruebe su local, el propietario solo ve Inicio (con el estado) y Perfil.
        sin_verificar = self.local_controller.sin_verificar(self.usuario) is not None
        for clave, texto, icono, roles, grupo in MENU:
            if sin_verificar and clave not in MENU_SIN_VERIFICAR:
                continue
            if self.usuario.rol in roles:
                opciones.append((clave, texto, icono, grupo))
        return opciones

    def contadores(self):
        """Cosas sin leer que salen en un circulito junto a cada opción. Ejemplo: {"comunidad": 2}."""
        return {
            # Avisos sin leer (se ven en el Panel).
            "panel": self.vigilancia_controller.sin_leer(self.usuario),
            # Mensajes privados sin leer.
            "comunidad": sum(self.comunidad_controller.sin_leer(self.usuario).values()),
            # Solicitudes de amistad sin contestar.
            "perfil": len(self.comunidad_controller.solicitudes(self.usuario)),
        }

    def boton_menu(self, clave, texto, icono, elegida, contador, compacto):
        """Una opción del menú: icono y nombre. La elegida sale en una pastilla clara; al pasar el ratón se explica."""
        if contador:
            # badge pone un circulito con el número encima del icono.
            dibujo = ft.Icon(icono, size=22, badge=str(contador))
        else:
            dibujo = ft.Icon(icono, size=22)
        # Elegida: pastilla blanca con letra oscura. Las demás: letra clara sobre el fondo oscuro.
        dibujo.color = ft.Colors.PRIMARY if elegida else LETRA_MENU_SUAVE
        controles = [dibujo]
        if not compacto:
            controles.append(
                ft.Text(texto, size=15, expand=True, color=FONDO_MENU if elegida else LETRA_MENU,
                        weight=ft.FontWeight.BOLD if elegida else ft.FontWeight.W_500)
            )
        return ft.Container(
            border_radius=12,
            padding=ft.Padding.symmetric(horizontal=14, vertical=11),
            bgcolor=ft.Colors.WHITE if elegida else None,
            tooltip=f"{texto}: {descripcion(clave, self.usuario.rol)}",
            ink=True,
            # getattr busca el método "ir_a_<clave>" (ejemplo: ir_a_mapa).
            on_click=lambda evento: getattr(self, f"ir_a_{clave}")(),
            content=ft.Row(spacing=14, controls=controles,
                           alignment=ft.MainAxisAlignment.CENTER if compacto else ft.MainAxisAlignment.START),
        )

    def menu(self, elegida):
        """Menú lateral OSCURO: la marca arriba, las opciones del rol (con una raya entre grupos)
        y abajo quién ha entrado y el botón de salir.

        En ventanas estrechas (móvil) solo salen los iconos.
        """
        compacto = (self.page.width or 1000) < ANCHO_MENU_COMPACTO
        contadores = self.contadores()
        raya = ft.Divider(height=18, color=ft.Colors.with_opacity(0.12, ft.Colors.WHITE))
        # 1. La marca: icono en un circulito de la paleta y el nombre.
        logo = ft.Container(width=40, height=40, border_radius=12, alignment=ft.Alignment.CENTER,
                            bgcolor=ft.Colors.PRIMARY,
                            content=ft.Icon(ft.Icons.SENSORS, color=ft.Colors.ON_PRIMARY, size=24))
        if compacto:
            arriba = ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[logo])
        else:
            arriba = ft.Row(spacing=12, controls=[
                logo,
                ft.Column(spacing=0, expand=True, controls=[
                    ft.Text("Bajos de Argüelles", size=16, weight=ft.FontWeight.BOLD, color=LETRA_MENU),
                    ft.Text("Monitorización ambiental", size=12, color=LETRA_MENU_SUAVE),
                ]),
            ])
        controles = [ft.Container(padding=ft.Padding.only(left=4, top=6, bottom=10), content=arriba)]
        # 2. Las opciones, con una raya fina al cambiar de grupo.
        grupo_anterior = ""
        for clave, texto, icono, grupo in self.opciones_menu():
            if grupo_anterior and grupo != grupo_anterior:
                controles.append(raya)
            grupo_anterior = grupo
            controles.append(
                self.boton_menu(clave, texto, icono, clave == elegida, contadores.get(clave, 0), compacto)
            )
        # 3. Abajo del todo: quién ha entrado y cerrar sesión.
        controles.append(ft.Container(expand=True))
        controles.append(raya)
        if not compacto:
            controles.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=8, vertical=6),
                    content=ft.Row(controls=[
                        avatar(self.usuario.foto, self.usuario.nombre, 18),
                        ft.Column(spacing=0, expand=True, controls=[
                            ft.Text(self.usuario.nombre, size=14, weight=ft.FontWeight.BOLD, color=LETRA_MENU,
                                    max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, tooltip=self.usuario.nombre),
                            ft.Text(self.usuario.rol, size=12, color=LETRA_MENU_SUAVE),
                        ]),
                    ]),
                )
            )
        salir = [ft.Icon(ft.Icons.LOGOUT, size=22, color=LETRA_MENU_SUAVE)]
        if not compacto:
            salir.append(ft.Text("Cerrar sesión", size=15, color=LETRA_MENU))
        controles.append(
            ft.Container(
                border_radius=12,
                padding=ft.Padding.symmetric(horizontal=14, vertical=11),
                tooltip="Salir de tu cuenta",
                ink=True,
                on_click=self.ir_a_login,
                content=ft.Row(spacing=14, controls=salir,
                               alignment=ft.MainAxisAlignment.CENTER if compacto else ft.MainAxisAlignment.START),
            )
        )
        # Fondo oscuro y, encima, un degradado transparente con el color de la paleta.
        return ft.Container(
            width=76 if compacto else 248,
            bgcolor=FONDO_MENU,
            content=ft.Container(
                padding=12,
                gradient=ft.LinearGradient(
                    begin=ft.Alignment.TOP_CENTER,
                    end=ft.Alignment.BOTTOM_CENTER,
                    colors=[ft.Colors.with_opacity(0.30, ft.Colors.PRIMARY),
                            ft.Colors.with_opacity(0.05, ft.Colors.PRIMARY)],
                ),
                content=ft.Column(spacing=4, controls=controles),
            ),
        )

    def mostrar(self, pantalla, opcion=None, recargar_solo=False):
        """Quita lo que hay en la ventana y pone la pantalla indicada.

        Si hay alguien conectado, a la izquierda sale el menú con "opcion" marcada.
        """
        self.recargar_solo = recargar_solo
        # Borra todo lo que se ve ahora.
        self.page.clean()
        if self.usuario is None:
            self.page.add(pantalla)
            return
        self.page.add(
            ft.Row(
                expand=True,
                spacing=0,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    self.menu(opcion),
                    # Más margen alrededor del contenido: respira mejor.
                    ft.Container(expand=True, padding=ft.Padding.symmetric(horizontal=24, vertical=18),
                                 content=pantalla),
                ],
            )
        )

    def recargar(self):
        """Vuelve a dibujar la pantalla actual (después de un cambio)."""
        self.pantalla_actual()

    # ------------------------------------------------------------------
    # MEDIDAS
    # ------------------------------------------------------------------
    def medir(self):
        """Toma medidas nuevas en todos los bares y revisa si hay que avisar a la policía."""
        self.sensor_controller.medir_todos()
        self.vigilancia_controller.revisar_alertas(self.sensor_controller)
        self.ultima_medida = datetime.now()

    def medir_y_recargar(self, evento=None):
        """Botón "Leer sensores ahora": lectura nueva de todos los sensores sin esperar a la automática."""
        self.medir()
        self.recargar()
        aviso(self, f"Lecturas nuevas de todos los sensores a las {self.ultima_medida.strftime('%H:%M')}.")
        self.avisar_emergencia()

    def avisar_emergencia(self):
        """(Propietario) Abre la ventana de EMERGENCIA si su bar está cerrado o tiene medidas peligrosas.

        Sale una sola vez por situación: si sigue igual en la siguiente medida no se repite;
        si cambia (otro sensor en rojo, un cierre nuevo...) vuelve a salir.
        """
        # Si ya hay una ventana abierta, se espera a la próxima medida (no se pisa lo que está haciendo).
        if self.usuario is None or self.ventana_abierta():
            return
        alerta = self.vigilancia_controller.emergencia_propietario(self.usuario, self.sensor_controller)
        if alerta is None:
            self.ultima_emergencia = ""
            return
        if alerta["clave"] != self.ultima_emergencia:
            self.ultima_emergencia = alerta["clave"]
            ventana_emergencia(self, alerta)

    def texto_actualizacion(self):
        """Texto de la cabecera. Ejemplo: "Medidas de las 21:35 · se actualizan solas cada 5 min"."""
        hora = self.ultima_medida.strftime("%H:%M") if self.ultima_medida else "--:--"
        return f"Medidas de las {hora} · se actualizan solas cada {MINUTOS_ENTRE_MEDIDAS} min"

    def ventana_abierta(self):
        """True si hay una ventanita abierta (no se recarga para no perder lo escrito)."""
        dialogos = getattr(getattr(self.page, "_dialogs", None), "controls", [])
        return any(isinstance(dialogo, ft.AlertDialog) and dialogo.open for dialogo in dialogos)

    async def actualizar_cada_5_minutos(self):
        """Se ejecuta en segundo plano mientras la aplicación está abierta."""
        while True:
            await asyncio.sleep(MINUTOS_ENTRE_MEDIDAS * 60)
            if self.usuario is None:
                continue
            self.medir()
            if self.recargar_solo and not self.ventana_abierta():
                self.recargar()
            self.avisar_emergencia()
            self.page.update()

    # ------------------------------------------------------------------
    # NAVEGACIÓN
    # "evento=None" permite llamar a estas funciones desde un botón (que manda
    # un evento) o directamente desde el código (sin mandar nada).
    # ------------------------------------------------------------------
    def ir_a_login(self, evento=None):
        # Al volver al login se cierra la sesión y se vuelve al aspecto de siempre.
        self.usuario = None
        self.aplicar_aspecto()
        self.mostrar(LoginView(self).construir())

    def ir_a_registro(self, evento=None):
        self.mostrar(RegisterView(self).construir())

    def entrar(self, usuario):
        """Se llama cuando el login o el registro han ido bien."""
        # Recordamos quién ha entrado y ponemos sus colores.
        self.usuario = usuario
        self.ultima_emergencia = ""
        self.aplicar_aspecto()
        # Tomamos medidas nuevas para que el panel esté al día.
        self.medir()
        # Si es un propietario sin pin o sin imagen, primero tiene que completar el alta de su bar.
        # (Si la policía aún no lo ha aprobado, Inicio le enseña cómo va la verificación.)
        pendiente = self.local_controller.sin_completar(usuario)
        if pendiente:
            self.ir_a_editar_local(pendiente)
        else:
            self.ir_a_inicio()
        # Si su bar está cerrado o en peligro, se lo decimos nada más entrar.
        self.avisar_emergencia()

    def ir_a_inicio(self, evento=None):
        """Pantalla de inicio: lo importante de hoy y una tarjeta con la descripción de cada apartado."""
        self.pantalla_actual = self.ir_a_inicio
        self.mostrar(InicioView(self).construir(), "inicio", True)

    def ir_a_principal(self, evento=None):
        self.pantalla_actual = self.ir_a_principal
        self.mostrar(PanelSensoresView(self).construir(), "panel", True)

    # El menú busca "ir_a_panel": es la misma pantalla que la principal.
    ir_a_panel = ir_a_principal

    def ir_a_mapa(self, evento=None):
        self.pantalla_actual = self.ir_a_mapa
        self.mostrar(MapaView(self).construir(), "mapa", True)

    def ir_a_locales(self, evento=None):
        self.pantalla_actual = self.ir_a_locales
        self.mostrar(LocalesView(self).construir(), "locales", True)

    def ir_a_comunidad(self, evento=None, codigo="", vecino=""):
        """Foro, planes, mensajes y reservas. "codigo" abre el foro de ese bar; "vecino" la conversación con él."""
        self.pantalla_actual = lambda: self.ir_a_comunidad(codigo=self.vista_comunidad.foro_de,
                                                           vecino=self.vista_comunidad.hablando_con)
        self.vista_comunidad = ComunidadView(self, codigo, vecino)
        self.mostrar(self.vista_comunidad.construir(), "comunidad")

    def ir_a_demandas(self, evento=None):
        self.pantalla_actual = self.ir_a_demandas
        self.mostrar(DemandasView(self).construir(), "demandas")

    def ir_a_dispositivos(self, evento=None):
        self.pantalla_actual = self.ir_a_dispositivos
        self.mostrar(DispositivosView(self).construir(), "dispositivos", True)

    def ir_a_datos(self, evento=None):
        self.pantalla_actual = self.ir_a_datos
        self.mostrar(DatosView(self).construir(), "datos")

    def ir_a_perfil(self, evento=None):
        self.pantalla_actual = self.ir_a_perfil
        self.mostrar(PerfilView(self).construir(), "perfil")

    def ir_a_bar(self, local):
        # Permiso: la Autoridad, o el Propietario de ese local.
        if not self.local_controller.puede_ver_sensores(self.usuario, local):
            return
        # "lambda: self.ir_a_bar(local)" guarda cómo volver a ESTE mismo bar.
        self.pantalla_actual = lambda: self.ir_a_bar(local)
        self.mostrar(BarSensoresView(self, local).construir(), "locales", True)

    def ir_a_editar_local(self, local):
        # Permiso: solo el Propietario de ese local (la Autoridad no puede cambiar datos de un bar).
        if not self.local_controller.puede_editar(self.usuario, local):
            return
        # El formulario sale relleno con los datos del local para editarlos.
        # (Los locales nuevos los da de alta su propietario al registrarse.)
        self.mostrar(LocalFormView(self, local).construir(), "locales")
