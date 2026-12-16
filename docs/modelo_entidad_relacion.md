# Modelo entidad-relación de CampusFlow

Base de datos: `AZURETAJAMAR`
Esquema definido en [`sql/01_schema_sqlserver.sql`](../sql/01_schema_sqlserver.sql).

## Diagrama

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

    ROLESCHARLASTAJAMAR {
        int IDROLE PK
        nvarchar ROLE
    }
    USUARIOSTAJAMAR {
        int IDUSUARIO PK
        nvarchar NOMBRE
        nvarchar APELLIDOS
        nvarchar EMAIL UK
        bit ESTADO
        nvarchar PASSWORD
        int IDROLE FK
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
    ETIQUETAS_GRUPO {
        int IdEtiqueta PK
        nvarchar NombreEtiqueta UK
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
    EVENTOS {
        int IdEvento PK
        nvarchar Titulo
        nvarchar TipoEvento
        int IdEtiqueta FK
        datetime2 FechaInicio
        datetime2 FechaFin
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
        nvarchar EstadoAdministrativo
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
    }
```

## Relaciones principales

| Relación | Cardinalidad | Descripción |
|---|---:|---|
| `USUARIOSTAJAMAR` – `CURSOSTAJAMAR` | N:M | Se implementa mediante `CURSOSUSUARIOSTAJAMAR`, que representa la matrícula. |
| `CURSOSTAJAMAR` – `VinculosCurso` | 1:0..1 | Guarda el código y la configuración específica de CampusFlow. |
| `CURSOSUSUARIOSTAJAMAR` – `EVENTOS` | 1:N | Un alumno matriculado puede crear eventos. |
| `EVENTOS` – `ASISTENTES_CONFERENCIA` | 1:N | Registra las inscripciones a una conferencia. |
| `EVENTOS` – `GRUPOS_HACKATHON` | 1:N | Un hackathon puede tener varios grupos. |
| `GRUPOS_HACKATHON` – `MIEMBROS_GRUPO_HACKATHON` | 1:N | Registra los participantes de cada grupo. |
| `CURSOSUSUARIOSTAJAMAR` – `TRAYECTOS` | 1:N | Un usuario matriculado puede publicar trayectos como conductor. |
| `TRAYECTOS` – `PASAJEROS_TRAYECTO` | 1:N | Registra los pasajeros de cada trayecto. |
| `UBICACIONES` – `TRAYECTOS` | 1:N | Cada trayecto tiene una ubicación de origen y otra de destino. |
| `TRAYECTOS` – `TRAYECTOS_DIAS_RECURRENCIA` | 1:N | Define los días de un trayecto recurrente. |

## Reglas importantes

- Los trayectos `RECURRENTE` guardan solo `HoraSalida` y, si procede, `HoraRegreso`.
  Los de tipo `EVENTO` y `OTROS` usan fecha y hora. Solo `EVENTO` lleva `IdEvento`.
- Un pasajero puede combinar su rutina con viajes puntuales. El índice único
  filtrado evita que la misma matrícula ocupe dos plazas en un trayecto.

- `CURSOSUSUARIOSTAJAMAR` es la entidad central: las acciones se vinculan al
  usuario dentro de un curso concreto.
- `ASISTENTES_CONFERENCIA` impide inscripciones duplicadas mediante una
  restricción `UNIQUE`.
- Los triggers controlan que un grupo no supere cuatro miembros y que un
  trayecto no supere sus plazas disponibles.
- `VW_TRAYECTOS_ESTADO` calcula plazas ocupadas y disponibles.
- `VW_GRUPOS_HACKATHON` calcula los miembros activos y si el grupo está completo.
- `campusflow.VinculosCurso` y `campusflow.Bajas` separan los metadatos de
  CampusFlow de las tablas académicas principales de Tajamar.
