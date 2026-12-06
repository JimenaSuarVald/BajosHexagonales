"""CONTROLADOR de vigilancia: alertas a la policía, cierres temporales,
reclamaciones de los propietarios, demandas y emergencias de los vecinos,
log de incidencias y notificaciones.

QUIÉN PUEDE HACER QUÉ
    Autoridad (policía):
        - recibe una notificación cuando un bar llega a niveles peligrosos (rojo)
        - cierra temporalmente un bar eligiendo una CATEGORÍA (ver CATEGORIAS_CIERRE);
          al cierre se le adjunta el historial de los sensores que lo justifican
        - reabre un bar
        - decide si una reclamación es "Justificado" o "No justificado"
        - revisa las demandas y emergencias de los vecinos
        - VERIFICA los locales nuevos: revisa sus medidas y los aprueba o los rechaza
    Propietario:
        - recibe una notificación si cierran su bar, con el motivo y las pruebas
        - recibe un AVISO DE EMERGENCIA en una ventana (popup) si cierran su bar o si
          sus sensores llegan a niveles peligrosos (ver emergencia_propietario)
        - al registrarse, su local espera la verificación de la policía
        - puede presentar UNA reclamación por cada cierre
        - puede avisar de una emergencia
        - ve el log de incidencias de su bar
    Vecino:
        - presenta demandas (con foto y DNI) contra un bar de la lista
        - puede avisar de una emergencia
    Autoridad: ve el log de incidencias de todos los bares

Las funciones que cambian algo devuelven "" si todo ha ido bien, o un texto
con el error (igual que LocalController).
"""
# "json" convierte listas y diccionarios en texto (para guardar la evidencia); "re" busca patrones.
import json
import re

# Datos de vigilancia (incidencias, cierres, notificaciones y demandas). "as datos" le pone un nombre corto.
from src.models import vigilancia as datos

# Para que los cambios que van juntos se guarden todos o ninguno; y para comprobar las fotos.
from src.models.base_datos import error_imagen, transaccion

# Para poner la fecha de ahora y saber los tipos de sensor.
from src.controllers.sensor_controller import fecha_actual
from src.models.sensor import NOMBRE_SENSOR, TIPOS_SENSOR, UNIDAD_SENSOR

# Para saber los locales que existen.
from src.models.local import APROBADO, PENDIENTE, RECHAZADO, actualizar_verificacion, buscar_local, cargar_locales

# Mínimo de letras que debe tener el motivo de un cierre (para que sea una explicación de verdad).
MINIMO_LETRAS_MOTIVO = 20

# Cuántas medidas de cada sensor se adjuntan como prueba de un cierre (las de las últimas horas).
MEDIDAS_EVIDENCIA = 36

# Tipos de incidencia que aparecen en el log.
TIPO_PELIGRO = "Nivel peligroso"
TIPO_NORMALIZADO = "Niveles normalizados"
TIPO_CIERRE = "Cierre temporal"
TIPO_REAPERTURA = "Reapertura"
TIPO_RECLAMACION = "Reclamación"
TIPO_RESOLUCION = "Resolución de reclamación"
TIPO_DEMANDA = "Demanda vecinal"
TIPO_EMERGENCIA = "Emergencia"
TIPO_VERIFICACION = "Verificación policial"
TIPOS_INCIDENCIA = [
    TIPO_PELIGRO, TIPO_NORMALIZADO, TIPO_CIERRE, TIPO_REAPERTURA, TIPO_RECLAMACION, TIPO_RESOLUCION,
    TIPO_DEMANDA, TIPO_EMERGENCIA, TIPO_VERIFICACION, "Control de dispositivos", "Simulación",
]

# Lo que los vecinos NO ven del log de un bar (es entre el propietario y la policía).
TIPOS_PRIVADOS = [TIPO_RECLAMACION, TIPO_RESOLUCION, "Control de dispositivos", "Simulación"]

# CATEGORÍAS DE CIERRE: categoría -> sensores cuyo historial se adjunta como prueba.
#   None -> automática: se adjuntan los sensores que estén en rojo y el motivo lo escribe el sistema.
CATEGORIA_AUTOMATICA = "Automática (niveles peligrosos)"
CATEGORIA_OTRO = "Otro motivo"
CATEGORIAS_CIERRE = {
    CATEGORIA_AUTOMATICA: None,
    "Exceso de ruido": ["ruido"],
    "Aforo superado": ["aforo"],
    "Temperatura peligrosa": ["temperatura"],
    "Humedad fuera de rango": ["humedad"],
    "Mala calidad del aire": ["calidad_aire"],
    "Uso ilegítimo de los sensores": TIPOS_SENSOR,
    CATEGORIA_OTRO: [],
}

# Categorías de las demandas de los vecinos y de las emergencias.
CATEGORIAS_DEMANDA = [
    "Sensor tapado, apagado o manipulado",
    "Ruido que el sensor no refleja",
    "Aforo que el sensor no refleja",
    "Molestias en la calle",
    "Otro",
]
CATEGORIAS_EMERGENCIA = ["Pelea o agresión", "Incendio o humo", "Persona herida", "Aglomeración peligrosa", "Otra"]

# Estados de una demanda.
ESTADOS_DEMANDA = ["Pendiente", "Revisada", "Atendida", "Archivada"]

# Qué tiene que hacer el propietario cuando un sensor de su bar llega a rojo (sale en el aviso de emergencia).
CONSEJOS = {
    "temperatura": "Enciende el aire acondicionado o el ventilador y abre puertas o ventanas.",
    "humedad": "Ventila el local o pon en marcha el deshumidificador.",
    "calidad_aire": "Ventila el local: abre puertas y ventanas y enciende el ventilador.",
    "ruido": "Baja el volumen de la música y cierra puertas y ventanas.",
    "aforo": "No dejes entrar a nadie más hasta que salga gente.",
}


def nombre_policia(usuario):
    """Texto que identifica al policía. Ejemplo: "Ayuntamiento Demo (POL-0001)"."""
    return f"{usuario.nombre} ({usuario.id_policial})"


def dni_valido(dni):
    """True si es un DNI (8 cifras + letra) o NIE (X/Y/Z + 7 cifras + letra) con la letra correcta."""
    dni = dni.upper()
    if not re.fullmatch(r"[XYZ0-9]\d{7}[A-Z]", dni):
        return False
    # El NIE cambia la primera letra por un número: X=0, Y=1, Z=2.
    numero = int("XYZ".index(dni[0]) if dni[0] in "XYZ" else dni[0])
    numero = int(str(numero) + dni[1:8])
    return "TRWAGMYFPDXBNJZSQVHLCKE"[numero % 23] == dni[8]


class VigilanciaController:
    # ------------------------------------------------------------------
    # LOG DE INCIDENCIAS
    # ------------------------------------------------------------------
    def apuntar_incidencia(self, codigo, tipo, autor, descripcion):
        """Añade una línea al log de incidencias de un bar."""
        datos.guardar_incidencia(codigo, fecha_actual(), tipo, autor, descripcion)

    def incidencias_de(self, codigo):
        """Log de incidencias de un bar, de la más nueva a la más antigua."""
        return list(datos.incidencias_de(codigo))

    def todas_las_incidencias(self, tipo, cantidad, codigo=""):
        """Las últimas incidencias de toda la zona (o de un bar). tipo="" significa todos los tipos."""
        return list(datos.ultimas_incidencias(tipo, cantidad, codigo))

    def incidencias_visibles(self, usuario, codigo, cantidad):
        """Log que puede ver cada rol: la Autoridad todo, el propietario el de su bar y el vecino lo público."""
        if usuario.rol == "Propietario":
            codigo = usuario.codigo_negocio
        incidencias = self.todas_las_incidencias("", cantidad, codigo)
        if usuario.rol == "Vecino":
            return [fila for fila in incidencias if fila["tipo"] not in TIPOS_PRIVADOS]
        return incidencias

    # ------------------------------------------------------------------
    # NOTIFICACIONES
    # ------------------------------------------------------------------
    def notificar(self, para, titulo, mensaje):
        """Crea un aviso. "para" es el código de un local o None (para la Autoridad)."""
        datos.guardar_notificacion(para, fecha_actual(), titulo, mensaje)

    def notificar_a(self, email, titulo, mensaje):
        """Crea un aviso solo para una persona (su correo). Ejemplo: "Ana se ha apuntado a tu plan"."""
        datos.guardar_notificacion(None, fecha_actual(), titulo, mensaje, email)

    def destino(self, usuario):
        """De quién son los avisos generales del usuario: None (Autoridad), su local, o "" (vecinos)."""
        if usuario.rol == "Autoridad":
            return None
        if usuario.rol == "Propietario" and usuario.codigo_negocio:
            return usuario.codigo_negocio
        return ""

    def notificaciones_de(self, usuario):
        """Avisos de un usuario (los de su rol o local y los personales), del más nuevo al más antiguo."""
        return list(datos.notificaciones_de(self.destino(usuario), usuario.email))

    def sin_leer(self, usuario):
        """Cuántos avisos no ha leído todavía el usuario."""
        total = 0
        for aviso in self.notificaciones_de(usuario):
            if not aviso["leida"]:
                total = total + 1
        return total

    def marcar_leidas(self, usuario):
        """Marca como leídos todos los avisos del usuario."""
        datos.marcar_leidas(self.destino(usuario), usuario.email)

    def marcar_leida(self, usuario, id_notificacion):
        """Marca como leído un aviso concreto (solo si es de ese usuario)."""
        for aviso in self.notificaciones_de(usuario):
            if aviso["id"] == id_notificacion:
                datos.marcar_leida(id_notificacion)

    # ------------------------------------------------------------------
    # ALERTAS AUTOMÁTICAS (niveles peligrosos)
    # ------------------------------------------------------------------
    def alerta_abierta(self, codigo):
        """True si el bar tiene una alerta de peligro que aún no se ha normalizado.

        Miramos la última incidencia automática del bar: si es "Nivel peligroso",
        la alerta sigue abierta; si es "Niveles normalizados" (o no hay), no.
        """
        # Van de la más nueva a la más antigua: la primera automática que sale es la última que hubo.
        for incidencia in self.incidencias_de(codigo):
            if incidencia["tipo"] in (TIPO_PELIGRO, TIPO_NORMALIZADO):
                return incidencia["tipo"] == TIPO_PELIGRO
        return False

    def revisar_alertas(self, sensor_controller):
        """Revisa todos los bares después de cada medida.

        - Si un bar pasa a ROJO: se apunta en su log y se avisa a la policía y a su propietario.
        - Si un bar que estaba en rojo se normaliza: se apunta en su log.
        Los locales que la policía aún no ha aprobado no se vigilan (todavía no funcionan).
        """
        for local in cargar_locales(solo_aprobados=True):
            codigo = local.codigo
            en_peligro = sensor_controller.color_bar(codigo) == "rojo"
            ya_avisado = self.alerta_abierta(codigo)

            if en_peligro and not ya_avisado:
                # Texto con los valores actuales, para que la policía sepa qué pasa.
                detalle = sensor_controller.texto_valores(codigo)
                with transaccion():
                    self.apuntar_incidencia(codigo, TIPO_PELIGRO, "Sistema de sensores", detalle)
                    self.notificar(None, f"Niveles peligrosos en {local.nombre} ({codigo})", detalle)
                    self.notificar(codigo, "Medidas peligrosas en tu local", detalle)

            if not en_peligro and ya_avisado:
                self.apuntar_incidencia(
                    codigo, TIPO_NORMALIZADO, "Sistema de sensores", "Los sensores vuelven a valores seguros."
                )

    # ------------------------------------------------------------------
    # AVISO DE EMERGENCIA PARA EL PROPIETARIO (la ventana que aparece sola)
    # ------------------------------------------------------------------
    def emergencia_propietario(self, usuario, sensor_controller):
        """(Propietario) Lo que tiene que saber YA de su bar, o None si todo está bien.

        Devuelve un diccionario para el aviso en ventana (popup):
            clave    -> identifica la situación (la ventana no se repite mientras no cambie)
            tipo     -> "cierre" (la policía ha cerrado el bar) o "peligro" (sensores en rojo)
            titulo, mensaje y detalles (lista de líneas con valores o consejos)
        El cierre va primero: si el bar está cerrado, eso es lo más importante.
        """
        if usuario.rol != "Propietario" or not usuario.codigo_negocio:
            return None
        codigo = usuario.codigo_negocio
        cierre = self.cierre_activo(codigo)
        if cierre:
            return {
                "clave": f"cierre-{cierre['id']}",
                "tipo": "cierre",
                "titulo": "Tu local ha sido CERRADO por la policía",
                "mensaje": f"Cerrado el {cierre['fecha']} por {cierre['policia']}. No puedes abrir al público "
                           f"hasta que la policía lo reabra.",
                "detalles": [f"Categoría: {cierre['categoria']}", f"Motivo: {cierre['motivo']}",
                             "Si crees que no está justificado, puedes presentar una reclamación desde tu Panel."],
            }
        tipos = sensor_controller.tipos_en_peligro(codigo)
        if tipos:
            detalles = []
            for tipo in tipos:
                valor = sensor_controller.valor(codigo, tipo)
                detalles.append(f"{NOMBRE_SENSOR[tipo]}: {valor} {UNIDAD_SENSOR[tipo]} → {CONSEJOS[tipo]}")
            return {
                "clave": "peligro-" + ",".join(tipos),
                "tipo": "peligro",
                "titulo": "Medidas PELIGROSAS en tu local",
                "mensaje": "Algunos sensores de tu local están en rojo. La policía ya ha recibido un aviso y "
                           "puede cerrar el local si no se corrige.",
                "detalles": detalles,
            }
        return None

    # ------------------------------------------------------------------
    # VERIFICACIÓN POLICIAL DE LOS LOCALES NUEVOS
    # ------------------------------------------------------------------
    def pedir_verificacion(self, local, de_nuevo=False):
        """El local queda PENDIENTE: se apunta en su log y se avisa a la policía para que lo revise."""
        local.verificacion = PENDIENTE
        local.nota_verificacion = ""
        if de_nuevo:
            texto = "El propietario ha corregido los datos del local y vuelve a pedir la verificación."
        else:
            texto = "Nuevo local registrado: espera la verificación de sus medidas por la policía."
        with transaccion():
            actualizar_verificacion(local.codigo, PENDIENTE, "")
            self.apuntar_incidencia(local.codigo, TIPO_VERIFICACION, "Sistema", texto)
            self.notificar(None, f"Local por verificar: {local.nombre} ({local.codigo})", texto)

    def revision_medidas(self, codigo, sensor_controller):
        """Lo que revisa la policía de cada sensor: lista de (tipo, valor, color del semáforo)."""
        revision = []
        for tipo in TIPOS_SENSOR:
            valor = sensor_controller.valor(codigo, tipo)
            revision.append((tipo, valor, sensor_controller.color_sensor(codigo, tipo, valor)))
        return revision

    def local_por_verificar(self, usuario, codigo):
        """Comprueba que la policía puede verificar ese local. Devuelve (local, "") o (None, error)."""
        if usuario.rol != "Autoridad":
            return None, "Solo la policía puede verificar locales."
        local = buscar_local(codigo)
        if local is None:
            return None, "Ese local ya no existe."
        if local.verificacion != PENDIENTE:
            return None, "Ese local no está pendiente de verificación."
        return local, ""

    def aprobar_local(self, usuario, codigo, sensor_controller, nota=""):
        """La policía aprueba un local nuevo después de revisar sus medidas.

        Solo se puede aprobar si su alta está completa (pin e imagen) y NINGUNA medida está en rojo.
        """
        local, error = self.local_por_verificar(usuario, codigo)
        if error:
            return error
        if not local.en_el_mapa():
            return "El propietario todavía no ha completado el alta (pin en el mapa e imagen)."
        peligrosas = [NOMBRE_SENSOR[tipo] for tipo, valor, color in self.revision_medidas(codigo, sensor_controller)
                      if color == "rojo"]
        if peligrosas:
            return "No se puede aprobar: hay medidas en nivel peligroso (" + ", ".join(peligrosas) + ")."
        texto = f"Medidas revisadas y aprobadas por {nombre_policia(usuario)} el {fecha_actual()}."
        if nota.strip():
            texto = f"{texto} {nota.strip()}"
        with transaccion():
            actualizar_verificacion(codigo, APROBADO, texto)
            self.apuntar_incidencia(codigo, TIPO_VERIFICACION, nombre_policia(usuario), texto)
            self.notificar(codigo, "¡Tu local ha sido aprobado!", f"{texto} Ya aparece en la aplicación.")
        return ""

    def rechazar_local(self, usuario, codigo, motivo):
        """La policía rechaza un local nuevo. El propietario ve el motivo y puede corregir sus datos."""
        local, error = self.local_por_verificar(usuario, codigo)
        if error:
            return error
        motivo = motivo.strip()
        if len(motivo) < MINIMO_LETRAS_MOTIVO:
            return f"Escribe el motivo del rechazo (mínimo {MINIMO_LETRAS_MOTIVO} letras)."
        texto = f"Rechazado por {nombre_policia(usuario)} el {fecha_actual()}: {motivo}"
        with transaccion():
            actualizar_verificacion(codigo, RECHAZADO, texto)
            self.apuntar_incidencia(codigo, TIPO_VERIFICACION, nombre_policia(usuario), texto)
            self.notificar(codigo, "Tu local no ha pasado la verificación", f"{texto} Corrige los datos y "
                                                                            "se volverá a revisar.")
        return ""

    # ------------------------------------------------------------------
    # CIERRES TEMPORALES
    # ------------------------------------------------------------------
    def cierre_activo(self, codigo):
        """El cierre que tiene ahora mismo el bar, o None si está abierto."""
        return datos.cierre_activo(codigo)

    def ultimo_cierre(self, codigo):
        """El último cierre que ha tenido el bar (activo o no), o None si nunca lo han cerrado."""
        return datos.ultimo_cierre(codigo)

    def cerrados(self):
        """Lista de todos los cierres activos (bares cerrados ahora mismo)."""
        return datos.cierres_activos()

    def bares_en_alerta(self, sensor_controller):
        """Los bares ABIERTOS que están ahora mismo en rojo (los que la policía debería revisar)."""
        en_alerta = []
        for local in cargar_locales(solo_aprobados=True):
            en_rojo = sensor_controller.color_bar(local.codigo) == "rojo"
            if en_rojo and not self.cierre_activo(local.codigo):
                en_alerta.append(local)
        return en_alerta

    def historico_cierres(self, usuario):
        """Todos los cierres que puede ver el usuario: la Autoridad todos, el propietario los suyos."""
        if usuario.rol == "Autoridad":
            return list(datos.todos_los_cierres())
        if usuario.rol == "Propietario" and usuario.codigo_negocio:
            return list(datos.todos_los_cierres(usuario.codigo_negocio))
        return []

    def evidencia(self, cierre):
        """Las pruebas adjuntas a un cierre: lista de {"tipo": ..., "medidas": [...]} (vacía si no hay)."""
        if not cierre or not cierre.get("evidencia"):
            return []
        return json.loads(cierre["evidencia"])

    def preparar_evidencia(self, sensor_controller, codigo, tipos):
        """Historial reciente de esos sensores, como texto JSON para guardarlo con el cierre."""
        pruebas = []
        for tipo in tipos:
            medidas = sensor_controller.historial_de(codigo, tipo, MEDIDAS_EVIDENCIA)
            pruebas.append({"tipo": tipo, "medidas": medidas})
        return json.dumps(pruebas)

    def cerrar_local(self, usuario, codigo, motivo, categoria=CATEGORIA_OTRO, sensor_controller=None):
        """La policía cierra temporalmente un bar.

        Hay que elegir una categoría. Con la categoría automática el motivo lo
        escribe el sistema con los valores en rojo; con las demás el motivo es obligatorio.
        Si se pasa sensor_controller, se adjunta el historial de los sensores de la categoría.
        """
        # 1. Solo la Autoridad.
        if usuario.rol != "Autoridad":
            return "Solo la policía puede cerrar un local."
        if categoria not in CATEGORIAS_CIERRE:
            return "Elige la categoría del cierre."
        # 2. No se puede cerrar un bar que ya está cerrado.
        if self.cierre_activo(codigo):
            return "Este local ya está cerrado."
        # 3. Qué sensores se adjuntan y el motivo.
        motivo = motivo.strip()
        tipos = CATEGORIAS_CIERRE[categoria]
        if categoria == CATEGORIA_AUTOMATICA:
            if sensor_controller is None:
                return "El cierre automático necesita los sensores."
            tipos = sensor_controller.tipos_en_peligro(codigo)
            if not tipos:
                return "El cierre automático solo se puede usar si el local tiene algún sensor en rojo."
            nombres = ", ".join(NOMBRE_SENSOR[tipo] for tipo in tipos)
            automatico = f"Cierre automático por niveles peligrosos en: {nombres}. {sensor_controller.texto_valores(codigo)}"
            motivo = f"{automatico} {motivo}".strip()
        elif len(motivo) < MINIMO_LETRAS_MOTIVO:
            return f"Escribe el motivo del cierre (mínimo {MINIMO_LETRAS_MOTIVO} letras)."
        evidencia = ""
        if sensor_controller is not None and tipos:
            evidencia = self.preparar_evidencia(sensor_controller, codigo, tipos)
        # 4. El cierre, el log del bar y el aviso al propietario: todo o nada.
        with transaccion():
            datos.guardar_cierre(codigo, fecha_actual(), nombre_policia(usuario), motivo, categoria, evidencia)
            self.apuntar_incidencia(codigo, TIPO_CIERRE, nombre_policia(usuario), f"[{categoria}] {motivo}")
            pruebas = " Se adjunta el historial de sensores que lo justifica." if evidencia else ""
            self.notificar(
                codigo,
                "Tu local ha sido cerrado temporalmente",
                f"Categoría: {categoria}. Motivo escrito por la policía: {motivo}{pruebas} "
                f"Si crees que no está justificado, puedes presentar una reclamación.",
            )
        # 5. Al cerrar, el bar se vacía: sus sensores vuelven poco a poco a valores normales.
        if sensor_controller is not None:
            sensor_controller.vaciar(codigo)
        return ""

    def reabrir_local(self, usuario, codigo, nota):
        """La policía vuelve a abrir un bar cerrado."""
        if usuario.rol != "Autoridad":
            return "Solo la policía puede reabrir un local."
        cierre = self.cierre_activo(codigo)
        if cierre is None:
            return "Este local no está cerrado."
        texto = nota.strip() or "El local puede volver a abrir."
        cierre["activo"] = 0
        with transaccion():
            datos.actualizar_cierre(cierre)
            self.apuntar_incidencia(codigo, TIPO_REAPERTURA, nombre_policia(usuario), texto)
            self.notificar(codigo, "Tu local ya puede volver a abrir", texto)
        return ""

    # ------------------------------------------------------------------
    # RECLAMACIONES
    # ------------------------------------------------------------------
    def reclamar(self, usuario, codigo, texto):
        """El propietario reclama un cierre que cree injustificado."""
        # 1. Solo el propietario de ESE local.
        if usuario.rol != "Propietario" or usuario.codigo_negocio != codigo:
            return "Solo el propietario del local puede reclamar."
        texto = texto.strip()
        if not texto:
            return "Escribe por qué crees que el cierre no está justificado."
        cierre = self.cierre_activo(codigo)
        if cierre is None:
            return "Tu local no está cerrado."
        # 2. Solo una reclamación por cierre.
        if cierre["estado_reclamacion"]:
            return "Ya has presentado una reclamación para este cierre."
        # 3. La guardamos como "Pendiente", con su log y el aviso a la policía.
        cierre["reclamacion"] = texto
        cierre["estado_reclamacion"] = "Pendiente"
        with transaccion():
            datos.actualizar_cierre(cierre)
            self.apuntar_incidencia(codigo, TIPO_RECLAMACION, usuario.nombre, texto)
            self.notificar(None, f"Nueva reclamación del local {codigo}", texto)
        return ""

    def reclamaciones_pendientes(self):
        """Cierres con una reclamación que la policía aún no ha valorado."""
        return datos.cierres_con_reclamacion_pendiente()

    def resolver_reclamacion(self, usuario, codigo, justificado, respuesta):
        """La policía valora una reclamación.

        justificado = True  -> el cierre estaba bien hecho: el local sigue cerrado.
        justificado = False -> el cierre no estaba justificado: el local se reabre.
        """
        if usuario.rol != "Autoridad":
            return "Solo la policía puede valorar reclamaciones."
        respuesta = respuesta.strip()
        if not respuesta:
            return "Escribe una respuesta para el propietario."
        pendientes = list(datos.cierres_con_reclamacion_pendiente(codigo))
        if not pendientes:
            return "No hay ninguna reclamación pendiente de este local."
        cierre = pendientes[0]
        cierre["respuesta"] = respuesta
        if justificado:
            cierre["estado_reclamacion"] = "Justificado"
            titulo = "Reclamación rechazada: el cierre está justificado"
        else:
            cierre["estado_reclamacion"] = "No justificado"
            # El cierre no era justo: el local se reabre.
            cierre["activo"] = 0
            titulo = "Reclamación aceptada: tu local puede volver a abrir"
        with transaccion():
            datos.actualizar_cierre(cierre)
            self.apuntar_incidencia(
                codigo, TIPO_RESOLUCION, nombre_policia(usuario), f"{cierre['estado_reclamacion']}. {respuesta}"
            )
            self.notificar(codigo, titulo, respuesta)
        return ""

    # ------------------------------------------------------------------
    # DEMANDAS DE LOS VECINOS Y EMERGENCIAS
    # ------------------------------------------------------------------
    def presentar_demanda(self, usuario, codigo, categoria, descripcion, dni, foto):
        """Un vecino denuncia a un bar (por ejemplo, porque un sensor se usa de forma ilegítima).

        Necesita el bar de la lista, una categoría, la explicación, su DNI/NIE y una foto.
        """
        if usuario.rol != "Vecino":
            return "Solo los vecinos pueden presentar demandas."
        local = buscar_local(codigo or "")
        if local is None:
            return "Elige el bar de la lista."
        if categoria not in CATEGORIAS_DEMANDA:
            return "Elige el motivo de la demanda."
        descripcion = descripcion.strip()
        if len(descripcion) < MINIMO_LETRAS_MOTIVO:
            return f"Explica lo que pasa (mínimo {MINIMO_LETRAS_MOTIVO} letras)."
        dni = dni.strip().upper()
        if not dni_valido(dni):
            return "Escribe un DNI o NIE válido (ejemplo 12345678Z)."
        error = error_imagen(foto)
        if error:
            return f"Foto: {error}"
        with transaccion():
            datos.guardar_demanda(
                {"tipo": "Demanda", "local": codigo, "fecha": fecha_actual(), "autor": usuario.email,
                 "nombre": usuario.nombre, "dni": dni, "categoria": categoria, "descripcion": descripcion,
                 "foto": foto}
            )
            self.apuntar_incidencia(codigo, TIPO_DEMANDA, "Vecino (identificado)", f"[{categoria}] {descripcion}")
            self.notificar(None, f"Nueva demanda vecinal contra {local.nombre} ({codigo})", f"{categoria}: {descripcion}")
        return ""

    def alertar_emergencia(self, usuario, codigo, categoria, descripcion):
        """Un vecino o un propietario avisa a la policía de una emergencia (el bar es opcional)."""
        if usuario.rol not in ("Vecino", "Propietario"):
            return "Solo vecinos y propietarios avisan de emergencias."
        if categoria not in CATEGORIAS_EMERGENCIA:
            return "Elige qué tipo de emergencia es."
        descripcion = descripcion.strip()
        if not descripcion:
            return "Explica brevemente qué pasa y dónde."
        codigo = codigo or None
        if codigo and buscar_local(codigo) is None:
            return "Ese local no existe."
        lugar = f" en {codigo}" if codigo else ""
        with transaccion():
            datos.guardar_demanda(
                {"tipo": "Emergencia", "local": codigo, "fecha": fecha_actual(), "autor": usuario.email,
                 "nombre": usuario.nombre, "categoria": categoria, "descripcion": descripcion}
            )
            if codigo:
                self.apuntar_incidencia(codigo, TIPO_EMERGENCIA, usuario.nombre, f"[{categoria}] {descripcion}")
            self.notificar(None, f"EMERGENCIA{lugar}: {categoria}", f"{usuario.nombre}: {descripcion}")
        return ""

    def demandas_de(self, usuario, tipo="", estado=""):
        """Demandas que puede ver el usuario: la Autoridad todas; el vecino solo las suyas."""
        if usuario.rol == "Autoridad":
            return list(datos.demandas(tipo, estado))
        if usuario.rol in ("Vecino", "Propietario"):
            return list(datos.demandas(tipo, estado, usuario.email))
        return []

    def resolver_demanda(self, usuario, id_demanda, estado, respuesta):
        """La policía cambia el estado de una demanda o emergencia."""
        if usuario.rol != "Autoridad":
            return "Solo la policía puede gestionar las demandas."
        if estado not in ESTADOS_DEMANDA:
            return "Ese estado no existe."
        demanda = datos.buscar_demanda(id_demanda)
        if demanda is None:
            return "Esa demanda ya no existe."
        datos.actualizar_demanda(id_demanda, estado, respuesta.strip() or demanda["respuesta"])
        return ""
