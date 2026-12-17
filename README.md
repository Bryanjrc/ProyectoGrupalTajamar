# Atajar — Angular y FastAPI

Aplicación para gestionar el calendario académico (conferencias y hackathons) y la movilidad
compartida (rutinas, eventos y otros viajes puntuales), con autenticación
delegada en la API externa de Tajamar y base de datos relacional 3FN.

## Instalar en el equipo de un compañero (Windows)

1. Instala [Python 3.14](https://www.python.org/downloads/windows/) con **Add Python to PATH**,
   [Node.js 24 LTS](https://nodejs.org/es/download) (24.15 o posterior) y
   [Microsoft ODBC Driver 18 para SQL Server](https://learn.microsoft.com/es-es/sql/connect/odbc/download-odbc-driver-for-sql-server).
2. [Descarga el ZIP del proyecto](https://github.com/Bryanjrc/ProyectoGrupalTajamar/archive/refs/heads/main.zip)
   y extráelo en una carpeta. También puedes usar `git clone`.
3. Abre **`instalar.bat`**. Introduce el usuario y contraseña de Azure SQL que
   te haya entregado el responsable. Se genera un `.env` privado en tu equipo.
4. Abre **`iniciar.bat`** y entra en **http://127.0.0.1:8000** con tu cuenta de
   Tajamar. Mantén la ventana abierta. Los días siguientes solo repite este paso.

No necesitas instalar SQL Server, SSMS o Tailscale. Si actualizas con `git pull`,
vuelve a ejecutar `instalar.bat` para recompilar la web conservando la configuración.

## Características

- **FastAPI + Pydantic v2 + SQLAlchemy 2.0** con separación por capas
  (API → servicios → repositorio/modelos).
- **Login delegado** en `https://apicharlasalumnostajamartesting2026.azurewebsites.net/api/Auth/Login`
  mediante `httpx.AsyncClient` (timeout 10 s) y emisión de un **JWT propio** con
  el `IDCURSOSUSUARIOS` activo.
- **SQL Server** (`pyodbc`) en desarrollo y producción. SQLite solo se usa en pruebas.
- **Privacidad estricta**:
  - pasajeros de un trayecto ocultos a usuarios externos;
  - integrantes de un grupo de hackathon ocultos cuando el grupo está lleno y
    el solicitante no pertenece a él.
- **Reglas de concurrencia** con `WITH (UPDLOCK, HOLDLOCK)` en SQL Server,
  índice único filtrado `UX_Pasajero_Un_Trayecto_Activo` y transacciones
  serializadas en SQLite (`BEGIN IMMEDIATE`).
- Códigos HTTP estandarizados: `201`, `400`, `401`, `403`, `404`, `409`, `502`.
- Pruebas automáticas de autenticación, privacidad, negocio, concurrencia y
  compilación del bloqueo T-SQL.

## Estructura

```text
proyecto_tajamar/
├── frontend/                    # Angular: acceso, eventos, trayectos y perfil
├── app/
│   ├── main.py                  # FastAPI, CORS, handlers globales, lifespan
│   ├── core/
│   │   ├── config.py            # .env: DB_URL, EXTERNAL_AUTH_URL, JWT_SECRET...
│   │   ├── security.py          # JWT propio y dependencia de sesión
│   │   └── exceptions.py        # Excepciones de negocio (400/401/403/...)
│   ├── db/
│   │   ├── session.py           # Engine + SessionLocal (SQL Server/SQLite)
│   │   ├── models.py            # Tablas/columnas 3FN y constantes de estado
│   │   └── seed.py              # Etiquetas y ubicaciones frecuentes
│   ├── schemas/                 # auth, common, eventos, trayectos
│   ├── services/                # auth, eventos, trayectos, ubicaciones
│   └── api/v1/                  # routers /api/v1
├── sql/
│   ├── 01_schema_sqlserver.sql  # DDL SQL Server (3FN + índices filtrados)
│   └── 02_seed_catalogos.sql    # Catálogos iniciales idempotentes
├── scripts/
│   ├── seed_demo.py             # Usuarios/eventos/trayectos de demostración
│   └── mock_auth_server.py      # Mock local de la API de login de Tajamar
├── tests/                       # pytest
├── requirements.txt
├── requirements-dev.txt
├── .env / .env.example
└── README.md
```

## Frontend Angular

El frontend está en `frontend/` y usa Angular standalone, señales, formularios
por plantilla y Leaflet/OpenStreetMap. No requiere claves comerciales:
Nominatim se usa para búsqueda/reversa de direcciones y OSM para los mapas.

```powershell
cd frontend
npm ci
npm start
```

Angular se sirve en `http://localhost:4200`. La configuración `proxy.conf.json`
redirige `/api` a `http://127.0.0.1:8000`, por lo que no es necesario cambiar
`environment.apiUrl` durante el desarrollo.

En el acceso puedes escribir el usuario sin dominio o el correo completo.
Si escribes solo el usuario se añade `@tajamar365.com`. Si tienes varios cursos,
el portal recupera la selección pendiente al recargar la página.

Build de producción:

```powershell
cd frontend
npm run build
# Resultado: frontend/dist/frontend/browser
```

## Despliegue combinado local (FastAPI + Angular)

FastAPI sirve automáticamente el build de Angular cuando existe
`frontend/dist/frontend/browser/index.html`. No hace falta CORS adicional para
el servicio combinado.

```powershell
# Terminal 1: API y SPA
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2, opcional para demo local
.\.venv\Scripts\python.exe scripts\mock_auth_server.py
```

Abre `http://127.0.0.1:8000/`. `/api/v1/...`, `/docs` y `/openapi.json` siguen
siendo rutas del backend. El fallback Angular conserva rutas como
`/eventos/42` y `/trayectos/7`.

## Compartir Atajar desde casa (Windows)

Un ordenador sirve Angular y FastAPI y conserva SQL Server. Los demás solo
necesitan navegador, Tailscale y su cuenta de Tajamar con matrícula activa.

1. En el ordenador anfitrión configura el proyecto y compila Angular como se
   explica arriba. Todos instalad [Tailscale](https://tailscale.com/download/windows)
   e iniciad sesión con cuentas individuales.
2. En [Access controls](https://console.tailscale.com/admin/acls) limita el
   acceso de invitados a HTTPS. En una red nueva dedicada al proyecto usa esta
   política en lugar de la regla inicial que permite todo. En una red existente
   revisa también los permisos previos: las reglas se suman.

   ```json
   {
     "grants": [
       {"src": ["autogroup:member"], "dst": ["autogroup:self"], "ip": ["*"]},
       {"src": ["autogroup:shared"], "dst": ["*"], "ip": ["tcp:443"]}
     ]
   }
   ```

3. En [Machines](https://console.tailscale.com/admin/machines) busca el ordenador
   anfitrión, pulsa **… → Share** y envía una invitación individual a cada compañero.
4. Abre `compartir.bat` en el anfitrión. Si Tailscale pide habilitar HTTPS,
   sigue el enlace de configuración. Envía al grupo la dirección `https://…ts.net`
   que aparece después. Cada compañero acepta su invitación y abre esa dirección.
5. Deja el equipo encendido, sin suspender, con la consola abierta. Pulsa
   `Ctrl+C` para dejar de servir la web. Para retirar una invitación utiliza
   **Machines → Share → Revoke invite**. No compartas `.env` ni abras SQL Server a Internet.

## Docker

El `Dockerfile` compila el frontend y crea una imagen con FastAPI. Docker no está
incluido en este entorno; cuando esté disponible:

```powershell
docker compose up --build
```

Servicio local: `http://localhost:8000/`.

Usa una URL de SQL Server accesible desde Linux (por ejemplo, con
`host.docker.internal` y autenticación SQL en Docker Desktop). La conexión
integrada de Windows de `.env.example` es para ejecución nativa.

```powershell
$env:DB_URL='mssql+pyodbc:///?odbc_connect=...'
$env:JWT_SECRET=python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:CORS_ORIGINS='http://localhost:8000'
docker compose up --build
```

Para despliegue público se necesita un proveedor concreto (Azure Container Apps,
Render, Railway, VPS, etc.), una URL HTTPS y el servicio externo de autenticación
configurado mediante `EXTERNAL_AUTH_URL`. El archivo no contiene credenciales de
proveedor ni secretos reales.

## Puesta en marcha rápida (SQL Server)

Requiere Python 3.11+ (probado con 3.14) y ODBC Driver 17/18 para el modo SQL
Server.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt

if (!(Test-Path .env)) { Copy-Item .env.example .env }
# Configura DB_URL y guarda este valor en JWT_SECRET dentro de .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
# Aplica el DDL de la sección «Configuración SQL Server» y arranca una sola instancia
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Documentación interactiva: <http://127.0.0.1:8000/docs>
- OpenAPI: <http://127.0.0.1:8000/openapi.json>
- Healthcheck: `GET /api/v1/health`

Comprueba el servidor y la base en el registro de inicio. Tras cambiar `.env`,
detén la instancia anterior con Ctrl+C y vuelve a arrancar. Si cambias de base,
vuelve a iniciar sesión para obtener los IDs de la matrícula correcta.

El login valida las credenciales en Tajamar. Para importar matrículas en el
primer acceso, configura `EXTERNAL_SYNC_ENABLED=true`, `EXTERNAL_SYNC_USERNAME`
y `EXTERNAL_SYNC_PASSWORD` en el entorno del backend con una cuenta administrativa.
Para importar en bloque ejecuta `python scripts/sync_external_users.py` con esas
credenciales. Sin sincronización se necesitan matrículas ya importadas.
La importación conserva el catálogo completo de `/api/Cursos`, incluso cursos
sin matrículas, y usa los roles de `/api/Admin/UsuariosActivos`. Para seleccionar
curso o etiquetar eventos deben estar activos tanto el curso como la matrícula.
Si ya existe `dbo.ALUMNOS`, sigue el procedimiento de migración antes de sincronizar.

### Probar el login sin la API real

La API externa del profesor exige credenciales reales. Para una demo local:

```powershell
# Terminal 1: datos demo
.\.venv\Scripts\python.exe scripts\seed_demo.py

# Terminal 2: mock de la API externa (puerto 9000)
.\.venv\Scripts\python.exe scripts\mock_auth_server.py

# Terminal 3: API apuntando al mock
$env:EXTERNAL_AUTH_URL = "http://127.0.0.1:9000/api/Auth/Login"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Credenciales demo (password `12345`):

| Email | Cursos |
| :--- | :--- |
| `alumno.demo@tajamar365.com` | 1º DAM |
| `conductor.demo@tajamar365.com` | 2º DAM |
| `pasajero.demo@tajamar365.com` | 2º DAM |
| `otro.demo@tajamar365.com` | 1º ASIR |
| `multi.demo@tajamar365.com` | 1º DAM + 2º DAM (prueba selección de curso) |

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/auth/login `
  -H "Content-Type: application/json" `
  -d '{\"userName\":\"alumno.demo@tajamar365.com\",\"password\":\"12345\"}'
```

## Configuración SQL Server

### Modelo entidad-relación

El diagrama completo de tablas, claves y relaciones está disponible en
[**docs/modelo_entidad_relacion.md**](docs/modelo_entidad_relacion.md).

### Trabajar en equipo con Azure SQL

Cada compañero ejecuta la aplicación en su ordenador. Todas las instalaciones
apuntan a la misma base, por lo que los cambios se ven al volver a cargar la
página. No hace falta Tailscale ni mantener encendido el ordenador de otro alumno.

1. El responsable verifica que el firewall permite la conexión. Para la práctica
   podéis usar la cuenta compartida `adminsql` y su contraseña, entregándolas
   únicamente a los miembros del grupo. No las subáis a GitHub.

   La cuenta tiene permisos administrativos, así que cualquiera que la use puede
   modificar o borrar datos de Azure SQL.
   En Windows puedes seguir el instalador del principio en vez de los pasos manuales.
2. Clona el proyecto e instala Python, ODBC Driver 18 y las dependencias de la
   sección «Puesta en marcha rápida». Copia `.env.example` a `.env` y genera
   un `JWT_SECRET` propio. Para la base compartida sustituye estos valores:

   ```dotenv
   DB_URL=mssql+pyodbc://USUARIO:CLAVE@SERVIDOR.database.windows.net:1433/AZURETAJAMAR?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes&TrustServerCertificate=no
   AUTO_CREATE_TABLES=false
   SEED_CATALOGOS=false
   EXTERNAL_SYNC_ENABLED=false
   ```

   Codifica los caracteres especiales del usuario y la clave para URL.
   No compartas `.env`, claves de administrador ni claves JWT. La cuenta de
   ejecución usa las matrículas existentes. Para sincronizar el catálogo, el
   responsable ejecuta `scripts/sync_external_users.py` por separado con una
   conexión con permisos de mantenimiento y las credenciales de sincronización.
3. Compila Angular con `npm ci` y `npm run build` en `frontend`. Desde la raíz
   ejecuta `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.
   Abre http://127.0.0.1:8000 e inicia sesión con tu cuenta de Tajamar.

En una base compartida **no ejecutes** los scripts de creación, copia, datos
demo o pruebas. Al reanudarse Azure SQL el primer acceso puede tardar un minuto.
Cierra las sesiones de SSMS cuando no las uses para facilitar la pausa automática.

#### Solo para la primera copia en una base sin Atajar

Con la aplicación detenida, `DB_URL` apunta al origen local y `AZURE_DB_URL`
se define temporalmente en el entorno con la conexión de destino y permisos DDL.
`python -m scripts.copiar_azure --base AZURETAJAMAR` ensaya la copia y la revierte.
Añade `--aplicar` para confirmarla tras comparar las filas. El script rechaza
destinos con objetos de Atajar existentes. La copia no sincroniza cambios
posteriores. El rol de ejecución y sus usuarios se administran por separado.

### Migrar desde el esquema anterior de Atajar

Detén la API, verifica que `DB_URL` apunta a la base indicada y crea una copia
completa con `BACKUP DATABASE ... WITH COPY_ONLY, CHECKSUM`. Comprueba la copia con
`RESTORE VERIFYONLY` y ensaya primero en una restauración independiente.

```powershell
python -m scripts.migrar_3fn --base TajamarCampusFlow
python -m scripts.migrar_3fn --base TajamarCampusFlow --aplicar
```

El primer comando revierte los cambios. El segundo confirma la transacción
tras comprobar las matrículas y los cupos. Ejecutan `00_migrar_3fn.sql` y el DDL
en la misma conexión. No ejecutes el archivo `00` por separado. Tras confirmar,
arranca la API con `SEED_CATALOGOS=true`. Para regresar al esquema previo tras
confirmar, restaura la copia y la versión anterior del backend.

Las 13 tablas de `dbo` usan la matrícula `CURSOSUSUARIOSTAJAMAR.IDCURSOSUSUARIOS`.
Los campos JSON y JWT `id_cursos_tajamar` conservan su nombre y valor. Se eliminan
solo matrículas inactivas duplicadas sin referencias. El rol pasa al usuario.
`PASSWORD` contiene un hash aleatorio sin uso local; las credenciales se validan
en Tajamar. Los estados de evento son `PROGRAMADO`, `EN_CURSO`, `FINALIZADO` y
`CANCELADO`. Las vistas `VW_TRAYECTOS_ESTADO` y `VW_GRUPOS_HACKATHON` calculan
la ocupación a partir de las participaciones actuales.

Dos tablas auxiliares fuera de `dbo` mantienen características de Atajar:
`campusflow.Bajas` conserva las matrículas desactivadas con historial, y
`campusflow.VinculosCurso` vincula códigos externos sin cambiar la
estructura del centro. Si solo se conoce el año académico, `FechasEstimadas=1`
identifica los límites provisionales del año inicial y final. La sincronización
con `/api/Cursos` los sustituye al recibir ambas fechas. Las fechas de alta y
creación retiradas, los colores y las marcas anteriores solo quedan en la copia.

Para actualizar una base anterior a las rutinas sin fecha, ejecuta una sola vez
[`sql/03_rutinas_y_etiquetas.sql`](sql/03_rutinas_y_etiquetas.sql) antes de arrancar la nueva versión.
Conserva las horas habituales y mueve los eventos de DAM y General a FullStack.
Después de esa migración, ejecuta `sql/02_seed_catalogos.sql` para añadir de nuevo
la etiqueta General para eventos de todos los cursos sin modificar eventos anteriores.
La base compartida `AZURETAJAMAR` ya está actualizada.

### Instalación nueva

1. Crea la base de datos `TajamarCampusFlow`.
2. Ejecuta `sql/01_schema_sqlserver.sql` y `sql/02_seed_catalogos.sql` (usa
   `-f 65001` para que `sqlcmd` lea el UTF-8 y conserve acentos y `º`):

```powershell
sqlcmd -S ".\SQLEXPRESS" -E -C -b -f 65001 -d TajamarCampusFlow -i sql\01_schema_sqlserver.sql
sqlcmd -S ".\SQLEXPRESS" -E -C -b -f 65001 -d TajamarCampusFlow -i sql\02_seed_catalogos.sql
```

3. Ajusta `.env`:

```dotenv
DB_URL=mssql+pyodbc://usuario:password@localhost/TajamarCampusFlow?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes&Encrypt=no
AUTO_CREATE_TABLES=false
SEED_CATALOGOS=true
```

Comprueba que el driver está instalado:

```powershell
Get-OdbcDriver -Platform '64-bit' | Where-Object Name -like '*SQL Server*'
```

Si utilizas una instancia con nombre (p. ej. `SQLEXPRESS`) y autenticación de
Windows, la forma más fiable es la cadena ODBC codificada:

```dotenv
DB_URL=mssql+pyodbc:///?odbc_connect=DRIVER%3D%7BODBC+Driver+18+for+SQL+Server%7D%3BSERVER%3Dlocalhost%5CSQLEXPRESS%3BDATABASE%3DTajamarCampusFlow%3BTrusted_Connection%3Dyes%3BTrustServerCertificate%3Dyes%3BEncrypt%3Dno
```

> En producción, `AUTO_CREATE_TABLES=false` y el DDL lo controla el equipo de
> base de datos. `app/db/models.py` centraliza **todos** los nombres físicos de
> tablas/columnas (`Tablas`, `ColAlumnos`, `ColEventos`, ...) para adaptarlos al
> DDL definitivo validado por Paco en un único sitio.

## Variables de entorno

| Variable | Por defecto | Descripción |
| :--- | :--- | :--- |
| `DB_URL` | obligatoria | URL SQLAlchemy. SQL Server: `mssql+pyodbc://...` |
| `AUTO_CREATE_TABLES` | `false` | Crea tablas al arrancar si se activa |
| `SEED_CATALOGOS` | `true` | Inserta etiquetas y ubicaciones frecuentes |
| `EXTERNAL_AUTH_URL` | API Tajamar | Endpoint de login externo |
| `EXTERNAL_AUTH_TIMEOUT` | `10` | Timeout de `httpx` en segundos |
| `JWT_SECRET` | obligatorio | Secreto aleatorio de al menos 32 caracteres |
| `JWT_EXPIRE_MINUTES` | `480` | Duración del JWT propio |
| `CORS_ORIGINS` | `http://localhost:4200,...` | Orígenes Angular permitidos |

## API `/api/v1`

### Autenticación

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `POST` | `/auth/login` | Login delegado + emisión de JWT con curso activo |
| `POST` | `/auth/seleccionar-curso` | Cambia el curso activo (valida pertenencia al alumno) |
| `GET` | `/auth/me` | Perfil, curso, trayecto activo y grupos de hackathon |

Flujo del login:

1. Angular envía `{ "userName": "...", "password": "..." }`.
2. FastAPI reenvía las credenciales a la API externa de Tajamar.
3. Si el login es correcto, se busca `USUARIOSTAJAMAR.EMAIL` + `ESTADO = 1`
   y sus matrículas en cursos activos de `CURSOSTAJAMAR`. El rol se obtiene
   mediante `USUARIOSTAJAMAR.IDROLE` → `ROLESCHARLASTAJAMAR.IDROLE`.
4. Se emite el JWT de Atajar con `sub`, `id_alumno`,
   `id_cursos_tajamar`, `id_curso`, `codigo_curso`, `rol`, `id_rol_externo`,
   `exp` e `iat`.
5. Si hay varios cursos, `requiere_seleccion_curso = true` y el primer curso
   queda activo por defecto.

Ningún endpoint de creación/participación acepta `IDCURSOSUSUARIOS` en el body:
siempre se toma del JWT validado.

### Calendario

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/eventos` | Lista activa; filtros `q`, `tipo_evento`, `id_etiqueta`, `fecha_desde`, `fecha_hasta`, `mes=YYYY-MM` |
| `GET` | `/eventos/etiquetas` | FullStack, IA & Big Data, Multi Cloud, Ciberseguridad y General (todos los cursos) |
| `POST` | `/eventos` | Crea `CONFERENCIA` o `HACKATHON` (201) |
| `GET` | `/eventos/{id_evento}` | Detalle con reglas de privacidad |
| `PUT` | `/eventos/{id_evento}` | El creador, desde el curso de publicación, puede editar un evento activo. Mismos campos que al crear; el tipo se conserva. |
| `DELETE` | `/eventos/{id_evento}` | El creador retira el evento del calendario (204). Se conserva el historial. Si hay trayectos activos, devuelve 409. |
| `POST` | `/eventos/{id_evento}/inscribirse` | Inscripción directa a conferencia (201) |
| `DELETE` | `/eventos/{id_evento}/inscribirse` | Cancela asistencia (204) |
| `POST` | `/eventos/{id_evento}/grupos` | Crea grupo de hackathon, máximo 4 (201) |
| `POST` | `/eventos/grupos/{id_grupo}/unirse` | Unión a grupo abierto (201) |
| `POST` | `/eventos/grupos/{id_grupo}/salir` | Abandona el grupo |

Privacidad de hackathons:

- `miembros_activos < 4` → integrantes visibles para todos.
- `miembros_activos == 4` y solicitante **no** es miembro → `miembros = []`,
  `grupo_completo = true`.
- Grupo lleno y solicitante **sí** es miembro → se muestran los 4 integrantes.

### Trayectos compartidos

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/trayectos` | Tablón público con plazas libres (sin pasajeros) |
| `GET` | `/trayectos/mis-trayectos` | Conductor o pasajero `UNIDO`, con pasajeros |
| `GET` | `/trayectos/{id_trayecto}` | Detalle público o de miembro según pertenencia |
| `POST` | `/trayectos` | Publica trayecto `RECURRENTE`, `EVENTO` u `OTROS` (201) |
| `POST` | `/trayectos/{id_trayecto}/unirse` | Unión directa como pasajero (201) |
| `POST` | `/trayectos/{id_trayecto}/salir` | Abandona y libera plaza |
| `PATCH` | `/trayectos/{id_trayecto}/cancelar` | Solo conductor; cascada a pasajeros |

Filtros del tablón: `origen`, `destino`, `q`, `fecha`, `fecha_desde`,
`fecha_hasta`, `tipo_trayecto`, `id_evento`, `divide_gastos`. Se aceptan también
las variantes camelCase de los filtros (`tipoTrayecto`, `idEvento`, ...).

Reglas:

- Listado público: `EstadoAdministrativo = 'ACTIVO'` y
  `PlazasTotales - COUNT(UNIDO) > 0`.
- Un pasajero puede combinar una rutina con viajes puntuales. No puede duplicar
  su plaza en un mismo trayecto ni apuntarse a dos rutinas a la vez (`409`).
- No se puede unir el propio conductor (`400`).
- Sin plazas (`409`).
- Cancelación del conductor: trayecto `CANCELADO` y todos los pasajeros `UNIDO`
  pasan a `SALIO`, quedando libres para otros trayectos.
- `RECURRENTE` usa horas sin fecha (`08:30`); `dias_recurrencia` es opcional
  (1=lunes … 7=domingo). Una vuelta anterior a la salida corresponde al día siguiente.
- `EVENTO` exige `id_evento`; `OTROS` no admite evento. Ambos usan fecha y hora.
  Los eventos y viajes puntuales se pueden crear desde hoy. `IDA_Y_VUELTA`
  exige `fecha_hora_regreso`.

### Ubicaciones

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/ubicaciones/frecuentes` | Sede Tajamar (Calle Pío Felipe, 12) y puntos habituales |

Las ubicaciones enviadas en los trayectos se reutilizan por `place_id_externo`
o por coordenadas (tolerancia de 1e-6), evitando duplicados en `UBICACIONES`.

## Concurrencia

- **SQL Server**: las comprobaciones de plazas y de miembros se ejecutan en una
  transacción que bloquea la fila del trayecto/evento con
  `WITH (UPDLOCK, HOLDLOCK)`. Los índices únicos filtrados cubren las carreras
  que implican al mismo alumno en dos transacciones distintas.
- **SQLite (pruebas)**: las operaciones de cupo abren `BEGIN IMMEDIATE`, con
  `busy_timeout=30000`, serializando las escrituras.
- Cualquier `IntegrityError` de índices únicos se traduce a `409 Conflict`.

## Pruebas

Desde la raíz, con el entorno virtual creado:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
npm --prefix frontend ci
npm --prefix frontend test -- --watch=false
npm --prefix frontend run build
```

Por defecto la suite usa un SQLite temporal. Para ejecutarla contra un **SQL
Server real**, define `TEST_DB_URL` apuntando a la base **desechable** `TajamarCampusFlowTest` (cada
test hace `drop_all`/`create_all` sobre ella):

```powershell
$env:TEST_DB_URL = "mssql+pyodbc:///?odbc_connect=DRIVER%3D%7BODBC+Driver+18+for+SQL+Server%7D%3BSERVER%3Dlocalhost%5CSQLEXPRESS%3BDATABASE%3DTajamarCampusFlowTest%3BTrusted_Connection%3Dyes%3BTrustServerCertificate%3Dyes%3BEncrypt%3Dno"
.\.venv\Scripts\python.exe -m pytest -q
```

Las pruebas de la API cubren:

- login correcto, multi-curso, selección de curso, usuario sin alta/sin curso;
- credenciales inválidas (`401`), API externa caída/timeout (`502`);
- JWT ausente, inválido, caducado o de otro tipo;
- filtros de calendario y validaciones;
- inscripción a conferencias e idempotencia/conflicto;
- privacidad y cupo de grupos de hackathon;
- privacidad de pasajeros, plazas, `mis-trayectos` y cancelación en cascada;
- carreras concurrentes por la última plaza y por los huecos de un grupo;
- compilación del hint `WITH (UPDLOCK, HOLDLOCK)` para SQL Server.

## Notas de despliegue

- Cambia `JWT_SECRET` por un valor aleatorio largo y mantén `JWT_ALGORITHM=HS256`.
- Restringe `CORS_ORIGINS` al dominio real de Angular.
- Configura HTTPS en el servidor ASGI y no expongas la base de datos.
- El token externo de Tajamar se devuelve en el login (`external_token`) para que
  Angular pueda consumir la API del profesor; no se persiste en la base de datos.
- Los timestamps se guardan en UTC naive (`datetime.utcnow` equivalente a
  `SYSDATETIME` sin zona). Ajusta la zona horaria en el frontend si es necesario.
