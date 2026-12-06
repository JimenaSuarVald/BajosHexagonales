"""CONTROLADOR de acceso: comprueba los datos del registro y del login.

Sus dos funciones devuelven dos cosas: el usuario (None si algo ha fallado)
y un mensaje de error para mostrar en pantalla.
"""
# Controlador de locales: el propietario da de alta su local al registrarse.
from src.controllers.local_controller import LocalController

# Para que el local y su propietario se guarden juntos (o ninguno de los dos).
from src.models.base_datos import transaccion

# Controlador de usuarios: crea y busca usuarios.
from src.controllers.user_controller import UserController


class LoginController:
    def __init__(self):
        # Guardamos un controlador de locales y otro de usuarios para usarlos después.
        # Primero los locales: el propietario de prueba necesita que exista su local.
        self.locales = LocalController()
        self.users = UserController()

    def registrar(self, nombre, email, password, confirmar, rol, codigo,
                  nombre_local="", direccion="", tipo="", aforo=""):
        """Da de alta a un usuario nuevo.

        "codigo" es el código de negocio (si el rol es Propietario) o el
        ID policial (si el rol es Autoridad). Para Vecino es su calle.
        El Propietario da de alta también su local: nombre_local, direccion, tipo y aforo.
        """
        # strip() quita los espacios sobrantes al principio y al final.
        nombre = nombre.strip()
        # lower() pasa el correo a minúsculas para que "Ana@x.es" y "ana@x.es" sean iguales.
        email = email.strip().lower()
        # La calle del vecino se guarda tal como la ha escrito.
        calle = codigo.strip()
        # upper() pasa el código a mayúsculas para que "neg-001" sirva igual que "NEG-001".
        codigo = calle.upper()

        # --- Comprobaciones comunes a todos los roles ---
        # "not nombre" es verdad cuando el nombre está vacío.
        if not nombre or not email or not password:
            return None, "Todos los campos son obligatorios."
        # Un correo válido debe llevar al menos una @ y un punto.
        if "@" not in email or "." not in email:
            return None, "El correo electrónico no tiene un formato válido."
        # len() cuenta cuántos caracteres tiene la contraseña.
        if len(password) < 4:
            return None, "La contraseña debe tener al menos 4 caracteres."
        # Las dos contraseñas escritas deben ser iguales.
        if password != confirmar:
            return None, "Las contraseñas no coinciden."
        # Hay que haber elegido un rol en el desplegable.
        if not rol:
            return None, "Debes seleccionar un rol."
        # No puede haber dos cuentas con el mismo correo.
        if self.users.buscar_por_email(email):
            return None, "Ya existe un usuario registrado con ese correo."

        # Por defecto ningún usuario tiene código de negocio ni ID policial.
        codigo_negocio = ""
        id_policial = ""

        # --- Comprobaciones especiales del Vecino ---
        if rol == "Vecino":
            if not calle:
                return None, "Los vecinos deben indicar su calle."
        else:
            # Los demás roles no tienen calle.
            calle = ""

        # --- Comprobaciones especiales del Propietario ---
        if rol == "Propietario":
            # El código de su local nuevo ("NEG-" y números, que no exista ya).
            error = self.locales.validar_codigo(codigo)
            if error:
                return None, error
            # Los datos del local (nombre, dirección, tipo y aforo).
            error = self.locales.validar(nombre_local.strip(), direccion.strip(), tipo, aforo.strip())
            if error:
                return None, error
            # Todo correcto: este usuario queda unido a ese local.
            codigo_negocio = codigo

        # --- Comprobaciones especiales de la Autoridad ---
        if rol == "Autoridad":
            # Es obligatorio escribir el ID policial.
            if not codigo:
                return None, "La autoridad debe introducir su ID de identificación policial."
            # El ID tiene que estar en la lista oficial (tabla ids_policiales).
            if not self.users.id_policial_valido(codigo):
                return None, "Ese ID policial no es válido."
            # Un mismo ID no se puede usar para dos cuentas.
            if self.users.buscar_por_id_policial(codigo):
                return None, "Ese ID policial ya está registrado."
            # Todo correcto: guardamos el ID en el usuario.
            id_policial = codigo

        # Si hemos llegado aquí, todo está bien: creamos el usuario y no hay error ("").
        # El local y el propietario van juntos: si algo falla, no se guarda ninguno.
        with transaccion():
            if rol == "Propietario":
                self.locales.crear(codigo, nombre_local, direccion, tipo, aforo)
            usuario = self.users.crear_usuario(nombre, email, password, rol, codigo_negocio, id_policial, calle)
        return usuario, ""

    def autenticar(self, email, password):
        """Comprueba el correo y la contraseña al iniciar sesión."""
        # Limpiamos el correo igual que en el registro.
        email = email.strip().lower()
        # Los dos campos son obligatorios.
        if not email or not password:
            return None, "Introduce tu correo y tu contraseña."

        # Buscamos al usuario por su correo.
        usuario = self.users.buscar_por_email(email)
        # Si no existe o la contraseña no coincide, damos el mismo mensaje
        # (así no revelamos si el correo está registrado o no).
        if usuario is None or not self.users.password_correcta(usuario, password):
            return None, "Correo o contraseña incorrectos."

        # Todo correcto: devolvemos el usuario y ningún error.
        return usuario, ""
