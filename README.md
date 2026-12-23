<div align="center">
  <img src="assets/taxi-7433597_1280.jpg" alt="TaxiTech Solutions — Plataforma de Taxímetro Digital" width="100%" />

  # 🚕 TaxiTech Solutions — Taxímetro Digital & Plataforma de Flota

  **Sustitución integral de taxímetros físicos Hale T200 por una solución full-stack en Python con Arquitectura Hexagonal, 3 vistas específicas por rol, botones XL para pantalla de coche, modo Claro/Oscuro, pasarela de pago sandbox *TaxiTech Pay*, API REST v1 y despliegue cloud-ready.**

  <p>
    <a href="https://taxitech-taximetro.vercel.app"><img src="https://img.shields.io/badge/🚀%20Demo%20en%20Producción-LIVE%20en%20Vercel-10B981?style=for-the-badge&logo=vercel&logoColor=white" alt="Demo en Producción — Vercel" /></a>
  </p>

  <p>
    <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+" /></a>
    <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-REST%20v1-009688?logo=fastapi&logoColor=white" alt="FastAPI" /></a>
    <a href="https://www.sqlalchemy.org/"><img src="https://img.shields.io/badge/SQLAlchemy-2.x-D71F00" alt="SQLAlchemy 2.x" /></a>
    <a href="#-accesos-rápidos-de-demo-e-instrumentos-de-prueba"><img src="https://img.shields.io/badge/Auth-Argon2id%20%2B%20RBAC-10B981" alt="Argon2id + RBAC" /></a>
    <a href="#-accesos-rápidos-de-demo-e-instrumentos-de-prueba"><img src="https://img.shields.io/badge/TaxiTech%20Pay-Sandbox%20TPV-F59E0B" alt="TaxiTech Pay Sandbox" /></a>
    <a href="#-testing-determinista"><img src="https://img.shields.io/badge/Pytest-75%2B%20Tests-0A9EDC?logo=pytest&logoColor=white" alt="Pytest" /></a>
    <a href="vercel.json"><img src="https://img.shields.io/badge/Vercel-Fluid%20Compute-000000?logo=vercel&logoColor=white" alt="Vercel Fluid Compute" /></a>
    <a href="docker-compose.yml"><img src="https://img.shields.io/badge/Docker-Compose%20Ready-2496ED?logo=docker&logoColor=white" alt="Docker Compose" /></a>
    <a href=".github/workflows/ci.yml"><img src="https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white" alt="GitHub Actions" /></a>
  </p>

  <p>
    <a href="https://taxitech-taximetro.vercel.app"><strong>Demo en Vivo</strong></a> ·
    <a href="#-experiencias-por-rol">Vistas por Rol</a> ·
    <a href="#-accesos-rápidos-de-demo-e-instrumentos-de-prueba">Credenciales y Sandbox</a> ·
    <a href="#-arquitectura-hexagonal-visual">Arquitectura</a> ·
    <a href="#-guía-de-despliegue-cloud--on-premise">Despliegue Cloud</a> ·
    <a href="#-api-rest-v1">API v1</a> ·
    <a href="docs/brifing.md">Briefing Original</a> ·
    <a href="docs/guia_usuario_y_despliegue.md">Manual Operativo</a>
  </p>
</div>

---

> **Proyecto:** `TTX-247` — Modernización del sistema de facturación en flota · **Cliente:** TaxiTech Solutions S.L. (Madrid)  
> **Documentación completa:** [`docs/brifing.md`](docs/brifing.md) *(briefing original byte-idéntico)* · [`ARCHITECTURE.md`](ARCHITECTURE.md) *(diseño y diagramas)* · [`docs/guia_usuario_y_despliegue.md`](docs/guia_usuario_y_despliegue.md) *(operación y despliegue)*

---

## ✨ Experiencias por Rol (3 Vistas Específicas)

La interfaz web es **100 % responsive (`320 px` a escritorio)**, funciona **offline sin CDNs externos**, incluye **iconos PWA propios** (`favicon.ico`, `favicon.svg`, `apple-touch-icon.png`, `icon-192.png`, `site.webmanifest`) y ofrece **selector persistente de tema Oscuro / Claro** (`localStorage`, alto contraste diurno para el salpicadero del vehículo).

| Perfil | Rol RBAC | Vista dedicada | Capacidades clave |
| :--- | :---: | :--- | :--- |
| **🚖 Taxista** | `DRIVER` | **Pantalla Coche XL `2×2`** (`#view-cabina` + `Mi Turno`) | Matriz táctil `2×2` extra-grande (`134–190 px` en coche/tablet, `114 px` en móvil), contador LED en vivo, indicador `● ACTIVO`, atajos `I`/`P`/`M`/`F`, recibo instantáneo, TPV **TaxiTech Pay** y resumen de su turno. |
| **📱 Pasajero** | `PASSENGER` | **Vista Móvil del Usuario** (`#view-pasajero`) | Taxímetro de **solo lectura** sincronizado en tiempo real (`En Movimiento`, `Parado`, `Esperando viaje`), desglose de tarifa oficial EMT Madrid, banner **¡Has llegado! Pagar ahora desde tu móvil**, **Justificante Digital** (`TXP-...`) e histórico de recibos. Bloqueado por RBAC (`403`) ante cualquier mutación de carrera o administración. |
| **🛡️ Administrador** | `ADMIN` | **Centro de Control de Flota** (`#view-flota`) | KPIs y cuadre diario, exportación CSV RFC-4180 UTF-8, **Monitor de Unidad en Vivo**, editor dinámico de tarifas (`PUT /api/v1/config/fares` sin redeploy), **Gestión de Usuarios y Roles** (`/api/v1/admin/users` sin exponer `password_hash`) y pestañas de supervisión de Cabina y Pasajero. |

---

## 🔑 Accesos Rápidos de Demo e Instrumentos de Prueba

La pantalla de login incluye **3 tarjetas clicables de perfil** que autocompletan las credenciales con un solo toque (contraseñas protegidas con **Argon2id**; auto-siembra automática de las 3 cuentas al arrancar).

### Cuentas por defecto

| Perfil | Usuario | Contraseña | Rol | Override por entorno |
| :--- | :--- | :--- | :---: | :--- |
| 🚖 **Taxista (Pantalla Coche)** | `taxista` | `taxitech2025` | `DRIVER` | `TAXITECH_DEFAULT_PASSWORD` |
| 📱 **Pasajero (Vista Móvil)** | `pasajero` | `pasajero2025` | `PASSENGER` | `TAXITECH_PASSENGER_PASSWORD` |
| 🛡️ **Administrador (Flota)** | `admin` | `admin2025` | `ADMIN` | `TAXITECH_ADMIN_PASSWORD` |

### TaxiTech Pay · Pasarela TPV Sandbox (PCI-Friendly)

Soporta **Tarjeta / Contactless** (validación Luhn, expiración y CVC; solo almacena `card_last4`, nunca el PAN ni el CVC), **Bizum** y **Efectivo** (con cálculo automático de cambio y propinas rápidas `0 €`, `+0.50 €`, `+1.00 €`, `+2.00 €` o personalizada).

| Método | Dato de prueba | Resultado esperado |
| :--- | :--- | :--- |
| **Tarjeta · Visa** | `4242 4242 4242 4242` | ✅ Aprobada (`200`, estado `PAID`) |
| **Tarjeta · Mastercard** | `5555 5555 5555 4444` | ✅ Aprobada (`200`, estado `PAID`) |
| **Tarjeta · Sin fondos** | `4000 0000 0000 9995` | ❌ Rechazada (`402`, `INSUFFICIENT_FUNDS`, permite reintentar) |
| **Tarjeta · Emisor** | `4000 0000 0000 0002` | ❌ Rechazada (`402`, `ISSUER_DECLINED`, permite reintentar) |
| **Bizum** | `612345678` | ✅ Aprobado (`200`, estado `PAID`) |
| **Bizum** | `600000000` | ❌ Rechazado (`402`, estado `FAILED`) |
| **Efectivo** | Importe ≥ total (+ propina) | ✅ Aprobado con **cambio a devolver** exacto |

> [!WARNING]
> En despliegues productivos reales, sobrescribe las contraseñas por defecto y configura una clave aleatoria robusta en `TAXITECH_SECRET_KEY` (ver [`.env.example`](.env.example)).

---

## 🏗️ Arquitectura Hexagonal Visual

El dominio (cálculo exacto de tarifas, máquina de estados y modelos) está completamente desacoplado de las interfaces y de la persistencia mediante **Ports & Adapters**:

```mermaid
flowchart LR
    subgraph UI["Adaptadores de Entrada"]
        CLI["CLI (Fases 1-2)"]
        GUI["Tkinter Tablet (Fase 3)"]
        WEB["Web PWA 3 Roles (Fase 4)"]
        API["FastAPI REST v1"]
    end

    subgraph APP["Capa de Aplicación"]
        TAX["TaximeterService (RLock)"]
        AUTH["AuthService (Argon2id + RBAC)"]
        PAY["PaymentService (TaxiTech Pay)"]
    end

    subgraph DOM["Dominio Puro"]
        CALC["FareCalculator (Decimal)"]
        MOD["Fare / Ride / User / Tx"]
    end

    subgraph INFRA["Infraestructura"]
        MEM["InMemory Repo"]
        FILE["File Repo (JSON / CSV)"]
        SQL["SQLAlchemy 2.x (SQLite / PG)"]
        CFG["ConfigLoader + Logger UTF-8"]
    end

    WEB --> API
    CLI --> TAX
    GUI --> TAX
    API --> TAX
    API --> AUTH
    API --> PAY
    TAX --> CALC
    TAX --> MOD
    AUTH --> MOD
    PAY --> MOD
    TAX --> MEM
    TAX --> FILE
    TAX --> SQL
    TAX --> CFG
    PAY --> SQL
```

---

## 🚀 Guía de Despliegue (Cloud & On-Premise)

> **🌐 Producción en vivo (Vercel Fluid Compute):**
> - **App Web (3 Roles + TaxiTech Pay):** [`https://taxitech-taximetro.vercel.app/`](https://taxitech-taximetro.vercel.app/)
> - **Swagger / OpenAPI Interactiva:** [`https://taxitech-taximetro.vercel.app/docs`](https://taxitech-taximetro.vercel.app/docs)
> - **Healthcheck Público:** [`https://taxitech-taximetro.vercel.app/api/v1/health`](https://taxitech-taximetro.vercel.app/api/v1/health)

| Entorno | Ficheros clave | Arranque / Características |
| :--- | :--- | :--- |
| **▲ Vercel Fluid Compute** | [`app.py`](app.py) + [`vercel.json`](vercel.json) + [`pyproject.toml`](pyproject.toml) | Serverless FastAPI (`entrypoint = "app:app"`, `fluid: true`, `maxDuration: 60`). Enrutamiento automático a `/tmp/taxitech` para datos, logs y copia mutable de `config.json`, logger resiliente en solo lectura y rehidratación de carrera activa. |
| **🐳 Docker Compose (1 comando)** | [`Dockerfile`](Dockerfile) + [`docker-compose.yml`](docker-compose.yml) | Stack completo **PostgreSQL 16-alpine** (con `pg_isready`) + API/Web multi-stage bajo usuario no-root `taxitech`, `HEALTHCHECK` HTTP dinámico (`${PORT:-8000}`), volúmenes persistentes y bind-mount `./config:/app/config` para tarifas en vivo. |
| **☁️ Render** | [`render.yaml`](render.yaml) + [`Dockerfile`](Dockerfile) | Servicio web Docker `taxitech-taximetro` con healthcheck `/api/v1/health`, soporte automático de `$PORT` y generación segura de `TAXITECH_SECRET_KEY`. |

```bash
# On-Premise / Producción local en 1 comando con PostgreSQL 16
cp .env.example .env
docker compose up --build -d
```

> Consulta la guía paso a paso de Vercel, Render, backups PostgreSQL y solución de problemas en [`docs/guia_usuario_y_despliegue.md`](docs/guia_usuario_y_despliegue.md).

---

## ⚡ Ejecución Local por Fases (`US-01` a `US-09`)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

| Fase | Alcance | Comando directo | Windows `start.ps1` | `Makefile` |
| :--- | :--- | :--- | :--- | :--- |
| **🟢 Fase 1** | CLI en memoria (`US-01` a `US-04`) | `python taximeter.py --phase 1` | `.\scripts\start.ps1 -Mode phase1` | `make phase1` |
| **🟡 Fase 2** | CLI + JSON/CSV + Logs + Config (`US-05` a `US-07`) | `python taximeter.py --phase 2` | `.\scripts\start.ps1 -Mode phase2` | `make phase2` |
| **🟠 Fase 3** | GUI Tablet Tkinter + Argon2id (`US-08`, `US-09`) | `python taximeter.py --phase 3` | `.\scripts\start.ps1 -Mode phase3` | `make phase3` |
| **🔴 Fase 4** | FastAPI REST v1 + Web 3 Roles + TaxiTech Pay + SQL | `python taximeter.py --phase 4` | `.\scripts\start.ps1 -Mode phase4` | `make phase4` |

*(Las Fases 1 y 2 funcionan incluso con Python stdlib puro gracias a la carga diferida de SQLAlchemy y el fallback automático `pbkdf2_sha256`.)*

---

## 🌐 API REST v1

Documentación interactiva Swagger disponible en **`/docs`** y healthcheck público en **`/api/v1/health`**.

| Método | Endpoint | Roles | Descripción |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/v1/health` | Pública | Estado del servicio, almacenamiento, carrera activa y tarifa |
| `POST` | `/api/v1/auth/login` | Pública | Emite token Bearer HMAC-SHA256 |
| `POST` | `/api/v1/auth/change-password` | Todos | Cambia la contraseña del usuario autenticado |
| `GET` | `/api/v1/rides/current` | Todos | Vista previa en vivo (`RidePreview`) |
| `POST` | `/api/v1/rides/start` | `DRIVER`, `ADMIN` | Inicia carrera en `STOPPED` (`201` / `403` / `409`) |
| `PUT` | `/api/v1/rides/status` | `DRIVER`, `ADMIN` | Cambia entre `STOPPED` y `MOVING` (`403` si `PASSENGER`) |
| `POST` | `/api/v1/rides/stop` · `/finish` | `DRIVER`, `ADMIN` | Finaliza carrera, calcula total y persiste |
| `GET` | `/api/v1/rides/history` | Todos | Histórico paginado + resumen diario |
| `GET` | `/api/v1/rides/history/export.csv` | `DRIVER`, `ADMIN` | Exportación CSV RFC-4180 UTF-8 |
| `GET` | `/api/v1/rides/summary` | Todos | Cuadre de caja diario (`DailySummary`) |
| `GET` | `/api/v1/rides/{ride_id}` | Todos | Detalle de una carrera (`404` si no existe) |
| `GET` | `/api/v1/config/fares` | Todos | Consulta tarifa activa (`config/config.json`) |
| `PUT` | `/api/v1/config/fares` | `ADMIN` | Actualiza tarifas en caliente para próximas carreras |
| `GET` | `/api/v1/payments/sandbox-info` | Todos | Catálogo sandbox de tarjetas, Bizum y propinas |
| `POST` | `/api/v1/rides/{ride_id}/pay` | Todos | Procesa cobro (`200`, `400`, `402`, `404`, `409`) |
| `GET` | `/api/v1/rides/{ride_id}/payments` | Todos | Historial de transacciones de la carrera |
| `GET` | `/api/v1/admin/users` | `ADMIN` | Lista usuarios públicos (sin `password_hash`) |
| `POST` | `/api/v1/admin/users` | `ADMIN` | Crea cuenta `DRIVER`/`PASSENGER`/`ADMIN` (`201` / `409`) |

---

## 🧪 Testing Determinista

```powershell
python -m pytest -v
```

La suite utiliza `FakeClock` (cero `time.sleep()`), `tmp_path` con cierre limpio de motores SQLite y cubre:
- Cálculo exacto EMT Madrid (`Decimal` + `ROUND_HALF_UP`), transiciones, encadenamiento e inmutabilidad de tarifa.
- Autenticación `Argon2id`, fallback `pbkdf2_sha256`, lockout, RBAC (`403`) y gestión de usuarios (`ADMIN`).
- Pasarela **TaxiTech Pay** (Luhn, expiración, CVC, Visa/Mastercard, rechazos `402`, Bizum, efectivo, enmascarado PCI).
- Auto-migración idempotente de bases SQLite heredadas y repositorios `InMemory` / `File` / `SQL`.
- Entorno **Vercel** (`/tmp/taxitech`), entrypoint `app.py` y rehidratación de carrera activa.
- Flujos completos de **CLI**, **Tkinter GUI**, **API REST v1** y activos PWA/favicon.

---

## 🧠 Decisiones de Ingeniería

| Área | Decisión | Por qué importa |
| :--- | :--- | :--- |
| **Precisión legal** | `time.monotonic()` + `Decimal` (`ROUND_HALF_UP`) | Inmune a ajustes NTP y errores de coma flotante binaria (`IEEE 754`). |
| **Tarifas en vivo** | `config/config.json` + snapshot por carrera | Permite cambiar precios sin redeploy (`US-07`) sin alterar carreras en curso. |
| **Seguridad** | `Argon2id` + `HMAC-SHA256` + RBAC + PCI masking | Cero contraseñas en texto plano, cero PAN/CVC persistido, aislamiento real entre roles. |
| **Cloud & Serverless** | Lazy imports + `/tmp` fallback + rehidratación | Funciona tanto en Python stdlib puro como en Vercel Fluid Compute, Render y Docker Compose. |
| **Calidad & Proceso** | `pytest` + GitHub Actions CI + Conventional Commits | Verificación automatizada en Python 3.11 y 3.12 con historial trazable. |

---

<div align="center">
  <sub>TaxiTech Solutions S.L. · Proyecto <code>TTX-247</code> · Backend Squad</sub>
</div>
