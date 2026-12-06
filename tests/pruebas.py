"""PRUEBAS automáticas. Para ejecutarlas, desde la carpeta del proyecto:

    python -m unittest tests.pruebas

Cada prueba trabaja con una base de datos nueva en una carpeta temporal: la
base de datos y los JSON reales de src/models NO se tocan.
"""
import json
import os
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace

from src.app import App
from src.controllers.sensor_controller import COLORES, fecha_actual, momentos_historial
from src.models import base_datos, sensor
from src.models.lista_enlazada import ListaEnlazada
from src.models.local import APROBADO, actualizar_verificacion, cargar_locales, simplificar_calle
from src.models.usuario import Usuario, cargar_usuarios
from src.views.bar_sensores_view import BarSensoresView
from src.views.panel_sensores_view import PanelSensoresView
from src.views.piezas_sensores import grafico_barras, grafico_lineas

MOTIVO = "Ruido muy por encima del límite durante toda la noche."


class PaginaFalsa:
    """Hace de ventana de Flet: guarda lo último que se ha enseñado."""

    width = 400
    title = theme_mode = dialogo = None

    def clean(self):
        self.pantalla = None

    def add(self, pantalla):
        self.pantalla = pantalla

    def update(self):
        pass

    def show_dialog(self, dialogo):
        self.dialogo = dialogo

    def pop_dialog(self):
        self.dialogo = None


def textos(control):
    """Todos los textos que hay dentro de una pantalla, en uno solo."""
    partes = []
    for nombre in ("value", "label", "tooltip"):
        valor = getattr(control, nombre, None)
        if isinstance(valor, str):
            partes.append(valor)
    for nombre in ("content", "controls", "rows", "cells", "columns"):
        valor = getattr(control, nombre, None)
        if isinstance(valor, str):
            partes.append(valor)
        elif isinstance(valor, (list, tuple)):
            for hijo in valor:
                partes.append(textos(hijo))
        elif valor is not None:
            partes.append(textos(valor))
    return " | ".join(partes)


class ConDatosTemporales(unittest.TestCase):
    def setUp(self):
        # La base de datos se crea en una carpeta temporal vacía.
        self.temporal = tempfile.TemporaryDirectory()
        self.carpeta_real = base_datos.CARPETA
        base_datos.CARPETA = self.temporal.name
        self.escribir("ids_policiales.json", ["POL-0001", "POL-0002"])
        self.datos_iniciales()
        self.app = App(PaginaFalsa())
        self.sensores = self.app.sensor_controller
        self.vigilancia = self.app.vigilancia_controller
        self.locales = self.app.local_controller
        self.login = self.app.login_controller
        # Un usuario de prueba por rol.
        self.vecino = self.login.users.buscar_por_email("vecino@arguelles.es")
        self.dueno = self.login.users.buscar_por_email("bar@arguelles.es")
        self.policia = self.login.users.buscar_por_email("ayto@arguelles.es")

    def tearDown(self):
        base_datos.CARPETA = self.carpeta_real
        self.temporal.cleanup()

    def datos_iniciales(self):
        """JSON que habrá en la carpeta antes de crear la base de datos (ninguno más)."""

    def escribir(self, nombre, datos):
        """Escribe un JSON inicial en la carpeta temporal."""
        with open(os.path.join(self.temporal.name, nombre), "w", encoding="utf-8") as archivo:
            json.dump(datos, archivo)

    def poner_valor(self, codigo, tipo, valor):
        """Cambia el valor actual de un sensor (añade una medida nueva)."""
        actual = sensor.sensores_actuales(codigo).buscar(lambda s: s["tipo"] == tipo)
        sensor.insertar_medida(actual["id"], valor, fecha_actual())

    def crear_aprobado(self, codigo, nombre):
        """Crea un local nuevo y lo da por aprobado por la policía (para las pruebas que no van de eso)."""
        local = self.locales.crear(codigo, nombre, "Calle X 1", "Bar", "50")[0]
        actualizar_verificacion(local.codigo, APROBADO, "")
        return local

    def pantalla(self, usuario):
        """Textos del panel principal de un usuario."""
        self.app.usuario = usuario
        self.app.ir_a_principal()
        return textos(self.app.page.pantalla)


class PruebasListaEnlazada(unittest.TestCase):
    def test_vacia(self):
        lista = ListaEnlazada()
        self.assertEqual((len(lista), list(lista), lista.ultimos(3)), (0, [], []))
        self.assertFalse(lista)
        self.assertIsNone(lista.buscar(lambda x: True))
        self.assertEqual(lista.eliminar(lambda x: True), 0)

    def test_anadir_y_recorrer(self):
        lista = ListaEnlazada([2, 3])
        lista.append(4)
        lista.insertar_inicio(1)
        self.assertEqual(list(lista), [1, 2, 3, 4])
        self.assertEqual(list(reversed(lista)), [4, 3, 2, 1])
        self.assertEqual(lista.ultimos(2), [4, 3])
        self.assertIn(3, lista)

    def test_insertar_inicio_en_vacia(self):
        lista = ListaEnlazada()
        lista.insertar_inicio(1)
        lista.append(2)
        self.assertEqual(list(reversed(lista)), [2, 1])

    def test_eliminar_en_cada_posicion(self):
        # (dato que se borra, lo que debe quedar)
        for borrar, queda in ((1, [2, 3]), (2, [1, 3]), (3, [1, 2]), (9, [1, 2, 3])):
            lista = ListaEnlazada([1, 2, 3])
            lista.eliminar(lambda x: x == borrar)
            self.assertEqual(list(lista), queda)
            self.assertEqual(list(reversed(lista)), queda[::-1])
            self.assertEqual(len(lista), len(queda))

    def test_eliminar_todos_y_seguir(self):
        lista = ListaEnlazada([1, 1])
        self.assertEqual(lista.eliminar(lambda x: True), 2)
        lista.append(5)
        self.assertEqual((list(lista), list(reversed(lista))), ([5], [5]))

    def test_filtrar(self):
        pares = ListaEnlazada([1, 2, 3, 4]).filtrar(lambda x: x % 2 == 0)
        self.assertIsInstance(pares, ListaEnlazada)
        self.assertEqual(list(pares), [2, 4])


class PruebasBaseDeDatos(ConDatosTemporales):
    def test_tablas_e_indices(self):
        nombres = [f["name"] for f in base_datos.consultar("SELECT name FROM sqlite_master")]
        for nombre in ("locales", "usuarios", "ids_policiales", "sensores", "medidas", "incidencias",
                       "cierres", "notificaciones", "medidas_por_sensor", "un_cierre_activo"):
            self.assertIn(nombre, nombres)

    def test_devuelve_listas_enlazadas(self):
        self.assertIsInstance(base_datos.consultar("SELECT * FROM locales"), ListaEnlazada)
        self.assertIsInstance(cargar_locales(), ListaEnlazada)
        self.assertIsInstance(cargar_usuarios(), ListaEnlazada)

    def test_claves_ajenas(self):
        # Un sensor de un local que no existe no se puede guardar.
        with self.assertRaises(sqlite3.IntegrityError):
            sensor.insertar_sensor("NEG-999", "ruido")
        # Ni un usuario con un ID policial que no está en la lista oficial.
        with self.assertRaises(sqlite3.IntegrityError):
            self.login.users.crear_usuario("X", "x@x.es", "1234", "Autoridad", id_policial="POL-9999")

    def test_transaccion_todo_o_nada(self):
        antes = len(self.vigilancia.incidencias_de("NEG-001"))
        with self.assertRaises(sqlite3.IntegrityError):
            with base_datos.transaccion():
                self.vigilancia.apuntar_incidencia("NEG-001", "Prueba", "Yo", "Se tiene que deshacer")
                sensor.insertar_sensor("NEG-999", "ruido")
        self.assertEqual(len(self.vigilancia.incidencias_de("NEG-001")), antes)

    def test_un_solo_cierre_activo_por_local(self):
        self.vigilancia.cerrar_local(self.policia, "NEG-001", MOTIVO)
        with self.assertRaises(sqlite3.IntegrityError):
            base_datos.insertar("cierres", {"local": "NEG-001", "fecha": "x", "policia": "x", "motivo": "x"})

    def test_texto_con_sql_se_guarda_tal_cual(self):
        texto = "Robert'); DROP TABLE locales; --"
        self.assertEqual(self.login.users.cambiar_calle(self.vecino, texto), "")
        self.assertEqual(self.login.users.buscar_por_email("vecino@arguelles.es").calle, texto)
        self.assertIsNotNone(self.locales.buscar("NEG-001"))

    def test_sin_json_crea_los_datos_de_prueba(self):
        self.assertEqual([l.codigo for l in cargar_locales()], ["NEG-001"])
        self.assertEqual(len(cargar_usuarios()), 3)
        self.assertEqual(len(self.sensores.sensores_de("NEG-001")), 5)


class PruebasImportarJson(ConDatosTemporales):
    def datos_iniciales(self):
        self.escribir("locales.json", [
            {"codigo": "NEG-001", "nombre": "Bar Demo", "direccion": "Calle Ferraz 10", "tipo": "Bar", "aforo": 80},
            {"codigo": "NEG-003", "nombre": "Otro", "direccion": "C/Gato 1", "tipo": "Bar", "aforo": 50},
        ])
        # Usuarios del Sprint 1 y 2: sin calle, con "" en vez de NULL y con un local que ya no existe.
        self.escribir("usuarios.json", [
            {"nombre": "V", "email": "vecino@arguelles.es", "rol": "Vecino", "password_hash": "h",
             "codigo_negocio": "", "id_policial": ""},
            {"nombre": "P", "email": "bar@arguelles.es", "rol": "Propietario", "password_hash": "h",
             "codigo_negocio": "NEG-001", "id_policial": ""},
            {"nombre": "A", "email": "ayto@arguelles.es", "rol": "Autoridad", "password_hash": "h",
             "codigo_negocio": "", "id_policial": "POL-0001"},
            {"nombre": "Q", "email": "q@a.es", "rol": "Propietario", "password_hash": "h",
             "codigo_negocio": "NEG-777", "id_policial": ""},
        ])
        self.escribir("sensores.json", [
            {"local": "NEG-001", "tipo": "temperatura", "valor": 25.0, "fecha": "2026-11-13 17:51"},
            {"local": "NEG-777", "tipo": "temperatura", "valor": 1.0, "fecha": "2026-11-13 17:51"},
        ])
        self.escribir("historial_sensores.json", [
            {"local": "NEG-001", "tipo": "temperatura", "valor": 20.0, "fecha": "2026-11-12 17:51"},
            {"local": "NEG-001", "tipo": "temperatura", "valor": 25.0, "fecha": "2026-11-13 17:51"},
            {"local": "NEG-777", "tipo": "temperatura", "valor": 1.0, "fecha": "2026-11-13 17:51"},
        ])
        self.escribir("incidencias.json", [
            {"local": "NEG-001", "fecha": "2026-11-12 23:51", "tipo": "Nivel peligroso",
             "autor": "Sistema de sensores", "descripcion": "x"},
        ])
        self.escribir("notificaciones.json", [
            {"para": "Autoridad", "fecha": "2026-11-12 23:51", "titulo": "t", "mensaje": "m", "leida": False},
            {"para": "NEG-777", "fecha": "2026-11-12 23:51", "titulo": "t", "mensaje": "m", "leida": False},
        ])

    def test_importa_el_historial_previo(self):
        medidas = self.sensores.historial_de("NEG-001", "temperatura", 10000)
        importadas = [m for m in medidas if m["fecha"] in ("2026-11-12 17:51", "2026-11-13 17:51")]
        self.assertEqual([m["valor"] for m in importadas], [25.0, 20.0])
        # El historial se completa hacia atrás hasta 30 días y hacia delante hasta ahora (sin huecos).
        self.assertEqual(medidas[0]["fecha"][:10], fecha_actual()[:10])
        self.assertLessEqual(medidas[-1]["fecha"], self.sensores.medidas_periodo("mes")[-1]["fecha"])
        # Los valores sin decimales vuelven como enteros (58 y no 58.0).
        self.poner_valor("NEG-001", "aforo", 58.0)
        self.assertEqual(repr(self.sensores.valor("NEG-001", "aforo")), "58")
        # Los demás sensores y el otro local reciben su historial inventado.
        self.assertEqual(len(self.sensores.sensores_de("NEG-001")), 5)
        self.assertEqual(len(self.sensores.historial_de("NEG-003", "ruido", 10000)), len(momentos_historial()))

    def test_importa_usuarios_antiguos_y_avisos(self):
        self.assertEqual(self.dueno.codigo_negocio, "NEG-001")
        self.assertEqual(self.policia.id_policial, "POL-0001")
        self.assertEqual(self.vecino.calle, "")
        self.assertEqual(self.login.users.buscar_por_email("q@a.es").codigo_negocio, "")
        self.assertEqual(len(self.vigilancia.incidencias_de("NEG-001")), 1)
        self.assertEqual(self.vigilancia.sin_leer(self.policia), 1)

    def test_solo_se_importa_una_vez(self):
        self.escribir("locales.json", [])
        base_datos.preparar()
        self.assertEqual(len(cargar_locales()), 2)

    def test_json_danado_no_deja_base_de_datos_a_medias(self):
        base_datos.CARPETA = tempfile.mkdtemp(dir=self.temporal.name)
        with open(os.path.join(base_datos.CARPETA, "cierres.json"), "w", encoding="utf-8") as archivo:
            archivo.write("[{")
        with self.assertRaises(ValueError):
            base_datos.preparar()
        self.assertIsNone(base_datos.consultar_uno("SELECT name FROM sqlite_master WHERE name = 'medidas'"))


class PruebasSensores(ConDatosTemporales):
    def test_umbrales(self):
        # (tipo, valor, color esperado). El Bar Demo tiene un aforo de 80.
        casos = [
            ("temperatura", 27, "verde"), ("temperatura", 27.1, "amarillo"),
            ("temperatura", 30, "amarillo"), ("temperatura", 30.1, "rojo"),
            ("humedad", 29.9, "rojo"), ("humedad", 30, "amarillo"), ("humedad", 34.9, "amarillo"),
            ("humedad", 35, "verde"), ("humedad", 65, "verde"), ("humedad", 70, "amarillo"),
            ("humedad", 70.1, "rojo"),
            ("calidad_aire", 799, "verde"), ("calidad_aire", 800, "amarillo"),
            ("calidad_aire", 1199, "amarillo"), ("calidad_aire", 1200, "rojo"),
            ("ruido", 65, "verde"), ("ruido", 65.1, "amarillo"), ("ruido", 80, "amarillo"), ("ruido", 80.1, "rojo"),
            ("aforo", 64, "verde"), ("aforo", 65, "amarillo"), ("aforo", 80, "amarillo"), ("aforo", 81, "rojo"),
        ]
        for tipo, valor, color in casos:
            self.assertEqual(self.sensores.color_sensor("NEG-001", tipo, valor), color, (tipo, valor))

    def test_todos_los_bares_tienen_todos_los_sensores(self):
        self.assertEqual([s["tipo"] for s in self.sensores.sensores_de("NEG-001")], sensor.TIPOS_SENSOR)

    def test_bar_antiguo_recibe_los_sensores_nuevos(self):
        base_datos.ejecutar("DELETE FROM sensores WHERE tipo IN ('ruido', 'aforo')")
        self.sensores.medir_todos()
        self.assertEqual(len(self.sensores.sensores_de("NEG-001")), 5)

    def test_leds_y_ventilador(self):
        # Sprint 4: cada componente se enciende en cuanto su sensor sale del verde (amarillo o rojo).
        for tipo, valor in (("temperatura", 31), ("humedad", 50), ("calidad_aire", 500)):
            self.poner_valor("NEG-001", tipo, valor)
        self.assertEqual(self.sensores.leds("NEG-001"), {"rojo": True, "azul": False, "verde": False})
        self.assertTrue(self.sensores.ventilador("NEG-001"))
        self.poner_valor("NEG-001", "temperatura", 20)
        self.assertFalse(self.sensores.ventilador("NEG-001"))
        # 900 ppm es "precaución" (amarillo): ya enciende el LED verde y el ventilador.
        self.poner_valor("NEG-001", "calidad_aire", 900)
        self.assertTrue(self.sensores.leds("NEG-001")["verde"])
        self.assertTrue(self.sensores.ventilador("NEG-001"))

    def test_color_bar_es_el_peor(self):
        for tipo, valor in (("temperatura", 20), ("humedad", 50), ("calidad_aire", 500), ("ruido", 50), ("aforo", 10)):
            self.poner_valor("NEG-001", tipo, valor)
        self.assertEqual(self.sensores.color_bar("NEG-001"), "verde")
        self.poner_valor("NEG-001", "ruido", 70)
        self.assertEqual(self.sensores.color_bar("NEG-001"), "amarillo")
        self.poner_valor("NEG-001", "aforo", 90)
        self.assertEqual(self.sensores.color_bar("NEG-001"), "rojo")

    def test_medir_guarda_todo_el_historial(self):
        antes = len(self.sensores.historial_de("NEG-001", "ruido", 10000))
        for _ in range(3):
            self.app.medir()
        self.assertEqual(len(self.sensores.historial_de("NEG-001", "ruido", 10000)), antes + 3)

    def test_historial_y_estadisticas(self):
        medidas = self.sensores.historial_de("NEG-001", "ruido", 24)
        self.assertEqual(len(medidas), 24)
        self.assertEqual(medidas[0]["fecha"][:10], fecha_actual()[:10])
        self.assertEqual(self.sensores.estadisticas([{"valor": 1}, {"valor": 2}, {"valor": 6}]), (1, 3.0, 6))
        self.assertIsNone(self.sensores.estadisticas([]))

    def test_simular_solo_el_propietario(self):
        self.locales.crear("NEG-002", "Ajeno", "Calle X 1", "Bar", "50")
        # El vecino y la Autoridad no pueden; el propietario solo en SU bar.
        self.assertNotEqual(self.sensores.simular(self.policia, "NEG-001", "alerta"), "")
        self.assertNotEqual(self.sensores.simular(self.vecino, "NEG-001", "alerta"), "")
        self.assertNotEqual(self.sensores.simular(self.dueno, "NEG-002", "alerta"), "")
        self.assertEqual(self.sensores.escenario("NEG-001"), "normal")
        self.assertEqual(self.sensores.simular(self.dueno, "NEG-001", "alerta"), "")
        self.assertEqual(self.vigilancia.todas_las_incidencias("Simulación", 5)[0]["local"], "NEG-001")
        # En 4 lecturas los valores llegan a la alerta (los aparatos aún no han tenido tiempo).
        for _ in range(4):
            self.app.medir()
        self.assertEqual(self.sensores.color_bar("NEG-001"), "rojo")


class PruebasLocales(ConDatosTemporales):
    def crear(self):
        return self.locales.crear("neg-002", "Otro", "C/ Martín de los Heros, nº 3", "Bar", "50")

    def test_local_nuevo_tiene_sensores_desde_el_principio(self):
        self.crear()
        self.assertEqual(len(self.sensores.sensores_de("NEG-002")), 5)
        self.assertGreater(self.sensores.valor("NEG-002", "temperatura"), 0)

    def test_eliminar_borra_tambien_sus_datos(self):
        self.crear()
        self.vigilancia.cerrar_local(self.policia, "NEG-002", MOTIVO)
        self.assertEqual(self.locales.eliminar(self.policia, "NEG-002"), "")
        self.assertEqual(len(self.vigilancia.cerrados()), 0)
        for tabla in ("sensores", "incidencias", "cierres", "notificaciones"):
            self.assertEqual(len(base_datos.consultar(f"SELECT * FROM {tabla} WHERE local = 'NEG-002'")), 0)
        huerfanas = "SELECT * FROM medidas WHERE sensor NOT IN (SELECT id FROM sensores)"
        self.assertEqual(len(base_datos.consultar(huerfanas)), 0)
        # El propietario de ese local se queda sin local (NULL), no con un código que no existe.
        self.assertEqual(self.dueno.codigo_negocio, "NEG-001")
        # Los datos de los demás locales siguen ahí.
        self.assertEqual(len(self.sensores.sensores_de("NEG-001")), 5)
        # Y si se vuelve a crear, empieza abierto.
        self.crear()
        self.assertIsNone(self.vigilancia.cierre_activo("NEG-002"))

    def test_permisos(self):
        otro = self.crear()[0]
        suyo = self.locales.buscar("NEG-001")
        # (usuario, puede eliminar, puede ver el suyo, puede ver el otro)
        for usuario, eliminar, ver_suyo, ver_otro in (
            (self.vecino, False, False, False),
            (self.dueno, False, True, False),
            (self.policia, True, True, True),
        ):
            self.assertEqual(self.locales.puede_eliminar(usuario), eliminar)
            self.assertEqual(self.locales.puede_ver_sensores(usuario, suyo), ver_suyo)
            self.assertEqual(self.locales.puede_ver_sensores(usuario, otro), ver_otro)
        self.assertNotEqual(self.locales.eliminar(self.dueno, "NEG-002"), "")
        self.assertIsNotNone(self.locales.buscar("NEG-002"))

    def test_calles(self):
        for texto, esperado in (
            ("Calle Ferraz 10", "ferraz"), ("C/Gato nº0", "gato"), ("c/ Martín de los Heros, nº 3 bajo B", "martin de los heros"),
            ("FERRAZ", "ferraz"), ("Calle 2 de Mayo 5", "2 de mayo"), ("Callejón del Gato 1", "callejon del gato"),
        ):
            self.assertEqual(simplificar_calle(texto), esperado)
        self.assertEqual([l.codigo for l in self.locales.de_calle("ferraz")], ["NEG-001"])
        self.assertEqual(len(self.locales.de_calle("")), 0)


class PruebasAcceso(ConDatosTemporales):
    def registrar(self, email, rol, codigo):
        return self.login.registrar("Ana", email, "1234", "1234", rol, codigo)

    def test_registro_por_rol(self):
        self.assertIsNone(self.registrar("a@a.es", "Vecino", "  ")[0])
        self.assertEqual(self.registrar("a@a.es", "Vecino", " Calle Ferraz ")[0].calle, "Calle Ferraz")
        self.assertIsNone(self.registrar("b@a.es", "Propietario", "NEG-999")[0])
        self.assertIsNone(self.registrar("b@a.es", "Propietario", "NEG-001")[0])  # ya existe ese local
        self.assertIsNone(self.registrar("c@a.es", "Autoridad", "POL-0001")[0])  # ya usado
        policia = self.registrar("c@a.es", "Autoridad", "pol-0002")[0]
        self.assertEqual((policia.id_policial, policia.calle), ("POL-0002", ""))

    def test_login(self):
        self.assertIsNotNone(self.login.autenticar("VECINO@arguelles.es", "1234")[0])
        self.assertIsNone(self.login.autenticar("vecino@arguelles.es", "mal")[0])

    def test_cambiar_calle(self):
        users = self.login.users
        self.assertEqual(users.cambiar_calle(self.vecino, " Calle Princesa "), "")
        self.assertEqual(users.buscar_por_email(self.vecino.email).calle, "Calle Princesa")
        self.assertNotEqual(users.cambiar_calle(self.vecino, " "), "")
        self.assertNotEqual(users.cambiar_calle(self.dueno, "Calle X"), "")


class PruebasVigilancia(ConDatosTemporales):
    def test_un_solo_aviso_por_alerta(self):
        self.poner_valor("NEG-001", "ruido", 95)
        for _ in range(3):
            self.vigilancia.revisar_alertas(self.sensores)
        self.assertEqual(self.vigilancia.sin_leer(self.policia), 1)
        self.assertTrue(self.vigilancia.alerta_abierta("NEG-001"))
        for tipo, valor in (("temperatura", 20), ("humedad", 50), ("calidad_aire", 500), ("ruido", 50), ("aforo", 10)):
            self.poner_valor("NEG-001", tipo, valor)
        self.vigilancia.revisar_alertas(self.sensores)
        self.assertFalse(self.vigilancia.alerta_abierta("NEG-001"))

    def test_cierre_reclamacion_y_resolucion(self):
        v = self.vigilancia
        self.assertNotEqual(v.cerrar_local(self.dueno, "NEG-001", MOTIVO), "")
        self.assertNotEqual(v.cerrar_local(self.policia, "NEG-001", "corto"), "")
        self.assertEqual(v.cerrar_local(self.policia, "NEG-001", MOTIVO), "")
        self.assertNotEqual(v.cerrar_local(self.policia, "NEG-001", MOTIVO), "")
        self.assertEqual(v.sin_leer(self.dueno), 1)
        self.assertNotEqual(v.reclamar(self.vecino, "NEG-001", "No es justo"), "")
        self.assertEqual(v.reclamar(self.dueno, "NEG-001", "No es justo"), "")
        self.assertNotEqual(v.reclamar(self.dueno, "NEG-001", "Otra vez"), "")
        self.assertEqual(len(v.reclamaciones_pendientes()), 1)
        self.assertNotEqual(v.resolver_reclamacion(self.dueno, "NEG-001", False, "Sí"), "")
        self.assertEqual(v.resolver_reclamacion(self.policia, "NEG-001", False, "Tienes razón"), "")
        self.assertIsNone(v.cierre_activo("NEG-001"))
        self.assertEqual(v.ultimo_cierre("NEG-001")["estado_reclamacion"], "No justificado")
        self.assertEqual(len(v.incidencias_de("NEG-001")), 3)
        self.assertEqual(len(v.todas_las_incidencias("Reclamación", 10)), 1)

    def test_justificado_sigue_cerrado_y_se_reabre(self):
        v = self.vigilancia
        v.cerrar_local(self.policia, "NEG-001", MOTIVO)
        v.reclamar(self.dueno, "NEG-001", "No es justo")
        v.resolver_reclamacion(self.policia, "NEG-001", True, "Está justificado")
        self.assertIsNotNone(v.cierre_activo("NEG-001"))
        self.assertNotEqual(v.reabrir_local(self.vecino, "NEG-001", ""), "")
        self.assertEqual(v.reabrir_local(self.policia, "NEG-001", ""), "")
        self.assertIsNone(v.cierre_activo("NEG-001"))

    def test_marcar_leidas_no_afecta_a_otros(self):
        self.vigilancia.notificar(None, "A", "a")
        self.vigilancia.notificar("NEG-001", "B", "b")
        self.vigilancia.marcar_leidas(self.dueno)
        self.assertEqual(self.vigilancia.sin_leer(self.dueno), 0)
        self.assertEqual(self.vigilancia.sin_leer(self.policia), 1)
        self.assertEqual(self.vigilancia.notificaciones_de(self.vecino), [])


class PruebasPantallas(ConDatosTemporales):
    def test_panel_del_vecino(self):
        texto = self.pantalla(self.vecino)
        self.assertIn("Mi calle: Calle Ferraz", texto)
        # Sprint 4: el vecino ve TODOS los sensores en tiempo real, pero sin gráficos ni historial.
        for visible in ("Ruido", "Aforo", "Temperatura", "Valores en tiempo real", "Notificaciones"):
            self.assertIn(visible, texto)
        for oculto in ("Ver sensores", "Cerrar temporalmente", "Periodo de los gráficos", "Mínimo"):
            self.assertNotIn(oculto, texto)

    def test_vecino_sin_calle_o_sin_bares(self):
        self.vecino.calle = ""
        self.assertIn("Todavía no has indicado tu calle", self.pantalla(self.vecino))
        self.vecino.calle = "Calle Inventada"
        self.assertIn("No hay locales registrados en tu calle", self.pantalla(self.vecino))

    def test_panel_del_propietario(self):
        self.locales.crear("NEG-002", "Ajeno", "Calle X 1", "Bar", "50")
        texto = self.pantalla(self.dueno)
        self.assertIn("Mi local: Bar Demo", texto)
        self.assertIn("Incidencias de mi local", texto)
        # 5 tarjetas con estadísticas (las de su local) y solo un botón de detalle (el suyo).
        self.assertEqual(texto.count("Mínimo"), 5)
        self.assertEqual(texto.count("Ver sensores e incidencias"), 1)
        self.assertNotIn("Resumen de la zona", texto)

    def test_propietario_sin_local(self):
        self.locales.eliminar(self.policia, "NEG-001")
        self.assertIn("ya no está registrado", self.pantalla(self.dueno))

    def test_propietario_cerrado_puede_reclamar(self):
        self.vigilancia.cerrar_local(self.policia, "NEG-001", MOTIVO)
        texto = self.pantalla(self.dueno)
        self.assertIn("Presentar reclamación", texto)
        self.assertIn(MOTIVO, texto)

    def test_panel_de_la_autoridad(self):
        self.poner_valor("NEG-001", "ruido", 95)
        texto = self.pantalla(self.policia)
        for visible in ("Resumen de la zona", "Temperatura actual", "Incidencias de la zona", "Cerrar temporalmente"):
            self.assertIn(visible, texto)

    def test_filtros_y_comparacion(self):
        self.crear_aprobado("NEG-002", "Zeta")
        # Valores fijos: de noche el historial inventado trae alertas.
        for tipo, valor in (("temperatura", 20), ("humedad", 50), ("calidad_aire", 500), ("ruido", 50), ("aforo", 10)):
            self.poner_valor("NEG-001", tipo, valor)
        self.poner_valor("NEG-002", "ruido", 95)
        self.app.usuario = self.policia
        panel = PanelSensoresView(self.app)
        panel.construir()
        # El más peligroso, primero.
        self.assertIn("Zeta", textos(panel.lista_bares.controls[0]))
        panel.buscador.value = "neg-001"
        panel.filtrar_bares("evento")
        self.assertEqual(len(panel.lista_bares.controls), 1)
        panel.buscador.value = ""
        for estado in ["todos", "cerrado"] + COLORES:
            panel.estado.value = estado
            panel.filtrar_bares("evento")
        for tipo in sensor.TIPOS_SENSOR:
            panel.tipo.value = tipo
            panel.comparar("evento")
            self.assertIn("Zeta", textos(panel.grafico))
        panel.tipo_incidencia.value = "Reapertura"
        panel.filtrar_incidencias("evento")
        self.assertIn("No hay incidencias", textos(panel.log))

    def test_detalle_del_bar(self):
        bar = self.locales.buscar("NEG-001")
        # La Autoridad puede cerrar el bar, pero no tiene simulador (no cambia nada del bar).
        self.app.usuario = self.policia
        texto = textos(BarSensoresView(self.app, bar).construir())
        self.assertIn("Cerrar temporalmente", texto)
        self.assertNotIn("Simulador", texto)
        self.app.usuario = self.dueno
        self.assertNotIn("Simulador", textos(BarSensoresView(self.app, bar).construir()))
        # Un vecino no puede abrirlo: la pantalla no cambia.
        self.app.usuario = self.vecino
        self.app.page.pantalla = "la de antes"
        self.app.ir_a_bar(bar)
        self.assertEqual(self.app.page.pantalla, "la de antes")

    def test_resto_de_pantallas(self):
        for usuario in (self.vecino, self.dueno, self.policia):
            self.app.entrar(usuario)
            self.app.ir_a_locales()
            self.assertIn("Bar Demo", textos(self.app.page.pantalla))
            self.app.ir_a_editar_local(self.locales.buscar("NEG-001"))
            self.app.ir_a_registro()
        self.app.ir_a_login()
        self.assertIsNone(self.app.usuario)

    def test_ventanita_de_la_calle(self):
        self.pantalla(self.vecino)
        PanelSensoresView(self.app).pedir_calle(None)
        dialogo = self.app.page.dialogo
        # controls[1] es la caja y actions[1] el botón "Guardar".
        dialogo.actions[1].on_click(None)
        self.assertIsNotNone(self.app.page.dialogo)  # vacía: sigue abierta con el error
        dialogo.content.controls[1].value = "Calle Princesa"
        dialogo.actions[1].on_click(None)
        self.assertIsNone(self.app.page.dialogo)
        self.assertIn("Mi calle: Calle Princesa", textos(self.app.page.pantalla))

    def test_graficos_con_pocos_datos_o_iguales(self):
        limites = {"precaucion": 5, "peligro": 10}
        for valores in ([], [1], [5, 5], [0, 0, 0]):
            medidas = [{"valor": v, "fecha": "2026-11-25 10:00"} for v in valores]
            grafico_lineas(medidas, limites)
        grafico_barras([])
        grafico_barras([("A", 0, "verde")])

    def test_grafico_se_adapta_al_tamano(self):
        medidas = [{"valor": v, "fecha": "2026-11-25 10:00"} for v in (3, 20, 8)]
        lienzo = grafico_lineas(medidas, {"precaucion": 5, "peligro": 10}).controls[0].controls[1]
        lienzo.update = lambda: None
        lienzo.on_resize(SimpleNamespace(width=600, height=130))
        # 2 límites + 2 tramos + 1 punto, todo dentro del lienzo.
        self.assertEqual(len(lienzo.shapes), 5)
        for forma in lienzo.shapes[:4]:
            self.assertTrue(0 <= forma.x1 <= 600 and 0 <= forma.x2 <= 600)
            self.assertTrue(0 <= forma.y1 <= 130 and 0 <= forma.y2 <= 130)


class PruebasDatosAntiguos(ConDatosTemporales):
    def test_autoridad_antigua_sin_id(self):
        # Cuentas del Sprint 1: el panel debe abrirse aunque no tengan ID policial.
        self.assertIn("Resumen", self.pantalla(Usuario("Vieja", "v@a.es", "Autoridad", "x")))


# Una "imagen" PNG de prueba: solo importan sus primeros bytes (la firma del formato).
PNG = bytes([0x89]) + b"PNG" + bytes(20)


class PruebasMapaYPerfil(ConDatosTemporales):
    def test_columnas_nuevas_en_base_de_datos_antigua(self):
        # Una base de datos de antes no tiene la columna: preparar() la añade sin perder nada.
        base_datos.ejecutar("ALTER TABLE cierres DROP COLUMN evidencia")
        base_datos.preparar()
        columnas = [f["name"] for f in base_datos.consultar("PRAGMA table_info(cierres)")]
        self.assertIn("evidencia", columnas)
        self.assertEqual(len(cargar_locales()), 1)

    def test_propietario_tiene_que_poner_pin_e_imagen(self):
        datos = ("NEG-001", "Bar Demo", "Calle Ferraz 10", "Bar", "80")
        self.assertIsNone(self.locales.modificar(self.dueno, *datos)[0])  # sin pin
        self.assertIsNone(self.locales.modificar(self.dueno, *datos, pin=(0.5, 0.5))[0])  # sin imagen
        self.assertIsNone(self.locales.modificar(self.dueno, *datos, pin=(0.5, 0.5), imagen=b"texto")[0])
        self.assertIsNone(self.locales.modificar(self.dueno, *datos, pin=(2, 0.5), imagen=PNG)[0])
        # Al entrar, mientras no lo complete, se le lleva al formulario.
        self.app.entrar(self.dueno)
        self.assertIn("Completa el alta de tu bar", textos(self.app.page.pantalla))
        local, error = self.locales.modificar(self.dueno, *datos, pin=(0.4, 0.6), imagen=PNG)
        self.assertEqual(error, "")
        self.assertTrue(self.locales.buscar("NEG-001").en_el_mapa())
        # Si no manda pin ni imagen, se quedan los que ya tenía.
        self.assertEqual(self.locales.modificar(self.dueno, *datos)[1], "")
        self.assertEqual(self.locales.buscar("NEG-001").pin_x, 0.4)
        self.assertEqual(len(self.locales.en_el_mapa()), 1)
        self.app.entrar(self.dueno)
        self.assertIn("¡Hola", textos(self.app.page.pantalla))

    def test_foto_y_aspecto(self):
        users = self.login.users
        self.assertNotEqual(users.cambiar_foto(self.vecino, b"no es una imagen"), "")
        self.assertEqual(users.cambiar_foto(self.vecino, PNG), "")
        self.assertNotEqual(users.cambiar_aspecto(self.vecino, "fucsia", "Azul"), "")
        self.assertEqual(users.cambiar_aspecto(self.vecino, "oscuro", "Verde"), "")
        guardado = users.buscar_por_email(self.vecino.email)
        self.assertEqual((guardado.foto, guardado.tema, guardado.paleta), (PNG, "oscuro", "Verde"))
        self.app.entrar(guardado)
        self.assertEqual(self.app.page.theme_mode.value, "dark")


class PruebasHistorialYDispositivos(ConDatosTemporales):
    def test_historial_de_un_mes_con_medidas_cada_5_minutos(self):
        todas = self.sensores.historial_de("NEG-001", "ruido", 10000)
        self.assertLessEqual(todas[-1]["fecha"], self.sensores.medidas_periodo("mes")[-1]["fecha"])
        self.assertGreaterEqual(len(self.sensores.medidas_periodo("hora", "NEG-001", "ruido")), 12)
        self.assertEqual(len(self.sensores.medidas_periodo("dia", "NEG-001")), 5 * len(
            self.sensores.medidas_periodo("dia", "NEG-001", "ruido")))

    def test_historial_corto_se_completa_sin_cambiar_el_valor_actual(self):
        actual = self.sensores.valor("NEG-001", "ruido")
        base_datos.ejecutar("DELETE FROM medidas WHERE fecha < ?", (self.sensores.medidas_periodo("dia")[-1]["fecha"],))
        self.sensores.medir_todos()
        self.assertGreater(len(self.sensores.historial_de("NEG-001", "ruido", 10000)), 700)
        self.assertEqual(self.sensores.historial_de("NEG-001", "ruido", 2)[1]["valor"], actual)

    def test_hueco_hasta_ahora_se_rellena(self):
        # Como si la aplicación hubiera estado cerrada el último día.
        base_datos.ejecutar("DELETE FROM medidas WHERE fecha > ?", (self.sensores.medidas_periodo("dia")[-1]["fecha"],))
        self.assertEqual(self.sensores.medidas_periodo("5horas"), [])
        self.sensores.medir_todos()
        self.assertGreaterEqual(len(self.sensores.medidas_periodo("hora", "NEG-001", "ruido")), 12)
        # Un hueco en medio (5 días sin medidas) también se rellena.
        mes = self.sensores.medidas_periodo("mes")[-1]["fecha"]
        base_datos.ejecutar("DELETE FROM medidas WHERE fecha > date(?, '+3 days') AND fecha < date(?, '+8 days')", (mes, mes))
        self.assertEqual(len(sensor.huecos_historial(mes, 2)), 5)
        self.sensores.medir_todos()
        self.assertEqual(len(sensor.huecos_historial(mes, 2)), 0)

    def test_dispositivos_solo_el_propietario(self):
        for tipo, valor in (("temperatura", 20), ("humedad", 50), ("calidad_aire", 500)):
            self.poner_valor("NEG-001", tipo, valor)
        self.assertNotEqual(self.sensores.cambiar_modo(self.vecino, "NEG-001", "rojo", "encendido"), "")
        self.assertNotEqual(self.sensores.cambiar_modo(self.policia, "NEG-001", "rojo", "encendido"), "")
        self.assertNotEqual(self.sensores.cambiar_modo(self.dueno, "NEG-001", "rojo", "a medias"), "")
        self.assertEqual(self.sensores.cambiar_modo(self.dueno, "NEG-001", "rojo", "encendido"), "")
        self.assertEqual(self.sensores.cambiar_modo(self.dueno, "NEG-001", "ventilador", "encendido"), "")
        self.assertTrue(self.sensores.leds("NEG-001")["rojo"])
        self.assertTrue(self.sensores.ventilador("NEG-001"))
        self.sensores.cambiar_modo(self.dueno, "NEG-001", "rojo", "automatico")
        self.assertFalse(self.sensores.leds("NEG-001")["rojo"])
        self.assertEqual(len(self.vigilancia.todas_las_incidencias("Control de dispositivos", 10)), 3)


class PruebasCierresYDemandas(ConDatosTemporales):
    def tranquilo(self):
        for tipo, valor in (("temperatura", 20), ("humedad", 50), ("calidad_aire", 500), ("ruido", 50), ("aforo", 10)):
            self.poner_valor("NEG-001", tipo, valor)

    def test_cierre_automatico_adjunta_los_sensores_en_rojo(self):
        v = self.vigilancia
        self.tranquilo()
        automatica = "Automática (niveles peligrosos)"
        self.assertNotEqual(v.cerrar_local(self.policia, "NEG-001", "", automatica, self.sensores), "")
        self.poner_valor("NEG-001", "ruido", 95)
        self.assertEqual(v.cerrar_local(self.policia, "NEG-001", "", automatica, self.sensores), "")
        cierre = v.cierre_activo("NEG-001")
        self.assertIn("Ruido: 95 dB", cierre["motivo"])
        self.assertEqual([p["tipo"] for p in v.evidencia(cierre)], ["ruido"])
        # El propietario ve las pruebas en su panel.
        self.assertIn("Pruebas adjuntas por la policía", self.pantalla(self.dueno))

    def test_cierre_por_categoria(self):
        v = self.vigilancia
        self.assertNotEqual(v.cerrar_local(self.policia, "NEG-001", MOTIVO, "Inventada", self.sensores), "")
        self.assertEqual(v.cerrar_local(self.policia, "NEG-001", MOTIVO, "Aforo superado", self.sensores), "")
        cierre = v.cierre_activo("NEG-001")
        self.assertEqual(cierre["categoria"], "Aforo superado")
        self.assertEqual(len(v.evidencia(cierre)[0]["medidas"]), 36)
        self.assertEqual(len(v.historico_cierres(self.dueno)), 1)
        self.assertEqual(v.historico_cierres(self.vecino), [])

    def test_demanda_de_vecino(self):
        v = self.vigilancia
        bien = ("NEG-001", "Sensor tapado, apagado o manipulado", "Han puesto una caja encima del sensor de ruido.")
        self.assertNotEqual(v.presentar_demanda(self.dueno, *bien, "12345678Z", PNG), "")
        self.assertNotEqual(v.presentar_demanda(self.vecino, *bien, "12345678A", PNG), "")  # letra mal
        self.assertNotEqual(v.presentar_demanda(self.vecino, *bien, "12345678Z", None), "")  # sin foto
        self.assertNotEqual(v.presentar_demanda(self.vecino, "NEG-999", *bien[1:], "12345678Z", PNG), "")
        self.assertEqual(v.presentar_demanda(self.vecino, *bien, "x1234567l", PNG), "")  # NIE válido
        self.assertEqual(v.sin_leer(self.policia), 1)
        mias = v.demandas_de(self.vecino)
        self.assertEqual((len(mias), mias[0]["dni"], mias[0]["foto"]), (1, "X1234567L", PNG))
        self.assertNotEqual(v.resolver_demanda(self.vecino, mias[0]["id"], "Archivada", ""), "")
        self.assertEqual(v.resolver_demanda(self.policia, mias[0]["id"], "Revisada", "Lo miramos"), "")
        self.assertEqual(v.demandas_de(self.vecino)[0]["respuesta"], "Lo miramos")

    def test_emergencia(self):
        v = self.vigilancia
        self.assertNotEqual(v.alertar_emergencia(self.policia, "", "Incendio o humo", "Sale humo"), "")
        self.assertNotEqual(v.alertar_emergencia(self.vecino, "", "Incendio o humo", " "), "")
        self.assertEqual(v.alertar_emergencia(self.vecino, "", "Incendio o humo", "Sale humo del portal 3"), "")
        self.assertEqual(v.alertar_emergencia(self.dueno, "NEG-001", "Pelea o agresión", "Pelea en la puerta"), "")
        self.assertTrue(v.notificaciones_de(self.policia)[0]["titulo"].startswith("EMERGENCIA"))
        self.assertIn("Emergencias sin atender", self.pantalla(self.policia))
        self.assertEqual(len(v.demandas_de(self.policia, "Emergencia", "Pendiente")), 2)


class PruebasComunidad(ConDatosTemporales):
    def setUp(self):
        super().setUp()
        self.comunidad = self.app.comunidad_controller
        self.ana = self.login.users.crear_usuario("Ana", "ana@a.es", "1234", "Vecino", calle="Calle Ferraz")

    def test_reservas(self):
        c = self.comunidad
        self.assertNotEqual(c.reservar(self.vecino, "NEG-001", "01/01/2000", "21:00", "4"), "")  # pasado
        self.assertNotEqual(c.reservar(self.vecino, "NEG-001", "31/12/2099", "21:00", "999"), "")  # aforo
        self.assertNotEqual(c.reservar(self.vecino, "NEG-001", "mañana", "21:00", "4"), "")
        self.assertNotEqual(c.reservar(self.dueno, "NEG-001", "31/12/2099", "21:00", "4"), "")
        self.assertEqual(c.reservar(self.vecino, "NEG-001", "31/12/2099", "21:00", "4"), "")
        reserva = c.reservas_de(self.dueno)[0]
        self.assertEqual((reserva["dia"], reserva["nombre"]), ("2099-12-31", "Vecino Demo"))
        self.assertNotEqual(c.cambiar_reserva(self.vecino, reserva["id"], "Confirmada"), "")
        self.assertEqual(c.cambiar_reserva(self.dueno, reserva["id"], "Confirmada"), "")
        self.assertNotEqual(c.cambiar_reserva(self.ana, reserva["id"], "Cancelada"), "")
        self.assertEqual(c.cambiar_reserva(self.vecino, reserva["id"], "Cancelada"), "")
        self.vigilancia.cerrar_local(self.policia, "NEG-001", MOTIVO)
        self.assertNotEqual(c.reservar(self.vecino, "NEG-001", "31/12/2099", "21:00", "4"), "")

    def test_foro_de_quedadas(self):
        c = self.comunidad
        self.assertEqual(c.publicar(self.vecino, "", "¡Hola, barrio!"), "")
        self.assertEqual(c.publicar(self.ana, "NEG-001", "¿Quedamos?", "31/12/2099", "20:30"), "")
        self.assertNotEqual(c.publicar(self.ana, "NEG-001", "¿Quedamos?", "01/01/2000", "20:30"), "")
        self.assertNotEqual(c.publicar(self.ana, "NEG-001", "   "), "")
        self.assertNotEqual(c.publicar(self.policia, "", "Hola"), "")
        self.assertEqual([m["texto"] for m in c.mensajes_foro("")], ["¡Hola, barrio!"])
        quedada = c.mensajes_foro("NEG-001")[0]
        self.assertEqual((quedada["quedada"], quedada["nombre"]), ("2099-12-31 20:30", "Ana"))
        self.assertNotEqual(c.borrar_del_foro(self.vecino, quedada["id"]), "")
        self.assertEqual(c.borrar_del_foro(self.ana, quedada["id"]), "")
        self.assertEqual(c.mensajes_foro("NEG-001"), [])

    def test_mensajes_entre_vecinos(self):
        c = self.comunidad
        self.assertEqual([v.email for v in c.vecinos(self.vecino)], ["ana@a.es"])
        self.assertNotEqual(c.enviar(self.dueno, "ana@a.es", "Hola"), "")
        self.assertNotEqual(c.enviar(self.vecino, "bar@arguelles.es", "Hola"), "")
        self.assertNotEqual(c.enviar(self.vecino, self.vecino.email, "Hola"), "")
        self.assertEqual(c.enviar(self.vecino, "ana@a.es", "Hola, Ana"), "")
        self.assertEqual(c.enviar(self.vecino, "ana@a.es", "¿Vienes el viernes?"), "")
        self.assertEqual(c.sin_leer(self.ana), {"vecino@arguelles.es": 2})
        self.app.usuario = self.ana
        self.app.ir_a_principal()
        # El menú enseña un circulito con el número de mensajes sin leer junto a "Comunidad".
        self.assertEqual(self.app.contadores()["comunidad"], 2)
        self.assertIn("Comunidad: ", textos(self.app.page.pantalla.controls[0]))
        conversacion = c.conversacion(self.ana, "vecino@arguelles.es")
        self.assertEqual([m["texto"] for m in conversacion], ["Hola, Ana", "¿Vienes el viernes?"])
        self.assertEqual(c.sin_leer(self.ana), {})


class PruebasPantallasNuevas(ConDatosTemporales):
    def test_todas_las_pantallas_nuevas_por_rol(self):
        self.app.comunidad_controller.publicar(self.vecino, "", "Hola")
        self.vigilancia.alertar_emergencia(self.vecino, "NEG-001", "Otra", "Algo pasa")
        for usuario in (self.vecino, self.dueno, self.policia):
            self.app.usuario = usuario
            for pantalla in ("inicio", "principal", "mapa", "locales", "comunidad", "demandas", "dispositivos", "datos",
                             "perfil"):
                getattr(self.app, f"ir_a_{pantalla}")()
                self.assertTrue(textos(self.app.page.pantalla))
        self.app.usuario = self.vecino
        self.app.ir_a_comunidad(vecino="vecino@arguelles.es")
        self.assertIn("Foro y planes del barrio", textos(self.app.page.pantalla))

    def test_periodos_de_los_graficos(self):
        self.app.usuario = self.dueno
        for periodo in ("hora", "5horas", "dia", "mes"):
            self.app.periodo = periodo
            self.app.ir_a_bar(self.locales.buscar("NEG-001"))
        self.assertIn("Último mes", textos(self.app.page.pantalla))

    def test_lista_de_datos_y_descargas(self):
        base_datos.CARPETA_DESCARGAS = self.temporal.name
        from src.views.datos_view import DatosView
        for usuario in (self.vecino, self.dueno, self.policia):
            self.app.usuario = usuario
            vista = DatosView(self.app)
            vista.construir()
            for que in vista.tablas():
                vista.que.value = que
                vista.mostrar_tabla("evento")
                # [0] es la fila con el aviso y el botón de descarga.
                vista.resultado.controls[0].controls[1].on_click(None)
        archivos = [n for n in os.listdir(self.temporal.name) if n.endswith(".csv")]
        self.assertTrue(any(n.startswith("historial_sensores") for n in archivos))
        with open(os.path.join(self.temporal.name, sorted(archivos)[0]), encoding="utf-8-sig") as archivo:
            self.assertIn(";", archivo.readline())

    def test_grafico_con_horas(self):
        medidas = [{"valor": v, "fecha": f"2026-11-25 10:{m:02d}"} for v, m in ((3, 40), (20, 20), (8, 0))]
        grafico = grafico_lineas(medidas, {"precaucion": 5, "peligro": 10})
        self.assertEqual([t.value for t in grafico.controls[1].controls], ["10:00", "10:10", "10:20", "10:30", "10:40"])


if __name__ == "__main__":
    unittest.main()


# ----------------------------------------------------------------------
# SPRINT 4
# ----------------------------------------------------------------------
class PruebasAltaYCambiosDeLocales(ConDatosTemporales):
    def registrar_dueno(self, codigo, nombre_local="Bar Nuevo", aforo="40"):
        return self.login.registrar("Luis", "luis@a.es", "1234", "1234", "Propietario", codigo,
                                    nombre_local, "Calle Ferraz 20", "Bar", aforo)

    def test_el_propietario_da_de_alta_su_local_al_registrarse(self):
        self.assertIsNone(self.registrar_dueno("NEG-001")[0])  # ese código ya existe
        self.assertIsNone(self.registrar_dueno("BAR-7")[0])  # formato incorrecto
        self.assertIsNone(self.registrar_dueno("NEG-005", aforo="0")[0])  # datos del local mal
        self.assertIsNone(self.locales.buscar("NEG-005"))  # si algo falla, no se crea nada
        dueno = self.registrar_dueno("neg-005")[0]
        self.assertEqual(dueno.codigo_negocio, "NEG-005")
        local = self.locales.buscar("NEG-005")
        self.assertEqual((local.nombre, local.aforo), ("Bar Nuevo", 40))
        self.assertEqual(len(self.sensores.sensores_de("NEG-005")), 5)
        # Todavía tiene que poner pin e imagen: al entrar va al formulario de su local.
        self.assertEqual(self.locales.sin_completar(dueno).codigo, "NEG-005")

    def test_la_autoridad_no_tiene_boton_de_nuevo_local(self):
        self.app.usuario = self.policia
        self.app.ir_a_locales()
        self.assertNotIn("Nuevo local", textos(self.app.page.pantalla))

    def test_la_autoridad_no_puede_cambiar_los_datos_de_un_bar(self):
        bar = self.locales.buscar("NEG-001")
        self.assertFalse(self.locales.puede_editar(self.policia, bar))
        # Puede ver sus sensores y eliminarlo, pero no modificarlo.
        self.assertTrue(self.locales.puede_ver_sensores(self.policia, bar))
        local, error = self.locales.modificar(self.policia, "NEG-001", "Otro", "Calle Ferraz 10", "Bar", "60",
                                              (0.5, 0.5), PNG)
        self.assertIsNone(local)
        self.assertNotEqual(error, "")
        self.assertEqual(self.locales.buscar("NEG-001").aforo, 80)
        self.assertEqual(self.locales.buscar("NEG-001").nombre, "Bar Demo")
        # En la lista de locales no tiene el botón "Editar" y el formulario no se abre.
        self.app.usuario = self.policia
        self.app.ir_a_locales()
        self.assertNotIn("Editar", textos(self.app.page.pantalla))
        self.app.page.pantalla = "la de antes"
        self.app.ir_a_editar_local(bar)
        self.assertEqual(self.app.page.pantalla, "la de antes")

    def test_al_cerrar_un_bar_vuelve_a_valores_normales(self):
        # El propietario simula una alerta; al cerrarlo la policía, el bar se vacía.
        self.sensores.simular(self.dueno, "NEG-001", "alerta")
        error = self.vigilancia.cerrar_local(self.policia, "NEG-001", "Motivo de prueba bastante largo",
                                             "Otro motivo", self.sensores)
        self.assertEqual(error, "")
        self.assertEqual(self.sensores.escenario("NEG-001"), "normal")

    def test_si_el_propietario_cambia_su_local_no_hay_aviso(self):
        self.locales.modificar(self.dueno, "NEG-001", "Bar Demo", "Calle Ferraz 10", "Bar", "70", (0.5, 0.5), PNG)
        self.assertEqual(self.vigilancia.notificaciones_de(self.dueno), [])


# Bytes de una imagen PNG mínima (la "firma" de los PNG) para las pruebas.
PNG = bytes([0x89]) + b"PNG" + b"0" * 20


class PruebasDispositivosAutomaticos(ConDatosTemporales):
    def poner_normal(self):
        for tipo, valor in (("temperatura", 20), ("humedad", 50), ("calidad_aire", 500), ("ruido", 50), ("aforo", 10)):
            self.poner_valor("NEG-001", tipo, valor)

    def test_cada_sensor_enciende_su_aparato(self):
        self.poner_normal()
        self.assertEqual(self.sensores.aparatos_encendidos("NEG-001"), [])
        self.poner_valor("NEG-001", "ruido", 70)  # amarillo
        self.poner_valor("NEG-001", "aforo", 90)  # más del 100 % de 80 personas: rojo
        self.assertEqual(self.sensores.aparatos_encendidos("NEG-001"),
                         ["Limitador de sonido (ruido)", "Control de acceso en la puerta (aforo)"])

    def test_historial_de_activaciones(self):
        self.poner_normal()
        self.sensores.revisar_componentes("NEG-001")
        self.poner_valor("NEG-001", "ruido", 90)
        self.sensores.revisar_componentes("NEG-001")
        ultima = self.sensores.historial_activaciones("NEG-001")[0]
        self.assertEqual((ultima["componente"], ultima["encendido"], ultima["origen"]), ("limitador", 1, "Automático"))
        self.assertIn("Ruido: 90 dB", ultima["motivo"])
        # Revisar otra vez sin cambios no apunta nada nuevo.
        total = len(self.sensores.historial_activaciones("NEG-001"))
        self.sensores.revisar_componentes("NEG-001")
        self.assertEqual(len(self.sensores.historial_activaciones("NEG-001")), total)
        # Un cambio manual del propietario queda como "Manual".
        self.sensores.cambiar_modo(self.dueno, "NEG-001", "ventilador", "encendido")
        ultima = self.sensores.historial_activaciones("NEG-001")[0]
        self.assertEqual((ultima["componente"], ultima["origen"]), ("ventilador", "Manual (Bar Demo)"))

    def test_los_aparatos_estabilizan_el_bar(self):
        self.sensores.simular(self.dueno, "NEG-001", "alerta")
        for _ in range(4):
            self.app.medir()
        self.assertEqual(self.sensores.color_bar("NEG-001"), "rojo")
        self.assertTrue(self.sensores.aparatos_encendidos("NEG-001"))
        # Con los aparatos encendidos, los valores vuelven solos a lo normal y se apagan.
        for _ in range(12):
            self.app.medir()
        self.assertEqual(self.sensores.color_bar("NEG-001"), "verde")
        self.assertEqual(self.sensores.aparatos_encendidos("NEG-001"), [])
        apagados = [fila for fila in self.sensores.historial_activaciones("NEG-001") if not fila["encendido"]]
        self.assertTrue(apagados)

    def test_aparato_apagado_a_mano_no_estabiliza(self):
        for componente in ("ventilador", "deshumidificador", "limitador", "puerta"):
            self.sensores.cambiar_modo(self.dueno, "NEG-001", componente, "apagado")
        self.sensores.simular(self.dueno, "NEG-001", "alerta")
        for _ in range(12):
            self.app.medir()
        self.assertEqual(self.sensores.color_bar("NEG-001"), "rojo")

    def test_pantalla_de_dispositivos(self):
        self.app.usuario = self.dueno
        self.app.medir()
        self.app.ir_a_dispositivos()
        texto = textos(self.app.page.pantalla)
        for visible in ("Historial de activaciones", "Limitador de sonido", "Control de acceso", "Aparatos"):
            self.assertIn(visible, texto)


class PruebasPlanesYForo(ConDatosTemporales):
    def setUp(self):
        super().setUp()
        self.comunidad = self.app.comunidad_controller
        self.ana = self.login.users.crear_usuario("Ana", "ana@a.es", "1234", "Vecino", calle="Calle Ferraz")
        self.luis = self.login.users.crear_usuario("Luis", "luis@a.es", "1234", "Vecino", calle="Calle Ferraz")

    def crear_plan(self, usuario, plazas="1", dia="31/12/2099"):
        return self.comunidad.crear_plan(usuario, "NEG-001", "Partido", "Vemos el partido", dia, "21:00", "", plazas)

    def test_crear_plan(self):
        c = self.comunidad
        self.assertNotEqual(c.crear_plan(self.ana, "", "", "Texto", "31/12/2099", "21:00"), "")  # sin título
        self.assertNotEqual(self.crear_plan(self.ana, dia="01/01/2000"), "")  # pasado
        self.assertNotEqual(self.crear_plan(self.ana, plazas="muchas"), "")
        self.assertNotEqual(self.crear_plan(self.policia), "")
        self.assertEqual(self.crear_plan(self.dueno), "")  # los bares también crean planes
        plan = c.mensajes_foro("NEG-001", "planes")[0]
        self.assertEqual((plan["titulo"], plan["lugar"], plan["plazas"], plan["rol"]),
                         ("Partido", "Bar Demo", 1, "Propietario"))
        c.publicar(self.ana, "NEG-001", "Un mensaje normal")
        self.assertEqual(len(c.mensajes_foro("NEG-001", "mensajes")), 1)
        self.assertEqual(len(c.mensajes_foro("NEG-001")), 2)

    def test_apuntarse_a_un_plan(self):
        c = self.comunidad
        self.crear_plan(self.dueno)
        plan = c.mensajes_foro("NEG-001", "planes")[0]["id"]
        self.assertNotEqual(c.apuntarse(self.dueno, plan), "")  # solo vecinos
        self.assertEqual(c.apuntarse(self.ana, plan), "")
        self.assertNotEqual(c.apuntarse(self.ana, plan), "")  # ya apuntada
        self.assertNotEqual(c.apuntarse(self.luis, plan), "")  # completo (1 plaza)
        self.assertEqual([a["nombre"] for a in c.apuntados_a(plan)], ["Ana"])
        # Al creador (el bar) le llega un aviso.
        self.assertIn("Ana se ha apuntado", self.vigilancia.notificaciones_de(self.dueno)[0]["mensaje"])
        self.assertEqual(c.desapuntarse(self.ana, plan), "")
        self.assertEqual(c.apuntarse(self.luis, plan), "")
        self.assertNotEqual(c.desapuntarse(self.ana, plan), "")

    def test_el_creador_no_se_apunta_a_su_plan(self):
        self.crear_plan(self.ana, plazas="")
        plan = self.comunidad.mensajes_foro("NEG-001")[0]["id"]
        self.assertNotEqual(self.comunidad.apuntarse(self.ana, plan), "")
        self.assertEqual(self.comunidad.apuntarse(self.luis, plan), "")
        # El aviso personal le llega a Ana (vecina) y lo ve en su panel.
        self.assertEqual(self.vigilancia.sin_leer(self.ana), 1)
        self.assertIn("Luis se ha apuntado", self.pantalla(self.ana))

    def test_pantalla_del_foro(self):
        self.crear_plan(self.dueno)
        self.app.usuario = self.ana
        self.app.ir_a_comunidad(codigo="NEG-001")
        texto = textos(self.app.page.pantalla)
        for visible in ("PLAN DEL BAR", "Partido", "Apuntarme", "quedan 1 de 1 plazas"):
            self.assertIn(visible, texto)
        self.comunidad.apuntarse(self.ana, self.comunidad.mensajes_foro("NEG-001")[0]["id"])
        self.app.ir_a_comunidad(codigo="NEG-001")
        self.assertIn("Ya no voy", textos(self.app.page.pantalla))


class PruebasPerfilYAmistades(ConDatosTemporales):
    def setUp(self):
        super().setUp()
        self.comunidad = self.app.comunidad_controller
        self.ana = self.login.users.crear_usuario("Ana", "ana@a.es", "1234", "Vecino", calle="Calle Ferraz")

    def test_descripcion(self):
        users = self.login.users
        self.assertEqual(users.cambiar_descripcion(self.vecino, "  Me gusta el fútbol  "), "")
        self.assertEqual(users.buscar_por_email(self.vecino.email).descripcion, "Me gusta el fútbol")
        self.assertNotEqual(users.cambiar_descripcion(self.vecino, "x" * 301), "")

    def test_amistades(self):
        c = self.comunidad
        self.assertNotEqual(c.pedir_amistad(self.vecino, self.vecino.email), "")
        self.assertNotEqual(c.pedir_amistad(self.vecino, self.policia.email), "")  # la Autoridad no
        self.assertEqual(c.pedir_amistad(self.vecino, "ana@a.es"), "")
        self.assertNotEqual(c.pedir_amistad(self.ana, self.vecino.email), "")  # ya hay solicitud
        self.assertEqual((c.relacion(self.vecino, "ana@a.es"), c.relacion(self.ana, self.vecino.email)),
                         ("enviada", "recibida"))
        self.assertEqual(len(c.solicitudes(self.ana)), 1)
        self.assertEqual(self.vigilancia.sin_leer(self.ana), 1)  # aviso de la solicitud
        self.assertNotEqual(c.responder_amistad(self.vecino, "ana@a.es", True), "")  # no le ha llegado a él
        self.assertEqual(c.responder_amistad(self.ana, self.vecino.email, True), "")
        self.assertEqual(c.relacion(self.vecino, "ana@a.es"), "amigos")
        self.assertEqual([a["nombre"] for a in c.amigos(self.vecino)], ["Ana"])
        self.assertEqual(c.quitar_amistad(self.ana, self.vecino.email), "")
        self.assertEqual(c.amigos(self.vecino), [])

    def test_historial_de_interacciones(self):
        c = self.comunidad
        c.publicar(self.vecino, "", "Hola, barrio")
        c.reservar(self.vecino, "NEG-001", "31/12/2099", "21:00", "4")
        c.enviar(self.vecino, "ana@a.es", "Hola, Ana")
        c.pedir_amistad(self.vecino, "ana@a.es")
        c.responder_amistad(self.ana, self.vecino.email, True)
        tipos = [tipo for fecha, tipo, texto in c.historial(self.vecino)]
        for tipo in ("Foro", "Reserva", "Mensaje", "Amistad"):
            self.assertIn(tipo, tipos)

    def test_pantalla_de_perfil_y_perfil_ajeno(self):
        self.comunidad.pedir_amistad(self.ana, self.vecino.email)
        self.app.usuario = self.vecino
        self.app.ir_a_perfil()
        texto = textos(self.app.page.pantalla)
        for visible in ("Sobre mí", "Amistades", "Solicitudes recibidas (1)", "Historial de interacciones"):
            self.assertIn(visible, texto)
        from src.views.perfil_view import ficha_usuario
        ficha_usuario(self.app, "ana@a.es")
        self.assertIn("Aceptar su solicitud", textos(self.app.page.dialogo.actions[0]))


class PruebasInicioYMenu(ConDatosTemporales):
    def test_inicio_con_descripcion_de_cada_apartado(self):
        for usuario in (self.vecino, self.dueno, self.policia):
            # (El propietario de prueba no tiene pin: al entrar iría antes a completar su local.)
            self.app.usuario = usuario
            self.app.ir_a_inicio()
            texto = textos(self.app.page.pantalla)
            self.assertIn("Ahora mismo", texto)
            self.assertIn("¿Qué quieres hacer?", texto)
            self.assertIn("Dónde está cada bar", texto)
        # La Autoridad ve también los bares en peligro y lo pendiente.
        self.assertIn("bares en nivel peligroso", texto)

    def test_boton_leer_sensores_explicado(self):
        texto = self.pantalla(self.policia)
        self.assertIn("Leer sensores ahora", texto)
        self.assertIn("sin esperar", texto)
        self.assertNotIn("Actualizar medidas", texto)

    def test_el_vecino_no_ve_historial_de_medidas(self):
        from src.views.datos_view import DatosView
        self.app.usuario = self.vecino
        vista = DatosView(self.app)
        vista.construir()
        self.assertNotIn("medidas", vista.tablas())
        self.app.ir_a_demandas()
        texto = textos(self.app.page.pantalla)
        self.assertIn("Sensores en tiempo real", texto)
        self.assertNotIn("últimas 5 horas", texto)


# Valores seguros (verde) de los 5 sensores.
NORMALES = (("temperatura", 20), ("humedad", 50), ("calidad_aire", 500), ("ruido", 50), ("aforo", 10))


class PruebasVerificacionPolicial(ConDatosTemporales):
    def setUp(self):
        super().setUp()
        self.nuevo = self.login.registrar("Luis", "luis@a.es", "1234", "1234", "Propietario", "NEG-005",
                                          "Bar Nuevo", "Calle Ferraz 20", "Bar", "40")[0]
        for tipo, valor in NORMALES:
            self.poner_valor("NEG-005", tipo, valor)

    def completar_alta(self):
        self.locales.modificar(self.nuevo, "NEG-005", "Bar Nuevo", "Calle Ferraz 20", "Bar", "40", (0.5, 0.5), PNG)

    def test_el_local_nuevo_espera_la_verificacion(self):
        local = self.locales.buscar("NEG-005")
        self.assertEqual(local.verificacion, "Pendiente")
        # No sale para nadie (listas, mapa, calle) hasta que lo apruebe la policía...
        self.assertNotIn("NEG-005", [bar.codigo for bar in self.locales.listar()])
        self.assertNotIn("NEG-005", [bar.codigo for bar in self.locales.de_calle("Calle Ferraz")])
        # ...pero la policía sí lo tiene en su lista de pendientes y le ha llegado un aviso.
        self.assertEqual([bar.codigo for bar in self.locales.por_verificar()], ["NEG-005"])
        self.assertIn("Local por verificar", self.vigilancia.notificaciones_de(self.policia)[0]["titulo"])
        # Los locales de antes siguen aprobados.
        self.assertTrue(self.locales.buscar("NEG-001").aprobado())

    def test_el_propietario_sin_verificar_solo_ve_su_verificacion(self):
        self.completar_alta()
        self.app.entrar(self.nuevo)
        claves = [opcion[0] for opcion in self.app.opciones_menu()]
        self.assertEqual(claves, ["inicio", "perfil"])
        texto = textos(self.app.page.pantalla)
        self.assertIn("pendiente de verificación", texto)
        self.assertIn("Tus medidas ahora", texto)

    def test_aprobar_solo_con_alta_completa_y_medidas_seguras(self):
        sensores = self.sensores
        # Solo la policía.
        self.assertNotEqual(self.vigilancia.aprobar_local(self.vecino, "NEG-005", sensores), "")
        # Sin pin ni imagen no se puede.
        self.assertIn("completado el alta", self.vigilancia.aprobar_local(self.policia, "NEG-005", sensores))
        self.completar_alta()
        # Con una medida en rojo tampoco.
        self.poner_valor("NEG-005", "ruido", 95)
        self.assertIn("Ruido", self.vigilancia.aprobar_local(self.policia, "NEG-005", sensores))
        # Con todo en verde, sí.
        self.poner_valor("NEG-005", "ruido", 50)
        self.assertEqual(self.vigilancia.aprobar_local(self.policia, "NEG-005", sensores), "")
        self.assertTrue(self.locales.buscar("NEG-005").aprobado())
        self.assertIn("NEG-005", [bar.codigo for bar in self.locales.listar()])
        self.assertIn("aprobado", self.vigilancia.notificaciones_de(self.nuevo)[0]["titulo"])
        # Ya no está pendiente: no se puede aprobar otra vez y el propietario ve todo el menú.
        self.assertNotEqual(self.vigilancia.aprobar_local(self.policia, "NEG-005", sensores), "")
        self.app.usuario = self.nuevo
        self.assertIn("panel", [opcion[0] for opcion in self.app.opciones_menu()])

    def test_rechazar_y_volver_a_pedir(self):
        self.assertNotEqual(self.vigilancia.rechazar_local(self.policia, "NEG-005", "corto"), "")
        motivo = "El aforo declarado no coincide con el local visitado."
        self.assertEqual(self.vigilancia.rechazar_local(self.policia, "NEG-005", motivo), "")
        self.assertEqual(self.locales.buscar("NEG-005").verificacion, "Rechazado")
        self.assertEqual(list(self.locales.por_verificar()), [])
        # El propietario ve el motivo en Inicio.
        self.app.usuario = self.nuevo
        self.app.ir_a_inicio()
        self.assertIn(motivo, textos(self.app.page.pantalla))
        # Al corregir sus datos, vuelve a quedar pendiente.
        self.completar_alta()
        self.assertEqual(self.locales.buscar("NEG-005").verificacion, "Pendiente")
        self.assertIn("vuelve a pedir", self.vigilancia.notificaciones_de(self.policia)[0]["mensaje"])

    def test_pantalla_de_la_policia(self):
        self.completar_alta()
        self.app.usuario = self.policia
        self.app.ir_a_demandas()
        texto = textos(self.app.page.pantalla)
        for visible in ("Locales por verificar (1)", "Bar Nuevo", "Revisión de las medidas", "Aprobar", "Rechazar"):
            self.assertIn(visible, texto)
        self.app.ir_a_inicio()
        self.assertIn("locales por verificar", textos(self.app.page.pantalla))


class PruebasAvisoDeEmergencia(ConDatosTemporales):
    def setUp(self):
        super().setUp()
        for tipo, valor in NORMALES:
            self.poner_valor("NEG-001", tipo, valor)
        self.app.usuario = self.dueno

    def dialogo(self):
        """Título de la ventana que hay abierta ("" si no hay ninguna)."""
        dialogo = self.app.page.dialogo
        return dialogo.title.value if dialogo is not None and hasattr(dialogo, "title") else ""

    def test_sin_peligro_no_hay_aviso(self):
        self.app.avisar_emergencia()
        self.assertEqual(self.dialogo(), "")

    def test_medidas_peligrosas(self):
        self.poner_valor("NEG-001", "ruido", 95)
        self.app.avisar_emergencia()
        self.assertIn("PELIGROSAS", self.dialogo())
        self.assertIn("Baja el volumen", textos(self.app.page.dialogo))
        # Mientras la situación sea la misma, no se repite.
        self.app.page.dialogo = None
        self.app.avisar_emergencia()
        self.assertEqual(self.dialogo(), "")
        # Si vuelve a lo normal y luego otra vez a rojo, sí.
        self.poner_valor("NEG-001", "ruido", 50)
        self.app.avisar_emergencia()
        self.poner_valor("NEG-001", "ruido", 95)
        self.app.avisar_emergencia()
        self.assertIn("PELIGROSAS", self.dialogo())

    def test_bar_cerrado(self):
        self.vigilancia.cerrar_local(self.policia, "NEG-001", MOTIVO, "Exceso de ruido")
        self.app.avisar_emergencia()
        self.assertIn("CERRADO", self.dialogo())
        self.assertIn(MOTIVO, textos(self.app.page.dialogo))

    def test_al_entrar_y_solo_al_propietario(self):
        self.poner_valor("NEG-001", "ruido", 95)
        # entrar() toma medidas nuevas: forzamos el escenario de alerta para que siga en rojo.
        self.sensores.simular(self.dueno, "NEG-001", "alerta")
        self.vigilancia.cerrar_local(self.policia, "NEG-001", MOTIVO, "Exceso de ruido")
        self.app.entrar(self.dueno)
        self.assertIn("CERRADO", self.dialogo())
        self.app.page.dialogo = None
        self.app.usuario = self.vecino
        self.app.avisar_emergencia()
        self.assertEqual(self.dialogo(), "")

    def test_el_propietario_recibe_aviso_si_su_bar_pasa_a_rojo(self):
        self.poner_valor("NEG-001", "ruido", 95)
        self.vigilancia.revisar_alertas(self.sensores)
        self.assertEqual(self.vigilancia.notificaciones_de(self.dueno)[0]["titulo"], "Medidas peligrosas en tu local")


class PruebasInterfaz(ConDatosTemporales):
    def test_bienvenida_en_pantalla_ancha(self):
        self.app.page.width = 1200
        self.app.ir_a_login()
        texto = textos(self.app.page.pantalla)
        self.assertIn("Bienvenido de nuevo", texto)
        self.assertIn("Monitorización ambiental del barrio", texto)
        self.app.ir_a_registro()
        self.assertIn("Crear cuenta", textos(self.app.page.pantalla))

    def test_en_el_movil_solo_el_formulario(self):
        self.app.ir_a_login()
        self.assertNotIn("Monitorización ambiental del barrio", textos(self.app.page.pantalla))

    def test_menu_con_el_usuario(self):
        self.app.page.width = 1200
        self.app.usuario = self.policia
        self.app.ir_a_inicio()
        self.assertIn("Autoridad", textos(self.app.menu("inicio")))
