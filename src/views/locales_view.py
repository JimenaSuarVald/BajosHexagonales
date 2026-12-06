"""VISTA: lista de locales con su estado y los botones que permite cada rol.

- Vecino:      solo ve la lista.
- Propietario: ve la lista y tiene los botones "Editar" y "Ver sensores" en SU local.
- Autoridad:   ve la lista, puede ver los sensores y eliminar locales, pero NO cambiar
               sus datos (eso solo lo hace su propietario). Tampoco da de alta locales:
               cada propietario da de alta el suyo al registrarse.
"""
# Flet es la librería que dibuja la interfaz gráfica.
import flet as ft

# Piezas que se repiten en varias pantallas.
from src.views.piezas_sensores import COLOR_SUAVE, anchos_sin_huecos, cabecera, estado_bar, valores_actuales


class LocalesView:
    def __init__(self, app):
        # Guardamos la aplicación, el usuario conectado y el controlador de locales.
        self.app = app
        self.usuario = app.usuario
        self.controller = app.local_controller

    def tarjeta(self, local, col):
        """Crea la tarjeta que muestra un local y sus botones. "col" es su ancho en la fila."""
        # Lista de botones; se llena según los permisos del usuario.
        botones = []
        # Botón "Editar" si el usuario puede editar este local.
        # "lambda evento: ..." es una función de una línea: al pulsar el botón
        # se ejecuta lo que hay detrás de los dos puntos.
        if self.controller.puede_editar(self.usuario, local):
            botones.append(
                ft.TextButton(
                    "Editar",
                    icon=ft.Icons.EDIT,
                    on_click=lambda evento: self.app.ir_a_editar_local(local),
                )
            )
        # Botón "Ver sensores" si puede ver el detalle de este local.
        if self.controller.puede_ver_sensores(self.usuario, local):
            botones.append(
                ft.TextButton(
                    "Ver sensores",
                    icon=ft.Icons.SENSORS,
                    on_click=lambda evento: self.app.ir_a_bar(local),
                )
            )
        # Botón "Eliminar" si el usuario puede eliminar locales.
        if self.controller.puede_eliminar(self.usuario):
            botones.append(
                ft.TextButton(
                    "Eliminar",
                    icon=ft.Icons.DELETE,
                    on_click=lambda evento: self.confirmar_eliminar(local),
                )
            )

        # Imagen del local; si no tiene, un recuadro del mismo alto (así todas las tarjetas se alinean).
        if local.imagen:
            foto = ft.Image(src=local.imagen, height=120, fit=ft.BoxFit.COVER, border_radius=8)
        else:
            foto = ft.Container(
                height=120,
                border_radius=8,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(ft.Icons.STOREFRONT, size=40, color=COLOR_SUAVE),
            )
        return ft.Card(
            col=col,
            content=ft.Container(
                padding=12,
                content=ft.Column(
                    spacing=6,
                    controls=[
                        foto,
                        ft.Text(local.nombre, size=17, weight=ft.FontWeight.BOLD),
                        estado_bar(self.app, local.codigo),
                        # Los datos del local en dos líneas cortas.
                        ft.Text(f"{local.codigo} · {local.tipo} · aforo máximo {local.aforo} personas", size=13),
                        ft.Text(local.direccion, size=13, color=COLOR_SUAVE),
                        # Valor de AHORA de sus sensores (lo ven todos los roles).
                        valores_actuales(self.app, local.codigo),
                        # Row coloca los botones uno al lado del otro (o debajo si no caben).
                        ft.Row(wrap=True, spacing=0, controls=botones),
                    ],
                ),
            ),
        )

    def confirmar_eliminar(self, local):
        """Abre una ventanita que pregunta antes de borrar."""
        dialogo = ft.AlertDialog(
            title=ft.Text("Eliminar local"),
            content=ft.Text(f"¿Seguro que quieres eliminar «{local.nombre}»?"),
            actions=[
                # "Cancelar" solo cierra la ventanita.
                ft.TextButton("Cancelar", on_click=lambda evento: self.app.page.pop_dialog()),
                # "Eliminar" borra de verdad.
                ft.FilledButton("Eliminar", on_click=lambda evento: self.eliminar(local)),
            ],
        )
        # Mostramos la ventanita encima de la pantalla.
        self.app.page.show_dialog(dialogo)

    def eliminar(self, local):
        """Borra el local y vuelve a dibujar la lista."""
        # Cerramos la ventanita de confirmación.
        self.app.page.pop_dialog()
        # Pedimos al controlador que lo borre (él comprueba el permiso).
        self.controller.eliminar(self.usuario, local.codigo)
        # Volvemos a cargar esta pantalla para que desaparezca de la lista.
        self.app.ir_a_locales()

    def construir(self):
        """Monta y devuelve la pantalla completa."""
        # No hay botón "Nuevo local": cada propietario da de alta el suyo al registrarse.
        barra = []

        # Creamos una tarjeta por cada local guardado, con el ancho justo para no dejar huecos.
        locales = list(self.controller.listar())
        anchos = anchos_sin_huecos(len(locales))
        tarjetas = []
        for posicion, local in enumerate(locales):
            tarjetas.append(self.tarjeta(local, anchos[posicion]))

        # Si no hay ninguno, lo decimos con un texto.
        if not tarjetas:
            contenido = ft.Text("Todavía no hay locales registrados.")
        # Si hay, los colocamos en una fila adaptable.
        else:
            contenido = ft.ResponsiveRow(controls=tarjetas)

        return ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                cabecera(self.app, "Locales de la zona", barra),
                contenido,
            ],
        )
