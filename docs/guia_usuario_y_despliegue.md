# 📘 Guía de Usuario y Despliegue — TaxiTech Solutions (`TTX-247`)

Manual operativo unificado para **conductores**, **responsables de flota** e **ingenieros de operaciones/despliegue**.

- Requisitos originales del cliente: [`docs/brifing.md`](brifing.md)
- Arquitectura y decisiones técnicas: [`ARCHITECTURE.md`](../ARCHITECTURE.md)
- Resumen ejecutivo y comandos rápidos: [`README.md`](../README.md)

---

## 1. Guía para Conductores

El sistema permite trabajar desde tres interfaces según el dispositivo disponible en el taxi: **Terminal (CLI)**, **Tablet Windows/Escritorio (Tkinter)** o **Navegador Web móvil/tablet (Cabina Web)**.

### 1.1 Acceso, perfiles y modo Claro / Oscuro

Al iniciar, el sistema siembra automáticamente **3 perfiles con RBAC** (contraseñas protegidas con **Argon2id**):

| Perfil | Usuario | Contraseña inicial | Variable de entorno | Experiencia |
| :--- | :--- | :--- | :--- | :--- |
| 🚖 **Taxista** (`DRIVER`) | `taxista` | `taxitech2025` | `TAXITECH_DEFAULT_PASSWORD` | Pantalla del Coche Taxi (botones XL `2×2` + `Mi Turno`) |
| 📱 **Pasajero** (`PASSENGER`) | `pasajero` | `pasajero2025` | `TAXITECH_PASSENGER_PASSWORD` | Vista Móvil del Usuario (lectura en vivo + pago TPV) |
| 🛡️ **Administrador** (`ADMIN`) | `admin` | `admin2025` | `TAXITECH_ADMIN_PASSWORD` | Centro de Control Admin & Flota + Tarifas + Usuarios |

- En el **login Web**, pulsa cualquiera de las 3 tarjetas selectoras para autocompletar las credenciales, o escríbelas manualmente.
- **Modo Claro / Oscuro (día y noche):** pulsa el selector **Claro / Oscuro** en la pantalla de login (`#login-theme-toggle`) o en la cabecera (`#theme-toggle-btn`). La preferencia se guarda en `localStorage` (`taxitech_theme`) con alto contraste diurno (`[data-theme="light"]`) pensado para reflejos solares en el salpicadero.
- En **GUI Tkinter** y **Web Cockpit**, pulsa el botón **Bloquear** al ausentarte del vehículo para impedir manipulaciones por parte de pasajeros (`US-08`).

### 1.2 Interfaz CLI (Fases 1 y 2)

```powershell
# Fase 1: prototipo rápido en memoria (sin contraseña)
python taximeter.py --phase 1

# Fase 2: persistencia en JSON/CSV + logs + configuración dinámica
python taximeter.py --phase 2
```

Comandos disponibles (numéricos o por palabra, insensibles a mayúsculas):

| Comando | Alias | Acción |
| :--- | :--- | :--- |
| `1` | `start`, `iniciar` | Inicia una nueva carrera en estado **PARADO** (`0.02 €/s`) |
| `2` | `move`, `mover`, `marcha` | Cambia a estado **EN MOVIMIENTO** (`0.05 €/s`) |
| `3` | `stop`, `parar`, `parado` | Cambia a estado **PARADO** (semáforo / atasco) |
| `4` | `finish`, `fin`, `finalizar`, `cobrar` | Finaliza la carrera, muestra el recibo en euros (2 decimales) y deja el sistema listo para la siguiente carrera |
| `5` | `history`, `historial` | Muestra las carreras finalizadas del día |
| `6` | `summary`, `resumen`, `caja` | Muestra el cuadre de caja diario |
| `7` | `fares`, `tarifas` | Muestra la tarifa activa y permite actualizarla en caliente |
| `8` | `lock`, `bloquear` | Bloquea el terminal y exige re-autenticación |
| `help` | `ayuda`, `?` | Muestra la ayuda contextual |
| `0` | `exit`, `salir`, `quit` | Cierra la aplicación limpiamente |

### 1.3 Interfaz Gráfica Tkinter para Tablet (Fase 3)

```powershell
python taximeter.py --phase 3
```

- Pantalla oscura de alto contraste con contador gigante en euros (`0.00 €`) actualizado en tiempo real sin bloquear la interfaz.
- Botones táctiles grandes: **Iniciar Carrera**, **Parado / Semáforo**, **En Movimiento** y **Finalizar y Cobrar**.
- Incluye acceso a **Historial y Caja** y botón de **Bloqueo** en la cabecera.

### 1.4 Cabina Web en Tablet o Móvil (Fase 4)

Con el servidor API/Web activo (local o en Docker), abre desde cualquier dispositivo en la red del vehículo:

```text
http://<IP_DEL_SERVIDOR>:8000/
```

- No requiere conexión a internet ni CDNs externos; incluye iconos propios y manifiesto PWA (`favicon.ico`, `favicon.svg`, `apple-touch-icon.png`, `icon-192.png`, `site.webmanifest`) para anclarla en la pantalla de inicio de la tablet o móvil.
- Interfaz adaptada de forma continua desde móviles de `320 px` y paneles divididos (`520–880 px`) hasta tablets (`768–1024 px`) y escritorio (`1280 px+`).
- En la vista **Taxista (`#view-cabina`)**, la botonera principal usa una matriz **2×2 XL** (`134–190 px` de altura en pantalla de coche/tablet/escritorio, `114 px` en móvil) con iconos SVG grandes, subtítulos claros de tarifa, pill `● ACTIVO` y halo visual en **Iniciar Carrera** cuando el taxi está libre. El conductor dispone además de la pestaña **Mi Turno** para revisar sus carreras y cobros del día (sin acceso a edición de tarifas ni gestión de usuarios).
- Atajos de teclado rápidos `I` / `P` / `M` / `F` activos únicamente para `DRIVER`/`ADMIN` dentro de `#view-cabina`.
- El contador visual se actualiza suavemente cada 250 ms y se sincroniza con el backend cada 1.5 s.
- Al pulsar **Finalizar y Cobrar** se muestra la tarjeta de recibo con el desglose completo (tiempo parado, tiempo en movimiento, tarifa aplicada e importe final), un acceso directo a **Cobrar con Pasarela TaxiTech Pay** y el botón de un toque para **Nueva Carrera**.

### 1.4.1 Vista Móvil del Pasajero (`PASSENGER`)

Al iniciar sesión como `pasajero` / `pasajero2025`, la app abre exclusivamente `#view-pasajero` (sin botones de conductor ni paneles de administración; la API responde `403 Forbidden` ante cualquier intento de iniciar/cambiar/finalizar carreras, exportar CSV, editar tarifas o gestionar usuarios):

- Taxímetro de solo lectura sincronizado en vivo (`🟢 En Movimiento`, `🟡 Parado`, `⚪ Esperando viaje`) con importe total, tiempos, tarifa activa y nombre del conductor.
- Cuando finaliza la carrera, muestra el aviso **¡Has llegado! Pagar ahora desde tu móvil** para abonar con **TaxiTech Pay** (Tarjeta, Bizum o Efectivo) o el **Justificante Digital** (`TXP-...`) si ya está pagada.
- Incluye recibos recientes y tarifas oficiales EMT Madrid.

### 1.5 Cobro con TaxiTech Pay · Pasarela TPV Sandbox

Desde el recibo tras finalizar la carrera o desde las filas de la tabla de **Flota & Cuadre de Caja** (`Cobrar` / `Ver Ticket`) puedes abrir el modal **TaxiTech Pay** (`MODO PRUEBA · SANDBOX`):

- **Propinas rápidas:** `0 €`, `+0.50 €`, `+1.00 €`, `+2.00 €` o importe personalizado (el total se recalcula en tiempo real).
- **Tarjeta / Contactless:** vista previa dinámica de la tarjeta, validación Luhn/expiración/CVC y enmascarado PCI (solo se guarda `card_last4`). Chips rápidos de prueba:
  - `4242 4242 4242 4242` (Visa) → **Aprobada** (`200`)
  - `5555 5555 5555 4444` (Mastercard) → **Aprobada** (`200`)
  - `4000 0000 0000 9995` → **Sin fondos** (`402`, `INSUFFICIENT_FUNDS`, permite reintentar)
  - `4000 0000 0000 0002` → **Denegada por emisor** (`402`, `ISSUER_DECLINED`, permite reintentar)
- **Bizum:** validación de móvil español de 9 dígitos (`6`/`7`) con chips rápidos (`612345678` aprobado / `600000000` rechazado).
- **Efectivo:** botones rápidos (`Exacto`, `5 €`, `10 €`, `20 €`, `50 €`) con cálculo automático de **Cambio a devolver**.
- Al aprobarse, se emite un comprobante con código `TXP-...` y `AUTH-...` y se actualizan de inmediato los badges de estado (`PAGADO · VISA •••• 4242`, `BIZUM`, `EFECTIVO`, `PENDIENTE`, `RECHAZADO`) tanto en Cabina como en Flota.

---

## 2. Guía para Responsables de Flota

Accede a `http://<IP_DEL_SERVIDOR>:8000/` con la cuenta de administración:

- **Usuario:** `admin`
- **Contraseña:** `admin2025` *(o el valor configurado en `TAXITECH_ADMIN_PASSWORD`)*

### 2.1 Cuadre de caja e histórico (`US-05`)

En la pestaña **Flota & Cuadre de Caja**:
1. Consulta los **KPIs del día**: recaudación total (€), carreras completadas, ticket medio (€) y reparto de tiempo (marcha vs parado).
2. Filtra por fecha concreta con el selector de calendario y pulsa **Actualizar**.
3. Pulsa **Exportar CSV** para descargar un archivo RFC-4180 UTF-8 (`taxitech_rides_<fecha|all>.csv`) listo para Excel o contabilidad.

También disponible vía API REST:

```bash
curl -H "Authorization: Bearer $TOKEN" \
  "http://127.0.0.1:8000/api/v1/rides/history/export.csv?target_date=2025-06-15" \
  -o taxitech_rides.csv
```

### 2.2 Actualización de tarifas en caliente (`US-07`)

Existen dos vías sin necesidad de reiniciar ni redesplegar el sistema:

1. **Desde el Panel Web (Flota):** edita `stopped_rate`, `moving_rate`, `currency` y `speed_threshold_kmh` y guarda. Invoca `PUT /api/v1/config/fares`.
2. **Editando `config/config.json` directamente:**

```json
{
  "stopped_rate": 0.02,
  "moving_rate": 0.05,
  "currency": "EUR",
  "speed_threshold_kmh": 20.0
}
```

> [!NOTE]
> Las nuevas tarifas se aplican automáticamente a la **siguiente carrera**. Las carreras que ya estén en curso conservan la tarifa con la que comenzaron (*snapshot*) para garantizar coherencia en el cobro.

### 2.3 Cambio de contraseña y gestión de usuarios (`ADMIN`)

- **Cambio de contraseña (todos los roles):** desde el panel de seguridad del Web Dashboard (o mediante `POST /api/v1/auth/change-password`), cada usuario puede actualizar su contraseña en cualquier momento. La contraseña anterior queda invalidada de inmediato y el nuevo hash se guarda con **Argon2id**.
- **Centro de Control Admin & Gestión de Usuarios (solo `ADMIN`):**
  - El administrador entra directamente en `#view-flota` con el **Monitor de Unidad en Vivo** y pestañas para cambiar entre **Admin & Flota**, **Supervisión Cabina** y **Vista Pasajero**.
  - La tarjeta **Gestión de Usuarios y Roles** consume `GET /api/v1/admin/users` (nunca expone `password_hash`) y permite dar de alta cuentas `DRIVER`, `PASSENGER` o `ADMIN` mediante `POST /api/v1/admin/users`. Los roles `DRIVER` y `PASSENGER` reciben `403 Forbidden` en estos endpoints.

---

## 3. Guía para Ingenieros de Operaciones y Despliegue

### 3.1 Variables de entorno

Copia `.env.example` a `.env` y ajusta los valores para tu entorno:

| Variable | Valor por defecto | Descripción |
| :--- | :--- | :--- |
| `TAXITECH_STORAGE` | `sql` | Backend de datos: `memory`, `file` o `sql` |
| `DATABASE_URL` | `sqlite:///./data/taxitech.db` | URL SQLAlchemy (en Docker apunta a PostgreSQL 16) |
| `POSTGRES_DB` | `taxitech` | Nombre de base de datos en Compose |
| `POSTGRES_USER` | `taxitech` | Usuario PostgreSQL en Compose |
| `POSTGRES_PASSWORD` | `taxitech_secret` | Contraseña PostgreSQL (cambiar en producción) |
| `TAXITECH_CONFIG_PATH` | `config/config.json` | Ruta del archivo de tarifas dinámicas |
| `TAXITECH_DATA_DIR` | `data` | Directorio para archivos JSON/CSV y SQLite |
| `TAXITECH_LOG_DIR` | `logs` | Directorio de archivos de log rotativos |
| `TAXITECH_DEFAULT_PASSWORD` | `taxitech2025` | Contraseña inicial de `taxista` (`DRIVER`) |
| `TAXITECH_PASSENGER_PASSWORD` | `pasajero2025` | Contraseña inicial de `pasajero` (`PASSENGER`) |
| `TAXITECH_ADMIN_PASSWORD` | `admin2025` | Contraseña inicial de `admin` (`ADMIN`) |
| `TAXITECH_SECRET_KEY` | *(clave dev)* | Secreto HMAC-SHA256 para firma de tokens (usar >= 32 bytes aleatorios en producción) |
| `TAXITECH_HOST` | `0.0.0.0` | Interfaz de red de escucha |
| `TAXITECH_PORT` | `8000` | Puerto HTTP expuesto |

### 3.2 Despliegue con Docker Compose (1 comando)

Requisitos: Docker Engine con plugin Docker Compose v2.

```bash
cp .env.example .env
# Editar .env con contraseñas y TAXITECH_SECRET_KEY seguros
docker compose up --build -d
```

Verificación rápida:

```bash
docker compose ps
curl http://127.0.0.1:8000/api/v1/health
docker compose logs -f taxitech-app
```

#### Volúmenes persistentes

| Volumen / Mount | Ruta en contenedor | Contenido |
| :--- | :--- | :--- |
| `taxitech_pgdata` | `/var/lib/postgresql/data` | Base de datos PostgreSQL 16 |
| `taxitech_data` | `/app/data` | Datos auxiliares (JSON/CSV/SQLite si se selecciona) |
| `taxitech_logs` | `/app/logs` | Logs rotativos (`taxitech.log`) |
| `./config` (bind mount) | `/app/config` | `config.json` y `logging.conf` editables sin rebuild |

> [!TIP]
> En servidores Linux, si el usuario desea actualizar tarifas desde el panel web escribiendo en `./config/config.json`, asegúrate de que el directorio `./config` en el host tenga permisos de escritura para el UID/GID `1000` (usuario `taxitech` dentro del contenedor).

### 3.2.1 Despliegue en Vercel (Fluid Compute Serverless)

El repositorio está listo para despliegue directo desde GitHub en **Vercel**:

1. Importa el repositorio en Vercel (detecta automáticamente `framework: "fastapi"` desde [`vercel.json`](../vercel.json) y `entrypoint = "app:app"` en [`pyproject.toml`](../pyproject.toml)).
2. Configura las variables de entorno recomendadas en *Project Settings → Environment Variables*:
   - `TAXITECH_STORAGE=sql` (por defecto usa SQLite en `/tmp/taxitech/data/taxitech.db`; en producción puedes pasar una `DATABASE_URL` de PostgreSQL administrado).
   - `TAXITECH_SECRET_KEY`: clave aleatoria segura (`>= 32` bytes).
   - Opcional: `TAXITECH_DEFAULT_PASSWORD`, `TAXITECH_PASSENGER_PASSWORD`, `TAXITECH_ADMIN_PASSWORD`.
3. Al detectar `VERCEL=1`, el sistema redirige automáticamente datos, logs y una copia editable de `config.json` a `/tmp/taxitech/`, omite el manejador de archivo del logger si el filesystem es de solo lectura y **rehidrata la carrera activa** entre invocaciones serverless.

### 3.2.2 Despliegue en Render (Docker Blueprint)

1. En Render, selecciona **New → Blueprint** y apunta a este repositorio (`render.yaml` define el servicio `taxitech-taximetro`).
2. Render construye el [`Dockerfile`](../Dockerfile), respeta automáticamente la variable dinámica `$PORT`, valida el estado mediante `GET /api/v1/health` y genera `TAXITECH_SECRET_KEY` automáticamente.

### 3.3 Logs y observabilidad (`US-06`)

- En local: `logs/taxitech.log` (UTF-8 con rotación automática).
- En Docker:

```bash
docker compose logs --tail=100 -f taxitech-app
docker compose exec taxitech-app cat /app/logs/taxitech.log
```

Cada evento crítico queda registrado: arranque, inicio de carrera, transiciones `STOPPED`/`MOVING`, cierre e importe final, actualización de tarifas y errores de autenticación o configuración.

### 3.4 Copias de seguridad (Backup / Restore)

**PostgreSQL en Docker:**

```bash
# Backup
docker compose exec -T db pg_dump -U taxitech taxitech > backup_taxitech_$(date +%Y%m%d).sql

# Restore
cat backup_taxitech_20250615.sql | docker compose exec -T db psql -U taxitech -d taxitech
```

**SQLite / JSON locales:**

Copia de forma segura la carpeta `data/` y `config/config.json` con la aplicación detenida.

### 3.5 Solución de problemas (Troubleshooting)

| Síntoma | Causa probable | Solución |
| :--- | :--- | :--- |
| `401 Unauthorized` en API | Token ausente, caducado o `TAXITECH_SECRET_KEY` cambiada | Repite `POST /api/v1/auth/login` y envía `Authorization: Bearer <token>` |
| Cuenta bloqueada temporalmente | Demasiados intentos de login fallidos | Espera el periodo de lockout o reinicia la sesión tras verificar credenciales |
| `409 Conflict` al iniciar carrera | Ya hay una carrera abierta | Finaliza la carrera actual (`POST /api/v1/rides/stop`) o consulta `/api/v1/rides/current` |
| Cambios en `config.json` no se reflejan | La carrera actual ya estaba iniciada o JSON inválido | Revisa sintaxis JSON y `logs/taxitech.log`; el cambio aplica a la **siguiente carrera** |
| Caracteres raros en terminal Windows | Consola en `cp1252` | Ejecuta usando `scripts/start.ps1` o `taximeter.py` (reconfiguran UTF-8 automáticamente) |
| Error de conexión a `db:5432` | PostgreSQL aún arrancando | Verifica `docker compose ps` y espera a que `taxitech-db` figure como `healthy` |
| Puerto `8000` ocupado | Otro proceso usando el puerto | Ajusta `TAXITECH_PORT` en `.env` o pasa `--port 8080` |
