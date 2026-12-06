"""CONTROLADOR de locales: operaciones CRUD.

CRUD son las cuatro operaciones básicas con datos:
    C = Create (Crear)      -> crear()
    R = Read   (Leer)       -> listar() y buscar()
    U = Update (Actualizar) -> modificar()
    D = Delete (Borrar)     -> eliminar()

Antes de cambiar nada se comprueba que el usuario tiene permiso según su rol
(ver docs/ROLES.md). crear() y modificar() devuelven dos cosas: el local
(None si algo ha fallado) y un mensaje de error. eliminar() devuelve solo el mensaje.

ALTA DE LOCALES: la Autoridad NO da de alta locales. Cada local lo da de alta
su propietario al registrarse (ver login_controller.py), y después pone su pin
en el mapa y su imagen.

VERIFICACIÓN POLICIAL (Sprint 4): un local nuevo empieza PENDIENTE. Hasta que la
policía revisa sus medidas y lo aprueba (VigilanciaController.aprobar_local), no
sale en las listas ni en el mapa y su dueño solo ve el estado de la verificación.
Si lo rechazan, el dueño corrige sus datos y la solicitud vuelve a quedar pendiente.

CAMBIAR LOS DATOS de un local: SOLO su propietario. La Autoridad (policía) puede
ver los sensores de todos los bares, cerrarlos y eliminarlos, pero NO cambiar sus datos.
"""
# Traemos del modelo el molde Local y las funciones que leen/escriben en la base de datos.
# TIPOS_LOCAL también, para que las vistas lo pidan al controlador y no al modelo (MVC).
from src.models.local import (
    PENDIENTE,
    RECHAZADO,
    TIPOS_LOCAL,
    Local,
    actualizar_local,
    borrar_local,
    buscar_local,
    cargar_locales,
    insertar_local,
)

# Para comprobar la imagen del local.
from src.models.base_datos import error_imagen

# Para dar sensores a un local nuevo.
from src.controllers.sensor_controller import preparar_sensores

# Para pedir a la policía la verificación de los locales nuevos.
from src.controllers.vigilancia_controller import VigilanciaController


class LocalController:
    def __init__(self):
        # La primera vez que se abre la aplicación (no hay locales) crea uno de prueba.
        # Su código "NEG-001" es el que usa el propietario de prueba bar@arguelles.es.
        if not cargar_locales():
            insertar_local(Local("NEG-001", "Bar Demo", "Calle Ferraz 10", "Bar", 80))
        self.vigilancia = VigilanciaController()

    # ------------------------------------------------------------------
    # PERMISOS: qué puede hacer cada rol con los locales
    # ------------------------------------------------------------------
    def puede_eliminar(self, usuario):
        """Solo la Autoridad puede eliminar locales."""
        return usuario.rol == "Autoridad"

    def puede_editar(self, usuario, local):
        """Solo el Propietario de ese local puede cambiar sus datos (la Autoridad NO)."""
        # True si es Propietario y el código de su cuenta es el del local.
        return usuario.rol == "Propietario" and usuario.codigo_negocio == local.codigo

    def puede_ver_sensores(self, usuario, local):
        """Detalle de los sensores: la Autoridad, de todos; el Propietario, solo del suyo."""
        # La Autoridad vigila todos los bares (los ve, pero no cambia sus datos).
        if usuario.rol == "Autoridad":
            return True
        # El Propietario, solo el suyo (la misma regla que para editar).
        return self.puede_editar(usuario, local)

    # ------------------------------------------------------------------
    # R = LEER
    # ------------------------------------------------------------------
    def listar(self):
        """Devuelve los locales que ya ha aprobado la policía. Todos los roles pueden verlos."""
        return cargar_locales(solo_aprobados=True)

    def por_verificar(self):
        """(Autoridad) Los locales nuevos que esperan la verificación policial."""
        return cargar_locales().filtrar(lambda local: local.verificacion == PENDIENTE)

    def sin_verificar(self, usuario):
        """(Propietario) Su local si la policía todavía no lo ha aprobado; si no, None."""
        if usuario.rol != "Propietario":
            return None
        local = self.buscar(usuario.codigo_negocio)
        if local is None or local.aprobado():
            return None
        return local

    def buscar(self, codigo):
        """Devuelve el local con ese código de negocio, o None si no existe."""
        return buscar_local(codigo)

    def nombre_de(self, codigo):
        """Nombre del local a partir de su código (o el código si ya no existe)."""
        local = self.buscar(codigo)
        if local is None:
            return codigo
        return local.nombre

    def de_calle(self, calle):
        """Devuelve los locales que están en esa calle."""
        return self.listar().filtrar(lambda local: local.esta_en(calle))

    def validar_mapa(self, usuario, pin, imagen):
        """El propietario TIENE que poner su local en el mapa: pin e imagen. Devuelve "" o el error.

        pin es (x, y) con valores de 0 a 1, o None. imagen son los bytes de la foto, o None.
        """
        obligatorio = usuario.rol == "Propietario"
        if pin is None:
            return "Pon el pin de tu local en el mapa (pulsa sobre el mapa)." if obligatorio else ""
        if not (0 <= pin[0] <= 1 and 0 <= pin[1] <= 1):
            return "El pin tiene que estar dentro del mapa."
        if imagen is None:
            return "Elige una imagen de tu local para el mapa." if obligatorio else ""
        return error_imagen(imagen)

    def poner_en_mapa(self, local, pin, imagen):
        """Copia el pin y la imagen en el local (sin guardar todavía)."""
        if pin is not None:
            local.pin_x, local.pin_y = pin
        if imagen is not None:
            local.imagen = imagen

    def sin_completar(self, usuario):
        """(Propietario) Su local si todavía no tiene pin e imagen; si no, None."""
        if usuario.rol != "Propietario":
            return None
        local = self.buscar(usuario.codigo_negocio)
        if local is None or local.en_el_mapa():
            return None
        return local

    def en_el_mapa(self):
        """Los locales que tienen pin (los que salen en el mapa)."""
        return self.listar().filtrar(lambda local: local.pin_x is not None)

    def validar(self, nombre, direccion, tipo, aforo):
        """Revisa los datos del formulario. Devuelve "" si todo está bien o el error."""
        # El nombre y la dirección no pueden estar vacíos.
        if not nombre or not direccion:
            return "El nombre y la dirección son obligatorios."
        # Hay que elegir un tipo en el desplegable.
        if not tipo:
            return "Debes elegir el tipo de local."
        # isdigit() comprueba que el texto solo tiene cifras (0-9).
        # int() convierte el texto "80" en el número 80.
        if not aforo.isdigit() or int(aforo) == 0:
            return "El aforo debe ser un número entero mayor que 0."
        # Sin errores.
        return ""

    # ------------------------------------------------------------------
    # C = CREAR (lo hace el propietario al registrarse)
    # ------------------------------------------------------------------
    def validar_codigo(self, codigo):
        """El código de negocio de un local nuevo: "NEG-" y números, y que no exista. Devuelve "" o el error."""
        if not codigo:
            return "El código de negocio es obligatorio."
        # codigo[4:] es lo que va después de "NEG-"; isdigit() comprueba que son solo cifras.
        if not codigo.startswith("NEG-") or not codigo[4:].isdigit():
            return "El código de negocio tiene que ser NEG- y números (ejemplo: NEG-002)."
        if self.buscar(codigo):
            return "Ya existe un local con ese código de negocio."
        return ""

    def crear(self, codigo, nombre, direccion, tipo, aforo):
        """Da de alta un local nuevo. Lo usa el REGISTRO del propietario (ver login_controller.py).

        El pin del mapa y la imagen los pone el propietario después, al entrar por primera vez.
        El local queda PENDIENTE hasta que la policía revise sus medidas y lo apruebe.
        """
        # 1. Limpiamos los textos (espacios sobrantes y código en mayúsculas).
        codigo = codigo.strip().upper()
        nombre = nombre.strip()
        direccion = direccion.strip()
        aforo = aforo.strip()
        # 2. Revisamos el código y el resto de datos; si hay error, lo devolvemos.
        error = self.validar_codigo(codigo) or self.validar(nombre, direccion, tipo, aforo)
        if error:
            return None, error
        # 3. Creamos el local (el aforo se guarda como número con int()).
        local = Local(codigo, nombre, direccion, tipo, int(aforo), verificacion=PENDIENTE)
        # 4. Lo guardamos en la base de datos.
        insertar_local(local)
        # 5. Le damos sus sensores (la policía revisará sus medidas antes de aprobarlo).
        preparar_sensores()
        # 6. Se pide la verificación a la policía (se apunta en su log y les llega un aviso).
        self.vigilancia.pedir_verificacion(local)
        # 7. Devolvemos el local creado y ningún error.
        return local, ""

    # ------------------------------------------------------------------
    # U = ACTUALIZAR
    # ------------------------------------------------------------------
    def modificar(self, usuario, codigo, nombre, direccion, tipo, aforo, pin=None, imagen=None):
        """Cambia los datos de un local. El código de negocio no se puede cambiar."""
        # Limpiamos los textos.
        nombre = nombre.strip()
        direccion = direccion.strip()
        aforo = aforo.strip()
        # Buscamos el local que tiene ese código.
        local = self.buscar(codigo)
        if local is None:
            # Es que alguien lo ha borrado.
            return None, "Este local ya no existe."
        # Permiso: solo el Propietario de ese local (la Autoridad no cambia datos de los bares).
        if not self.puede_editar(usuario, local):
            return None, "Solo el propietario del local puede cambiar sus datos."
        # Revisamos los datos nuevos. Si no se manda pin o imagen, se quedan los que tenía.
        if pin is None and local.pin_x is not None:
            pin = (local.pin_x, local.pin_y)
        error = self.validar(nombre, direccion, tipo, aforo) or self.validar_mapa(usuario, pin, imagen or local.imagen)
        if error:
            return None, error
        # Ponemos el pin y la imagen nuevos (si los hay).
        self.poner_en_mapa(local, pin, imagen)
        # Sustituimos los datos antiguos por los nuevos y los guardamos.
        local.nombre = nombre
        local.direccion = direccion
        local.tipo = tipo
        local.aforo = int(aforo)
        actualizar_local(local)
        # Si la policía lo había rechazado, al corregir los datos se vuelve a pedir la verificación.
        if local.verificacion == RECHAZADO:
            self.vigilancia.pedir_verificacion(local, de_nuevo=True)
        return local, ""

    # ------------------------------------------------------------------
    # D = BORRAR
    # ------------------------------------------------------------------
    def eliminar(self, usuario, codigo):
        """Borra un local (solo Autoridad). Devuelve "" si ha ido bien o el error."""
        # Permiso.
        if not self.puede_eliminar(usuario):
            return "Solo la Autoridad puede eliminar locales."
        # Lo borramos (con sus sensores, medidas, incidencias, cierres y avisos).
        borrar_local(codigo)
        # Sin errores.
        return ""
