"""CONTROLADOR de usuarios: los crea, los busca y protege sus contraseñas."""
# hashlib es una herramienta de Python para transformar textos de forma irreversible.
import hashlib

# Traemos del modelo el molde Usuario y las funciones que leen/escriben en la base de datos.
# PALETAS y ROLES también los usan las vistas: las piden a este controlador, no al modelo (MVC).
from src.models.base_datos import error_imagen
from src.models.usuario import (
    PALETAS,
    ROLES,
    TEMAS,
    Usuario,
    actualizar_dato,
    buscar_usuario,
    cargar_usuarios,
    existe_id_policial,
    insertar_usuario,
)


# Largo máximo del texto "Sobre mí" del perfil.
MAXIMO_DESCRIPCION = 300


class UserController:
    def __init__(self):
        # La primera vez que se abre la aplicación (no hay usuarios) crea uno por rol.
        if not cargar_usuarios():
            # Vecino: vive en la misma calle que el local de prueba.
            self.crear_usuario("Vecino Demo", "vecino@arguelles.es", "1234", "Vecino", calle="Calle Ferraz")
            # Propietario: va unido al local de prueba "NEG-001".
            self.crear_usuario(
                "Bar Demo", "bar@arguelles.es", "1234", "Propietario", codigo_negocio="NEG-001"
            )
            # Autoridad: usa el ID policial de prueba "POL-0001".
            self.crear_usuario(
                "Ayuntamiento Demo", "ayto@arguelles.es", "1234", "Autoridad", id_policial="POL-0001"
            )

    def calcular_hash(self, password):
        """Transforma la contraseña para no guardarla tal cual."""
        # encode convierte el texto en bytes; sha256 lo transforma;
        # hexdigest lo devuelve como un texto de 64 letras y números.
        return hashlib.sha256(password.encode("utf-8")).hexdigest()

    def password_correcta(self, usuario, password):
        """Devuelve True si la contraseña escrita coincide con la guardada."""
        # Transformamos la contraseña escrita y la comparamos con la guardada.
        return usuario.password_hash == self.calcular_hash(password)

    def buscar_por_email(self, email):
        """Devuelve el usuario con ese correo, o None si no existe."""
        return buscar_usuario("email", email)

    def buscar_por_codigo_negocio(self, codigo):
        """Devuelve el propietario que tiene ese código de negocio, o None."""
        return buscar_usuario("codigo_negocio", codigo)

    def buscar_por_id_policial(self, id_policial):
        """Devuelve la autoridad que tiene ese ID policial, o None."""
        return buscar_usuario("id_policial", id_policial)

    def id_policial_valido(self, id_policial):
        """Devuelve True si el ID está en la lista oficial."""
        return existe_id_policial(id_policial)

    def crear_usuario(self, nombre, email, password, rol, codigo_negocio="", id_policial="", calle=""):
        """Crea un usuario, lo guarda y lo devuelve."""
        # Creamos el usuario guardando la contraseña ya transformada.
        usuario = Usuario(
            nombre, email, rol, self.calcular_hash(password), codigo_negocio, id_policial, calle
        )
        # Lo guardamos en la base de datos.
        insertar_usuario(usuario)
        # Devolvemos el usuario recién creado.
        return usuario

    def cambiar_calle(self, usuario, calle):
        """Un vecino cambia su calle. Devuelve "" si ha ido bien o el error."""
        if usuario.rol != "Vecino":
            return "Solo los vecinos tienen calle."
        calle = calle.strip()
        if not calle:
            return "Escribe el nombre de tu calle."
        actualizar_dato(usuario.email, "calle", calle)
        # También en el usuario que está conectado ahora.
        usuario.calle = calle
        return ""

    def cambiar_foto(self, usuario, foto):
        """Pone (o quita, con foto=None) la foto de perfil. Devuelve "" o el error."""
        if foto is not None:
            error = error_imagen(foto)
            if error:
                return error
        actualizar_dato(usuario.email, "foto", foto)
        usuario.foto = foto
        return ""

    def cambiar_descripcion(self, usuario, descripcion):
        """Guarda el texto "Sobre mí" del perfil (como mucho MAXIMO_DESCRIPCION letras). Devuelve "" o el error."""
        descripcion = descripcion.strip()
        if len(descripcion) > MAXIMO_DESCRIPCION:
            return f"La descripción es demasiado larga (máximo {MAXIMO_DESCRIPCION} letras)."
        actualizar_dato(usuario.email, "descripcion", descripcion)
        usuario.descripcion = descripcion
        return ""

    def cambiar_aspecto(self, usuario, tema, paleta):
        """Guarda el tema (claro u oscuro) y la paleta de colores preferidos."""
        if tema not in TEMAS or paleta not in PALETAS:
            return "Ese tema o paleta no existe."
        actualizar_dato(usuario.email, "tema", tema)
        actualizar_dato(usuario.email, "paleta", paleta)
        usuario.tema = tema
        usuario.paleta = paleta
        return ""
