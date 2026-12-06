"""VISTA: pantalla de inicio de sesión."""
# Flet es la librería que dibuja la interfaz gráfica.
import flet as ft

# Fondo de bienvenida común al login y al registro.
from src.views.piezas_sensores import pantalla_acceso


class LoginView:
    def __init__(self, app):
        # Guardamos la aplicación para poder cambiar de pantalla y usar los controladores.
        self.app = app
        # Caja de texto para el correo. autofocus=True pone el cursor aquí al abrir.
        self.email = ft.TextField(label="Correo electrónico", prefix_icon=ft.Icons.EMAIL_OUTLINED,
                                  border_radius=12, autofocus=True)
        # Caja de texto para la contraseña.
        self.password = ft.TextField(
            label="Contraseña",
            prefix_icon=ft.Icons.LOCK_OUTLINE,
            border_radius=12,
            # password=True oculta lo que se escribe con puntos.
            password=True,
            # Muestra un icono de "ojo" para ver la contraseña si se quiere.
            can_reveal_password=True,
            # Al pulsar Intro en esta caja se intenta entrar.
            on_submit=self.entrar,
        )
        # Texto rojo donde aparecerán los errores (empieza vacío).
        self.mensaje = ft.Text("", color=ft.Colors.RED)

    def entrar(self, evento):
        """Se ejecuta al pulsar "Iniciar sesión" (o Intro)."""
        # Pedimos al controlador que compruebe el correo y la contraseña.
        usuario, mensaje = self.app.login_controller.autenticar(
            self.email.value, self.password.value
        )
        # Si ha devuelto un usuario, todo ha ido bien: entramos.
        if usuario:
            self.app.entrar(usuario)
        # Si no, mostramos el error y refrescamos la pantalla para que se vea.
        else:
            self.mensaje.value = mensaje
            self.app.page.update()

    def construir(self):
        """Monta y devuelve la pantalla completa."""
        # Column coloca los elementos uno debajo de otro.
        formulario = ft.Column(
            tight=True,
            spacing=14,
            # STRETCH: las cajas y el botón ocupan todo el ancho de la tarjeta.
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            # Elementos de la pantalla, en orden de arriba a abajo.
            controls=[
                ft.Icon(ft.Icons.SENSORS, size=44, color=ft.Colors.PRIMARY),
                ft.Text("Bienvenido de nuevo", size=26, weight=ft.FontWeight.BOLD),
                ft.Text("Entra en Bajos de Argüelles · Sistema de monitorización ambiental",
                        color=ft.Colors.ON_SURFACE_VARIANT),
                self.email,
                self.password,
                self.mensaje,
                ft.FilledButton("Iniciar sesión", icon=ft.Icons.LOGIN, on_click=self.entrar),
                ft.TextButton("¿No tienes cuenta? Regístrate", on_click=self.app.ir_a_registro),
            ],
        )
        # A la izquierda la bienvenida y a la derecha el formulario en una tarjeta (ver piezas_sensores.py).
        return pantalla_acceso(self.app, formulario)
