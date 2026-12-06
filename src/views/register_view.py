"""VISTA: pantalla de registro de usuarios.

Si se elige el rol Propietario, salen también las cajas para dar de alta su
local (nombre, dirección, tipo y aforo). El pin del mapa y la imagen se ponen
después, al entrar por primera vez.
"""
# Flet es la librería que dibuja la interfaz gráfica.
import flet as ft

# Tipos de local para el desplegable del propietario.
from src.controllers.local_controller import TIPOS_LOCAL

# Lista de roles ("Vecino", "Propietario", "Autoridad") para el desplegable.
from src.controllers.user_controller import ROLES

# Fondo de bienvenida común al login y al registro.
from src.views.piezas_sensores import pantalla_acceso


class RegisterView:
    def __init__(self, app):
        # Guardamos la aplicación para cambiar de pantalla y usar los controladores.
        self.app = app
        # Cajas de texto del formulario. on_submit: al pulsar Intro se intenta registrar.
        self.nombre = ft.TextField(label="Nombre", width=320, border_radius=12, on_submit=self.registrar)
        self.email = ft.TextField(label="Correo electrónico", width=320, border_radius=12, on_submit=self.registrar)
        self.password = ft.TextField(
            label="Contraseña", width=320, border_radius=12, password=True, can_reveal_password=True,
            helper="Mínimo 4 caracteres", on_submit=self.registrar,
        )
        self.confirmar = ft.TextField(
            label="Repetir contraseña", width=320, border_radius=12, password=True, can_reveal_password=True,
            on_submit=self.registrar,
        )

        # Construimos las opciones del desplegable de roles, una por cada rol.
        opciones = []
        for rol in ROLES:
            opciones.append(ft.DropdownOption(key=rol, text=rol))
        # Desplegable de rol. on_select llama a cambiar_rol cada vez que se elige uno.
        self.rol = ft.Dropdown(
            label="Rol", width=320, border_radius=12, options=opciones, on_select=self.cambiar_rol
        )

        # Caja para el dato especial del rol: calle (Vecino), código de negocio
        # (Propietario) o ID policial (Autoridad). Empieza oculta hasta elegir rol.
        self.codigo = ft.TextField(width=320, border_radius=12, visible=False, on_submit=self.registrar)

        # Datos del local (solo Propietario). Van en una columna que se enseña o se oculta entera.
        self.nombre_local = ft.TextField(label="Nombre del local", width=320, border_radius=12)
        self.direccion = ft.TextField(label="Dirección del local (ej. Calle Ferraz 12)", width=320, border_radius=12)
        tipos = []
        for tipo in TIPOS_LOCAL:
            tipos.append(ft.DropdownOption(key=tipo, text=tipo))
        self.tipo = ft.Dropdown(label="Tipo de local", width=320, border_radius=12, options=tipos)
        self.aforo = ft.TextField(
            label="Aforo máximo (personas)", width=320, border_radius=12, keyboard_type=ft.KeyboardType.NUMBER
        )
        self.datos_local = ft.Column(
            visible=False,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text("Datos de tu local", weight=ft.FontWeight.BOLD),
                self.nombre_local,
                self.direccion,
                self.tipo,
                self.aforo,
                ft.Text("Al entrar pondrás su pin en el mapa y su imagen. Después la policía "
                        "revisará sus medidas: hasta que lo apruebe, tu local no saldrá en la aplicación.",
                        size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
        )

        # Texto para los errores (ERROR es el rojo del tema: se ve bien en claro y en oscuro).
        self.mensaje = ft.Text("", color=ft.Colors.ERROR)

    def cambiar_rol(self, evento):
        """Muestra la caja del dato especial según el rol elegido."""
        # Propietario: inventa el código de su local nuevo.
        if self.rol.value == "Propietario":
            self.codigo.label = "Código de negocio de tu local (ej. NEG-002)"
        # Autoridad: debe escribir su ID de identificación policial.
        elif self.rol.value == "Autoridad":
            self.codigo.label = "ID de identificación policial (ej. POL-0001)"
        # Vecino: debe escribir su calle.
        else:
            self.codigo.label = "Calle donde vives (ej. Calle Ferraz)"
        # Enseñamos la caja vacía, por si tenía el dato de otro rol.
        self.codigo.visible = True
        self.codigo.value = ""
        # Los datos del local solo salen para el propietario.
        self.datos_local.visible = self.rol.value == "Propietario"
        # Refrescamos la pantalla para que se vea el cambio.
        self.app.page.update()

    def registrar(self, evento):
        """Se ejecuta al pulsar "Registrarme" (o Intro)."""
        # Pasamos todos los datos al controlador para que los compruebe y guarde.
        # "or ''" pone un texto vacío si la caja no tiene nada.
        usuario, mensaje = self.app.login_controller.registrar(
            self.nombre.value or "",
            self.email.value or "",
            self.password.value or "",
            self.confirmar.value or "",
            self.rol.value,
            self.codigo.value or "",
            self.nombre_local.value or "",
            self.direccion.value or "",
            self.tipo.value or "",
            self.aforo.value or "",
        )
        # Si todo ha ido bien, entramos directamente en la aplicación.
        if usuario:
            self.app.entrar(usuario)
        # Si no, mostramos el error.
        else:
            self.mensaje.value = mensaje
            self.app.page.update()

    def construir(self):
        """Monta y devuelve la pantalla completa."""
        formulario = ft.Column(
            # Si la ventana es pequeña, permite desplazarse hacia abajo.
            scroll=ft.ScrollMode.AUTO,
            tight=True,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.PERSON_ADD, size=44, color=ft.Colors.PRIMARY),
                ft.Text("Crear cuenta", size=26, weight=ft.FontWeight.BOLD),
                ft.Text("Elige tu rol: vecino, propietario de un local o autoridad.",
                        color=ft.Colors.ON_SURFACE_VARIANT),
                self.nombre,
                self.email,
                self.password,
                self.confirmar,
                self.rol,
                self.codigo,
                self.datos_local,
                self.mensaje,
                ft.FilledButton("Registrarme", width=320, on_click=self.registrar),
                ft.TextButton("¿Ya tienes cuenta? Inicia sesión", on_click=self.app.ir_a_login),
            ],
        )
        # A la izquierda la bienvenida y a la derecha el formulario en una tarjeta (ver piezas_sensores.py).
        return pantalla_acceso(self.app, formulario)
