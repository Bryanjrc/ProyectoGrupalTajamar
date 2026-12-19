# Documentación técnica del proyecto — Atajar

> Documento de referencia completo del proyecto **Atajar** (ProyectoGrupalTajamar): arquitectura, base de datos, tecnologías, API REST, funcionalidades, frontend, seguridad, concurrencia, pruebas y despliegue.
>
> Documentación relacionada ya existente en el repositorio:
> - [`README.md`](README.md) — guía de instalación, puesta en marcha y operación.
> - [`docs/modelo_entidad_relacion.md`](docs/modelo_entidad_relacion.md) — diagrama entidad-relación detallado.

---

## Índice

1. [Visión general](#1-visión-general)
2. [Arquitectura](#2-arquitectura)
3. [Lenguajes, librerías y herramientas](#3-lenguajes-librerías-y-herramientas)
4. [Estructura del repositorio](#4-estructura-del-repositorio)
5. [Base de datos](#5-base-de-datos)
6. [API REST `/api/v1`](#6-api-rest-apiv1)
7. [Autenticación y seguridad](#7-autenticación-y-seguridad)
8. [Reglas de negocio y funcionalidades](#8-reglas-de-negocio-y-funcionalidades)
9. [Frontend Angular](#9-frontend-angular)
10. [Concurrencia e integridad](#10-concurrencia-e-integridad)
11. [Configuración y variables de entorno](#11-configuración-y-variables-de-entorno)
12. [Pruebas](#12-pruebas)
13. [Scripts y operación](#13-scripts-y-operación)
14. [Despliegue](#14-despliegue)
15. [Notas y limitaciones conocidas](#15-notas-y-limitaciones-conocidas)

---

## 1. Visión general

**Atajar** es una aplicación web para alumnos de Tajamar que combina dos áreas:

1. **Calendario académico**: conferencias y hackathons.
   - En las **conferencias** los alumnos se inscriben directamente y se muestra la lista de asistentes.
   - En los **hackathons** los alumnos crean o se unen a grupos de hasta **4 miembros**, con reglas de privacidad cuando el grupo está lleno.
   - Los eventos se clasifican con etiquetas de área: `FullStack`, `IA & Big Data`, `Multi Cloud`, `Ciberseguridad` y `General` (esta última válida para todos los cursos).
2. **Movilidad compartida (carpooling)**: publicación de trayectos compartidos por alumnos.
   - **RECURRENTE**: rutina habitual identificada por hora (sin fecha) y días de la semana opcionales.
   - **EVENTO**: viaje puntual asociado a un evento del calendario.
   - **OTROS**: viaje puntual sin evento asociado.
   - Los pasajeros se unen y salen libremente; el conductor puede cancelar el trayecto con efecto en cascada sobre los pasajeros.

Características transversales:

- **Autenticación delegada**: las credenciales se validan contra la API externa de Tajamar; Atajar emite su propio **JWT** con el curso (matrícula) activo.
- **Base de datos relacional en 3ª Forma Normal (3FN)** sobre **SQL Server / Azure SQL**, definida en `sql/01_schema_sqlserver.sql`.
- **Privacidad estricta**: los pasajeros de un trayecto solo son visibles para el conductor y los pasajeros unidos; los integrantes de un grupo de hackathon lleno se ocultan a quien no pertenece a él.
- **Reglas de concurrencia** para evitar que dos solicitudes simultáneas ocupen la misma última plaza o hueco de grupo.
- **Frontend SPA** en Angular 22 con mapas Leaflet/OpenStreetMap y geocodificación Nominatim (sin claves comerciales).
- **Despliegue combinado**: FastAPI sirve el build de Angular en un único servicio, y hay utilidades para compartir la aplicación por Tailscale o trabajar contra una base Azure SQL compartida.

---

## 2. Arquitectura

### 2.1 Diagrama de alto nivel

```mermaid
flowchart LR
    subgraph Cliente["Navegador del alumno"]
        A["Angular 22 SPA<br/>(standalone + signals)"]
        L["Leaflet / OpenStreetMap<br/>Nominatim"]
        A --- L
    end

    subgraph Servidor["Servidor FastAPI (uvicorn)"]
        CORS["Middleware CORS +<br/>handlers globales"]
        R["Routers /api/v1<br/>auth · eventos · trayectos · ubicaciones · health"]
        SCH["Schemas Pydantic v2"]
        SVC["Servicios de negocio<br/>auth_service · eventos_service ·<br/>trayectos_service · ubicaciones_service"]
        SEC["core/security.py<br/>JWT propio + dependencia de sesión"]
        ORM["SQLAlchemy 2.0 ORM<br/>app/db/models.py"]
        R --> SCH --> SVC --> ORM
        SEC --> SVC
        CORS --> R
    end

    EXT["API externa de Tajamar<br/>Login · Admin/UsuariosActivos ·<br/>Cursos · CursosUsuarios"]
    DB[("SQL Server / Azure SQL<br/>AZURETAJAMAR / TajamarCampusFlow")]
    STATIC["Build Angular<br/>frontend/dist/frontend/browser"]

    A -- "HTTP /api/v1 (JSON + Bearer JWT)" --> CORS
    A -- "HTTPS tiles/búsqueda" --> L
    SVC -- "httpx.AsyncClient" --> EXT
    ORM -- "pyodbc (ODBC Driver 18)" --> DB
    CORS -- "fallback SPA" --> STATIC
```

### 2.2 Arquitectura por capas del backend

El backend sigue una separación estricta por capas:

| Capa | Módulos | Responsabilidad |
| :--- | :--- | :--- |
| **Entrada HTTP** | `app/main.py` | Instancia FastAPI, CORS, `lifespan`, handlers globales de errores, montaje de `/api/v1`, servicio del build Angular y fallback SPA. |
| **Routers** | `app/api/v1/*.py` | Declaración de endpoints, parámetros de ruta/query, códigos de estado HTTP, dependencias (`get_db`, `get_current_session`). No contienen lógica de negocio. |
| **Schemas** | `app/schemas/*.py` | Validación y serialización con Pydantic v2: requests (`LoginRequest`, `EventoCreate`, `TrayectoCreate`, …) y responses (`LoginResponse`, `EventoOut`, `TrayectoPublicoOut`, …). |
| **Servicios** | `app/services/*.py` | Toda la lógica de negocio y reglas de autorización/privacidad: autenticación, eventos, trayectos, ubicaciones y utilidades comunes. |
| **Núcleo** | `app/core/config.py`, `security.py`, `exceptions.py` | Configuración desde `.env` (pydantic-settings), emisión/validación de JWT, jerarquía de excepciones de negocio con códigos HTTP. |
| **Persistencia** | `app/db/session.py`, `models.py`, `seed.py`, `ddl.py` | Engine de SQLAlchemy (SQL Server en ejecución real, SQLite solo en tests), modelos ORM con nombres físicos centralizados, seed idempotente y ejecutor de scripts SQL. |

Flujo típico de una petición:

```text
Petición HTTP → CORSMiddleware → Router (/api/v1/...)
   → Dependencia get_db (sesión SQLAlchemy)
   → Dependencia get_current_session (Bearer JWT + comprobación en BD)
   → Validación del body/query con el schema Pydantic
   → Servicio de negocio (consultas ORM, reglas, bloqueos, commit)
   → Respuesta serializada con el response_model
```

### 2.3 `app/main.py`: arranque, middlewares y errores

- **`lifespan`** (arranque/apagado):
  - Si el dialecto es SQL Server, registra en el log el servidor y la base (`SELECT @@SERVERNAME, DB_NAME()`).
  - Si `AUTO_CREATE_TABLES=true`, ejecuta `crear_tablas()` (en SQL Server aplica `sql/01_schema_sqlserver.sql`; en SQLite `Base.metadata.create_all`).
  - Si `SEED_CATALOGOS=true`, inserta de forma idempotente las etiquetas iniciales y las ubicaciones frecuentes.
- **CORS**: `CORSMiddleware` con orígenes de `CORS_ORIGINS` (por defecto `http://localhost:4200` y `http://127.0.0.1:4200`), credenciales, todos los métodos y cabeceras.
- **Handlers globales**:
  - `IntegrityError` → `409 Conflict` con mensaje genérico (`"La operación entra en conflicto con el estado actual de los datos."`).
  - `SQLAlchemyError` → si es un `DBAPIError` con código `08001` (Azure SQL reactivándose) devuelve `503 Service Unavailable`; en cualquier otro caso `500` con mensaje genérico.
  - Las excepciones de negocio (`app/core/exceptions.py`) heredan de `HTTPException` y FastAPI las convierte automáticamente en JSON con su código: `400 BadRequestError`, `401 UnauthorizedError` (con cabecera `WWW-Authenticate: Bearer`), `403 ForbiddenError`, `404 NotFoundError`, `409 ConflictError`, `502 BadGatewayError`.
- **Despliegue combinado FastAPI + Angular**:
  - `GET /` devuelve `frontend/dist/frontend/browser/index.html` si existe; si no, un JSON informativo con la app, versión, `/docs` y `/api/v1`.
  - `GET /{full_path:path}` actúa como fallback del router Angular para enlaces directos (`/eventos/42`, `/trayectos/7`, …). Protege rutas reservadas (`api`, `docs`, `openapi.json`, `redoc`, `/api/v1/...`) devolviendo `404`, evita *path traversal* comprobando que la ruta resuelta está dentro del directorio del frontend, sirve archivos estáticos reales si existen y devuelve `index.html` para rutas de navegación de la SPA.

### 2.4 API externa de Tajamar

Integración mediante `httpx.AsyncClient` (`app/services/auth_service.py`):

| Uso | Llamada | Cuándo |
| :--- | :--- | :--- |
| Login de usuario (obligatorio) | `POST {EXTERNAL_AUTH_URL}` con `{"userName": ..., "password": ...}` | Cada `POST /api/v1/auth/login`. |
| Sincronización individual | `POST {EXTERNAL_API_BASE_URL}/api/Auth/Login` (cuenta admin) + `GET /api/Admin/UsuariosActivos`, `/api/Cursos`, `/api/CursosUsuarios` | En el login si `EXTERNAL_SYNC_ENABLED=true` y hay credenciales de sincronización. |
| Sincronización masiva | Las mismas llamadas anteriores | Script `scripts/sync_external_users.py`. |

La respuesta del login externo se parsea de forma tolerante: acepta `response`/`token`/`access_token`, `role`/`rol` e `idrole`/`idRole`/`id_rol`/`idRol`, sin distinguir mayúsculas.

### 2.5 Sesión de base de datos (`app/db/session.py`)

- En entorno real solo se admite `mssql+pyodbc://`; SQLite se acepta únicamente cuando `ENVIRONMENT=test` (error en caso contrario).
- **Azure SQL** (host terminado en `.database.windows.net`):
  - Desactiva el pooling interno de `pyodbc` (`pyodbc.pooling = False`) y usa `NullPool` con `connect_args={"timeout": 60}` y `hide_parameters=True` para no mantener la base serverless activa artificialmente.
  - Hook `do_connect`: si la conexión falla con el error `40613` (base en pausa/reanudación), reintenta solo la conexión con esperas de 5, 10, 20, 30 y 0 segundos. Nunca reintenta transacciones.
- **SQL Server local**: engine con `pool_pre_ping=True`.
- **SQLite de pruebas**: `check_same_thread=False`, `timeout=30`, `StaticPool` si es en memoria, y en cada conexión `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=30000`, `PRAGMA journal_mode=WAL`; además `schema_translate_map={"campusflow": None}` para que las tablas auxiliares se creen en el esquema principal de pruebas.
- `SessionLocal`: `autocommit=False`, `autoflush=False`, `expire_on_commit=False`.
- Dependencia `get_db()`: abre sesión, hace `rollback` ante excepción y siempre cierra.

---

## 3. Lenguajes, librerías y herramientas

### 3.1 Backend (Python)

Requisitos en `requirements.txt`:

| Librería | Versión mínima | Uso en el proyecto |
| :--- | :--- | :--- |
| `fastapi` | `>=0.115.0` | Framework web: routers, dependencias, validación OpenAPI, `HTTPBearer`. |
| `uvicorn[standard]` | `>=0.30.0` | Servidor ASGI para ejecutar `app.main:app`. |
| `httpx` | `>=0.27.0` | Cliente HTTP asíncrono hacia la API externa de Tajamar (login y sincronización). |
| `sqlalchemy` | `>=2.0.35` | ORM 2.0 (`DeclarativeBase`, `Mapped`, `mapped_column`), consultas, transacciones, `IntegrityError`. |
| `pyodbc` | `>=5.1.0` | Driver de conexión a SQL Server / Azure SQL (necesita ODBC Driver 17/18 instalado). |
| `pydantic` | `>=2.9.0` | Schemas de entrada/salida, `EmailStr`, validaciones y serializadores. |
| `pydantic-settings` | `>=2.5.0` | Carga de configuración desde `.env` y variables de entorno. |
| `email-validator` | `>=2.2.0` | Validación del email en `LoginRequest.userName`. |
| `pyjwt` | `>=2.9.0` | Firma y verificación del JWT propio (HS256). |

Dependencias de desarrollo (`requirements-dev.txt`): `-r requirements.txt`, `pytest>=8.0` y `httpx2>=2.18.1`.

Otras tecnologías del backend:

- **Python 3.11+** (probado con Python 3.14).
- **Microsoft ODBC Driver 18 for SQL Server** (se usa en las cadenas de conexión).
- **SQL Server / Azure SQL** como base de datos real; **SQLite** solo para la suite de pruebas.
- `sqlcmd` (herramienta externa) para aplicar scripts SQL en instalaciones nuevas.

### 3.2 Frontend (TypeScript / Angular)

Dependencias de `frontend/package.json`:

| Paquete | Versión | Uso |
| :--- | :--- | :--- |
| `@angular/common`, `compiler`, `core`, `forms`, `platform-browser`, `router` | `^22.2.0` | Angular 22 con componentes **standalone**, **signals**, `computed`, `linkedSignal`, formularios por plantilla y enrutado con carga diferida (`loadComponent`). |
| `rxjs` | `~7.8.0` | Observables de `HttpClient`, `firstValueFrom`, operadores (`catchError`, `throwError`). |
| `leaflet` | `^1.9.4` | Mapas interactivos (visor de rutas y selector de ubicación). |
| `@types/leaflet` | `^1.9.23` | Tipos TypeScript de Leaflet. |
| `@fontsource-variable/instrument-sans`, `@fontsource-variable/space-grotesk`, `@fontsource/space-mono` | `^5.3.x` | Tipografías empaquetadas localmente. |
| `tslib` | `^2.3.0` | Utilidades de compilación de Angular. |

Dependencias de desarrollo:

| Paquete | Versión | Uso |
| :--- | :--- | :--- |
| `@angular/build`, `@angular/cli`, `@angular/compiler-cli` | `^22.2.x` | Compilación y CLI (`ng serve`, `ng build`, `ng test`). |
| `typescript` | `~6.0.2` | Lenguaje del frontend. |
| `vitest` | `^5.0.0` | Framework de pruebas unitarias. |
| `jsdom` | `^30.0.0` | Entorno DOM para las pruebas. |
| `prettier` | `^3.8.1` | Formateo de código. |

Servicios externos del frontend (sin API keys):

- **OpenStreetMap**: tiles `https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png` (con reintento cambiando subdominio `a` → `b` → `c` si falla un tile).
- **Nominatim**: búsqueda (`/search`) y geocodificación inversa (`/reverse`) para el selector de ubicaciones.

### 3.3 Pruebas y herramientas

- **pytest** para el backend (`pytest.ini`: `testpaths = tests`, `python_files = test_*.py`, `addopts = -q`).
- **Vitest + jsdom** para el frontend (`npm --prefix frontend test -- --watch=false`).
- Scripts `.bat` para Windows: `instalar.bat`, `iniciar.bat`, `compartir.bat`.
- **Tailscale** (opcional) para compartir la aplicación con compañeros desde un equipo anfitrión.

---

## 4. Estructura del repositorio

```text
ProyectoGrupalTajamar/
├── app/                                # Backend FastAPI
│   ├── main.py                         # App FastAPI, CORS, lifespan, handlers, SPA fallback
│   ├── api/v1/
│   │   ├── router.py                   # Agrupa routers + GET /health
│   │   ├── auth.py                     # /auth/*
│   │   ├── eventos.py                  # /eventos/*
│   │   ├── trayectos.py                # /trayectos/*
│   │   └── ubicaciones.py              # /ubicaciones/*
│   ├── core/
│   │   ├── config.py                   # Settings (pydantic-settings) desde .env
│   │   ├── security.py                 # JWT propio, get_current_session, HTTPBearer
│   │   └── exceptions.py               # Errores de negocio → códigos HTTP
│   ├── db/
│   │   ├── session.py                  # Engine, SessionLocal, get_db, motor_azure
│   │   ├── models.py                   # 15 modelos ORM, constantes de estado, Tablas/Col*
│   │   ├── seed.py                     # ETIQUETAS_INICIALES, UBICACIONES_FRECUENTES, seed
│   │   └── ddl.py                      # ejecutar_sql(): divide por GO y ejecuta lotes
│   ├── schemas/
│   │   ├── auth.py                     # Login, token, curso, perfil, /me
│   │   ├── common.py                   # Ubicacion, UsuarioBasico, Etiqueta, Mensaje
│   │   ├── eventos.py                  # EventoCreate/Out, GrupoCreate/Out
│   │   └── trayectos.py                # TrayectoCreate/PublicoOut/DetalleMiembroOut
│   └── services/
│       ├── auth_service.py             # Login delegado, sync, seleccionar curso, /me
│       ├── eventos_service.py          # Calendario, inscripciones, grupos
│       ├── trayectos_service.py        # Trayectos, pasajeros, cancelación
│       ├── ubicaciones_service.py      # Reutilización y frecuentes
│       └── comunes.py                  # normalizar_datetime, usuario_basico, bloqueo_actualizacion
├── frontend/                           # Angular 22
│   ├── src/app/
│   │   ├── app.ts / app.html / app.css / app.config.ts / app.routes.ts
│   │   ├── core/                       # api.service, auth.service, auth.guard, auth.interceptor,
│   │   │                               # models, format, toast.service, foto-perfil.service
│   │   ├── features/
│   │   │   ├── login/                  # Pantalla de acceso y selección de curso
│   │   │   ├── eventos/                # eventos-lista (calendario/lista + crear/editar), evento-detalle
│   │   │   ├── trayectos/              # trayectos-lista (tablón/míos + crear), trayecto-detalle
│   │   │   └── perfil/                 # Perfil del alumno
│   │   ├── layout/shell.*              # Cabecera, navegación, menús, toasts
│   │   └── shared/                     # icon, location-picker (Leaflet+Nominatim), map-view (Leaflet)
│   ├── src/environments/environment.ts # apiUrl: '/api/v1'
│   ├── src/styles.css                  # Estilos globales
│   ├── public/                         # Recursos estáticos (logos, etc.)
│   ├── proxy.conf.json                 # Proxy dev /api → http://127.0.0.1:8000
│   ├── angular.json / package.json / tsconfig*.json
├── sql/
│   ├── 00_migrar_3fn.sql               # Migración desde el esquema anterior a 3FN
│   ├── 01_schema_sqlserver.sql         # DDL completo: tablas, índices, vistas, triggers
│   ├── 02_seed_catalogos.sql           # Catálogos iniciales idempotentes
│   └── 03_rutinas_y_etiquetas.sql      # Actualización de rutinas sin fecha y etiquetas
├── scripts/
│   ├── configurar_equipo.py            # Genera .env para Azure SQL y verifica conexión/rol
│   ├── sync_external_users.py          # Sincronización masiva de usuarios/cursos
│   ├── migrar_3fn.py                   # Migración transaccional con ensayo/reversión
│   ├── copiar_azure.py                 # Copia inicial de una BD local a Azure SQL
│   └── compartir.py                    # Sirve la app por Tailscale (HTTPS)
├── tests/                              # Suite pytest
│   ├── conftest.py                     # Fixtures: BD temporal/SQL Server test, client, usuario, mocks
│   ├── test_auth.py
│   ├── test_eventos.py
│   ├── test_trayectos.py
│   ├── test_concurrencia.py
│   └── test_integracion.py
├── docs/modelo_entidad_relacion.md     # Diagrama ER Mermaid y descripción de tablas
├── .env / .env.example                 # Configuración (el .env real no se comparte)
├── requirements.txt / requirements-dev.txt
├── pytest.ini
├── instalar.bat / iniciar.bat / compartir.bat
├── INSTALACION_SIN_BAT.txt
├── README.md
└── DOCUMENTACION.md                    # Este documento
```

> `app/db/models.py` centraliza **todos** los nombres físicos de tablas y columnas en las clases `Tablas` y `Col*`. Si cambia el DDL definitivo, basta con ajustar esos nombres; el resto del código usa atributos ORM y constantes de estado, nunca SQL concatenado con nombres de columnas.

---

## 5. Base de datos

### 5.1 Consideraciones generales

- Motor: **SQL Server** (desarrollo local/Express y **Azure SQL** en producción, base `AZURETAJAMAR`; base local de ejemplo `TajamarCampusFlow`).
- Esquema principal `dbo` con **13 tablas**, más **2 tablas auxiliares** en el esquema `campusflow` (`VinculosCurso` y `Bajas`).
- **Vistas**: `dbo.VW_TRAYECTOS_ESTADO` y `dbo.VW_GRUPOS_HACKATHON`.
- **Triggers** de cupo: `dbo.TR_Miembros_Cupo` y `dbo.TR_Pasajeros_Cupo`.
- Clave de negocio común: la matrícula `CURSOSUSUARIOSTAJAMAR.IDCURSOSUSUARIOS`. Todas las participaciones (conductor, pasajero, asistente, miembro de grupo, creador) referencian esa matrícula, no directamente al usuario.
- Timestamps: `DATETIME2` naive en UTC (en Python `ahora_bd()` = `datetime.now(timezone.utc).replace(tzinfo=None)`; en SQL `SYSDATETIME()` como valor por defecto). Las fechas de eventos y horas de rutinas se manejan como hora local sin zona.
- En SQLite (solo pruebas): las tablas de `campusflow` se traducen al esquema principal y las vistas/triggers T-SQL no existen; ciertas consultas tienen variante específica para SQLite (ver §10).

### 5.2 Diagrama entidad-relación

```mermaid
erDiagram
    ROLESCHARLASTAJAMAR ||--o{ USUARIOSTAJAMAR : tiene
    USUARIOSTAJAMAR ||--o{ CURSOSUSUARIOSTAJAMAR : se_matricula
    CURSOSTAJAMAR ||--o{ CURSOSUSUARIOSTAJAMAR : incluye
    CURSOSTAJAMAR ||--o| VinculosCurso : configura
    ETIQUETAS_GRUPO |o--o| VinculosCurso : etiqueta
    CURSOSUSUARIOSTAJAMAR ||--o| Bajas : registra

    ETIQUETAS_GRUPO ||--o{ EVENTOS : clasifica
    CURSOSUSUARIOSTAJAMAR ||--o{ EVENTOS : crea
    EVENTOS ||--o{ ASISTENTES_CONFERENCIA : recibe
    CURSOSUSUARIOSTAJAMAR ||--o{ ASISTENTES_CONFERENCIA : asiste

    EVENTOS ||--o{ GRUPOS_HACKATHON : contiene
    CURSOSUSUARIOSTAJAMAR ||--o{ GRUPOS_HACKATHON : crea
    GRUPOS_HACKATHON ||--o{ MIEMBROS_GRUPO_HACKATHON : tiene
    CURSOSUSUARIOSTAJAMAR ||--o{ MIEMBROS_GRUPO_HACKATHON : participa

    CURSOSUSUARIOSTAJAMAR ||--o{ TRAYECTOS : conduce
    EVENTOS |o--o{ TRAYECTOS : relaciona
    UBICACIONES ||--o{ TRAYECTOS : origen
    UBICACIONES ||--o{ TRAYECTOS : destino
    TRAYECTOS ||--o{ TRAYECTOS_DIAS_RECURRENCIA : repite
    TRAYECTOS ||--o{ PASAJEROS_TRAYECTO : admite
    CURSOSUSUARIOSTAJAMAR ||--o{ PASAJEROS_TRAYECTO : viaja

    USUARIOSTAJAMAR {
        int IDUSUARIO PK
        nvarchar NOMBRE
        nvarchar APELLIDOS
        nvarchar EMAIL UK
        bit ESTADO
        nvarchar PASSWORD
        nvarchar IMAGEN
        int IDROLE FK
    }
    ROLESCHARLASTAJAMAR {
        int IDROLE PK
        nvarchar ROLE UK
    }
    CURSOSTAJAMAR {
        int IDCURSO PK
        nvarchar NOMBRE
        datetime2 FECHAINICIO
        datetime2 FECHAFIN
        bit ACTIVO
    }
    CURSOSUSUARIOSTAJAMAR {
        int IDCURSOSUSUARIOS PK
        int IDCURSO FK
        int IDUSUARIO FK
    }
    VinculosCurso {
        int IDCURSO PK,FK
        nvarchar CodigoCurso UK
        bit FechasEstimadas
        int IdEtiqueta FK
    }
    Bajas {
        int IDCURSOSUSUARIOS PK,FK
    }
    ETIQUETAS_GRUPO {
        int IdEtiqueta PK
        nvarchar NombreEtiqueta UK
    }
    EVENTOS {
        int IdEvento PK
        nvarchar Titulo
        nvarchar Descripcion
        nvarchar TipoEvento
        int IdEtiqueta FK
        datetime2 FechaInicio
        datetime2 FechaFin
        nvarchar Ubicacion
        nvarchar Estado
        int CreadoPorIdCursosUsuarios FK
    }
    ASISTENTES_CONFERENCIA {
        int IdAsistencia PK
        int IdEvento FK
        int IDCURSOSUSUARIOS FK
        datetime2 FechaInscripcion
    }
    GRUPOS_HACKATHON {
        int IdGrupo PK
        int IdEvento FK
        nvarchar NombreGrupo
        int CreadorIdCursosUsuarios FK
        int MaxMiembros
    }
    MIEMBROS_GRUPO_HACKATHON {
        int IdMiembroGrupo PK
        int IdGrupo FK
        int IDCURSOSUSUARIOS FK
        nvarchar EstadoMiembro
        datetime2 FechaUnion
        datetime2 FechaSalida
    }
    UBICACIONES {
        int IdUbicacion PK
        nvarchar DireccionTexto
        decimal Latitud
        decimal Longitud
        nvarchar PlaceIdGoogle
    }
    TRAYECTOS {
        int IdTrayecto PK
        int ConductorIdCursosUsuarios FK
        nvarchar TipoTrayecto
        int IdEvento FK
        nvarchar Modalidad
        int IdUbicacionOrigen FK
        int IdUbicacionDestino FK
        datetime2 FechaHoraSalida
        datetime2 FechaHoraRegreso
        time HoraSalida
        time HoraRegreso
        int PlazasTotales
        bit DivideGastos
        nvarchar DescripcionReglas
        nvarchar EstadoAdministrativo
        datetime2 FechaCreacion
    }
    TRAYECTOS_DIAS_RECURRENCIA {
        int IdTrayecto PK,FK
        tinyint DiaSemana PK
    }
    PASAJEROS_TRAYECTO {
        int IdPasajeroTrayecto PK
        int IdTrayecto FK
        int PasajeroIdCursosUsuarios FK
        nvarchar EstadoParticipacion
        datetime2 FechaUnion
        datetime2 FechaSalida
    }
```

### 5.3 Descripción de tablas

#### Tablas del dominio académico (procedentes de Tajamar)

| Tabla | Columnas principales | Claves y restricciones | Notas |
| :--- | :--- | :--- | :--- |
| `dbo.ROLESCHARLASTAJAMAR` | `IDROLE` (PK, IDENTITY), `ROLE` (NVARCHAR(50) UNIQUE) | — | Catálogo de roles (`ALUMNO`, etc.). En el modelo ORM: `Rol`, atributo `nombre_rol`. |
| `dbo.USUARIOSTAJAMAR` | `IDUSUARIO` (PK, IDENTITY), `NOMBRE` (100), `APELLIDOS` (150), `EMAIL` (150, UNIQUE), `ESTADO` (BIT, default 1), `IMAGEN` (500, null), `PASSWORD` (255), `IDROLE` (FK) | Índice único `UX_Alumnos_Email` sobre `EMAIL`; FK a `ROLESCHARLASTAJAMAR` | Modelo `Alumno`. `ESTADO=1` indica alumno activo. `PASSWORD` guarda un hash SHA-256 aleatorio sin uso local: **las credenciales solo se validan en Tajamar**. `IMAGEN` guarda la URL de la foto de perfil externa. |
| `dbo.CURSOSTAJAMAR` | `IDCURSO` (PK), `NOMBRE` (150), `FECHAINICIO`, `FECHAFIN` (DATETIME2), `ACTIVO` (BIT, default 1) | — | Modelo `Curso`. `codigo_curso` se obtiene de `VinculosCurso.CodigoCurso` (o `EXT-{id}` si no existe enlace); `anio_academico` se extrae del nombre (p. ej. `2025-2026`) o de las fechas. |
| `dbo.CURSOSUSUARIOSTAJAMAR` | `IDCURSOSUSUARIOS` (PK, IDENTITY), `IDCURSO` (FK), `IDUSUARIO` (FK) | `UQ_Matricula UNIQUE(IDCURSO, IDUSUARIO)`, índice `IX_Matricula_Usuario(IDUSUARIO)` | Modelo `CursoUsuarioTajamar`. Es la **matrícula** y su ID es la clave de negocio usada en todo Atajar (JWT `id_cursos_tajamar`, creadores, asistentes, conductores, pasajeros, miembros). |

#### Tablas auxiliares fuera de `dbo` (esquema `campusflow`)

| Tabla | Columnas | Claves y restricciones | Propósito |
| :--- | :--- | :--- | :--- |
| `campusflow.VinculosCurso` | `IDCURSO` (PK, FK a `CURSOSTAJAMAR`), `CodigoCurso` (NVARCHAR(20) UNIQUE), `FechasEstimadas` (BIT), `IdEtiqueta` (FK a `ETIQUETAS_GRUPO`, null) | Índice único filtrado `UX_Curso_Etiqueta(IdEtiqueta) WHERE IdEtiqueta IS NOT NULL` | Metadatos de integración con el catálogo externo sin modificar las tablas del centro: código de curso, si las fechas son estimadas (cuando solo se conoce el año académico) y etiqueta del curso. Modelo `CursoCampus`. |
| `campusflow.Bajas` | `IDCURSOSUSUARIOS` (PK, FK a `CURSOSUSUARIOSTAJAMAR`) | — | Registra matrículas dadas de baja conservando el historial. En el ORM, `CursoUsuarioTajamar.activo` es una `hybrid_property`: una matrícula está activa si **no** existe fila en `Bajas`. Modelo `BajaMatricula`. |

#### Tablas de Atajar (eventos y hackathons)

| Tabla | Columnas | Claves y restricciones | Notas |
| :--- | :--- | :--- | :--- |
| `dbo.ETIQUETAS_GRUPO` | `IdEtiqueta` (PK, IDENTITY), `NombreEtiqueta` (NVARCHAR(100) UNIQUE) | — | Etiquetas de área: `FullStack`, `IA & Big Data`, `Multi Cloud`, `Ciberseguridad`, `General`. El modelo ORM expone además `id_curso` como subconsulta a `VinculosCurso`. |
| `dbo.EVENTOS` | `IdEvento` (PK, IDENTITY), `Titulo` (150), `Descripcion` (NVARCHAR(MAX)), `TipoEvento` (20), `IdEtiqueta` (FK), `FechaInicio`, `FechaFin` (DATETIME2), `Ubicacion` (150, null), `Estado` (20, default `PROGRAMADO`), `CreadoPorIdCursosUsuarios` (FK) | FKs a etiqueta y creador; `CK_Eventos_Tipo` (`CONFERENCIA`/`HACKATHON`), `CK_Eventos_Estado` (`PROGRAMADO`/`EN_CURSO`/`FINALIZADO`/`CANCELADO`), `CK_Eventos_Fechas` (`FechaFin > FechaInicio`); índices `IX_Eventos_FechaInicio`, `IX_Eventos_Tipo`, `IX_Eventos_Etiqueta` | Modelo `Evento`. Un evento eliminado lógicamente pasa a `CANCELADO` y conserva su historial. |
| `dbo.ASISTENTES_CONFERENCIA` | `IdAsistencia` (PK, IDENTITY), `IdEvento` (FK), `IDCURSOSUSUARIOS` (FK), `FechaInscripcion` (default `SYSDATETIME()`) | `UX_Asistente_Conferencia UNIQUE(IdEvento, IDCURSOSUSUARIOS)` | Modelo `AsistenteConferencia`. Inscripción directa a conferencias; el único evita duplicados. |
| `dbo.GRUPOS_HACKATHON` | `IdGrupo` (PK, IDENTITY), `IdEvento` (FK), `NombreGrupo` (100), `CreadorIdCursosUsuarios` (FK), `MaxMiembros` (default 4) | `CK_Grupos_MaxMiembros CHECK (MaxMiembros = 4)`; índice `IX_GruposHackathon_Evento` | Modelo `GrupoHackathon`. Siempre 4 plazas como máximo. |
| `dbo.MIEMBROS_GRUPO_HACKATHON` | `IdMiembroGrupo` (PK, IDENTITY), `IdGrupo` (FK), `IDCURSOSUSUARIOS` (FK), `EstadoMiembro` (20, default `ACTIVO`), `FechaUnion`, `FechaSalida` (null) | `CK_Miembros_Estado` (`ACTIVO`/`SALIO`); índice único filtrado `UX_Miembro_Grupo_Activo(IdGrupo, IDCURSOSUSUARIOS) WHERE EstadoMiembro = 'ACTIVO'`; índice `IX_MiembrosGrupo_Curso` | Modelo `MiembroGrupoHackathon`. Salir del grupo no borra la fila: cambia estado a `SALIO` y registra `FechaSalida`, permitiendo volver a unirse. |

#### Tablas de Atajar (trayectos compartidos)

| Tabla | Columnas | Claves y restricciones | Notas |
| :--- | :--- | :--- | :--- |
| `dbo.UBICACIONES` | `IdUbicacion` (PK, IDENTITY), `DireccionTexto` (200), `Latitud`/`Longitud` (DECIMAL(9,6)), `PlaceIdGoogle` (100, null) | `CK_Ubicaciones_Latitud` (−90..90), `CK_Ubicaciones_Longitud` (−180..180); índices `IX_Ubicaciones_Coordenadas(Latitud, Longitud)` e `IX_Ubicaciones_PlaceId` | Modelo `Ubicacion`. `PlaceIdGoogle` almacena el `place_id_externo` (p. ej. `tajamar-sede`, o el ID de Nominatim/OSM enviado por el frontend). Las ubicaciones se reutilizan por `place_id_externo` o por coordenadas con tolerancia `1e-6`; reutilizar una ubicación **no** modifica su dirección ni coordenadas. |
| `dbo.TRAYECTOS` | `IdTrayecto` (PK, IDENTITY), `ConductorIdCursosUsuarios` (FK), `TipoTrayecto` (20), `IdEvento` (FK, null), `Modalidad` (20), `IdUbicacionOrigen`/`IdUbicacionDestino` (FK), `FechaHoraSalida`/`FechaHoraRegreso` (DATETIME2, null), `HoraSalida`/`HoraRegreso` (TIME, null), `PlazasTotales`, `DivideGastos` (BIT, default 0), `DescripcionReglas` (MAX, null), `EstadoAdministrativo` (20, default `ACTIVO`), `FechaCreacion` (default `SYSDATETIME()`) | `CK_Trayectos_Tipo` (`RECURRENTE`/`EVENTO`/`OTROS`), `CK_Trayectos_Modalidad` (`SOLO_IDA`/`SOLO_VUELTA`/`IDA_Y_VUELTA`), `CK_Trayectos_Estado` (`ACTIVO`/`CANCELADO`/`FINALIZADO`), `CK_Trayectos_Plazas (> 0)`, `CK_Trayectos_Evento` (`EVENTO` ⇔ `IdEvento` no nulo), `CK_Trayectos_Regreso` (`IDA_Y_VUELTA` exige regreso), `CK_Trayectos_Fechas` (recurrente ⇒ solo horas; puntual ⇒ solo fechas y regreso posterior); índices por estado, fecha de salida, conductor y evento | Modelo `Trayecto`. Una rutina `RECURRENTE` guarda `HoraSalida`/`HoraRegreso`; un viaje puntual (`EVENTO`/`OTROS`) guarda `FechaHoraSalida`/`FechaHoraRegreso`. |
| `dbo.TRAYECTOS_DIAS_RECURRENCIA` | `IdTrayecto` (PK, FK `ON DELETE CASCADE`), `DiaSemana` (TINYINT, PK) | `CK_Dias_Semana CHECK (DiaSemana BETWEEN 1 AND 7)` (1 = lunes … 7 = domingo) | Modelo `TrayectoDiaRecurrencia`. Días habituales opcionales de una rutina. |
| `dbo.PASAJEROS_TRAYECTO` | `IdPasajeroTrayecto` (PK, IDENTITY), `IdTrayecto` (FK `ON DELETE CASCADE`), `PasajeroIdCursosUsuarios` (FK), `EstadoParticipacion` (20, default `UNIDO`), `FechaUnion`, `FechaSalida` (null) | `CK_Pasajeros_Estado` (`UNIDO`/`SALIO`); índice único filtrado `UX_Pasajero_Trayecto_Unido(PasajeroIdCursosUsuarios, IdTrayecto) WHERE EstadoParticipacion = 'UNIDO'`; índices `IX_PasajerosTrayecto_Trayecto` e `IX_PasajerosTrayecto_Trayecto_Estado` | Modelo `PasajeroTrayecto`. Salir o cancelar el trayecto no borra la fila: pasa a `SALIO` con `FechaSalida`, liberando la plaza. |

### 5.4 Vistas

| Vista | Definición | Uso |
| :--- | :--- | :--- |
| `dbo.VW_TRAYECTOS_ESTADO` | `TRAYECTOS t CROSS APPLY` cuenta de `PASAJEROS_TRAYECTO` con `EstadoParticipacion='UNIDO'`; calcula `PlazasOcupadas`, `PlazasDisponibles = PlazasTotales − PlazasOcupadas` y `EstadoOcupacion` (`COMPLETO`/`DISPONIBLE`). | El tablón público (`GET /trayectos`) hace `JOIN` con esta vista en SQL Server para filtrar `PlazasDisponibles > 0` sin cargar identidades de pasajeros. En SQLite (tests) se usa una subconsulta equivalente. También se usa en la validación de la migración. |
| `dbo.VW_GRUPOS_HACKATHON` | `GRUPOS_HACKATHON g CROSS APPLY` cuenta de `MIEMBROS_GRUPO_HACKATHON` con `EstadoMiembro='ACTIVO'`; calcula `MiembrosActivos` y `Estado` (`COMPLETO` si ≥ `MaxMiembros`, si no `ABIERTO`). | Vista de consulta/validación de ocupación de grupos (también comprobada en la migración). |

### 5.5 Triggers

| Trigger | Tabla | Lógica |
| :--- | :--- | :--- |
| `dbo.TR_Miembros_Cupo` | `MIEMBROS_GRUPO_HACKATHON` (`AFTER INSERT, UPDATE`) | Bloquea con `UPDLOCK, HOLDLOCK` la fila del grupo y lanza `THROW 51004, 'Grupo completo'` si el número de miembros `ACTIVO` supera `MaxMiembros`. |
| `dbo.TR_Pasajeros_Cupo` | `PASAJEROS_TRAYECTO` (`AFTER INSERT, UPDATE`) | Bloquea la fila del trayecto y lanza `THROW 51005` si el pasajero es el mismo que el conductor o si el número de pasajeros `UNIDO` supera `PlazasTotales`. |

### 5.6 Constantes de estado (modelo ORM)

| Constante | Valores |
| :--- | :--- |
| `TipoEvento` | `CONFERENCIA`, `HACKATHON` |
| `EstadoEvento` | `PROGRAMADO`, `EN_CURSO`, `FINALIZADO`, `CANCELADO` (`ABIERTOS = (PROGRAMADO, EN_CURSO)`) |
| `EstadoMiembro` | `ACTIVO`, `SALIO` |
| `TipoTrayecto` | `RECURRENTE`, `EVENTO`, `OTROS` |
| `Modalidad` | `SOLO_IDA`, `SOLO_VUELTA`, `IDA_Y_VUELTA` |
| `EstadoTrayecto` | `ACTIVO`, `CANCELADO`, `FINALIZADO` |
| `EstadoParticipacion` | `UNIDO`, `SALIO` |

### 5.7 Datos iniciales (seed)

`app/db/seed.py` (también reflejado en `sql/02_seed_catalogos.sql`) inserta de forma idempotente:

- **Etiquetas** (`ETIQUETAS_INICIALES`): `FullStack`, `IA & Big Data`, `Multi Cloud`, `Ciberseguridad`, `General`.
- **Ubicaciones frecuentes** (`UBICACIONES_FRECUENTES`), con coordenadas aproximadas de OpenStreetMap en Madrid:

| `place_id_externo` | Dirección | Latitud | Longitud |
| :--- | :--- | :--- | :--- |
| `tajamar-sede` | Calle Pío Felipe, 12, 28038 Madrid | 40.398330 | −3.648560 |
| `atocha` | Glorieta de Carlos V (Atocha), 28012 Madrid | 40.406700 | −3.689200 |
| `mendez-alvaro` | Calle Sur (Méndez Álvaro), 28045 Madrid | 40.395300 | −3.685400 |
| `sol` | Puerta del Sol, 28013 Madrid | 40.416800 | −3.703800 |
| `moncloa` | Intercambiador de Moncloa, 28008 Madrid | 40.435300 | −3.719500 |

Se ejecuta al arrancar si `SEED_CATALOGOS=true` (valor por defecto). En la base compartida Azure se recomienda `false` porque ya está aplicado.

### 5.8 Scripts SQL

| Archivo | Propósito |
| :--- | :--- |
| `sql/01_schema_sqlserver.sql` | DDL completo e idempotente: crea el esquema `campusflow`, las 15 tablas, índices, restricciones, vistas y triggers. Comprueba que no exista el esquema antiguo `dbo.ALUMNOS` (si existe, indica ejecutar `scripts/migrar_3fn.py`). |
| `sql/02_seed_catalogos.sql` | Catálogos iniciales idempotentes (etiquetas y ubicaciones frecuentes). |
| `sql/03_rutinas_y_etiquetas.sql` | Migración puntual para bases anteriores: añade `HoraSalida`/`HoraRegreso` a `TRAYECTOS`, mueve las horas de rutinas `RECURRENTE` de fechas a horas, actualiza restricciones e índice único de pasajeros y reorganiza etiquetas (eventos de DAM/General pasan a FullStack). Se ejecuta una sola vez. |
| `sql/00_migrar_3fn.sql` | Script de migración desde el esquema anterior de Atajar al modelo 3FN. **No debe ejecutarse por separado**: lo usa `scripts/migrar_3fn.py` dentro de una transacción con comprobaciones. |

`app/db/ddl.py` (`ejecutar_sql`) lee estos archivos en UTF-8, los divide por lotes `GO` y ejecuta cada lote con `pyodbc`, consumiendo todos los result sets para detectar errores.

---

## 6. API REST `/api/v1`

- Prefijo base: `/api/v1` (configurable con `API_V1_PREFIX`).
- Formato: JSON. Documentación interactiva en `/docs`, esquema OpenAPI en `/openapi.json`.
- **Todos** los endpoints salvo `GET /api/v1/health` y `POST /api/v1/auth/login` requieren cabecera `Authorization: Bearer <jwt>`.
- El ámbito de usuario (matrícula `id_cursos_tajamar`) **nunca** se acepta en el body: se toma siempre del JWT validado.
- Códigos HTTP usados: `200`, `201`, `204`, `400`, `401`, `403`, `404`, `409`, `422` (validación Pydantic), `500`, `502`, `503`.
- Los errores tienen la forma `{"detail": "mensaje"}`.

### 6.1 Sistema

| Método | Ruta | Auth | Descripción | Respuestas |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | No | Comprobación de salud. | `200 {"status": "ok"}` |

### 6.2 Autenticación (`/auth`)

| Método | Ruta | Auth | Descripción | Body / Respuesta |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/auth/login` | No | Login delegado en Tajamar + emisión de JWT con curso activo. | Body: `{ "userName": "email", "password": "..." }`. Respuesta `200 LoginResponse` (ver abajo). |
| `POST` | `/auth/seleccionar-curso` | Sí | Cambia el curso activo y reemite el JWT. Valida que la matrícula pertenezca al alumno y esté activa. | Body: `{ "id_cursos_tajamar": 123 }`. Respuesta `200 SeleccionarCursoResponse`. `403` si no pertenece/no está activo. |
| `GET` | `/auth/me` | Sí | Perfil del alumno, curso actual, cursos disponibles, trayecto activo y grupos de hackathon activos. | `200 MeResponse`. `403` si el alumno o curso activo ya no están activos. |

**`LoginResponse`**:

```json
{
  "access_token": "<jwt propio>",
  "token_type": "bearer",
  "external_token": "<token de la API de Tajamar, no persistido>",
  "role": "ALUMNO",
  "idrole": 3,
  "id_cursos_tajamar_activo": 15,
  "cursos_disponibles": [
    {
      "id_cursos_tajamar": 15,
      "id_curso": 4,
      "codigo_curso": "EXT-4",
      "nombre_curso": "2º DAM 2025-2026",
      "anio_academico": "2025-2026",
      "rol": "ALUMNO"
    }
  ],
  "requiere_seleccion_curso": false
}
```

- Si el alumno tiene varios cursos activos, `requiere_seleccion_curso = true` y el primero (orden por `id_cursos_tajamar`) queda activo por defecto; el frontend fuerza la selección antes de navegar.
- **Flujo interno del login**:
  1. `autenticar_externo`: `POST` a `EXTERNAL_AUTH_URL` con `httpx.AsyncClient` (timeout `EXTERNAL_AUTH_TIMEOUT`, 10 s por defecto).
     - `400/401/403` externos → `401` (`"Credenciales institucionales incorrectas."` / rechazo de credenciales).
     - `5xx`, timeout, error de red, respuesta no JSON o incompleta → `502`.
  2. Si `EXTERNAL_SYNC_ENABLED=true` (y hay credenciales de sync configuradas), sincroniza el usuario, su catálogo de cursos y matrículas desde la API administrativa; un fallo de la API → `502`; si el email no aparece en `UsuariosActivos` → `403`.
  3. Busca en `USUARIOSTAJAMAR` por email (sin distinguir mayúsculas) con `ESTADO = 1`; si no existe → `403` (`"El usuario no está dado de alta en Atajar..."`).
  4. Obtiene sus matrículas activas: sin fila en `campusflow.Bajas` y con `CURSOSTAJAMAR.ACTIVO = 1`; si no hay ninguna → `403`.
  5. Emite el JWT propio con la primera matrícula activa y devuelve también los datos del login externo.

**`MeResponse`**:

```json
{
  "alumno": { "imagen": null, "id_alumno": 7, "nombre": "Ana", "apellidos": "García", "email_institucional": "ana@tajamar365.com" },
  "curso_actual": { "id_cursos_tajamar": 15, "id_curso": 4, "codigo_curso": "EXT-4", "nombre_curso": "...", "anio_academico": "...", "rol": "ALUMNO" },
  "cursos_disponibles": [ ... ],
  "trayecto_activo": {
    "id_trayecto": 3, "rol": "CONDUCTOR", "tipo_trayecto": "RECURRENTE", "modalidad": "SOLO_IDA",
    "origen": "Calle Pío Felipe, 12...", "destino": "Puerta del Sol...",
    "fecha_hora_salida": "08:30:00", "fecha_hora_regreso": null, "estado_administrativo": "ACTIVO"
  },
  "grupos_hackathon_activos": [
    { "id_grupo": 1, "id_evento": 5, "nombre_grupo": "Los Cuatro", "nombre_evento": "Hackathon IA", "plazas_ocupadas": 2, "max_miembros": 4, "grupo_completo": false }
  ]
}
```

- `trayecto_activo`: primero busca un trayecto `ACTIVO` como conductor (el de salida más próxima); si no, uno `ACTIVO` como pasajero `UNIDO`.
- `grupos_hackathon_activos`: grupos donde el alumno es miembro `ACTIVO` y el evento está en estado `PROGRAMADO` o `EN_CURSO`.

### 6.3 Eventos y hackathons (`/eventos`)

| Método | Ruta | Descripción | Códigos |
| :--- | :--- | :--- | :--- |
| `GET` | `/eventos` | Lista de eventos abiertos (`PROGRAMADO`, `EN_CURSO`), ordenados por `fecha_inicio` y `id_evento`. Filtros query: `q` (título/descripción, `ILIKE`), `tipo_evento`, `id_etiqueta`, `fecha_desde`, `fecha_hasta`, `mes=YYYY-MM`. Se aceptan alias camelCase `tipoEvento`, `idEtiqueta`, `fechaDesde`, `fechaHasta`. | `200`, `400`, `422` |
| `GET` | `/eventos/etiquetas` | Lista las etiquetas comunes (`FullStack`, `IA & Big Data`, `Multi Cloud`, `Ciberseguridad`, `General`), ordenadas por id. | `200` |
| `POST` | `/eventos` | Crea un evento `CONFERENCIA` o `HACKATHON` en estado `PROGRAMADO` con el creador de la sesión. | `201`, `400` |
| `GET` | `/eventos/{id_evento}` | Detalle de un evento (con reglas de privacidad de grupos y asistentes). El orden de declaración de rutas hace que `/eventos/etiquetas` no colisione con `/{id_evento}`. | `200`, `404` |
| `PUT` | `/eventos/{id_evento}` | Edita un evento. Solo el creador y mientras esté abierto (`PROGRAMADO`/`EN_CURSO`). Mismos campos que al crear; **no se puede cambiar `tipo_evento`** (`400`). | `200`, `400`, `403`, `404` |
| `DELETE` | `/eventos/{id_evento}` | Retira el evento del calendario: pasa a estado `CANCELADO` (se conserva el historial). Si hay trayectos `ACTIVO` asociados devuelve `409`. Solo el creador mientras esté abierto. | `204`, `403`, `404`, `409` |
| `POST` | `/eventos/{id_evento}/inscribirse` | Inscripción directa a una conferencia. | `201`, `400`, `404`, `409` |
| `DELETE` | `/eventos/{id_evento}/inscribirse` | Cancela la asistencia a una conferencia. | `204`, `400`, `404` |
| `POST` | `/eventos/{id_evento}/grupos` | Crea un grupo de hackathon (máx. 4); el creador queda como miembro `ACTIVO`. | `201`, `400`, `404`, `409` |
| `POST` | `/eventos/grupos/{id_grupo}/unirse` | Une al alumno a un grupo abierto de hackathon. | `201` (devuelve el grupo), `400`, `404`, `409` |
| `POST` | `/eventos/grupos/{id_grupo}/salir` | Abandona un grupo de hackathon (estado `SALIO`). | `200`, `400`, `404` |

**Body de creación/edición (`EventoCreate`)**:

```json
{
  "titulo": "Charla de ciberseguridad",
  "descripcion": "Opcional, máx. 4000 caracteres",
  "tipo_evento": "CONFERENCIA",
  "id_etiqueta": 1,
  "fecha_inicio": "2026-03-10T10:00:00",
  "fecha_fin": "2026-03-10T12:00:00",
  "ubicacion": "Aula 2.1"
}
```

**Respuesta de evento (`EventoOut`)**:

```json
{
  "id_evento": 12,
  "puede_gestionar": true,
  "titulo": "Charla de ciberseguridad",
  "descripcion": "...",
  "tipo_evento": "CONFERENCIA",
  "id_etiqueta": 1,
  "nombre_etiqueta": "Ciberseguridad",
  "fecha_inicio": "2026-03-10T10:00:00",
  "fecha_fin": "2026-03-10T12:00:00",
  "ubicacion": "Aula 2.1",
  "estado": "PROGRAMADO",
  "total_asistentes": 3,
  "usuario_inscrito": true,
  "asistentes": [ { "id_cursos_tajamar": 15, "nombre": "Ana", "apellidos": "García", "codigo_curso": "EXT-4", "rol": "ALUMNO" } ],
  "grupos": []
}
```

- En **CONFERENCIA**: se rellenan `total_asistentes`, `usuario_inscrito` y `asistentes`; `grupos = []`.
- En **HACKATHON**: se rellena `grupos` (cada uno con `id_grupo`, `id_evento`, `nombre_grupo`, `creador_id_cursos_tajamar`, `max_miembros`, `plazas_ocupadas`, `grupo_completo`, `es_miembro`, `miembros`); `total_asistentes = null`, `usuario_inscrito = false`, `asistentes = []`.
- `puede_gestionar` es `true` si el solicitante es el creador y el evento está abierto.
- Un evento `CANCELADO` se comporta como inexistente (`404`) en detalle y operaciones.

**Reglas de negocio de eventos**:

- **Validaciones de creación/edición**:
  - `titulo` no vacío tras `strip()` (máx. 150).
  - `fecha_fin > fecha_inicio` (si no, `400`).
  - La fecha de inicio no puede ser anterior a hoy (`400`).
  - `id_etiqueta` debe ser una de las 5 etiquetas comunes (`400`).
- **Inscripción a conferencia**:
  - Solo para `CONFERENCIA` (`400` en hackathons).
  - El evento no debe haber finalizado: si `datetime.now() >= fecha_fin` → `400` (`"El evento ha finalizado. Las inscripciones están cerradas."`).
  - El evento debe estar abierto (`PROGRAMADO`/`EN_CURSO`).
  - Si el alumno ya está inscrito → `409`. El `IntegrityError` del único también se traduce a `409`.
  - Cancelar una inscripción inexistente → `404`.
- **Grupos de hackathon**:
  - Solo en eventos `HACKATHON` y abiertos, y antes de `fecha_fin`.
  - Un alumno no puede crear ni unirse a un grupo si ya pertenece a otro grupo activo del mismo hackathon (`409`). Al crear un grupo se comprueba también con el índice único filtrado; un `IntegrityError` se traduce a `409`.
  - El creador se añade automáticamente como miembro `ACTIVO`.
  - `nombre_grupo` no vacío (1–100).
  - Unirse: si ya es miembro activo de ese grupo → `409`; si está en otro grupo del evento → `409`; si `activos >= max_miembros` (4) → `409` (`"El grupo ya está completo (máximo 4 miembros)."`).
  - Salir: si no es miembro activo → `400`; pasa a `SALIO` con `FechaSalida`.
- **Privacidad de grupos de hackathon**:
  - `miembros_activos < 4` → integrantes visibles para todos.
  - `miembros_activos == 4` y solicitante **no** es miembro → `miembros = []` y `grupo_completo = true`.
  - Grupo lleno y solicitante **sí** es miembro → se muestran los 4 integrantes.
- **Eliminación**: si existe algún `TRAYECTOS` con ese `id_evento` en estado `ACTIVO` → `409` con `"Los conductores deben cancelar los trayectos activos antes de eliminar el evento."`.

### 6.4 Trayectos compartidos (`/trayectos`)

| Método | Ruta | Descripción | Códigos |
| :--- | :--- | :--- | :--- |
| `GET` | `/trayectos` | Tablón público: solo trayectos `ACTIVO` con plazas libres (`plazas_disponibles > 0`). **Nunca** devuelve pasajeros. | `200`, `400` |
| `GET` | `/trayectos/mis-trayectos` | Trayectos en los que el alumno es conductor o pasajero `UNIDO`, con detalle de pasajeros. Ordenados por `fecha_hora_salida` descendente. | `200` |
| `GET` | `/trayectos/{id_trayecto}` | Detalle: si el solicitante es conductor o pasajero `UNIDO` devuelve `TrayectoDetalleMiembroOut` (incluye `pasajeros_unidos`); en otro caso devuelve `TrayectoPublicoOut` (sin pasajeros). | `200`, `404` |
| `POST` | `/trayectos` | Publica un trayecto `RECURRENTE`, `EVENTO` u `OTROS` como conductor. | `201`, `400` |
| `POST` | `/trayectos/{id_trayecto}/unirse` | Unión directa como pasajero (sin aprobación). | `201`, `400`, `404`, `409` |
| `POST` | `/trayectos/{id_trayecto}/salir` | Abandona el trayecto y libera la plaza. | `200`, `400`, `404` |
| `PATCH` | `/trayectos/{id_trayecto}/cancelar` | Solo el conductor; cancela el trayecto en cascada a los pasajeros `UNIDO`. | `200`, `403`, `404`, `409` |

**Filtros del tablón (`GET /trayectos`)**:

- `origen`, `destino`: coincidencia parcial (`ILIKE`) sobre `DireccionTexto` de la ubicación de origen/destino.
- `q`: coincidencia parcial en dirección de origen, dirección de destino o `descripcion_reglas`.
- `fecha`: atajo que fija `fecha_desde = fecha_hasta = fecha`.
- `fecha_desde`, `fecha_hasta`:
  - Los trayectos puntuales (`fecha_hora_salida` no nula) se filtran por rango de `fecha_hora_salida`.
  - Las rutinas `RECURRENTE` se incluyen si no tienen días de recurrencia o si alguno de sus días coincide con el rango de fechas (convertido a días 1..7 con lunes = 1; se consideran como máximo 7 días).
- `tipo_trayecto`: `RECURRENTE` | `EVENTO` | `OTROS`.
- `id_evento`: filtra por evento asociado.
- `divide_gastos`: booleano.
- Alias camelCase admitidos: `fechaDesde`, `fechaHasta`, `tipoTrayecto`, `idEvento`, `divideGastos`.

**Body de creación (`TrayectoCreate`)**:

```json
{
  "tipo_trayecto": "RECURRENTE",
  "id_evento": null,
  "modalidad": "SOLO_IDA",
  "origen": {
    "direccion_texto": "Calle Pío Felipe, 12, 28038 Madrid",
    "latitud": 40.39833,
    "longitud": -3.64856,
    "place_id_externo": "tajamar-sede"
  },
  "destino": {
    "direccion_texto": "Puerta del Sol, 28013 Madrid",
    "latitud": 40.4168,
    "longitud": -3.7038,
    "place_id_externo": "sol"
  },
  "fecha_hora_salida": "08:30",
  "fecha_hora_regreso": null,
  "dias_recurrencia": [1, 3, 5],
  "plazas_totales": 4,
  "divide_gastos": true,
  "descripcion_reglas": "Punto de encuentro en la puerta"
}
```

Para un trayecto puntual (`EVENTO` u `OTROS`), `fecha_hora_salida` y `fecha_hora_regreso` son fechas con hora ISO (p. ej. `"2026-03-10T18:30:00"`), `dias_recurrencia` debe ser `[]` y `id_evento` es obligatorio en `EVENTO` y prohibido en `OTROS`.

**Respuesta pública (`TrayectoPublicoOut`)**:

```json
{
  "id_trayecto": 7,
  "conductor": { "id_cursos_tajamar": 15, "nombre": "Ana", "apellidos": "García", "codigo_curso": "EXT-4", "rol": "ALUMNO" },
  "tipo_trayecto": "RECURRENTE",
  "id_evento": null,
  "titulo_evento": null,
  "modalidad": "SOLO_IDA",
  "origen": { "id_ubicacion": 1, "direccion_texto": "...", "latitud": 40.39833, "longitud": -3.64856, "place_id_externo": "tajamar-sede" },
  "destino": { ... },
  "fecha_hora_salida": "08:30:00",
  "fecha_hora_regreso": null,
  "dias_recurrencia": [1, 3, 5],
  "plazas_totales": 4,
  "plazas_disponibles": 4,
  "divide_gastos": true,
  "descripcion_reglas": "Punto de encuentro en la puerta",
  "estado_administrativo": "ACTIVO"
}
```

`TrayectoDetalleMiembroOut` extiende la respuesta anterior con:

```json
{
  "es_conductor": false,
  "usuario_unido": true,
  "pasajeros_unidos": [ { "id_cursos_tajamar": 21, "nombre": "...", "apellidos": "...", "codigo_curso": "...", "rol": "..." } ]
}
```

- `fecha_hora_salida` devuelve `hora_salida` (rutinas) o `fecha_hora_salida` (puntuales), según cuál exista.

**Reglas de negocio de trayectos**:

- **Validaciones de creación**:
  - `EVENTO` exige `id_evento`; `OTROS` y `RECURRENTE` no admiten `id_evento` (`400`).
  - Si el trayecto es puntual, la fecha de salida no puede ser anterior a hoy (`400`).
  - **RECURRENTE**:
    - No se admite zona horaria (`400`); si llega un `datetime`, se convierte a `time` (compatibilidad con clientes antiguos que enviaban fecha + hora).
    - `dias_recurrencia`: valores 1..7 (lunes..domingo), sin duplicados (`400`).
  - **Puntuales (`EVENTO`/`OTROS`)**: requieren fecha y hora (no solo `time`) y no admiten días de rutina (`400`).
  - `IDA_Y_VUELTA` exige `fecha_hora_regreso`; las demás modalidades no admiten regreso (`400`).
  - `plazas_totales` entre 1 y 8 (`400`).
  - Horas de salida y regreso distintas en rutinas; en puntuales, regreso estrictamente posterior a salida.
  - Si es `EVENTO`, se bloquea la fila del evento y se comprueba que exista y esté abierto (`PROGRAMADO`/`EN_CURSO`); si no, `400`.
  - Origen y destino se resuelven con `obtener_o_crear_ubicacion` (reutiliza por `place_id_externo` o coordenadas con tolerancia `1e-6`, sin modificar ubicaciones existentes).
- **Listado público**: solo `ACTIVO` y con plazas libres. El cálculo de plazas se delega en `VW_TRAYECTOS_ESTADO` (SQL Server) o subconsulta equivalente (SQLite).
- **`mis-trayectos`**: incluye trayectos donde es conductor (cualquier estado) o pasajero `UNIDO`; devuelve siempre detalle de miembros.
- **Unirse (`POST /{id}/unirse`)**:
  - Bloquea la fila del trayecto.
  - Si el trayecto no está `ACTIVO` → `409`.
  - El conductor no puede unirse a su propio trayecto → `400`.
  - En SQL Server bloquea también la matrícula del solicitante para serializar solicitudes simultáneas en distintos trayectos.
  - Si ya está `UNIDO` a este trayecto → `409` (`"Ya estás unido a este trayecto."`).
  - Si intenta unirse a otra rutina `RECURRENTE` estando ya unido a una rutina → `409` (`"Ya estás unido a otra rutina. Sal de ella para cambiar de rutina."`). Los viajes puntuales sí se pueden combinar entre sí y con una rutina.
  - Sin plazas (`ocupadas >= plazas_totales`) → `409`.
  - Un `IntegrityError` del índice único filtrado → `409` (`"No se pudo confirmar la plaza. Actualiza el trayecto."`).
- **Salir (`POST /{id}/salir`)**: debe existir participación `UNIDO` del solicitante (`400` si no); pasa a `SALIO` con `fecha_salida`. Devuelve la vista pública.
- **Cancelar (`PATCH /{id}/cancelar`)**: solo el conductor (`403`), trayecto `ACTIVO` (`409`); el trayecto pasa a `CANCELADO` y todos los pasajeros `UNIDO` pasan a `SALIO` con la misma marca temporal, quedando libres para otros trayectos.

### 6.5 Ubicaciones (`/ubicaciones`)

| Método | Ruta | Descripción | Respuestas |
| :--- | :--- | :--- | :--- |
| `GET` | `/ubicaciones/frecuentes` | Devuelve las ubicaciones precargadas (sede Tajamar y puntos habituales) cuyo `place_id_externo` está en la lista de frecuentes, ordenadas por `id_ubicacion`. | `200`, `401` |

---

## 7. Autenticación y seguridad

### 7.1 JWT propio de Atajar

Emitido en `app/core/security.py` (`crear_access_token`), firmado con `JWT_SECRET` y algoritmo `JWT_ALGORITHM` (HS256 por defecto), duración `JWT_EXPIRE_MINUTES` (480 min = 8 h por defecto).

| Claim | Contenido |
| :--- | :--- |
| `sub` | Email institucional del alumno |
| `id_alumno` | `USUARIOSTAJAMAR.IDUSUARIO` |
| `id_cursos_tajamar` | Matrícula activa (`CURSOSUSUARIOSTAJAMAR.IDCURSOSUSUARIOS`) |
| `id_curso` | `CURSOSTAJAMAR.IDCURSO` de la matrícula activa |
| `codigo_curso` | Código de curso (`VinculosCurso.CodigoCurso` o `EXT-{id}`) |
| `rol` | Nombre del rol (`ROLESCHARLASTAJAMAR.ROLE`) |
| `id_rol_externo` | `idrole` devuelto por la API de Tajamar en el login |
| `iat`, `exp` | Emisión y caducidad (epoch segundos) |
| `tipo` | `"access"` |

### 7.2 Validación de sesión (`get_current_session`)

1. Extrae el `Bearer` token con `HTTPBearer(auto_error=False)`; si falta o está vacío → `401`.
2. Decodifica y valida firma y expiración (`exp` y `sub` obligatorios): caducado o inválido → `401`; `tipo != "access"` → `401`; contenido que no cumple `TokenPayload` → `401`.
3. **Comprueba contra la base de datos** que la matrícula del token sigue vigente: existe `CURSOSUSUARIOSTAJAMAR` con ese `id_cursos_tajamar`, sin baja, con `CURSOSTAJAMAR.ACTIVO = 1` y `USUARIOSTAJAMAR.ESTADO = 1`. Si no → `403`.
4. Comprueba que `id_alumno`, `id_curso` y `sub` (email, sin distinguir mayúsculas) coinciden con los de la base de datos; si no → `401` (`"La matrícula de la sesión ha cambiado. Vuelve a iniciar sesión."`).

Así, desactivar una matrícula o un curso invalida inmediatamente los tokens ya emitidos.

### 7.3 Contraseñas y credenciales

- Atajar **no almacena ni verifica contraseñas institucionales**. La columna `USUARIOSTAJAMAR.PASSWORD` contiene un hash SHA-256 de bytes aleatorios sin uso funcional (marcada como `deferred` en el ORM y nunca copiada de la clave real).
- Las credenciales se envían por HTTPS a la API externa de Tajamar en cada login.
- El token externo (`external_token`) se devuelve en la respuesta del login para que el frontend pueda consumir la API del centro, pero **no se persiste en la base de datos** ni en la sesión que guarda el frontend.
- Las credenciales de sincronización (`EXTERNAL_SYNC_USERNAME`, `EXTERNAL_SYNC_PASSWORD`) solo se usan si `EXTERNAL_SYNC_ENABLED=true`; se recomienda mantenerlas fuera del entorno de ejecución normal y usar el script masivo.

### 7.4 Otras medidas

- El identificador de matrícula usado para crear/participar se toma siempre del JWT validado, nunca del body.
- `.env` no se comparte ni se versiona.
- `DB_URL` se renderiza con `hide_parameters=True`; las contraseñas no aparecen en logs de SQL.
- El frontend no guarda `external_token` y cierra sesión automáticamente ante un `401`.
- `JWT_SECRET` exige longitud mínima de 32 caracteres (validado por Pydantic).

---

## 8. Reglas de negocio y funcionalidades

### 8.1 Resumen de funcionalidades por actor

| Actor | Funcionalidades |
| :--- | :--- |
| **Alumno autenticado** | Iniciar sesión con credenciales de Tajamar; elegir curso activo si tiene varios; ver calendario de eventos (lista o mes) con filtros por texto, tipo, etiqueta y fechas; ver detalle de conferencias/hackathons; inscribirse o cancelar asistencia a conferencias; crear/unirse/salir de grupos de hackathon; ver tablón de trayectos con filtros; publicar trayectos (recurrentes, de evento u otros); ver sus trayectos; unirse/salir de trayectos; ver perfil con curso actual, trayecto activo y grupos activos. |
| **Creador de evento** | Editar su evento mientras esté abierto (sin cambiar tipo); eliminarlo del calendario (cancela lógicamente) siempre que no haya trayectos activos asociados. |
| **Conductor** | Publicar trayectos (los suyos aparecen en «Mis trayectos» con pasajeros); cancelar su trayecto con efecto en cascada. |
| **Administración / responsable** | Sincronizar catálogo de usuarios, cursos y matrículas desde la API de Tajamar; migrar el esquema anterior a 3FN; copiar una base local a Azure SQL; compartir la app por Tailscale. |

### 8.2 Flujos principales paso a paso

**Login y selección de curso**

```text
Login (usuario + contraseña)
  → POST /auth/login
  → API externa Tajamar valida
  → [sync opcional de usuario/cursos/matrículas]
  → búsqueda de alumno y matrículas activas
  → JWT + cursos_disponibles (+ requiere_seleccion_curso si hay >1)
  → si multi-curso: pantalla de selección → POST /auth/seleccionar-curso → nuevo JWT
  → GET /auth/me → perfil y resumen
  → navegación a /eventos
```

El frontend acepta usuario sin dominio: si se escribe solo el usuario, añade `@tajamar365.com`. La selección de curso pendiente se conserva al recargar la página (sesión persistida).

**Inscripción a conferencia**

```text
Detalle del evento (CONFERENCIA) → botón Inscribirse
  → POST /eventos/{id}/inscribirse
  → validaciones (tipo, plazo, estado, no duplicado)
  → alta en ASISTENTES_CONFERENCIA
  → respuesta EventoOut actualizado (usuario_inscrito=true, total_asistentes, asistentes)
Cancelar → DELETE /eventos/{id}/inscribirse → 204
```

**Grupos de hackathon**

```text
Detalle del evento (HACKATHON)
  → Crear grupo: POST /eventos/{id}/grupos { nombre_grupo }
       → 201 grupo con creador como miembro ACTIVO
  → Unirse: POST /eventos/grupos/{idGrupo}/unirse → 201
  → Salir: POST /eventos/grupos/{idGrupo}/salir → 200
Privacidad al renderizar:
  grupo lleno + no miembro → miembros ocultos (grupo_completo=true)
```

**Publicar y unirse a un trayecto**

```text
Tablón de trayectos
  → Crear trayecto (modal): tipo, modalidad, origen/destino (selector con mapa),
    fecha/hora o días de rutina, plazas, divide gastos, reglas
  → POST /trayectos → 201 detalle de miembro
  → aparece en "Mis trayectos"
  → Otro alumno: GET /trayectos → detalle → Unirse → POST /trayectos/{id}/unirse → 201
  → Salir → POST /trayectos/{id}/salir → 200
  → Conductor cancela → PATCH /trayectos/{id}/cancelar → 200 (cascada)
```

### 8.3 Matriz de permisos y privacidad

| Recurso | Quién ve qué |
| :--- | :--- |
| Trayecto en tablón público | Datos del trayecto y del conductor; **sin pasajeros**. |
| Trayecto en detalle | Conductor y pasajeros `UNIDO` ven el detalle completo (`pasajeros_unidos`, `es_conductor`, `usuario_unido`); el resto ve la vista pública. |
| `mis-trayectos` | Solo los del alumno como conductor o pasajero `UNIDO`, siempre con detalle. |
| Grupo de hackathon | Abierto (< 4): todos ven integrantes. Lleno (4): solo sus miembros ven la lista; el resto ve `miembros = []`. |
| Evento cancelado | No accesible (`404`). |
| Gestión de evento (editar/eliminar) | Solo su creador y mientras esté abierto. |
| Cancelar trayecto | Solo su conductor. |
| Curso activo | Cualquier matrícula activa del alumno; `seleccionar-curso` valida pertenencia. |

---

## 9. Frontend Angular

### 9.1 Configuración y arranque

- Angular **standalone** (sin `NgModule`): `main.ts` arranca `App` con `appConfig`.
- `app.config.ts`: `provideRouter(routes, withComponentInputBinding())`, `provideHttpClient(withInterceptors([authInterceptor]))` y `provideBrowserGlobalErrorListeners()`.
- `environments/environment.ts`: `apiUrl: '/api/v1'`.
  - En desarrollo (`ng serve`), `proxy.conf.json` redirige `/api` a `http://127.0.0.1:8000`.
  - En el despliegue combinado, Angular y la API comparten origen (`http://127.0.0.1:8000`), por lo que no hace falta CORS adicional.
- Estilos globales en `src/styles.css`; tipografías locales de Fontsource (Instrument Sans, Space Grotesk, Space Mono); iconos SVG propios mediante el componente `Icon`.

### 9.2 Rutas (`app.routes.ts`)

| Ruta | Componente | Guard | Notas |
| :--- | :--- | :--- | :--- |
| `/login` | `Login` | `loginGuard` | Si ya hay sesión válida y sin selección pendiente redirige a `/eventos`. |
| `''` | `Shell` | `authGuard` en hijos | Layout con cabecera, navegación y `<router-outlet>`. |
| `''` (hijo) | redirección | — | Redirige a `/eventos`. |
| `/eventos` | `EventosLista` (lazy) | `authGuard` | Calendario/lista de eventos, filtros y creación/edición. |
| `/eventos/:id` | `EventoDetalle` (lazy) | `authGuard` | Detalle de conferencia/hackathon. |
| `/trayectos` | `TrayectosLista` (lazy) | `authGuard` | Tablón y «Mis trayectos», filtros y creación. |
| `/trayectos/:id` | `TrayectoDetalle` (lazy) | `authGuard` | Detalle de trayecto. |
| `/perfil` | `Perfil` (lazy) | `authGuard` | Perfil del alumno. |
| `**` | redirección | — | Redirige a `/eventos`. |

- `authGuard`: permite el acceso si hay sesión autenticada y no hay selección de curso pendiente; en caso contrario redirige a `/login` con `returnUrl` (salvo para `/eventos`).
- El `returnUrl` permite volver a la página solicitada tras iniciar sesión.

### 9.3 Servicios y utilidades (`core/`)

| Archivo | Responsabilidad |
| :--- | :--- |
| `api.service.ts` | Cliente HTTP tipado con todos los endpoints de `/api/v1`: auth, eventos, trayectos y ubicaciones. Construye `HttpParams` omitiendo valores vacíos/nulos (`aParams`). |
| `auth.service.ts` | Estado de sesión con signals: `sesion`, `perfil`, `cargandoPerfil`; computeds `cursos`, `cursoActivo`, `claims`, `idCursoTajamar`, `nombreVisible`, `emailVisible`. Métodos `login`, `seleccionarCurso`, `refrescarPerfil`, `cerrarSesion`, `autenticado()`, `seleccionPendiente()`. Persiste la sesión en `localStorage` (si «recordar») o `sessionStorage` bajo la clave `campusflow.sesion.v1`; decodifica el JWT en cliente para comprobar `exp`. |
| `auth.guard.ts` | `authGuard` y `loginGuard`. |
| `auth.interceptor.ts` | Añade `Authorization: Bearer <token>` a las peticiones a la API (salvo `/auth/login`). Ante `401` en la API (salvo login) y si el token no ha cambiado: cierra sesión, muestra toast `"Tu sesión ha caducado. Vuelve a iniciar sesión."` si estaba autenticado y redirige a `/login` con `returnUrl`. |
| `models.ts` | Interfaces TypeScript espejo de los schemas de la API (`LoginResponse`, `MeResponse`, `Evento`, `TrayectoPublico`, `TrayectoDetalleMiembro`, `TrayectoCreate`, filtros, etc.), tipos literales de estados y type guard `esDetalleMiembro`. |
| `format.ts` | Etiquetas legibles de tipos/modalidades, días y meses, formateo de fechas/horas (`formatFecha`, `formatHora`, `formatFechaHora`, `formatRango`), utilidades de `<input type="datetime-local">` (hora local ↔ ISO), claves de mes (`claveMes`, `nombreMes`, `sumarMeses`), iniciales/colores de avatar, colores de etiqueta, resumen de días (`diasResumen`), `extraerMensajeError`, recorte de direcciones (`cortarDireccion`, `etiquetaCorta`). |
| `toast.service.ts` | Notificaciones efímeras (`toast.ok`, `toast.error`, `toast.info`, `cerrar`). |
| `foto-perfil.service.ts` | URL de la foto de perfil del alumno con estado de error para caer a las iniciales como avatar. |

### 9.4 Componentes y pantallas

| Componente | Funcionalidad |
| :--- | :--- |
| `Login` | Formulario de acceso (usuario/email y contraseña, mostrar/ocultar contraseña), estado de carga y error; paso adicional de selección de curso si `seleccionPendiente()`. Recupera la selección pendiente al recargar. |
| `Shell` | Cabecera con logo, navegación «Calendario» y «Trayectos», menú de usuario (avatar/foto/iniciales, nombre, email, enlace a perfil, cerrar sesión) y menú de cambio de curso (lista de cursos disponibles, marca el activo, cambio mediante `seleccionarCurso`). Contenedor de toasts. |
| `EventosLista` | Vista de **calendario mensual** o **lista** de eventos, con filtros por búsqueda, tipo (`CONFERENCIA`/`HACKATHON`) y etiqueta; navegación entre meses; selección de evento y panel de detalle; modal de creación/edición con campos título, descripción, tipo, etiqueta, fechas, ubicación; eliminar eventos propios. Actualiza el listado tras operaciones. |
| `EventoDetalle` | Detalle de evento con rango de fechas, etiqueta, ubicación, estado; para conferencia: inscripción/cancelación y listado de asistentes; para hackathon: listado de grupos con plazas, crear grupo (modal), unirse/salir; detecta si el evento ha finalizado para cerrar inscripciones; opciones de gestión si `puede_gestionar`. |
| `TrayectosLista` | Dos pestañas: **Tablón** (público) y **Mis trayectos**; búsqueda y filtros por tipo y `divide_gastos`; vista con mapa (`MapView`) de los puntos de los trayectos visibles; panel de detalle (`TrayectoDetalle` embebido); modal de creación de trayecto con tipo (`RECURRENTE`/`EVENTO`/`OTROS`), modalidad, selector de origen y destino (`LocationPicker`), fecha/hora o días de rutina, plazas (1–8), dividir gastos y descripción de reglas; usa las ubicaciones frecuentes de la API y el listado de eventos para asociar viajes de tipo `EVENTO`; resalta la rutina activa del alumno. |
| `TrayectoDetalle` | Muestra conductor, origen/destino, modalidad, tipo, fecha/hora o días de rutina, plazas, divide gastos, reglas, estado y mapa de la ruta; según el rol permite **Unirse**, **Salir** o **Cancelar** (con confirmación); lista pasajeros solo si el backend devuelve detalle de miembro; actualiza el estado tras cada acción. Puede usarse como componente hijo (input `inicial`, output `actualizado`) o como página de ruta. |
| `Perfil` | Datos del alumno (avatar, nombre, email, curso actual y disponible), resumen del trayecto activo y grupos de hackathon activos; permite cambiar de curso y cerrar sesión. |
| `LocationPicker` (shared) | Selector de ubicación con **Leaflet** + tiles de OpenStreetMap (con reintento de subdominios si falla un tile), búsqueda de direcciones con **Nominatim** (`/search`) y geocodificación inversa (`/reverse`) al hacer clic/arrastrar el marcador; permite partir de una ubicación frecuente o de coordenadas actuales; emite una `UbicacionCreate` (`direccion_texto`, `latitud`, `longitud`, `place_id_externo`). |
| `MapView` (shared) | Visor de mapa Leaflet con marcadores/puntos y ruta entre origen y destino; se usa en el tablón y en los detalles de trayecto. |
| `Icon` (shared) | Registro de iconos SVG inline reutilizables (`calendar`, `car`, `user`, `logout`, `layers`, etc.). |

### 9.5 Flujo de sesión en el frontend

1. Al arrancar, `AuthService` carga la sesión de `sessionStorage` o `localStorage` y comprueba que el `access_token` exista y no esté caducado (`exp`).
2. `login()` guarda `access_token`, `role`, `idrole`, `id_cursos_tajamar_activo`, `cursos_disponibles`, `requiere_seleccion_curso` y `perfil` (inicialmente `null`). No guarda `external_token`.
3. Si hay selección de curso pendiente (`requiere_seleccion_curso` y más de un curso), no refresca perfil todavía y el `Login` muestra el paso de selección.
4. `seleccionarCurso()` obtiene un nuevo JWT, actualiza la sesión y refresca el perfil.
5. `Shell` refresca el perfil (`GET /auth/me`) si no estaba cargado.
6. Cualquier `401` en la API cierra la sesión y redirige a `/login` con `returnUrl`.

---

## 10. Concurrencia e integridad

El proyecto implementa defensa en profundidad para las carreras por cupo (última plaza de un trayecto, último hueco de un grupo de hackathon, mismo alumno en dos grupos o rutinas):

| Mecanismo | Dónde | Qué protege |
| :--- | :--- | :--- |
| `WITH (UPDLOCK, HOLDLOCK)` (SQL Server) / `FOR UPDATE` (otros) | `bloqueo_actualizacion` en `app/services/comunes.py`, usado por `_bloquear_trayecto`, `_bloquear_evento` y en `crear_trayecto` para eventos | Serializa las comprobaciones de plazas y miembros dentro de una transacción: unir a grupo, crear grupo, unirse/salir de trayecto, inscribirse/cancelar conferencia, crear/editar/eliminar evento y crear trayecto de evento. |
| Bloqueo de la matrícula del pasajero | `unirse_trayecto` en SQL Server | Serializa dos solicitudes simultáneas del mismo alumno a rutinas distintas. |
| `BEGIN IMMEDIATE` + `busy_timeout=30000` | `bloqueo_actualizacion` en SQLite (pruebas) | Serializa todas las escrituras en SQLite para reproducir el comportamiento de bloqueo. |
| Índice único filtrado `UX_Miembro_Grupo_Activo` | `MIEMBROS_GRUPO_HACKATHON` | Impide que el mismo alumno tenga dos membresías `ACTIVO` en el mismo grupo. |
| Índice único filtrado `UX_Pasajero_Trayecto_Unido` | `PASAJEROS_TRAYECTO` | Impide dos participaciones `UNIDO` del mismo alumno en el mismo trayecto. |
| `UX_Asistente_Conferencia` | `ASISTENTES_CONFERENCIA` | Impide doble inscripción a una conferencia. |
| Triggers `TR_Miembros_Cupo` y `TR_Pasajeros_Cupo` | SQL Server | Última barrera en base de datos: abortan inserciones/actualizaciones que excedan el cupo o que hagan al conductor pasajero de su propio trayecto. |
| Traducción de `IntegrityError` | Handlers globales y `try/except` en servicios | Cualquier violación de unicidad se convierte en `409 Conflict` con mensaje adecuado. |

---

## 11. Configuración y variables de entorno

`app/core/config.py` define `Settings` (pydantic-settings), leído de `.env` en la raíz del proyecto y de variables de entorno (sin distinguir mayúsculas, `extra="ignore"`).

| Variable | Por defecto | Descripción |
| :--- | :--- | :--- |
| `APP_NAME` | `Atajar API` | Nombre mostrado en OpenAPI. |
| `APP_VERSION` | `1.0.0` | Versión mostrada en OpenAPI y en `/`. |
| `ENVIRONMENT` | `development` | Con `test` permite SQLite en `DB_URL`. |
| `API_V1_PREFIX` | `/api/v1` | Prefijo de los routers. |
| `DB_URL` | **obligatoria** | URL SQLAlchemy. Debe ser `mssql+pyodbc://...` (salvo tests con SQLite). Azure: `mssql+pyodbc://USUARIO:CLAVE@SERVIDOR.database.windows.net:1433/AZURETAJAMAR?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes&TrustServerCertificate=no`. Los caracteres especiales deben ir codificados para URL. |
| `DB_ECHO` | `false` | Log de SQL emitido por SQLAlchemy. |
| `AUTO_CREATE_TABLES` | `false` | Ejecuta el DDL al arrancar (útil en desarrollo; en producción lo controla el equipo de BD). |
| `SEED_CATALOGOS` | `true` | Inserta etiquetas y ubicaciones frecuentes al arrancar (idempotente). |
| `EXTERNAL_AUTH_URL` | `https://apicharlasalumnostajamartesting2026.azurewebsites.net/api/Auth/Login` | Endpoint de login externo de Tajamar. |
| `EXTERNAL_AUTH_TIMEOUT` | `10.0` | Timeout en segundos (1–60) para `httpx`. |
| `EXTERNAL_API_BASE_URL` | `https://apicharlasalumnostajamartesting2026.azurewebsites.net` | Base de la API administrativa para sincronización. |
| `EXTERNAL_SYNC_ENABLED` | `false` | Activa la sincronización automática de usuario/cursos en el login. |
| `EXTERNAL_SYNC_USERNAME` | `""` | Cuenta administrativa para sincronización. |
| `EXTERNAL_SYNC_PASSWORD` | `""` | Contraseña de la cuenta de sincronización (no se muestra en `repr`). |
| `JWT_SECRET` | **obligatoria** (≥ 32 caracteres) | Secreto de firma del JWT propio. Generar con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `JWT_ALGORITHM` | `HS256` | Algoritmo de firma. |
| `JWT_EXPIRE_MINUTES` | `480` | Duración del JWT propio. |
| `CORS_ORIGINS` | `http://localhost:4200,http://127.0.0.1:4200` | Lista separada por comas de orígenes permitidos. |
| `FRONTEND_DIST_DIR` | `frontend/dist/frontend/browser` | Ruta (relativa a la raíz o absoluta) del build de Angular que sirve FastAPI. |

Ejemplo mínimo de `.env`:

```dotenv
DB_URL=mssql+pyodbc://usuario:password@localhost/TajamarCampusFlow?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes&Encrypt=no
AUTO_CREATE_TABLES=false
SEED_CATALOGOS=true
JWT_SECRET=<cadena aleatoria de al menos 32 caracteres>
```

Para **Azure SQL compartido** (ver README):

```dotenv
DB_URL=mssql+pyodbc://USUARIO:CLAVE@SERVIDOR.database.windows.net:1433/AZURETAJAMAR?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes&TrustServerCertificate=no
AUTO_CREATE_TABLES=false
SEED_CATALOGOS=false
EXTERNAL_SYNC_ENABLED=false
```

---

## 12. Pruebas

### 12.1 Backend (pytest)

Ubicación: `tests/`. Configuración en `pytest.ini`.

- **`conftest.py`**:
  - Por defecto usa un **SQLite temporal** (`ENVIRONMENT=test`) y crea las tablas con los modelos ORM.
  - Si se define `TEST_DB_URL`, ejecuta contra un **SQL Server real desechable** (base `TajamarCampusFlowTest`, p. ej. LocalDB/SQLEXPRESS). Cada test hace `drop_all`/`create_all` sobre esa base.
  - Fixtures: `client` (TestClient de FastAPI), `db_session`, `usuario` (datos de alumno/curso/matrícula de ejemplo), `mock_external_auth`/`auth_ok` (simulan la API externa de Tajamar) y utilidades para peticiones autenticadas.
- **Cobertura por archivo**:

| Archivo | Qué verifica |
| :--- | :--- |
| `test_auth.py` | Catálogo completo de cursos y roles; primer login sin alta manual; token de otra matrícula con IDs coincidentes; login de un curso y `/auth/me`; reenvío de credenciales a la API externa; login multi-curso y selección de curso; usuario no dado de alta (`403`) y sin cursos (`403`); credenciales inválidas (`401`); API externa caída o timeout (`502`); JWT ausente, inválido, caducado o de otro tipo (`401`); curso activo ya no asignado (`403`). |
| `test_eventos.py` | Cierre de inscripciones al llegar `fecha_fin`; gestión del evento propio (editar/eliminar y restricciones); etiquetas comunes al cambiar de curso; evento `General` admite alumnos de otro curso; filtros y validaciones del calendario; inscripción y cancelación en conferencias; privacidad, cupo y salida en grupos de hackathon; no pertenecer a dos grupos y no cambiar tipo de evento. |
| `test_trayectos.py` | Reutilizar ubicación no modifica trayectos anteriores; validaciones de creación y trayecto recurrente; listado público, privacidad de pasajeros y filtros; trayecto asociado a evento; límite del día de inicio; unirse, salir, plazas y cancelación en cascada; ubicaciones frecuentes. |
| `test_concurrencia.py` | Solo un pasajero ocupa la última plaza; solo tres alumnos ocupan las plazas libres de un grupo; un alumno no entra en dos grupos del mismo evento en paralelo. |
| `test_integracion.py` | El frontend distingue rutas de recursos, API y SPA; `/auth/me` incluye trayecto activo y grupos de hackathon; el bloqueo `WITH (UPDLOCK, HOLDLOCK)` compila con el hint de SQL Server. |

### 12.2 Frontend (Vitest + jsdom)

- Pruebas existentes: `frontend/src/app/app.spec.ts` y `frontend/src/app/features/eventos/eventos-lista.spec.ts`.
- Se ejecutan con `npm --prefix frontend test -- --watch=false`.

### 12.3 Comandos

```powershell
# Desde la raíz, con el entorno virtual creado
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q

# Frontend
npm --prefix frontend ci
npm --prefix frontend test -- --watch=false
npm --prefix frontend run build

# Suite contra SQL Server real desechable
$env:TEST_DB_URL = "mssql+pyodbc:///?odbc_connect=DRIVER%3D%7BODBC+Driver+18+for+SQL+Server%7D%3BSERVER%3Dlocalhost%5CSQLEXPRESS%3BDATABASE%3DTajamarCampusFlowTest%3BTrusted_Connection%3Dyes%3BTrustServerCertificate%3Dyes%3BEncrypt%3Dno"
.\.venv\Scripts\python.exe -m pytest -q
```

> ⚠️ En una base compartida (Azure `AZURETAJAMAR`) **no** se deben ejecutar los scripts de creación, copia ni pruebas: los tests hacen `drop_all`/`create_all` sobre la base configurada en `TEST_DB_URL`.

---

## 13. Scripts y operación

### 13.1 Scripts Python (`scripts/`)

| Script | Función |
| :--- | :--- |
| `configurar_equipo.py` | Primera instalación de un cliente con la base compartida `AZURETAJAMAR` en `sqlbryan3597.database.windows.net`: comprueba que existe ODBC Driver 18, pide usuario/contraseña SQL (no de Tajamar), genera un `JWT_SECRET` aleatorio, verifica la conexión y el rol (`campusflow_runtime` o `db_owner`) y escribe un `.env` nuevo con `AUTO_CREATE_TABLES=false`, `SEED_CATALOGOS=false`, `EXTERNAL_SYNC_ENABLED=false`. Si ya existe `.env`, lo conserva. |
| `sync_external_users.py` | Sincronización masiva e idempotente: hace login con la cuenta administrativa, obtiene token y llama a `sincronizar_todos_usuarios_externos`, que carga usuarios activos, catálogo completo de cursos y matrículas desde `/api/Admin/UsuariosActivos`, `/api/Cursos` y `/api/CursosUsuarios`. Imprime usuarios, cursos y asignaciones nuevas. |
| `migrar_3fn.py` | Migración transaccional desde el esquema anterior: exige `--base <nombre>` y que la conexión sea SQL Server a esa base; ejecuta `00_migrar_3fn.sql` + `01_schema_sqlserver.sql` en la misma transacción; verifica que no se pierdan matrículas activas ni que haya cupos negativos/excedidos (`THROW 51006`/`51007`). Sin `--aplicar` hace rollback (ensayo); con `--aplicar` confirma. |
| `copiar_azure.py` | Copia inicial de una base local de Atajar a Azure SQL: requiere `AZURE_DB_URL` (con `Encrypt=yes` y `TrustServerCertificate=no`) apuntando a la base destino; rechaza destinos que ya contengan objetos de Atajar; aplica el DDL, copia tabla a tabla (con `IDENTITY_INSERT`, lotes y conversión ISO 126 para `DATETIME2`), verifica filas y confirma con `--aplicar` o revierte sin él. Uso: `python -m scripts.copiar_azure --base AZURETAJAMAR [--aplicar]`. |
| `compartir.py` | Sirve la aplicación por Tailscale con HTTPS para compartirla con compañeros desde el equipo anfitrión (ver README, sección «Compartir Atajar desde casa»). |

### 13.2 Scripts Windows (`.bat`)

| Archivo | Función |
| :--- | :--- |
| `instalar.bat` | Instalación para el equipo de un compañero en Windows: instala/verifica requisitos, ejecuta `configurar_equipo.py` para crear el `.env` privado, instala dependencias Python y compila Angular (`npm ci` + `npm run build`). |
| `iniciar.bat` | Comprueba que existan `.venv`, `.env` y el build de Angular; arranca `uvicorn app.main:app --host 127.0.0.1 --port 8000` y muestra la URL `http://127.0.0.1:8000`. |
| `compartir.bat` | Arranca la aplicación compartida por Tailscale utilizando `scripts/compartir.py`. |
| `INSTALACION_SIN_BAT.txt` | Pasos manuales equivalentes para quien prefiera no usar los `.bat`. |

---

## 14. Despliegue

### 14.1 Desarrollo local (dos servidores)

```powershell
# Backend en http://127.0.0.1:8000
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend en http://localhost:4200 (proxy /api → 127.0.0.1:8000)
cd frontend
npm ci
npm start
```

### 14.2 Despliegue combinado (un solo servicio)

```powershell
cd frontend
npm run build          # genera frontend/dist/frontend/browser
cd ..
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Abrir `http://127.0.0.1:8000/`. FastAPI sirve la SPA y mantiene `/api/v1/...`, `/docs` y `/openapi.json`.
- El fallback Angular conserva rutas directas como `/eventos/42` o `/trayectos/7`.
- No se necesita CORS adicional para el servicio combinado.

### 14.3 Instalación nueva de base de datos (SQL Server local)

1. Crear la base de datos (p. ej. `TajamarCampusFlow`).
2. Aplicar DDL y seed con `sqlcmd` (usar `-f 65001` para UTF-8 y conservar acentos y `º`):

```powershell
sqlcmd -S ".\SQLEXPRESS" -E -C -b -f 65001 -d TajamarCampusFlow -i sql\01_schema_sqlserver.sql
sqlcmd -S ".\SQLEXPRESS" -E -C -b -f 65001 -d TajamarCampusFlow -i sql\02_seed_catalogos.sql
```

3. Configurar `.env` (ver §11) y arrancar. Para autenticación de Windows con instancia con nombre, usar la cadena ODBC codificada (`DB_URL=mssql+pyodbc:///?odbc_connect=...`).

### 14.4 Trabajo en equipo con Azure SQL (`AZURETAJAMAR`)

- Todas las instalaciones apuntan a la misma base; los cambios se ven al recargar la página. No hace falta Tailscale ni mantener encendido el equipo de otro alumno.
- Cada compañero ejecuta la aplicación en su equipo con su propio `.env` y `JWT_SECRET`.
- En la base compartida `AUTO_CREATE_TABLES=false`, `SEED_CATALOGOS=false` y `EXTERNAL_SYNC_ENABLED=false`.
- La sincronización del catálogo la ejecuta el responsable con `scripts/sync_external_users.py`.
- El rol de ejecución (`campusflow_runtime`) y sus usuarios se administran por separado.
- Al reanudarse Azure SQL, el primer acceso puede tardar un minuto; el engine reintenta la conexión y la API responde `503` con un mensaje indicando que Azure SQL se está reactivando si el error `08001` persiste.

### 14.5 Migración desde el esquema anterior

1. Detener la API y hacer copia completa (`BACKUP DATABASE ... WITH COPY_ONLY, CHECKSUM`) verificada con `RESTORE VERIFYONLY`; ensayar en una restauración independiente.
2. Ensayo (revierte): `python -m scripts.migrar_3fn --base TajamarCampusFlow`.
3. Aplicar (confirma): `python -m scripts.migrar_3fn --base TajamarCampusFlow --aplicar`.
4. Arrancar la API con `SEED_CATALOGOS=true`.
5. Para bases anteriores a las rutinas sin fecha, ejecutar una vez `sql/03_rutinas_y_etiquetas.sql` y después `sql/02_seed_catalogos.sql`.

### 14.6 Compartir desde casa con Tailscale

1. El anfitrión compila Angular y ejecuta la app; todos instalan Tailscale con cuentas individuales.
2. En Access controls se restringe a los invitados a HTTPS (regla `autogroup:shared` → `tcp:443`).
3. Se comparte el equipo anfitrión con invitaciones individuales (Machines → Share).
4. `compartir.bat` publica la app en una URL `https://…ts.net`; los compañeros aceptan la invitación y abren esa URL.
5. No compartir `.env` ni abrir SQL Server a Internet.

### 14.7 Notas de despliegue y seguridad

- Cambiar `JWT_SECRET` por un valor aleatorio largo; mantener `JWT_ALGORITHM=HS256`.
- Restringir `CORS_ORIGINS` al dominio real de Angular en producción.
- Configurar HTTPS en el servidor ASGI y no exponer la base de datos.
- `AUTO_CREATE_TABLES=false` en producción; el DDL lo controla el equipo de base de datos.
- El login devuelve `external_token` para uso del frontend, pero no se persiste en base de datos.

---

## 15. Notas y limitaciones conocidas

- **Timestamps**: los timestamps de base de datos se guardan en UTC naive (`ahora_bd()` equivale a `SYSDATETIME()` sin zona). Las fechas de eventos y las horas de rutinas se interpretan en hora local del usuario sin zona horaria; si se despliega en otra zona, ajustar en el frontend.
- **Cierre de inscripciones**: se compara `datetime.now()` (hora local del servidor) con `Evento.fecha_fin`.
- **Base compartida**: no ejecutar `AUTO_CREATE_TABLES`, seed ni pruebas contra `AZURETAJAMAR`; los tests destruyen datos.
- **Sincronización administrativa**: si el email del alumno no aparece en `/api/Admin/UsuariosActivos`, el login con sincronización activa devuelve `403`; sin sincronización se requieren matrículas ya importadas.
- **Cursos sin matrículas**: el catálogo conserva todos los cursos de `/api/Cursos`, incluso los que no tienen alumnos; para seleccionar curso o etiquetar eventos deben estar activos tanto el curso como la matrícula.
- **Fechas estimadas de curso**: si solo se conoce el año académico, `VinculosCurso.FechasEstimadas=1` marca límites provisionales (1 de enero del año inicial a 31 de diciembre del año final); la sincronización los sustituye al recibir fechas reales.
- **Nombres físicos**: cualquier cambio en el DDL definitivo debe reflejarse en `Tablas`/`Col*` de `app/db/models.py` y en los scripts SQL; el resto del código no contiene SQL con nombres de columnas.
- **Dependencias de desarrollo**: `requirements-dev.txt` incluye `httpx2>=2.18.1` además de `pytest`; si el entorno no resuelve ese paquete, revisar la instalación de dependencias de desarrollo.
- **Documentación complementaria**: el diagrama ER ampliado y detalles adicionales del modelo están en [`docs/modelo_entidad_relacion.md`](docs/modelo_entidad_relacion.md); los procedimientos operativos completos, en [`README.md`](README.md).
