<div align="center">
  <img src="assets/taxi-7433597_1280.jpg" alt="TaxiTech Solutions — Taxímetro Digital" width="100%" />

  # 🚕 TaxiTech Solutions — Sistema de Taxímetro Digital (`TTX-247`)

  [![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
  [![FastAPI](https://img.shields.io/badge/FastAPI-REST%20v1-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
  [![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.x-D71F00)](https://www.sqlalchemy.org/)
  [![Security](https://img.shields.io/badge/Auth-Argon2id%20%2B%20HMAC--SHA256-10B981)](docs/guia_usuario_y_despliegue.md)
  [![Docker](https://img.shields.io/badge/Docker-Compose%20Ready-2496ED?logo=docker&logoColor=white)](docker-compose.yml)
  [![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)](.github/workflows/ci.yml)
  [![Estado](https://img.shields.io/badge/Estado-Fases%201--4%20Completadas-10B981)](#resumen-de-fases-e-historias-de-usuario)

  **Sustitución integral de los taxímetros físicos Hale T200 por una plataforma modular en Python con CLI, GUI táctil para tablet, API REST v1, Panel Web de Flota y despliegue contenerizado.**

</div>

---

## 📚 Documentación del Proyecto

| Documento | Descripción |
| :--- | :--- |
| **[`docs/brifing.md`](docs/brifing.md)** | **Briefing original íntegro del cliente** (copia exacta byte a byte del encargo inicial `TTX-247`). |
| **[`ARCHITECTURE.md`](ARCHITECTURE.md)** | Arquitectura Hexagonal / Clean Architecture, árbol final del repositorio, diagramas Mermaid y justificación técnica. |
| **[`docs/guia_usuario_y_despliegue.md`](docs/guia_usuario_y_despliegue.md)** | Manual operativo para **conductores**, **responsables de flota** e **ingenieros de despliegue/ops**. |

---

## 📋 Resumen de Fases e Historias de Usuario

Todas las fases incrementales y las historias de usuario (`US-01` a `US-09`) definidas en [`docs/brifing.md`](docs/brifing.md) han sido implementadas y verificadas:

| Fase | Entregable Principal | Historias de Usuario | Persistencia | Estado |
| :--- | :--- | :--- | :--- | :---: |
| **🟢 Fase 1** | MVP CLI interactivo con encadenamiento de carreras y cálculo en tiempo real | `US-01`, `US-02`, `US-03`, `US-04` | Memoria (`InMemoryRideRepository`) | ✅ Completada |
| **🟡 Fase 2** | Persistencia JSON/CSV incremental, logging rotativo UTF-8 y tarifas externas sin redeploy | `US-05`, `US-06`, `US-07` | Archivos planos (`FileRideRepository`) | ✅ Completada |
| **🟠 Fase 3** | Refactorización Clean Architecture, autenticación Argon2id y GUI táctil Tkinter para tablet | `US-08`, `US-09` | Archivos planos (`FileRideRepository` + `JsonUserRepository`) | ✅ Completada |
| **🔴 Fase 4** | API REST v1 (FastAPI), Panel Web responsive + PWA icons, **TaxiTech Pay (Sandbox)**, SQLAlchemy 2.x y Docker Compose | `US-01` a `US-09` + Producción | Relacional (`SQLRideRepository` + `SQLPaymentRepository`: SQLite / PostgreSQL 16) | ✅ Completada |

| ID | Historia de Usuario | Prioridad | Estado |
| :--- | :--- | :---: | :---: |
| `US-01` | Iniciar una carrera con un solo comando para empezar a cobrar desde el arranque | Must | ✅ |
| `US-02` | Cambiar entre estado **parado** (`0.02 €/s`) y **en movimiento** (`0.05 €/s`) | Must | ✅ |
| `US-03` | Finalizar la carrera y mostrar el importe total en euros con 2 decimales | Must | ✅ |
| `US-04` | Encadenar nuevas carreras sin reiniciar ni cerrar la aplicación | Must | ✅ |
| `US-05` | Consultar histórico diario, cuadre de caja y exportación CSV | Should | ✅ |
| `US-06` | Generar logs estructurados rotativos para diagnóstico en producción | Should | ✅ |
| `US-07` | Modificar tarifas dinámicamente en `config/config.json` sin redeploy | Should | ✅ |
| `US-08` | Proteger el sistema con contraseña hasheada (Argon2id, cero texto plano) | Could | ✅ |
| `US-09` | Interfaz visual con botones grandes para tablet / móvil (Tkinter + Web Cockpit) | Could | ✅ |

---

## 🏗️ Arquitectura y Estructura del Repositorio

El sistema aplica **Arquitectura Hexagonal (Ports & Adapters)** + **Clean Architecture**: el cálculo de tarifas y el ciclo de vida de la carrera son independientes de la interfaz (CLI, Tkinter, REST/Web) y del motor de persistencia (Memoria, JSON/CSV, SQLite, PostgreSQL).

```plaintext
taximetro/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   └── feature.yml               # Plantilla de historias de usuario TTX-247
│   └── workflows/
│       └── ci.yml                    # CI GitHub Actions (Python 3.11 y 3.12)
├── assets/
│   └── taxi-7433597_1280.jpg         # Banner del proyecto
├── config/
│   ├── config.json                   # Tarifas externas recargables en caliente (US-07)
│   └── logging.conf                  # Configuración de logging estructurado (US-06)
├── docs/
│   ├── brifing.md                    # Briefing original del cliente (byte-idéntico)
│   └── guia_usuario_y_despliegue.md  # Manual operativo y de despliegue
├── scripts/
│   └── start.ps1                     # Lanzador rápido para Windows PowerShell
├── src/
│   └── taxitech/
│       ├── bootstrap.py              # Contenedor de dependencias (AppContainer)
│       ├── core/                     # Dominio puro (enums, exceptions, models, calculator)
│       ├── services/                 # Casos de uso (TaximeterService, AuthService, PaymentService)
│       ├── infrastructure/           # ConfigLoader, logger rotativo y repositorios
│       │   └── repositories/         # base, memory_repo, file_repo, db_repo, user_repo, payment_repo
│       └── interfaces/
│           ├── cli/app.py            # Adaptador CLI interactivo (Fases 1-2)
│           ├── gui/app.py            # Adaptador GUI táctil Tkinter (Fase 3)
│           └── api/                  # Adaptador FastAPI + Frontend Web offline (Fase 4)
│               ├── app.py            # Factory create_app(), /favicon.ico y montaje estático
│               ├── dependencies.py   # Inyección (Taximeter/Auth/Payment) y Bearer Auth
│               ├── routes.py         # Endpoints /api/v1/* (incl. TaxiTech Pay sandbox)
│               ├── schemas.py        # Contratos Pydantic v2
│               └── static/           # index.html, styles.css, app.js, favicon/PWA icons (sin CDNs)
├── tests/
│   ├── conftest.py                   # Fixtures compartidas y FakeClock determinista
│   ├── unit/                         # Pruebas unitarias de cálculo, servicio, auth, config
│   └── integration/                  # Pruebas de repositorios, API REST, CLI y GUI
├── .dockerignore
├── .env.example
├── .gitignore
├── ARCHITECTURE.md
├── Dockerfile                        # Build multi-stage sin root + HEALTHCHECK
├── docker-compose.yml                # Stack PostgreSQL 16 + API/Web en 1 comando
├── Makefile                          # Atajos multiplataforma
├── pyproject.toml                    # Empaquetado PEP 621 y config pytest
├── requirements.txt
└── taximeter.py                      # Punto de entrada unificado (Fases 1 a 4)
```

---

## ⚡ Inicio Rápido

### 1. Instalación local

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Ejecutar cualquiera de las 4 fases

| Fase | Comando directo | Con `Makefile` | Con `scripts/start.ps1` (Windows) |
| :--- | :--- | :--- | :--- |
| **Fase 1** — CLI en memoria (sin auth) | `python taximeter.py --phase 1` | `make phase1` | `.\scripts\start.ps1 -Mode phase1` |
| **Fase 2** — CLI + JSON/CSV + Logs + Config | `python taximeter.py --phase 2` | `make phase2` | `.\scripts\start.ps1 -Mode phase2` |
| **Fase 3** — GUI Tablet Tkinter + Argon2id | `python taximeter.py --phase 3` | `make phase3` | `.\scripts\start.ps1 -Mode phase3` |
| **Fase 4** — API REST + Web Dashboard + SQL | `python taximeter.py --phase 4` | `make phase4` | `.\scripts\start.ps1 -Mode phase4` |

En Fase 4, abre en tu navegador:
- **Panel Cabina & Flota (Web UI):** `http://127.0.0.1:8000/`
- **Documentación OpenAPI / Swagger:** `http://127.0.0.1:8000/docs`
- **Healthcheck público:** `http://127.0.0.1:8000/api/v1/health`

También puedes invocar interfaces con opciones personalizadas:

```powershell
python taximeter.py cli --storage file --no-auth
python taximeter.py gui --storage sql
python taximeter.py api --host 0.0.0.0 --port 8000 --storage sql
```

---

## 🔐 Credenciales por Defecto, Roles (RBAC) y Variables de Entorno

Al iniciar por primera vez, `AuthService.ensure_default_users()` crea automáticamente tres cuentas protegidas con **Argon2id** (salt aleatorio; **nunca** se almacenan contraseñas en texto plano) y auto-siembra `pasajero` en bases de datos existentes:

| Usuario | Contraseña inicial | Rol | Vista principal | Variable de entorno de override |
| :--- | :--- | :--- | :--- | :--- |
| `taxista` | `taxitech2025` | `DRIVER` | **Pantalla del Coche Taxi** (botones XL `2×2` + `Mi Turno`) | `TAXITECH_DEFAULT_PASSWORD` |
| `pasajero` | `pasajero2025` | `PASSENGER` | **Vista Móvil del Usuario** (solo lectura en vivo + pago TPV) | `TAXITECH_PASSENGER_PASSWORD` |
| `admin` | `admin2025` | `ADMIN` | **Centro de Control Admin & Flota** (todo + tarifas + usuarios) | `TAXITECH_ADMIN_PASSWORD` |

La pantalla de login ofrece **3 tarjetas selectoras de perfil** (`Taxista`, `Pasajero`, `Administrador`) que autocompletan el formulario sin impedir el inicio de sesión manual.

> [!WARNING]
> En producción, define contraseñas robustas y una clave secreta aleatoria (`TAXITECH_SECRET_KEY`) mediante variables de entorno o un fichero `.env` (usa [`.env.example`](.env.example) como plantilla).

---

## 🌐 Endpoints API REST v1

Todos los endpoints bajo `/api/v1/` salvo `health` y `auth/login` requieren cabecera `Authorization: Bearer <token>`.

| Método | Ruta | Roles permitidos | Descripción |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/v1/health` | Pública | Estado del servicio, almacenamiento activo, carrera en curso y tarifa vigente |
| `POST` | `/api/v1/auth/login` | Pública | Autentica usuario/contraseña y emite token Bearer HMAC-SHA256 |
| `POST` | `/api/v1/auth/change-password` | Todos | Cambia la contraseña del usuario autenticado |
| `GET` | `/api/v1/rides/current` | Todos | Vista en vivo de la carrera activa (`RidePreview`) |
| `POST` | `/api/v1/rides/start` | `DRIVER`, `ADMIN` | Inicia carrera en estado `STOPPED` (`201`, `403` si `PASSENGER`, `409` si activa) |
| `PUT` | `/api/v1/rides/status` | `DRIVER`, `ADMIN` | Cambia el estado entre `STOPPED` y `MOVING` (`403` si `PASSENGER`) |
| `POST` | `/api/v1/rides/stop` | `DRIVER`, `ADMIN` | Finaliza la carrera, calcula el total exacto y la persiste (`403` si `PASSENGER`) |
| `POST` | `/api/v1/rides/finish` | `DRIVER`, `ADMIN` | Alias de `POST /api/v1/rides/stop` (`403` si `PASSENGER`) |
| `GET` | `/api/v1/rides/history` | Todos | Histórico paginado (`target_date`, `limit`, `offset`) + resumen diario |
| `GET` | `/api/v1/rides/history/export.csv` | `DRIVER`, `ADMIN` | Descarga CSV RFC-4180 UTF-8 filtrable por `target_date` (`403` si `PASSENGER`) |
| `GET` | `/api/v1/rides/summary` | Todos | Cuadre de caja diario (`DailySummary`) |
| `GET` | `/api/v1/rides/{ride_id}` | Todos | Detalle de una carrera por su ID (`404` si no existe) |
| `GET` | `/api/v1/config/fares` | Todos | Consulta la configuración tarifaria activa |
| `PUT` | `/api/v1/config/fares` | `ADMIN` | Actualiza tarifas en vivo para las próximas carreras (`403` si `DRIVER`/`PASSENGER`) |
| `GET` | `/api/v1/payments/sandbox-info` | Todos | Catálogo de métodos, tarjetas/Bizum de prueba y propinas sugeridas (TaxiTech Pay) |
| `POST` | `/api/v1/rides/{ride_id}/pay` | Todos | Cobra una carrera finalizada (`CARD`, `BIZUM` o `CASH`); devuelve `200`, `400`, `402`, `404` o `409` |
| `GET` | `/api/v1/rides/{ride_id}/payments` | Todos | Historial de transacciones/intentos de pago asociados a la carrera |
| `GET` | `/api/v1/admin/users` | `ADMIN` | Lista usuarios registrados sin exponer `password_hash` (`403` si `DRIVER`/`PASSENGER`) |
| `POST` | `/api/v1/admin/users` | `ADMIN` | Crea un usuario (`DRIVER`, `PASSENGER` o `ADMIN`); devuelve `201`, `400`/`422`, `403` o `409` |

---

## 💳 TaxiTech Pay · Pasarela TPV Sandbox y UI Responsive

La Fase 4 incorpora una **interfaz web multi-dispositivo y PWA** (sin CDNs externos, con `favicon.ico`, `favicon.svg`, `apple-touch-icon.png`, `icon-192.png` y `site.webmanifest`):

- **Botones XL de pantalla de coche (`#view-cabina`):** matriz táctil `2×2` extra-grande (`134–190 px` en pantalla de coche/tablet/escritorio, `114 px` en móvil) con iconos SVG grandes, subtítulos de tarifa, indicador `● ACTIVO` y halo visual en `Iniciar Carrera` cuando el taxi está libre.
- **Tema Oscuro / Claro persistente:** selector **Claro / Oscuro** tanto en login (`#login-theme-toggle`) como en la barra superior (`#theme-toggle-btn`), guardado en `localStorage` (`taxitech_theme`), con paleta de alto contraste diurno (`[data-theme="light"]`, `#f1f5f9` / `#ffffff` / `#0f172a`) y actualización de `<meta name="theme-color">`.
- **3 vistas dedicadas por rol:** `DRIVER` (`#view-cabina` + `Mi Turno`), `PASSENGER` (`#view-pasajero` solo lectura en vivo + pago móvil y justificante digital) y `ADMIN` (`#view-flota` + monitor en vivo + gestión de usuarios `/api/v1/admin/users`, más pestañas de supervisión).
- **Diseño adaptativo:** optimizado desde móviles (`320 px`), paneles divididos (`520–880 px`), tablets (`768–1024 px`) y escritorio (`1280 px+`). Incluye barra superior compacta con pestañas segmentadas, tipografía fluida `clamp()`, tabla de flota convertida en tarjetas apiladas (`data-label`) en pantallas estrechas y modales tipo *bottom-sheet*.
- **Pasarela Sandbox (PCI-friendly):** enmascara tarjetas conservando solo `card_last4` y nunca almacena ni registra en logs el PAN completo ni el CVC. Soporta propinas (`0 €`, `+0.50 €`, `+1.00 €`, `+2.00 €` o importe personalizado) y cálculo automático de cambio en efectivo.

| Método | Dato de prueba | Resultado esperado |
| :--- | :--- | :--- |
| **Tarjeta (Visa)** | `4242 4242 4242 4242` | ✅ Aprobada (`200`, estado `PAID`) |
| **Tarjeta (Mastercard)** | `5555 5555 5555 4444` | ✅ Aprobada (`200`, estado `PAID`) |
| **Tarjeta (Sin fondos)** | `4000 0000 0000 9995` | ❌ Rechazada (`402`, `INSUFFICIENT_FUNDS`) |
| **Tarjeta (Denegada)** | `4000 0000 0000 0002` | ❌ Rechazada (`402`, `ISSUER_DECLINED`) |
| **Bizum** | `612345678` | ✅ Aprobado (`200`, estado `PAID`) |
| **Bizum** | `600000000` | ❌ Rechazado (`402`, estado `FAILED`) |
| **Efectivo** | Importe ≥ total (+ propina) | ✅ Aprobado con cálculo exacto de cambio |

---

## ⚙️ Configuración Dinámica de Tarifas (`US-07`)

Las tarifas vigentes de la Zona EMT Madrid se externalizan en [`config/config.json`](config/config.json):

```json
{
  "stopped_rate": 0.02,
  "moving_rate": 0.05,
  "currency": "EUR",
  "speed_threshold_kmh": 20.0
}
```

- **Sin redeploy:** editar `config/config.json` (o usar `PUT /api/v1/config/fares`) aplica la nueva tarifa automáticamente a la **siguiente carrera**.
- **Inmutabilidad de carreras en curso:** cada carrera toma una instantánea (*snapshot*) de su `Fare` al iniciar, garantizando consistencia de facturación ante cambios de tarifa en medio de un trayecto.

---

## 🐳 Despliegue de Producción en 1 Comando (Docker Compose)

```bash
cp .env.example .env   # Opcional: personaliza contraseñas y secretos
docker compose up --build -d
```

Este comando levanta:
- **`taxitech-db` (`postgres:16-alpine`)**: base de datos relacional con healthcheck `pg_isready` y volumen persistente `taxitech_pgdata`.
- **`taxitech-app` (build multi-stage `python:3.12-slim`)**: API REST v1 + Dashboard Web ejecutándose bajo usuario no-root `taxitech`, con `HEALTHCHECK` HTTP y volúmenes persistentes `taxitech_data` (`/app/data`), `taxitech_logs` (`/app/logs`) y bind-mount `./config:/app/config` para cambios de tarifa en vivo.

Comandos útiles:

```bash
docker compose ps
docker compose logs -f
docker compose down        # Detiene el stack conservando datos y logs
```

---

## 🧪 Pruebas Automatizadas

La suite de `pytest` utiliza un reloj monotónico simulado (`FakeClock`) para pruebas deterministas instantáneas sin `time.sleep()`:

```powershell
python -m pytest -v
```

Cubre:
- Cálculo exacto con `Decimal` y redondeo `ROUND_HALF_UP` (tarifas EMT Madrid y casos límite).
- Máquina de estados y encadenamiento de carreras en `TaximeterService`.
- Hashing `Argon2id`, tokens HMAC-SHA256, cambio de contraseña y bloqueo por fuerza bruta.
- `ConfigLoader` dinámico (con fallback ante JSON corrupto) y logging rotativo UTF-8.
- Persistencia entre reinicios en memoria, JSON/CSV y SQLite/SQLAlchemy.
- Endpoints REST v1 (códigos HTTP, autenticación `401`, exportación CSV, actualización de tarifas).
- Flujos completos en `CLIApp` y `TaximeterGUI` (Tkinter).

---

## 🧠 Decisiones Técnicas y Conventional Commits

| Área | Decisión | Justificación |
| :--- | :--- | :--- |
| **Medición temporal** | `time.monotonic()` | Inmune a saltos del reloj del sistema o ajustes NTP durante una carrera. |
| **Precisión monetaria** | `Decimal` + `ROUND_HALF_UP` (`0.01`) | Elimina errores de punto flotante binario (`0.1 + 0.2`) en cobros legales. |
| **Seguridad** | `Argon2id` + `HMAC-SHA256` | Estándar moderno resistente a GPU/ASIC con salt único; tokens firmados con expiración y `hmac.compare_digest`. |
| **Persistencia** | Patrón Repositorio + SQLAlchemy 2.x | Permite evolucionar de memoria -> JSON/CSV -> SQLite -> PostgreSQL sin alterar el dominio. |
| **Frontend Web** | HTML/CSS/JS nativo sin CDNs | Funciona al 100% offline dentro de la red LAN del vehículo. |
| **Contenedores** | Multi-stage + usuario no-root | Imagen ligera, menor superficie de ataque, persistencia garantizada en volúmenes. |

El repositorio sigue la convención [Conventional Commits](https://www.conventionalcommits.org/es/v1.0.0/) (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`, `ci:`).

---

<div align="center">
  <sub>TaxiTech Solutions S.L. — Proyecto <code>TTX-247</code> · Backend Squad</sub>
</div>
