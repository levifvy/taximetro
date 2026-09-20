# 🏗️ Arquitectura y Plan Global de Desarrollo — TaxiTech Solutions (`TTX-247`)

Este documento define la arquitectura de software, los patrones de diseño, las decisiones técnicas y el plan global de desarrollo incremental para el sistema de taxímetro digital de **TaxiTech Solutions**.

---

## 📑 Tabla de Contenidos

1. [Visión General de la Arquitectura](#1-visión-general-de-la-arquitectura)
2. [Principios de Diseño y Patrones](#2-principios-de-diseño-y-patrones)
3. [Estructura Global de Directorios del Proyecto](#3-estructura-global-de-directorios-del-proyecto)
4. [Justificación Técnica por Áreas de Especialización](#4-justificación-técnica-por-áreas-de-especialización)
   - [4.1 Python y Programación Orientada a Objetos](#41-python-y-programación-orientada-a-objetos)
   - [4.2 Redes, Seguridad y Arquitectura API](#42-redes-seguridad-y-arquitectura-api)
   - [4.3 Docker y Entornos de Despliegue](#43-docker-y-entornos-de-despliegue)
   - [4.4 Ingeniería de Software y Observabilidad](#44-ingeniería-de-software-y-observabilidad)
5. [Estrategia de Persistencia Evolutiva](#5-estrategia-de-persistencia-evolutiva)
6. [Plan Global de Desarrollo por Fases y Diagramas](#6-plan-global-de-desarrollo-por-fases-y-diagramas)
   - [6.1 Diagrama de Evolución Incremental (Roadmap)](#61-diagrama-de-evolución-incremental-roadmap)
   - [6.2 Diagrama de Componentes por Capas y Fases](#62-diagrama-de-componentes-por-capas-y-fases)
   - [6.3 Diagrama de Secuencia del Ciclo de Vida de una Carrera](#63-diagrama-de-secuencia-del-ciclo-de-vida-de-una-carrera)
7. [Estrategia de Pruebas Automatizadas](#7-estrategia-de-pruebas-automatizadas)

---

## 1. Visión General de la Arquitectura

El sistema utiliza una **Arquitectura Hexagonal (Ports & Adapters)** combinada con **Clean Architecture**. El objetivo fundamental es **desacoplar el núcleo de dominio (cálculo de tiempo y tarifas)** de los mecanismos de entrada (CLI, GUI Tkinter o API REST) y de almacenamiento (archivos JSON o bases de datos relacionales).

```text
               +-------------------------------------------------------+
               |                  INTERFACES (DRIVERS)                |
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
               |  - TaximeterService (Orquestación del flujo)          |
               |  - AuthService (Hashing Argon2/Bcrypt)                |
               |  - DTOs / Schemas de validación                       |
               +--------------------------+----------------------------+
                                          |
                                          v
               +-------------------------------------------------------+
               |                   CAPA DE DOMINIO                     |
               |                                                       |
               |  - Modelos: Ride (Carrera), Fare (Tarifa)             |
               |  - Enums: RideStatus (STOPPED, MOVING, FINISHED)       |
               |  - Reglas de Cálculo de Tarifas                       |
               +--------------------------+----------------------------+
                                          |
                                          v
               +-------------------------------------------------------+
               |              CAPA DE INFRAESTRUCTURA                  |
               |                                                       |
               |  - Loggers (logging stdlib)                           |
               |  - ConfigLoader (JSON/YAML/ENV sin redeploy)          |
               |  - Persistence: FileRepository (JSON/CSV) /           |
               |                 SQLRepository (PostgreSQL/SQLite)     |
               +-------------------------------------------------------+
```

---

## 2. Principios de Diseño y Patrones

*   **Responsabilidad Única (SRP):** `FareCalculator` solo calcula costes por intervalo de tiempo; `RideRepository` solo gestiona persistencia; los controladores UI solo procesan interacciones de usuario.
*   **Inversión de Dependencias (DIP):** Los servicios de alto nivel dependen de abstracciones (interfaces de repositorio), no de implementaciones concretas de bases de datos o almacenamiento en disco.
*   **Patrón Repositorio (Repository Pattern):** Aísla el acceso a datos. Permite cambiar el backend de almacenamiento sin modificar la lógica del taxímetro.
*   **Seguridad por Diseño:** Autenticación protegida mediante hashing con salt. No se almacenan credenciales ni contraseñas en texto plano.

---

## 3. Estructura Global de Directorios del Proyecto

Estructura modular para organizar el código dentro del repositorio:

```plaintext
project-py-taximetro/
├── .github/                     # Integración Continua (Workflows de GitHub Actions e Issue Templates)
│   ├── ISSUE_TEMPLATE/
│   │   └── feature.yml
│   └── workflows/
│       └── ci.yml
├── assets/                      # Recursos multimedia y gráficos (imágenes, banners)
│   └── taxi-7433597_1280.jpg
├── config/                      # Configuración externa dinámicamente cargada (US-07)
│   ├── config.json              # Tarifas (parado: 0.02€/s, movimiento: 0.05€/s)
│   └── logging.conf             # Niveles y formato de logs
├── docker/                      # Entorno de despliegue contenerizado (Fase 4)
│   ├── Dockerfile               # Build optimizado para producción en Python
│   └── docker-compose.yml       # Orquestación de API, DB y red interna
├── docs/                        # Documentación técnica adicional y esquemas
│   └── ARCHITECTURE.md          # Plan global de arquitectura
├── src/                         # Código fuente del sistema
│   └── taxitech/
│       ├── __init__.py
│       ├── core/                # CAPA DE DOMINIO
│       │   ├── __init__.py
│       │   ├── models.py        # Modelos Ride, Fare, User
│       │   ├── enums.py         # RideStatus (STOPPED, MOVING, FINISHED)
│       │   └── calculator.py    # Algoritmo de cálculo de tarifas
│       ├── services/            # CAPA DE APLICACIÓN
│       │   ├── __init__.py
│       │   ├── taximeter.py     # Orquestador del ciclo de vida de la carrera
│       │   └── auth.py          # Autenticación y hashing de seguridad
│       ├── infrastructure/      # CAPA DE INFRAESTRUCTURA
│       │   ├── __init__.py
│       │   ├── config.py        # Cargador dinámico de configuración
│       │   ├── logger.py        # Sistema de logging estructurado
│       │   └── repositories/    # Adaptadores de Persistencia
│       │       ├── base.py      # Interfaz abstracta (ABC)
│       │       ├── file_repo.py # Persistencia en archivos JSON/CSV (Fase 2)
│       │       └── db_repo.py   # Persistencia SQLAlchemy (Fase 4)
│       └── interfaces/          # ADAPTADORES DE ENTRADA (DRIVER ADAPTERS)
│           ├── __init__.py
│           ├── cli/             # Interfaz por línea de comandos (Fase 1 y 2)
│           │   └── app.py
│           ├── gui/             # Interfaz gráfica Tkinter para tablet (Fase 3)
│           │   └── app.py
│           └── api/             # API REST & Dashboard Web (Fase 4)
│               ├── app.py
│               ├── routes.py
│               └── static/      # Frontend Web (HTML/CSS/JS)
├── tests/                       # Pruebas automatizadas unitarias y de integración
│   ├── unit/
│   │   ├── test_calculator.py
│   │   ├── test_taximeter.py
│   │   └── test_auth.py
│   └── integration/
│       └── test_repository.py
├── .env.example                 # Variables de entorno
├── .gitignore
├── docker-compose.yml           # Acceso directo para docker compose up
├── Makefile                     # Automatización de tareas (test, run, docker)
├── pyproject.toml
├── requirements.txt
├── README.md                    # Especificación del cliente y User Stories
└── taximetro.py                 # Punto de entrada ejecutable principal
```

---

## 4. Justificación Técnica por Áreas de Especialización

### 4.1 Python y Programación Orientada a Objetos
*   **Uso de Monotonic Clocks:** Se utiliza `time.monotonic()` para medir los deltas de tiempo entre transiciones de estado (`STOPPED` / `MOVING`). Esto evita discrepancias de cobro provocadas por ajustes en el reloj del sistema operativo (p. ej., sincronización NTP).
*   **Abstracción e Inyección de Dependencias:** El servicio `TaximeterService` recibe sus componentes (repositorio y cargador de configuración) por el constructor, lo que facilita el desacoplamiento y el testing con Mocks.

### 4.2 Redes, Seguridad y Arquitectura API
*   **Diseño de API REST (Fase 4):** Endpoints estandarizados para el control remoto del taxímetro:
    *   `POST /api/v1/rides/start` — Iniciar carrera.
    *   `PUT /api/v1/rides/status` — Cambiar estado (`STOPPED` / `MOVING`).
    *   `POST /api/v1/rides/stop` — Finalizar carrera y calcular el importe final.
    *   `GET /api/v1/rides/history` — Consulta del histórico para el responsable de flota.
*   **Seguridad (US-08):** Autenticación mediante hashing seguro (`bcrypt` / `argon2`). No se almacenan contraseñas en texto plano.

### 4.3 Docker y Entornos de Despliegue
*   **Construcción Multi-stage:** Uso de Dockerfile multi-etapa basado en `python:3.11-slim` para generar imágenes ligeras de producción.
*   **Volúmenes Persistentes:** Definición de volúmenes en `docker-compose.yml` para garantizar que los datos de la base de datos y los archivos de log sobrevivan a los reinicios del contenedor.
*   **Políticas de Resiliencia:** Configuración de healthcheck y directivas `restart: unless-stopped` para alta disponibilidad en el hardware embebido del vehículo.

### 4.4 Ingeniería de Software y Observabilidad
*   **Trazabilidad mediante Logging (US-06):** Sistema de registro centralizado con la librería nativa `logging`. Genera logs estructurados orientados tanto a la consola (`stdout`) como a ficheros en disco con rotación (`app.log`).
*   **Externalización de Configuración (US-07):** Lectura dinámica de parámetros desde `config/config.json`. Permite actualizar la tarifa por segundo sin necesidad de modificar el código fuente ni hacer un redeploy de la aplicación.

---

## 5. Estrategia de Persistencia Evolutiva

| Fase | Mecanismo de Almacenamiento | Implementación | Propósito |
| :--- | :--- | :--- | :--- |
| **Fase 1** | Memoria Volátil | Estructuras en memoria | Prototipo inicial y pruebas rápidas del MVP |
| **Fase 2-3** | Archivos Planos | `FileRideRepository` (JSON / CSV) | Persistencia local ligera para sobrevivir a reinicios de aplicación |
| **Fase 4** | BD Relacional | `SQLRideRepository` (SQLAlchemy + SQLite/PostgreSQL) | Consultas estructuradas, integridad transaccional y panel web de flota |

---

## 6. Plan Global de Desarrollo por Fases y Diagramas

### 6.1 Diagrama de Evolución Incremental (Roadmap)

```mermaid
timeline
    title Plan Global de Desarrollo por Fases (TTX-247)
    section Fase 1 : MVP Funcional
        Entregable : CLI interactiva
        Lógica : Cálculo acumulativo en tiempo real (Parado vs Movimiento)
        Flujo : Encadenamiento de carreras sin reinicio del programa
    section Fase 2 : Observabilidad & Persistencia
        Persistencia : Guardado de carreras en disco (JSON / CSV)
        Calidad : Logging estructurado + Configuración externa (config.json)
        Pruebas : Cobertura de tests unitarios
    section Fase 3 : UX & Seguridad
        Interfaz : GUI táctil con Tkinter para tablet
        Seguridad : Autenticación por contraseña con hashing
        Arquitectura : Refactorización completa a Clean Architecture / OOP
    section Fase 4 : Versión de Producción
        Persistencia : Base de datos relacional con SQLAlchemy
        API & Web : API RESTful + Dashboard Web para la flota
        Despliegue : Contenerización con Docker y Docker Compose
```

### 6.2 Diagrama de Componentes por Capas y Fases

```mermaid
graph TD
    subgraph Fase1["🟢 FASE 1: MVP CLI"]
        CLI[Interfaz CLI - app.py] --> Core[TaximeterService]
        Core --> FareCalc[FareCalculator]
    end

    subgraph Fase2["🟡 FASE 2: Observabilidad & Persistencia"]
        Core --> FileRepo[FileRideRepository - JSON/CSV]
        Core --> Logger[Structured Logger]
        Config[config.json] --> FareCalc
    end

    subgraph Fase3["🟠 FASE 3: UI & Seguridad"]
        GUI[GUI Tablet - Tkinter] --> AuthService[AuthService]
        AuthService --> Core
    end

    subgraph Fase4["🔴 FASE 4: Producción Contenerizada"]
        WebUI[Dashboard Web] --> API[API REST - FastAPI/Flask]
        API --> Core
        Core --> DBRepo[SQLRideRepository - PostgreSQL]
        
        subgraph DockerEnv["Entorno Docker Compose"]
            API
            DBRepo
        end
    end

    style Fase1 fill:#e1f5fe,stroke:#0288d1
    style Fase2 fill:#fff9c4,stroke:#fbc02d
    style Fase3 fill:#ffe0b2,stroke:#f57c00
    style Fase4 fill:#ffcdd2,stroke:#d32f2f
```

### 6.3 Diagrama de Secuencia del Ciclo de Vida de una Carrera

```mermaid
sequenceDiagram
    autonumber
    actor Taxista
    participant UI as Interfaz (CLI / GUI / Web)
    participant Service as TaximeterService
    participant Calc as FareCalculator
    participant Repo as RideRepository

    Taxista->>UI: Iniciar carrera
    UI->>Service: start_ride()
    Service-->>UI: Carrera iniciada (Estado: STOPPED)

    Taxista->>UI: Cambiar estado a EN MOVIMIENTO
    UI->>Service: update_status(RideStatus.MOVING)
    Service->>Calc: Registrar delta de tiempo transcurrido

    Taxista->>UI: Cambiar estado a PARADO
    UI->>Service: update_status(RideStatus.STOPPED)
    Service->>Calc: Registrar delta de tiempo transcurrido

    Taxista->>UI: Finalizar carrera
    UI->>Service: stop_ride()
    Service->>Calc: calculate_total_fare()
    Calc-->>Service: Importe total (€)
    Service->>Repo: save_ride(ride_data)
    Repo-->>Service: OK (Confirmación de persistencia)
    Service-->>UI: Desglose final del trayecto e importe a cobrar
```

---

## 7. Estrategia de Pruebas Automatizadas

El proyecto utiliza un conjunto de pruebas para verificar la precisión del cálculo de tarifas y la estabilidad de la arquitectura:

*   **Pruebas Unitarias (`tests/unit/`):**
    *   Precisión matemática del cálculo del importe según la tarifa activa (0.02 €/s en parado y 0.05 €/s en movimiento).
    *   Verificación de la máquina de estados de la carrera (`STOPPED` <-> `MOVING` -> `FINISHED`).
    *   Validación del hashing y verificación de contraseñas.
*   **Pruebas de Integración (`tests/integration/`):**
    *   Lectura y escritura correcta mediante `FileRideRepository` y `SQLRideRepository`.
    *   Verificación de la carga dinámica de parámetros desde el fichero `config.json`.