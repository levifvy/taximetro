# 🏗️ Arquitectura y Plan Global de Desarrollo — TaxiTech Solutions (`TTX-247`)

Este documento describe la arquitectura definitiva, los patrones de diseño, las decisiones técnicas y los diagramas del sistema de taxímetro digital de **TaxiTech Solutions**.

> El briefing original íntegro del cliente se conserva sin modificaciones en [`docs/brifing.md`](docs/brifing.md). La guía operativa para conductores, responsables de flota y operaciones se encuentra en [`docs/guia_usuario_y_despliegue.md`](docs/guia_usuario_y_despliegue.md).

---

## 📑 Tabla de Contenidos

1. [Visión General de la Arquitectura](#1-visión-general-de-la-arquitectura)
2. [Principios de Diseño y Patrones](#2-principios-de-diseño-y-patrones)
3. [Estructura Final de Directorios del Proyecto](#3-estructura-final-de-directorios-del-proyecto)
4. [Justificación Técnica por Áreas de Especialización](#4-justificación-técnica-por-áreas-de-especialización)
   - [4.1 Python, Dominio y Precisión Numérica](#41-python-dominio-y-precisión-numérica)
   - [4.2 API REST v1 y Seguridad](#42-api-rest-v1-y-seguridad)
   - [4.3 Docker y Entornos de Despliegue](#43-docker-y-entornos-de-despliegue)
   - [4.4 Observabilidad y Configuración Externa](#44-observabilidad-y-configuración-externa)
5. [Estrategia de Persistencia Evolutiva](#5-estrategia-de-persistencia-evolutiva)
6. [Diagramas de Arquitectura y Ciclo de Vida](#6-diagramas-de-arquitectura-y-ciclo-de-vida)
   - [6.1 Evolución Incremental por Fases (Roadmap)](#61-evolución-incremental-por-fases-roadmap)
   - [6.2 Diagrama de Componentes por Capas y Fases](#62-diagrama-de-componentes-por-capas-y-fases)
   - [6.3 Secuencia del Ciclo de Vida de una Carrera](#63-secuencia-del-ciclo-de-vida-de-una-carrera)
7. [Estrategia de Pruebas Automatizadas](#7-estrategia-de-pruebas-automatizadas)

---

## 1. Visión General de la Arquitectura

El sistema implementa una **Arquitectura Hexagonal (Ports & Adapters)** combinada con **Clean Architecture**. El núcleo de dominio (estados, tarifas y cálculo monetario) está completamente desacoplado de las interfaces de usuario (CLI, GUI Tkinter, API REST / Web Dashboard) y de los adaptadores de persistencia (Memoria, JSON/CSV, SQLite, PostgreSQL).

```text
               +-------------------------------------------------------+
               |                INTERFACES (ADAPTADORES)               |
               |                                                       |
               |   +-----------+     +------------+     +----------+   |
               |   |  CLI App  |     | GUI Tablet |     | Web UI / |   |
               |   | (Fase 1-2)|     |  (Fase 3)  |     | API REST |   |
               |   +-----+-----+     +-----+------+     | (Fase 4) |   |
               +---------|-----------------|------------+----+-----+---+
                         |                 |                 |
                         +--------+--------+-----------------+
                                  |
                                  v
               +-------------------------------------------------------+
               |                  CAPA DE APLICACIÓN                   |
               |                                                       |
               |  - TaximeterService (Orquestación thread-safe RLock)  |
               |  - AuthService (Argon2id + HMAC-SHA256 + lockout)     |
               |  - PaymentService (TaxiTech Pay Sandbox TPV)        |
               |  - AppContainer / bootstrap.py (Composition Root)     |
               +--------------------------+----------------------------+
                                          |
                                          v
               +-------------------------------------------------------+
               |                   CAPA DE DOMINIO                     |
               |                                                       |
               |  - Modelos: Fare, Ride, RidePreview, DailySummary,    |
               |             User                                      |
               |  - Enums: RideStatus, UserRole                        |
               |  - Excepciones tipadas (TaximeterError hierarchy)     |
               |  - FareCalculator (Decimal + ROUND_HALF_UP)           |
               +--------------------------+----------------------------+
                                          |
                                          v
               +-------------------------------------------------------+
               |              CAPA DE INFRAESTRUCTURA                  |
               |                                                       |
               |  - Logger rotativo UTF-8 (logging stdlib)             |
               |  - ConfigLoader dinámico (config.json sin redeploy)   |
               |  - Repositorios: InMemory / File (JSON+CSV) /         |
               |                  SQL (SQLAlchemy 2.x: SQLite/PG)      |
               |  - Usuarios: JsonUserRepository / SQLUserRepository   |
               +-------------------------------------------------------+
```

---

## 2. Principios de Diseño y Patrones

* **Responsabilidad Única (SRP):** `FareCalculator` solo calcula importes; los repositorios solo persisten datos; las interfaces solo presentan estado y despachan acciones de usuario.
* **Inversión de Dependencias (DIP):** `TaximeterService` y `AuthService` reciben abstracciones (`RideRepository`, `UserRepository`, `ConfigLoader`, `clock`) mediante constructor. `src/taxitech/bootstrap.py` actúa como *Composition Root* (`AppContainer`).
* **Patrón Repositorio (Repository Pattern):** Permite intercambiar el almacenamiento (`memory` / `file` / `sql`) desde configuración o argumentos de CLI sin tocar una línea de lógica de negocio.
* **Inmutabilidad del Snapshot Tarifario:** Cada `Ride` congela el objeto `Fare` (`@dataclass(frozen=True)`) en el instante de `start_ride()`, evitando alteraciones retroactivas cuando se actualizan tarifas en caliente (`US-07`).
* **Seguridad por Diseño:** Hashing adaptativo `Argon2id` con verificación en tiempo constante, tokens firmados `HMAC-SHA256`, expiración, bloqueo temporal ante fuerza bruta y ejecución en contenedor con usuario no-root.

---

## 3. Estructura Final de Directorios del Proyecto

```plaintext
taximetro/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   └── feature.yml                  # Plantilla de issues TTX-247
│   └── workflows/
│       └── ci.yml                       # Pipeline CI (Python 3.11 & 3.12)
├── assets/
│   └── taxi-7433597_1280.jpg            # Imagen de cabecera del proyecto
├── config/
│   ├── config.json                      # Tarifas EMT Madrid (carga dinámica US-07)
│   └── logging.conf                     # Configuración declarativa de logs (US-06)
├── docs/
│   ├── brifing.md                       # Briefing original del cliente (byte-idéntico)
│   └── guia_usuario_y_despliegue.md     # Manual operativo, flota y despliegue
├── scripts/
│   └── start.ps1                        # Script lanzador para Windows PowerShell
├── src/
│   └── taxitech/
│       ├── __init__.py
│       ├── bootstrap.py                 # AppContainer y build_container()
│       ├── core/                        # CAPA DE DOMINIO
│       │   ├── __init__.py
│       │   ├── calculator.py            # FareCalculator (Decimal + ROUND_HALF_UP)
│       │   ├── enums.py                 # RideStatus, UserRole, PaymentMethod, PaymentStatus
│       │   ├── exceptions.py            # Jerarquía TaximeterError / PaymentError
│       │   └── models.py                # Fare, Ride, RidePreview, DailySummary, User, PaymentTransaction
│       ├── services/                    # CAPA DE APLICACIÓN
│       │   ├── __init__.py
│       │   ├── auth.py                  # PasswordHasher (Argon2id) + AuthService
│       │   ├── payment.py               # PaymentService (Luhn, Bizum, Efectivo, Sandbox)
│       │   └── taximeter.py             # TaximeterService (RLock + reloj monotónico)
│       ├── infrastructure/              # CAPA DE INFRAESTRUCTURA
│       │   ├── __init__.py
│       │   ├── config.py                # ConfigLoader dinámico con fallback seguro
│       │   ├── logger.py                # setup_logger / get_logger rotativo UTF-8
│       │   └── repositories/
│       │       ├── __init__.py          # Exports stdlib + carga lazy de repos SQL
│       │       ├── base.py              # Contratos ABC y format_rides_csv() unificado
│       │       ├── memory_repo.py       # InMemoryRideRepository (Fase 1)
│       │       ├── file_repo.py         # FileRideRepository JSON/CSV (Fases 2-3)
│       │       ├── db_repo.py           # SQLRideRepository SQLAlchemy 2.x + auto-migración
│       │       ├── payment_repo.py      # InMemory / File / SQLPaymentRepository
│       │       └── user_repo.py         # JsonUserRepository / SQLUserRepository (lazy)
│       └── interfaces/                  # ADAPTADORES DE ENTRADA
│           ├── __init__.py
│           ├── cli/
│           │   ├── __init__.py
│           │   └── app.py               # CLIApp interactiva (Fases 1-2)
│           ├── gui/
│           │   ├── __init__.py
│           │   └── app.py               # TaximeterGUI Tkinter para tablet (Fase 3)
│           └── api/
│               ├── __init__.py
│               ├── app.py               # FastAPI factory create_app(), /favicon.ico y estáticos
│               ├── dependencies.py      # Dependencias FastAPI y Bearer Auth
│               ├── routes.py            # Endpoints REST /api/v1/* (carreras, pagos, flota)
│               ├── schemas.py           # Esquemas de validación Pydantic v2
│               └── static/
│                   ├── index.html       # UI Cabina, TaxiTech Pay y Flota (sin CDN)
│                   ├── styles.css       # Tema oscuro responsive (320px a desktop)
│                   ├── app.js           # Cliente SPA conectado a API REST v1
│                   ├── favicon.ico      # Favicon clásico multi-resolución
│                   ├── favicon.svg      # Icono vectorial
│                   ├── apple-touch-icon.png # Icono iOS
│                   ├── icon-192.png     # Icono PWA
│                   └── site.webmanifest # Manifiesto PWA offline-ready
├── tests/
│   ├── __init__.py
│   ├── conftest.py                      # FakeClock y fixtures aisladas con tmp_path
│   ├── unit/
│   │   ├── __init__.py
│   │   ├── test_auth_service.py
│   │   ├── test_calculator.py
│   │   ├── test_config_and_logger.py
│   │   └── test_taximeter_service.py
│   └── integration/
│       ├── __init__.py
│       ├── test_api.py
│       ├── test_cli_and_gui.py
│       └── test_repositories.py
├── .dockerignore
├── .env.example
├── .gitignore
├── ARCHITECTURE.md
├── Dockerfile                           # Build multi-stage python:3.12-slim no-root
├── docker-compose.yml                   # PostgreSQL 16-alpine + taxitech-app
├── Makefile                             # Automatización de tareas
├── pyproject.toml                       # Metadatos PEP 621 y configuración pytest
├── README.md                            # Portada técnica y guía rápida
├── requirements.txt                     # Dependencias fijadas mínimas
└── taximeter.py                         # Lanzador unificado (cli/gui/api/--phase)
```

---

## 4. Justificación Técnica por Áreas de Especialización

### 4.1 Python, Dominio y Precisión Numérica
* **Reloj monotónico (`time.monotonic()`):** Mide deltas entre transiciones `STOPPED` ↔ `MOVING` evitando cobros erróneos ante ajustes NTP o cambios horarios del SO. Además, es inyectable en `TaximeterService` y `AuthService` para tests deterministas instantáneos.
* **Cálculo exacto (`Decimal` + `ROUND_HALF_UP`):** `FareCalculator` realiza la aritmética en decimal exacto y redondea a `0.01`, eliminando errores típicos de coma flotante binaria (`IEEE 754`).
* **Concurrencia segura (`threading.RLock`):** Protege el estado de la carrera activa en entornos web concurrentes (`uvicorn`).
* **Sin deprecaciones modernas:** Uso de `datetime.now()`, Pydantic v2 (`ConfigDict`, `model_dump`), FastAPI `lifespan` (`asynccontextmanager`) y SQLAlchemy 2.x (`DeclarativeBase`, `Mapped`, `mapped_column`).

### 4.2 API REST v1 y Seguridad
* **Contrato HTTP REST v1 (`src/taxitech/interfaces/api/routes.py`):**
  * `GET /api/v1/health` *(público)* — Estado, versión, motor de almacenamiento, carrera activa y tarifa.
  * `POST /api/v1/auth/login` *(público)* — Emisión de token Bearer HMAC-SHA256.
  * `POST /api/v1/auth/change-password` — Cambio de contraseña del usuario autenticado.
  * `GET /api/v1/rides/current` — Vista previa en vivo de la carrera en curso.
  * `POST /api/v1/rides/start` — Inicio de carrera en estado `STOPPED` (`201` / `409`).
  * `PUT /api/v1/rides/status` — Transición entre `STOPPED` y `MOVING` (`200` / `400` / `409`).
  * `POST /api/v1/rides/stop` y alias `POST /api/v1/rides/finish` — Cierre, cálculo final y persistencia (`200` / `409`).
  * `GET /api/v1/rides/history` — Listado paginado (`target_date`, `limit`, `offset`) + `DailySummary`.
  * `GET /api/v1/rides/history/export.csv` — Exportación CSV RFC-4180 UTF-8 con `Content-Disposition`.
  * `GET /api/v1/rides/summary` — Cuadre de caja diario por fecha.
  * `GET /api/v1/rides/{ride_id}` — Detalle de carrera por identificador (`200` / `404`).
  * `GET /api/v1/config/fares` y `PUT /api/v1/config/fares` — Consulta y actualización en caliente de tarifas.
  * `GET /api/v1/payments/sandbox-info` — Métodos, tarjetas/Bizum de prueba y propinas sugeridas para la pasarela **TaxiTech Pay**.
  * `POST /api/v1/rides/{ride_id}/pay` — Cobro de carrera finalizada (`CARD`, `BIZUM`, `CASH`) con validación Luhn/expiración/CVC, cálculo de propina y cambio (`200`, `400`, `402` en rechazo, `404`, `409`).
  * `GET /api/v1/rides/{ride_id}/payments` — Historial de transacciones/intentos de pago de la carrera.
  * `GET /api/v1/admin/users` *(solo `ADMIN`)* — Listado de cuentas públicas (`username`, `role`, `full_name`, `created_at`, nunca `password_hash`).
  * `POST /api/v1/admin/users` *(solo `ADMIN`)* — Alta de usuarios `DRIVER`, `PASSENGER` o `ADMIN` (`201`, `400`/`422`, `403`, `409` duplicado).
* **Control de Acceso Basado en Roles (RBAC — `require_roles`):**
  * Roles soportados en `UserRole`: `DRIVER` (`taxista`), `PASSENGER` (`pasajero`) y `ADMIN` (`admin`).
  * `PASSENGER` recibe `403 Forbidden` en mutaciones de carrera (`/rides/start`, `/rides/status`, `/rides/stop`, `/rides/finish`), exportación CSV (`/rides/history/export.csv`), actualización de tarifas (`PUT /config/fares`) y gestión de usuarios (`/admin/users`).
  * `DRIVER` recibe `403 Forbidden` en `PUT /config/fares` y `/admin/users`.
  * Excepciones de dominio mapeadas en `app.py`: `AuthorizationError` → `403`, `UserAlreadyExistsError` → `409`.
* **Autenticación, PCI y Protección de Credenciales (`US-08`):**
  * Hashing primario con **`Argon2id`** (`argon2-cffi`) con salt aleatorio único por usuario (y fallback `pbkdf2_sha256` en entornos bare stdlib).
  * En **TaxiTech Pay** nunca se persisten ni se registran en logs el número completo de tarjeta (PAN) ni el CVC: solo `card_brand`, `card_last4`, `authorization_code` y metadatos del recibo.
  * Tokens Bearer firmados con `HMAC-SHA256` usando `TAXITECH_SECRET_KEY`, expiración configurable y verificación estricta de firma.
  * Política de bloqueo temporal ante intentos fallidos consecutivos.
* **Frontend Responsive, Tema Claro/Oscuro, Botones XL y 3 Vistas por Rol:** La interfaz web (`static/index.html`, `styles.css`, `app.js`) no depende de CDNs externos; ofrece 3 tarjetas de perfil en login, toggle **Claro / Oscuro** persistido en `localStorage` (`taxitech_theme`, paleta diurna de alto contraste `[data-theme="light"]`), matriz `2×2` XL (`134–190 px`) en `#view-cabina`, vista móvil de solo lectura y pago `#view-pasajero` para `PASSENGER`, centro de control `#view-flota` con monitor en vivo y gestión de usuarios para `ADMIN`, iconos PWA (`favicon.ico`, `favicon.svg`, `apple-touch-icon.png`, `icon-192.png`, `site.webmanifest`), tarjetas apiladas (`data-label`) y modales *bottom-sheet* en móvil.

### 4.3 Docker y Entornos de Despliegue
* **Dockerfile Multi-stage (`python:3.12-slim`):** La etapa `builder` instala dependencias en un entorno virtual aislado `/opt/venv`. La etapa `runtime` copia únicamente `/opt/venv`, `src/`, `config/` y `taximeter.py`.
* **Privilegios mínimos:** Ejecución bajo usuario del sistema no-root `taxitech` (UID/GID `1000`).
* **Healthchecks integrados:** `Dockerfile` incluye `HEALTHCHECK` en Python contra `/api/v1/health`; `docker-compose.yml` usa `pg_isready` en `db` con `depends_on: condition: service_healthy`.
* **Persistencia y configuración viva:** Volúmenes nombrados (`taxitech_pgdata`, `taxitech_data`, `taxitech_logs`) para sobrevivir a reinicios y actualizaciones; bind-mount `./config:/app/config` para ajustar tarifas sin reconstruir la imagen.
* **Resiliencia:** Directiva `restart: unless-stopped` en ambos servicios.

### 4.4 Observabilidad y Configuración Externa
* **Logging rotativo UTF-8 (`US-06`):** `setup_logger()` gestiona salida estructurada a consola y archivo `logs/taxitech.log` con rotación y soporte completo para acentos y caracteres especiales en Windows y Linux.
* **Configuración dinámica (`US-07`):** `ConfigLoader` lee `config/config.json` en cada inicio de carrera y realiza escrituras atómicas al actualizar tarifas. Ante un archivo temporalmente corrupto o inválido, `get_effective_fare()` registra el error y mantiene la última tarifa válida para no interrumpir el servicio en ruta.

---

## 5. Estrategia de Persistencia Evolutiva

| Fase | Backend | Implementación | Uso Principal |
| :--- | :--- | :--- | :--- |
| **Fase 1** | Memoria volátil | `InMemoryRideRepository` | Validación rápida del MVP sin dependencias en disco |
| **Fase 2-3** | Archivos planos | `FileRideRepository` (JSON/CSV) + `JsonUserRepository` | Persistencia local ligera entre reinicios de sesión |
| **Fase 4** | BD relacional | `SQLRideRepository` + `SQLUserRepository` (SQLAlchemy 2.x) | SQLite local o PostgreSQL 16 en producción con integridad transaccional |

Tanto `SQLRideRepository`, `SQLUserRepository` como `SQLPaymentRepository` implementan `close()` invocando `engine.dispose()`, evitando bloqueos de archivos `.db` en entornos Windows. Además, `SQLRideRepository` ejecuta una auto-migración idempotente (`_ensure_ride_columns`) para añadir las columnas de pago (`payment_status`, `payment_method`, `payment_reference`, `paid_at`, `tip_amount`) en bases de datos SQLite existentes sin pérdida de datos, y `repositories/__init__.py` carga SQLAlchemy de forma diferida (*lazy*) para que las Fases 1-2 funcionen con Python puro stdlib.

---

## 6. Diagramas de Arquitectura y Ciclo de Vida

### 6.1 Evolución Incremental por Fases (Roadmap)

```mermaid
flowchart LR
    F1["Fase 1: MVP Funcional\nCLI + InMemory\nUS-01 a US-04"] --> F2["Fase 2: Observabilidad\nJSON/CSV + Logs + Config\nUS-05 a US-07"]
    F2 --> F3["Fase 3: UX y Seguridad\nClean Arch + Argon2id + GUI\nUS-08 y US-09"]
    F3 --> F4["Fase 4: Produccion\nFastAPI + Web + SQL + Docker\nDespliegue en 1 comando"]

    style F1 fill:#e1f5fe,stroke:#0288d1,stroke-width:2px
    style F2 fill:#fff9c4,stroke:#fbc02d,stroke-width:2px
    style F3 fill:#ffe0b2,stroke:#f57c00,stroke-width:2px
    style F4 fill:#ffcdd2,stroke:#d32f2f,stroke-width:2px
```

### 6.2 Diagrama de Componentes por Capas y Fases

```mermaid
flowchart TD
    subgraph Interfaces["Adaptadores de Entrada"]
        CLI["CLIApp (Fase 1-2)"]
        GUI["TaximeterGUI Tkinter (Fase 3)"]
        WebUI["Web Cockpit y Flota (Fase 4)"]
        API["FastAPI REST v1 (Fase 4)"]
    end

    subgraph App["Capa de Aplicacion"]
        Boot["bootstrap.py (AppContainer)"]
        TaxSvc["TaximeterService (RLock)"]
        AuthSvc["AuthService (Argon2id + HMAC)"]
    end

    subgraph Domain["Capa de Dominio"]
        Models["Fare, Ride, RidePreview, DailySummary, User"]
        Calc["FareCalculator (Decimal ROUND_HALF_UP)"]
    end

    subgraph Infra["Capa de Infraestructura"]
        Config["ConfigLoader (config/config.json)"]
        Logger["Logger rotativo UTF-8"]
        MemRepo["InMemoryRideRepository (Fase 1)"]
        FileRepo["FileRideRepository JSON/CSV (Fase 2-3)"]
        SQLRepo["SQLRideRepository SQLite/PostgreSQL (Fase 4)"]
        UserRepo["JsonUserRepository / SQLUserRepository"]
    end

    WebUI --> API
    CLI --> TaxSvc
    CLI --> AuthSvc
    GUI --> TaxSvc
    GUI --> AuthSvc
    API --> TaxSvc
    API --> AuthSvc
    Boot --> TaxSvc
    Boot --> AuthSvc
    TaxSvc --> Models
    TaxSvc --> Calc
    TaxSvc --> Config
    TaxSvc --> Logger
    TaxSvc --> MemRepo
    TaxSvc --> FileRepo
    TaxSvc --> SQLRepo
    AuthSvc --> UserRepo
```

### 6.3 Secuencia del Ciclo de Vida de una Carrera

```mermaid
sequenceDiagram
    autonumber
    actor Taxista
    participant UI as "Interfaz (CLI / GUI / Web)"
    participant API as "FastAPI / Controlador"
    participant Service as "TaximeterService"
    participant Config as "ConfigLoader"
    participant Calc as "FareCalculator"
    participant Repo as "RideRepository"

    Taxista->>UI: Iniciar carrera
    UI->>API: POST /api/v1/rides/start (Bearer)
    API->>Service: start_ride(driver_username)
    Service->>Config: get_effective_fare()
    Config-->>Service: Fare snapshot
    Service-->>API: Ride (estado STOPPED)
    API-->>UI: 201 RidePreview

    Taxista->>UI: En movimiento
    UI->>API: PUT /api/v1/rides/status (MOVING)
    API->>Service: change_status(RideStatus.MOVING)
    Service->>Service: Acumula delta parado (monotonic)
    API-->>UI: 200 RidePreview

    Taxista->>UI: Parado / Semaforo
    UI->>API: PUT /api/v1/rides/status (STOPPED)
    API->>Service: change_status(RideStatus.STOPPED)
    Service->>Service: Acumula delta movimiento (monotonic)
    API-->>UI: 200 RidePreview

    Taxista->>UI: Finalizar y cobrar
    UI->>API: POST /api/v1/rides/stop
    API->>Service: finish_ride()
    Service->>Calc: calculate_breakdown(stopped, moving, fare)
    Calc-->>Service: stopped_cost, moving_cost, total_cost
    Service->>Repo: save(ride)
    Repo-->>Service: OK (persistencia confirmada)
    Service-->>API: Ride (estado FINISHED)
    API-->>UI: 200 Recibo final en euros
```

---

## 7. Estrategia de Pruebas Automatizadas

Ejecución completa: `python -m pytest -v` (también automatizada en [`.github/workflows/ci.yml`](.github/workflows/ci.yml) para Python 3.11 y 3.12).

* **Unitarias (`tests/unit/`):**
  * `test_calculator.py` — Precisión `Decimal`, redondeo `ROUND_HALF_UP`, tarifas EMT Madrid y validación de errores.
  * `test_taximeter_service.py` — Transiciones de estado, idempotencia, encadenamiento de carreras, `update_fare_config()` sin alterar carrera activa y resumen diario.
  * `test_auth_service.py` — Hashing `Argon2id` con salt aleatorio, tokens HMAC-SHA256, cambio de contraseña y lockout por fuerza bruta.
  * `test_config_and_logger.py` — Carga dinámica, escritura atómica, fallback ante corrupción y logs UTF-8.
* **Integración (`tests/integration/`):**
  * `test_repositories.py` — Contrato compartido en `InMemory`, `File` (JSON/CSV) y `SQL` (SQLite), incluyendo persistencia entre reinicios y cierre limpio de motores.
  * `test_api.py` — Pruebas de extremo a extremo con `TestClient` sobre todos los endpoints `/api/v1/*`, auth `401`, exportación CSV y frontend estático.
  * `test_cli_and_gui.py` — Flujos completos de `CLIApp` (con y sin auth, EOF) y `TaximeterGUI` (arranque, movimiento, parada, cobro y limpieza sin bloquear).
