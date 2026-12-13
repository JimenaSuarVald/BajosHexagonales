# Guía del código — Sensores, alertas policiales y cierres

Esta parte de la aplicación añade:

1. **Sensores simulados en todos los bares** (temperatura, humedad, calidad del aire, ruido y aforo), guardados en la base de datos con su **historial** y sus **gráficos**.
2. **Semáforo** en cada local: 🟢 verde, 🟡 amarillo o 🔴 rojo.
3. **LEDs de aviso**: 🔴 rojo por temperatura, 🔵 azul por humedad y 🟢 verde por calidad del aire.
4. **Aparatos que corrigen el problema** (Sprint 4): ventilador (temperatura y aire), control de
   humedad, limitador de sonido (ruido) y control de acceso en la puerta (aforo). Se **encienden
   solos** en cuanto su sensor sale del verde y, tras unas lecturas encendidos, **estabilizan** el bar.
   Cada encendido y apagado queda en el **historial de activaciones**.
5. **Alertas a la policía** cuando un bar llega a niveles peligrosos.
6. **Cierre temporal** de un bar por la policía, que antes tiene que escribir el motivo.
7. **Log de incidencias** de cada bar.
8. **Notificaciones** al propietario cuando cierran su bar, con el motivo.
9. **Reclamaciones**: el propietario reclama y la policía decide si el cierre fue justificado o no.

El código sigue el mismo estilo que el resto del proyecto: **MVC**, comentarios en cada bloque y lo más sencillo posible. Si no sabes nada de Python, lee primero los apartados 1 y 2 de `docs/GUIA_DEL_CODIGO.md`.

---

## 1. Cómo probarlo

Desde la carpeta `Proyecto-Informatica-Grupo5`:

```bash
python main.py
```

Se abre la aplicación de siempre (con el mismo login y los mismos usuarios), con el panel de sensores como pantalla principal. Usuarios de prueba (contraseña `1234`):

| Rol | Correo | Qué ver |
|---|---|---|
| Autoridad | `ayto@arguelles.es` | Resumen y comparación de la zona, alertas, cerrar bares, reclamaciones, incidencias |
| Propietario | `bar@arguelles.es` (local `NEG-001`) | «Mi local», sus 5 sensores con gráficos, incidencias y botón de reclamación |
| Vecino | `vecino@arguelles.es` | Los 5 sensores de los bares en tiempo real (sin historial); semáforo de toda la zona |

**Prueba completa paso a paso:**

1. Entra como **Propietario** → **Dispositivos** → **Forzar alerta** → pulsa **Leer sensores ahora** 3 o 4 veces (la Autoridad ya no tiene simulador: no puede cambiar nada de un bar). Los valores suben, los LEDs y los aparatos se encienden y el semáforo se pone rojo. Si sigues pulsando, los aparatos estabilizan el bar: los valores bajan, vuelve el verde y los aparatos se apagan solos (míralo como Propietario en **Dispositivos → Historial de activaciones**).
2. **Volver** al panel: aparece una notificación y el bar sale en «Alertas de niveles peligrosos».
3. Pulsa **Cerrar temporalmente**, escribe el motivo (mínimo 20 letras) y confirma.
4. **Cerrar sesión** y entra como **Propietario**: verás el aviso del cierre con el motivo y el botón **Presentar reclamación**.
5. Escribe la reclamación, cierra sesión y entra otra vez como **Autoridad**: aparece en «Reclamaciones pendientes». Elige **Justificado** (el bar sigue cerrado) o **No justificado** (el bar se reabre). El propietario recibe la respuesta.
6. En el detalle del bar, el **Log de incidencias** muestra todo lo ocurrido.

---

## 2. Archivos

Todos están en `src`, junto al resto del código:

```
main.py                               Arranca App
src/
├── app.py                            Cambia de pantalla, toma medidas y recarga
├── models/                           MODELO (datos y base de datos)
│   ├── base_datos.py                 Base de datos: tablas y consultas
│   ├── sensor.py                     Sensores, medidas y UMBRALES
│   ├── simulador_sensores.py         Se inventa las medidas
│   ├── vigilancia.py                 Incidencias, cierres y notificaciones
│   └── sensores.json, historial_sensores.json, incidencias.json, notificaciones.json
│                                     Datos iniciales (historial previo) que se copian a la base de datos
├── controllers/                      CONTROLADOR (reglas)
│   ├── sensor_controller.py          Semáforo, componentes, historial de activaciones, estabilización y medidas
│   └── vigilancia_controller.py      Alertas, cierres, reclamaciones, notificaciones
└── views/                            VISTA (pantallas)
    ├── piezas_sensores.py            Piezas repetidas: cabecera, semáforo, LED, gráficos, tablas, ventanitas
    ├── panel_sensores_view.py        Panel principal según el rol
    ├── bar_sensores_view.py          Detalle de un bar
    ├── dispositivos_view.py          (Propietario) LEDs, aparatos, historial de activaciones y simulador
    └── locales_view.py               Lista de locales con su semáforo y sus valores de ahora
```

**Orden recomendado de lectura:** `models/base_datos.py` → `models/sensor.py` → `models/simulador_sensores.py` → `models/vigilancia.py` → `controllers/sensor_controller.py` → `controllers/vigilancia_controller.py` → `app.py` → las vistas.

Al crear un local con el CRUD se le dan sus 5 sensores en ese momento. Al eliminarlo se borran también sus sensores, historial, incidencias, cierres y avisos.

---

## 3. Los datos (base de datos)

Todo está en la base de datos (ver el apartado 5 de `GUIA_DEL_CODIGO.md`).

| Tabla | Qué guarda |
|---|---|
| `sensores` | Los 5 sensores de cada local |
| `medidas` | **Todas** las medidas de cada sensor. La última es su valor actual |
| `incidencias` | El **log** de cada bar: fecha, tipo, autor y descripción |
| `cierres` | Los cierres de la policía: motivo, si sigue activo, la reclamación, su estado y la respuesta |
| `notificaciones` | Avisos para un propietario (`local` = su código), para la policía (`local` vacío) o para una persona (`usuario` = su correo) |
| `dispositivos` | El modo de cada componente si el propietario lo ha forzado a mano |
| `activaciones` | **Historial de activaciones**: cada encendido y apagado, con fecha, origen (automático o manual) y motivo |

- **Historial previo:** al crear la base de datos se copian los JSON iniciales. Incluyen 25 medidas, una por hora, de cada uno de los 5 sensores del Bar Demo (del 12 al 13 de noviembre). También incluyen una alerta a medianoche con su normalización y el aviso a la policía.
- Un bar sin sensores (por ejemplo, uno creado con el CRUD) recibe al momento sus 5 sensores con un **historial de 24 horas** (una medida por hora). Entre las 23:00 y la 01:59 el bar está lleno, así que en esas horas salen valores peligrosos.

---

## 4. Reglas: semáforo, componentes y estabilización (`sensor_controller.py`)

Todos los números están en `UMBRALES`, al principio de `models/sensor.py`. Si hay que cambiarlos, solo se cambian ahí.

| Sensor | 🟢 Verde | 🟡 Amarillo (precaución) | 🔴 Rojo (peligro) | LED | Aparato |
|---|---|---|---|---|---|
| Temperatura | hasta 27 °C | de 27 a 30 °C | **más de 30 °C** | 🔴 rojo | Ventilador |
| Humedad | 35 % a 65 % | 30–35 % o 65–70 % | **menos de 30 % o más de 70 %** | 🔵 azul | Control de humedad |
| Calidad del aire (CO2) | «Buena»: menos de 800 ppm | «Moderada»: 800–1199 ppm | **«Mala»: 1200 ppm o más** | 🟢 verde | Ventilador |
| Ruido | hasta 65 dB | de 65 a 80 dB | **más de 80 dB** | — | Limitador de sonido |
| Aforo | hasta el 80 % del máximo del local | del 80 al 100 % | **más del 100 %** | — | Control de acceso en la puerta |

- **Semáforo del bar** = el peor color de sus 5 sensores.
- **Componentes** (tablas `COMPONENTES`, `SENSORES_COMPONENTE` y `APARATO_SENSOR` en `models/sensor.py`):
  cada LED y cada aparato se **enciende solo** en cuanto alguno de sus sensores sale del verde
  (amarillo o rojo) y se **apaga solo** cuando vuelven al verde. Los LEDs solo avisan; los aparatos corrigen.
- **Modo manual**: el propietario puede forzar cada componente a «Encendido» o «Apagado» en *Dispositivos*.
- **Historial de activaciones**: después de cada lectura, `revisar_componentes()` compara el estado de cada
  componente con el último apuntado en la tabla `activaciones` y apunta los cambios (fecha, origen y motivo).
- **Estabilización (simulada)**: cuando un aparato lleva `LECTURAS_PARA_ESTABILIZAR` (3) lecturas encendido,
  las medidas de su sensor van hacia valores normales (`escenario_sensor()`), aunque el bar esté en
  «Forzar alerta». Al volver al verde, el aparato se apaga solo. Si el propietario lo apaga a mano, no estabiliza.

| Función | Qué devuelve |
|---|---|
| `color_sensor(codigo, tipo, valor)` | `"verde"`, `"amarillo"` o `"rojo"` |
| `color_bar(codigo)` | El color del bar |
| `estado_componentes(codigo)` | `{"rojo": True, "ventilador": True, "limitador": False, ...}` |
| `leds(codigo)` / `ventilador(codigo)` | Solo los LEDs / `True` o `False` |
| `aparatos_encendidos(codigo)` | Nombres de los aparatos encendidos |
| `revisar_componentes(codigo, origen)` | Apunta en el historial los componentes que han cambiado |
| `historial_activaciones(codigo)` | El historial de encendidos y apagados |
| `medir_todos()` | Toma una medida nueva en todos los bares |
| `limites(codigo, tipo)` | Los umbrales del sensor (los del aforo, en personas de ese local) |
| `historial_de(codigo, tipo, cantidad)` / `estadisticas(medidas)` | Datos de los gráficos y su mínimo, media y máximo |
| `simular(usuario, codigo, escenario)` | Solo el propietario de ese bar. `"alerta"` o `"normal"`: hacia dónde van las próximas medidas |
| `preparar_sensores()` (función suelta) | Da a cada bar los sensores que le falten |

Las medidas se toman **solas cada 5 minutos**, al iniciar sesión y cada vez que se pulsa **Leer sensores ahora** (antes «Actualizar medidas»). Los valores van cambiando poco a poco, como en un sensor real.

---

## 5. Policía, cierres y reclamaciones (`vigilancia_controller.py`)

Igual que `LocalController`, las funciones que cambian algo devuelven `""` si ha ido bien, o el texto del error. **Los permisos se comprueban aquí**, no solo escondiendo botones.

| Función | Quién | Qué hace |
|---|---|---|
| `revisar_alertas()` | Automático, tras cada medida | Si un bar **aprobado** pasa a **rojo**: lo apunta en su log y **avisa a la policía y al propietario**. Si vuelve a la normalidad, lo apunta también. Solo avisa una vez por alerta. |
| `emergencia_propietario(usuario, sensores)` | Propietario | Lo que tiene que saber YA: su bar **cerrado** o sus sensores **en rojo** (con un consejo por sensor, `CONSEJOS`). `App.avisar_emergencia()` lo enseña en una **ventana roja** al entrar y tras cada medida, una sola vez por situación. |
| `pedir_verificacion(local)` | Automático (registro o corrección) | El local queda **Pendiente**, se apunta en su log y se avisa a la policía. |
| `aprobar_local(usuario, codigo, sensores)` | Autoridad | Solo si el alta está completa (pin e imagen) y **ninguna medida está en rojo** (`revision_medidas`). |
| `rechazar_local(usuario, codigo, motivo)` | Autoridad | Motivo de 20 letras como mínimo; el propietario lo ve y corrige sus datos. |
| `cerrar_local(usuario, codigo, motivo)` | Autoridad | Exige un **motivo de 20 letras como mínimo**. Guarda el cierre, lo apunta en el log y **avisa al propietario con el motivo**. |
| `reabrir_local(usuario, codigo, nota)` | Autoridad | Reabre el bar y avisa al propietario. |
| `reclamar(usuario, codigo, texto)` | Propietario de ese bar | Una reclamación por cierre. Queda «Pendiente» y **avisa a la policía**. |
| `resolver_reclamacion(usuario, codigo, justificado, respuesta)` | Autoridad | **Justificado**: el bar sigue cerrado. **No justificado**: el bar se reabre. El propietario recibe la respuesta. |
| `incidencias_de(codigo)` | Autoridad y Propietario de ese bar | El log del bar, lo más nuevo primero. |
| `todas_las_incidencias(tipo, cantidad)` | Autoridad | El log de toda la zona. |
| `notificaciones_de(usuario)` / `marcar_leidas(usuario)` | Autoridad y Propietario | Sus avisos. |

Recorrido de un cierre con reclamación:

```
Sensores en ROJO ─► revisar_alertas() ─► log "Nivel peligroso" + aviso a la POLICÍA
                                                     │
Policía: "Cerrar temporalmente" + motivo ─► cerrar_local() ─► log "Cierre temporal"
                                                     └──────► aviso al PROPIETARIO (con el motivo)
                                                                     │
Propietario: "Presentar reclamación" ─► reclamar() ─► log "Reclamación" + aviso a la POLICÍA
                                                                     │
Policía: "Justificado" ──────► sigue cerrado ─┐
Policía: "No justificado" ───► se reabre ─────┴► log "Resolución" + aviso al PROPIETARIO
```

---

## 6. Las pantallas

| Pantalla | Archivo | Quién | Qué tiene |
|---|---|---|---|
| Inicio | `inicio_view.py` | Todos | «Ahora mismo» (lo pendiente) y una tarjeta con la **descripción** de cada apartado |
| Panel principal | `panel_sensores_view.py` | Todos | *Leer sensores ahora* (explicado), **cifras grandes** arriba y **pestañas** debajo; la pestaña *Bares de la zona* tiene el semáforo, **valores de ahora**, buscador y filtro |
| | | Vecino | Cifras de su calle. Pestañas: **Mi calle** (los 5 sensores en tiempo real, sin gráficos ni historial) y Avisos |
| | | Propietario | Cifras de su local (estado, aforo, avisos, abierto/cerrado). Pestañas: **Mi local**, Sensores (con gráfico y periodo), Avisos e Incidencias |
| | | Autoridad | Emergencias arriba y **Resumen de la zona** en cifras. Pestañas: Alertas y bares cerrados, **Comparar bares**, Reclamaciones, Avisos e Incidencias de la zona |
| Detalle de un bar | `bar_sensores_view.py` | Autoridad y Propietario de ese bar | LEDs, aparatos encendidos, los 5 sensores con gráfico y tabla, y log. Solo la Autoridad: *Cerrar* y *Reabrir* (sin simulador) |
| Lista de locales | `locales_view.py` | Todos | Semáforo, valores de ahora y cartel de cerrado. *Editar* (solo el propietario, en su local), *Eliminar* (Autoridad), *Ver sensores* si tiene permiso. **Sin «Nuevo local»** |
| Dispositivos | `dispositivos_view.py` | Propietario | LEDs y aparatos (modo automático/encendido/apagado), lecturas para estabilizar, **historial de activaciones** (CSV) y simulador |

Los gráficos (`grafico_lineas` y `grafico_barras`, en `piezas_sensores.py`) se dibujan con Flet, sin instalar nada más.

`piezas_sensores.py` tiene `ventana_texto(...)`: la ventanita donde se escribe el motivo, la reclamación o la respuesta. Si el controlador devuelve un error (por ejemplo, un motivo demasiado corto), lo muestra en rojo y la ventana no se cierra.

`App.recargar()` vuelve a dibujar la pantalla que se está viendo después de cada acción.
