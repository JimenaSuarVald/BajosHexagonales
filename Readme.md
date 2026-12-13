# Proyecto Informática - Grupo 5

## Descripción

Repositorio oficial del proyecto deinformatica del Grupo 5.

La gestión del proyecto se realiza siguiendo la metodología ágil Scrum y utilizando Git y GitHub como sistema de control de versiones.

---

## Estructura de ramas

El proyecto se organiza mediante las siguientes ramas:

### MAIN
Contiene únicamente las versiones estables de cada sprint y los tags asociados a las entregas.

### PRODUCTION
Contiene exclusivamente versiones publicadas provenientes de la rama MAIN.

### DEVELOPMENT
Rama principal de desarrollo e integración del proyecto. Todas las nuevas funcionalidades se integran aquí antes de pasar a MAIN.

---

## Metodología de trabajo

1. Los cambios se suben en DEVELOPMENT mediante Pull Requests.
2. DEVELOPMENT se fusiona en MAIN al finalizar cada sprint.
3. MAIN se publica en PRODUCTION cuando la versión es estable.

---

## Sprint Actual

**Sprint 4: pulido de la interfaz y más funcionalidad** (última etapa)

- Menú principal nuevo (agrupado) y pantalla de **Inicio** con la descripción de cada apartado.
- Botón **«Leer sensores ahora»** explicado (antes «Actualizar medidas»).
- La Autoridad ya no da de alta locales: cada **propietario da de alta el suyo** al registrarse.
- **Solo el propietario cambia los datos de su bar**: la Autoridad (policía) los ve, cierra y reabre
  bares, pero no puede editarlos ni forzar sus sensores.
- Interfaz **sin huecos**: menú lateral oscuro, Panel con cifras grandes y pestañas a todo el ancho,
  tarjetas que llenan la última fila, tablas a todo el ancho y el mapa con la lista de bares al lado.
- Arquitectura **MVC revisada**: las vistas solo hablan con los controladores (nunca con `src/models`).
- Los **componentes** de cada bar (LEDs, ventilador, control de humedad, limitador de sonido y
  control de acceso) se **encienden solos**, guardan un **historial de activaciones** y
  **estabilizan** el bar (simulado).
- Los vecinos ven los sensores **en tiempo real** (sin historial).
- **Foro** más usable y **planes** a los que los vecinos se apuntan.
- **Perfil** con descripción, **amistades** e **historial de interacciones**.
- **Mapa vectorial** de la zona (redibujado a partir de una captura, sin iconos) con los pines de los bares.
- **Verificación policial** de los locales nuevos: la policía revisa sus medidas y los aprueba
  o rechaza antes de que aparezcan en la aplicación.
- **Aviso de emergencia** en ventana para el propietario si cierran su bar o sus medidas son peligrosas.
- **Interfaz más cuidada**: pantalla de bienvenida en el login y el registro, cabeceras con degradado,
  tarjetas y botones redondeados y el usuario conectado en el menú.

Sprints anteriores: dashboards por rol, sensores de ruido y aforo, base de datos SQLite
con historial y listas de nodos enlazados (Sprint 3).

### Cómo ejecutarlo

```bash
python -m pip install -r requirements.txt
python main.py
python -m unittest tests.pruebas   # pruebas automáticas
```

Usuarios de prueba: `usuarios_prueba.txt`. Documentación: carpeta `docs`.


---

## Tecnologías

- Python 3
- [Flet](https://flet.dev/) (interfaz gráfica responsive)
- Base de datos SQLite (datos iniciales en JSON)
- Arquitectura Modelo-Vista-Controlador (MVC)
- Git y GitHub
- Metodología Scrum

