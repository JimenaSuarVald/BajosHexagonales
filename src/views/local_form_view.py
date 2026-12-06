"""VISTA: formulario para EDITAR un local (cajas rellenas; el código no se puede cambiar).

Solo lo usa el PROPIETARIO de ese local: la Autoridad no puede cambiar los datos
de un bar (lo comprueban App.ir_a_editar_local y LocalController.modificar).
Los locales nuevos los da de alta su propietario al registrarse (ver register_view.py).

A la derecha sale el mapa de la zona: se pulsa sobre él para poner el pin del local,
y un botón para elegir su imagen. Las dos cosas son obligatorias: hasta que no
las ponga, el alta de su bar no está completa.
"""
# Flet es la librería que dibuja la interfaz gráfica.
import flet as ft

# Lista de tipos de local para el desplegable (se pide al controlador, no al modelo).
from src.controllers.local_controller import TIPOS_LOCAL
from src.views.mapa_view import plano
from src.views.piezas_sensores import COLOR_SUAVE, aviso, cabecera, elegir_imagen, seccion


class LocalFormView:
    def __init__(self, app, local):
        # Guardamos la aplicación, el usuario conectado, el controlador y el local.
        self.app = app
        self.usuario = app.usuario
        self.controller = app.local_controller
        self.local = local
        # Pin e imagen elegidos en esta pantalla (None = sin cambiar).
        self.pin = None
        self.imagen = None
        if local.pin_x is not None:
            self.pin = (local.pin_x, local.pin_y)

        # Cajas de texto del formulario. expand=True: ocupan todo el ancho de su tarjeta.
        self.codigo = ft.TextField(label="Código de negocio", expand=True)
        self.nombre = ft.TextField(label="Nombre del local", expand=True)
        self.direccion = ft.TextField(label="Dirección", expand=True)
        # keyboard_type=NUMBER muestra el teclado numérico en el móvil.
        self.aforo = ft.TextField(label="Aforo máximo (personas)", keyboard_type=ft.KeyboardType.NUMBER,
                                  expand=True)

        # Desplegable con los tipos de local.
        opciones = []
        for tipo in TIPOS_LOCAL:
            opciones.append(ft.DropdownOption(key=tipo, text=tipo))
        self.tipo = ft.Dropdown(label="Tipo de local", options=opciones, expand=True)

        # Texto para los errores (ERROR es el rojo del tema).
        self.mensaje = ft.Text("", color=ft.Colors.ERROR)

        # Donde se dibujan el mapa y la foto (se cambian al elegir).
        self.zona_mapa = ft.Column()
        self.zona_imagen = ft.Column()

        # Rellenamos las cajas con los datos actuales del local.
        self.codigo.value = local.codigo
        # read_only=True: se ve pero no se puede cambiar (el código identifica al local).
        self.codigo.read_only = True
        self.nombre.value = local.nombre
        self.direccion.value = local.direccion
        self.tipo.value = local.tipo
        # str() convierte el número 80 en el texto "80" para poder mostrarlo.
        self.aforo.value = str(local.aforo)

    # ------------------------------------------------------------------
    # MAPA E IMAGEN
    # ------------------------------------------------------------------
    def dibujar_mapa(self):
        """Mapa con los demás bares y el pin de este (si ya tiene)."""
        otros = []
        for local in self.controller.listar():
            if local.codigo != self.local.codigo:
                otros.append(local)
        self.zona_mapa.controls = [plano(self.app, otros, self.poner_pin, self.pin)]

    def poner_pin(self, x, y):
        """Se llama al pulsar sobre el mapa."""
        self.pin = (x, y)
        self.dibujar_mapa()
        self.app.page.update()

    def dibujar_imagen(self):
        foto = self.imagen or self.local.imagen
        if foto:
            self.zona_imagen.controls = [ft.Image(src=foto, height=160, fit=ft.BoxFit.COVER, border_radius=8)]
        else:
            self.zona_imagen.controls = [ft.Text("Sin imagen todavía.", size=12, color=COLOR_SUAVE)]

    async def elegir(self, evento):
        """Botón "Elegir imagen"."""
        datos = await elegir_imagen(self.app)
        if datos:
            self.imagen = datos
            self.dibujar_imagen()
            self.app.page.update()

    # ------------------------------------------------------------------
    # GUARDAR
    # ------------------------------------------------------------------
    def guardar(self, evento):
        """Se ejecuta al pulsar "Guardar"."""
        # Pedimos al controlador que lo modifique (él comprueba el permiso y los datos).
        local, mensaje = self.controller.modificar(
            self.usuario,
            self.local.codigo,
            self.nombre.value or "",
            self.direccion.value or "",
            self.tipo.value,
            self.aforo.value or "",
            self.pin,
            self.imagen,
        )
        # Si ha ido bien, el propietario ve su bar en el mapa (o, si la policía
        # aún no lo ha aprobado, cómo va la verificación).
        if local:
            if local.aprobado():
                self.app.ir_a_mapa()
                aviso(self.app, "Datos de tu local guardados.")
            else:
                self.app.ir_a_inicio()
                aviso(self.app, "Datos guardados. La policía revisará las medidas de tu local.")
        # Si no, mostramos el error.
        else:
            self.mensaje.value = mensaje
            self.app.page.update()

    def cancelar(self, evento):
        """Vuelve a su panel (o a la verificación, si su local aún no está aprobado) sin guardar."""
        if self.local.aprobado():
            self.app.ir_a_principal()
        else:
            self.app.ir_a_inicio()

    def construir(self):
        """Monta y devuelve la pantalla completa."""
        self.dibujar_mapa()
        self.dibujar_imagen()

        controles = [cabecera(self.app, f"Editar local: {self.local.nombre}", [])]
        if not self.local.en_el_mapa():
            controles.append(
                ft.Container(
                    bgcolor=ft.Colors.TERTIARY_CONTAINER,
                    padding=10,
                    border_radius=8,
                    content=ft.Text(
                        "Completa el alta de tu bar: pon su pin en el mapa y elige una imagen. "
                        "Así todos los usuarios podrán encontrarlo.",
                        color=ft.Colors.ON_TERTIARY_CONTAINER,
                    ),
                )
            )
        # Izquierda: los datos, la imagen y los botones. Derecha: el mapa.
        datos = seccion(
            "Datos del local",
            [
                # Cada caja va en su propia fila (Row) para que se pueda estirar a lo ancho.
                ft.Row(controls=[self.codigo]),
                ft.Row(controls=[self.nombre]),
                ft.Row(controls=[self.direccion]),
                ft.Row(controls=[self.tipo]),
                ft.Row(controls=[self.aforo]),
                ft.Divider(height=8),
                ft.Text("Imagen del local (obligatoria)", weight=ft.FontWeight.BOLD),
                self.zona_imagen,
                ft.OutlinedButton("Elegir imagen", icon=ft.Icons.IMAGE, on_click=self.elegir),
                self.mensaje,
                ft.Row(
                    controls=[
                        ft.FilledButton("Guardar", icon=ft.Icons.SAVE, on_click=self.guardar),
                        ft.TextButton("Cancelar", on_click=self.cancelar),
                    ]
                ),
            ],
            ft.Icons.STOREFRONT,
            col={"xs": 12, "lg": 5},
        )
        mapa = seccion(
            "Ubicación en el mapa (obligatoria)",
            [
                ft.Text("Pulsa sobre el mapa para poner el pin de tu local.", size=12, color=COLOR_SUAVE),
                self.zona_mapa,
            ],
            ft.Icons.MAP,
            col={"xs": 12, "lg": 7},
        )
        controles.append(ft.ResponsiveRow(vertical_alignment=ft.CrossAxisAlignment.START, controls=[datos, mapa]))
        return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, controls=controles)
