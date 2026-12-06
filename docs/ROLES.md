# Roles de usuario — Bajos de Argüelles

La aplicación tiene **tres roles**. Cada usuario elige el suyo al registrarse y
no se puede cambiar después. El rol decide **qué datos tiene que dar al
registrarse** y **qué puede hacer** dentro de la aplicación.

---

## 1. Vecino

**Quién es:** una persona que vive en la zona de Argüelles.

**Registro:** nombre, correo, contraseña y su **calle** (por ejemplo `Calle Ferraz`). Puede cambiarla después desde su panel.

**Qué puede hacer:**
- Ver la lista de locales de la zona (nombre, tipo, dirección y aforo).
- Ver el semáforo de todos los locales.
- Ver **en tiempo real** el valor de AHORA de los 5 sensores de cada bar (en el panel,
  en Locales, en el mapa y al presentar una demanda). **No** ve su historial ni sus gráficos.
- Escribir en el **foro**, crear **planes** y **apuntarse** a los planes de otros vecinos o de los bares.
- Mandar mensajes privados a otros vecinos (con "Enviado ✓" / "Leído ✓✓").
- Pedir y aceptar **amistades**, escribir su descripción y ver su **historial de interacciones** (Perfil).
- Reservar mesa, presentar demandas y avisar de emergencias.

**Qué NO puede hacer:** crear, modificar ni eliminar locales; ver el historial de los
sensores (ni en "Datos" ni en "Demandas") ni las incidencias privadas.

---

## 2. Propietario

**Quién es:** el dueño o responsable de un local (bar, restaurante, discoteca...).

**Registro (Sprint 4):** el propietario **da de alta su local al registrarse**.
Además de nombre, correo y contraseña, escribe el **código de negocio** de su
local nuevo (por ejemplo `NEG-002`) y los datos del local: nombre, dirección,
tipo y aforo. Al entrar por primera vez tiene que poner el **pin en el mapa**
y una **imagen** del local.

El registro solo se acepta si se cumplen estas condiciones:

| Comprobación | Mensaje si falla |
|---|---|
| Ha escrito un código | "El código de negocio es obligatorio." |
| El código es `NEG-` y números | "El código de negocio tiene que ser NEG- y números (ejemplo: NEG-002)." |
| No existe ya un local con ese código | "Ya existe un local con ese código de negocio." |
| Los datos del local están bien | Los de `validar()` (nombre, dirección, tipo y aforo mayor que 0) |

El local y la cuenta se guardan juntos (en una transacción): si algo falla, no se guarda ninguno.

**Verificación policial (Sprint 4).** El local nuevo queda **Pendiente** hasta que la policía
revisa sus medidas y lo aprueba:

| Estado | Qué ve el propietario | Qué ven los demás |
|---|---|---|
| Pendiente | Solo **Inicio** (pasos del alta, estado y sus medidas ahora) y **Perfil** | No aparece en listas, mapa ni panel |
| Rechazado | El **motivo** de la policía y el botón «Corregir los datos de mi local». Al guardar, vuelve a Pendiente | No aparece |
| Aprobado | Toda la aplicación | Aparece con normalidad |

**Aviso de emergencia (Sprint 4).** Si la policía **cierra su bar** o algún sensor de su bar
llega a **rojo**, al propietario le aparece una **ventana roja** (popup) con el motivo o los
valores peligrosos y qué hacer. Sale al entrar y después de cada medida, y no se repite
mientras la situación siga igual. También queda guardado en sus avisos.

**Qué puede hacer:**
- Ver la lista de todos los locales.
- **Editar los datos de SU local** (nombre, dirección, tipo, aforo, pin e imagen). El código
  de negocio no se puede cambiar. Es el **único** que puede cambiar los datos de su local.

- Ver los **5 sensores, gráficos e incidencias de SU local** y reclamar sus cierres.
- Controlar los **dispositivos** de su local (LEDs y aparatos) y ver su **historial de activaciones**.
- Usar el **simulador de sensores** de su local (menú Dispositivos).
- Crear planes en nombre de su bar ("Plan del bar") y confirmar o rechazar reservas.

**Qué NO puede hacer:** crear más locales, eliminarlos, editar locales de otros ni ver su historial
(de los demás ve el semáforo y los valores de ahora).

---

## 3. Autoridad

**Quién es:** un agente de policía o persona del Ayuntamiento encargada de
supervisar la zona.

**Registro:** además de nombre, correo y contraseña, debe introducir su
**ID de identificación policial** (por ejemplo `POL-0001`).

El registro solo se acepta si se cumplen estas condiciones:

| Comprobación | Mensaje si falla |
|---|---|
| Ha escrito un ID | "La autoridad debe introducir su ID de identificación policial." |
| El ID está en la lista oficial (tabla `ids_policiales`) | "Ese ID policial no es válido." |
| Ese ID no lo usa ya otra cuenta | "Ese ID policial ya está registrado." |

> **Lista oficial de IDs.** En este prototipo es el archivo
> la tabla `ids_policiales` de la base de datos (sus datos iniciales están en
> `src/models/ids_policiales.json`). Para autorizar a un agente nuevo basta con
> añadir su ID a esa tabla. En una versión real se consultaría un registro oficial.

**Qué puede hacer (vigilancia de locales):**
- **Ver** todos los locales con sus datos.
- **Eliminar** cualquier local (pide confirmación antes).
- **Supervisar los sensores de toda la zona**: resumen, comparación, alertas e incidencias.
- Cerrar y reabrir locales, y resolver reclamaciones.
- **Verificar los locales nuevos** (menú Demandas → «Locales por verificar»): revisa sus 5 medidas
  y los **aprueba** o los **rechaza** con un motivo (mínimo 20 letras). No puede aprobar un local
  sin pin e imagen ni con alguna medida en rojo.

**Qué NO puede hacer (Sprint 4):**
- **Cambiar la información de un bar** (nombre, dirección, tipo, aforo, pin o imagen):
  solo la cambia su propietario. No tiene botón "Editar" y, aunque lo intentara,
  `LocalController.modificar()` lo rechaza.
- Usar el simulador de sensores de un bar (cambiaría sus medidas).
- Dar de alta locales. Cada local lo da de alta su propietario al registrarse.

---

## Tabla resumen de permisos

| Acción sobre locales | Vecino | Propietario | Autoridad |
|---|:---:|:---:|:---:|
| Ver la lista | ✅ | ✅ | ✅ |
| Dar de alta | ❌ | Solo el suyo, al registrarse | ❌ |
| Verificar (aprobar o rechazar) un local nuevo | ❌ | ❌ | ✅ |
| Aviso de emergencia en ventana | ❌ | Solo el de su local | ❌ |
| Modificar sus datos | ❌ | Solo el suyo | ❌ |
| Eliminar | ❌ | ❌ | ✅ |
| Ver el semáforo | ✅ | ✅ | ✅ |
| Ver los sensores ahora (tiempo real) | ✅ Todos | ✅ Todos | ✅ Todos |
| Ver historial, gráficos e incidencias | ❌ | Solo los de su local | ✅ Todos |
| Controlar dispositivos | ❌ | Solo los de su local | ❌ |
| Cerrar y reabrir | ❌ | ❌ | ✅ |
| Reclamar un cierre | ❌ | Solo el suyo | ❌ |
| Usar el simulador | ❌ | Solo el de su local | ❌ |
| Foro, planes y amistades | ✅ (y apuntarse a planes) | ✅ (planes del bar) | ❌ |

## Dato que guarda cada rol

| Rol | Campo especial en la tabla `usuarios` | Ejemplo |
|---|---|---|
| Vecino | `calle` | `"Calle Ferraz"` |
| Propietario | `codigo_negocio` | `"NEG-001"` |
| Autoridad | `id_policial` | `"POL-0001"` |

## Dónde está en el código

| Qué | Archivo | Función |
|---|---|---|
| Lista de roles | `src/models/usuario.py` | `ROLES` |
| Comprobaciones del registro por rol | `src/controllers/login_controller.py` | `registrar()` |
| Permisos sobre locales | `src/controllers/local_controller.py` | `puede_editar()`, `puede_eliminar()`, `puede_ver_sensores()` |
| Alta del local del propietario | `src/controllers/local_controller.py` | `validar_codigo()`, `crear()` |
| Verificación policial | `src/controllers/vigilancia_controller.py` | `pedir_verificacion()`, `aprobar_local()`, `rechazar_local()` |
| Aviso de emergencia del propietario | `src/controllers/vigilancia_controller.py` y `src/app.py` | `emergencia_propietario()`, `avisar_emergencia()` |
| Solo el propietario cambia su local | `src/controllers/local_controller.py` | `puede_editar()`, `modificar()` |
| Solo el propietario usa el simulador | `src/controllers/sensor_controller.py` | `puede_simular()`, `simular()` |
| Campo que aparece según el rol | `src/views/register_view.py` | `cambiar_rol()` |
| Botones que ve cada rol | `src/views/locales_view.py` | `tarjeta()`, `construir()` |

## Usuarios de prueba

Se crean solos la primera vez que se abre la aplicación (contraseña `1234`):

| Rol | Correo | Código |
|---|---|---|
| Vecino | `vecino@arguelles.es` | Calle `Calle Ferraz` |
| Propietario | `bar@arguelles.es` | Negocio `NEG-001` (local "Bar Demo") |
| Autoridad | `ayto@arguelles.es` | ID policial `POL-0001` |

IDs policiales libres para probar el registro de una Autoridad: `POL-0002` a `POL-0005`.
Para registrar un Propietario nuevo, elige el rol Propietario en el registro,
escribe un código libre (por ejemplo `NEG-002`) y los datos de su local.
