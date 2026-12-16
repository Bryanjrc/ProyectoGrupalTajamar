/* ============================================================================
   Tajamar CampusFlow - Esquema SQL Server 3FN
   Ejecutar sobre una base de datos vacía (TajamarCampusFlow).
   Los nombres coinciden con app/db/models.py (punto único de ajuste).
   ============================================================================ */

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET XACT_ABORT ON;

IF OBJECT_ID('dbo.ALUMNOS','U') IS NOT NULL
    THROW 51000, 'Ejecuta primero scripts/migrar_3fn.py', 1;
IF SCHEMA_ID('campusflow') IS NULL EXEC('CREATE SCHEMA campusflow');
GO
IF OBJECT_ID('dbo.ROLESCHARLASTAJAMAR','U') IS NULL
CREATE TABLE dbo.ROLESCHARLASTAJAMAR (
    IDROLE int IDENTITY PRIMARY KEY,
    [ROLE] nvarchar(50) NOT NULL UNIQUE
);
IF OBJECT_ID('dbo.USUARIOSTAJAMAR','U') IS NULL
CREATE TABLE dbo.USUARIOSTAJAMAR (
    IDUSUARIO int IDENTITY PRIMARY KEY,
    NOMBRE nvarchar(100) NOT NULL,
    APELLIDOS nvarchar(150) NOT NULL,
    EMAIL nvarchar(150) NOT NULL UNIQUE,
    ESTADO bit NOT NULL DEFAULT 1,
    IMAGEN nvarchar(500) NULL,
    [PASSWORD] nvarchar(255) NOT NULL,
    IDROLE int NOT NULL REFERENCES dbo.ROLESCHARLASTAJAMAR(IDROLE)
);
IF OBJECT_ID('dbo.CURSOSTAJAMAR','U') IS NULL
CREATE TABLE dbo.CURSOSTAJAMAR (
    IDCURSO int IDENTITY PRIMARY KEY,
    NOMBRE nvarchar(150) NOT NULL,
    FECHAINICIO datetime2 NOT NULL,
    FECHAFIN datetime2 NOT NULL,
    ACTIVO bit NOT NULL DEFAULT 1
);
IF OBJECT_ID('dbo.CURSOSUSUARIOSTAJAMAR','U') IS NULL
BEGIN
    CREATE TABLE dbo.CURSOSUSUARIOSTAJAMAR (
        IDCURSOSUSUARIOS int IDENTITY PRIMARY KEY,
        IDCURSO int NOT NULL REFERENCES dbo.CURSOSTAJAMAR(IDCURSO),
        IDUSUARIO int NOT NULL REFERENCES dbo.USUARIOSTAJAMAR(IDUSUARIO),
        CONSTRAINT UQ_Matricula UNIQUE(IDCURSO,IDUSUARIO)
    );
    CREATE INDEX IX_Matricula_Usuario ON dbo.CURSOSUSUARIOSTAJAMAR(IDUSUARIO);
END;
IF OBJECT_ID('dbo.ETIQUETAS_GRUPO','U') IS NULL
CREATE TABLE dbo.ETIQUETAS_GRUPO (
    IdEtiqueta int IDENTITY PRIMARY KEY,
    NombreEtiqueta nvarchar(100) NOT NULL UNIQUE
);
-- Metadatos de integración separados del modelo académico de Tajamar.
IF OBJECT_ID('campusflow.VinculosCurso','U') IS NULL
BEGIN
    CREATE TABLE campusflow.VinculosCurso (
        IDCURSO int PRIMARY KEY REFERENCES dbo.CURSOSTAJAMAR(IDCURSO),
        CodigoCurso nvarchar(20) NOT NULL UNIQUE,
        FechasEstimadas bit NOT NULL,
        IdEtiqueta int NULL REFERENCES dbo.ETIQUETAS_GRUPO(IdEtiqueta)
    );
    CREATE UNIQUE INDEX UX_Curso_Etiqueta ON campusflow.VinculosCurso(IdEtiqueta) WHERE IdEtiqueta IS NOT NULL;
END;
IF OBJECT_ID('campusflow.Bajas','U') IS NULL
CREATE TABLE campusflow.Bajas (
    IDCURSOSUSUARIOS int PRIMARY KEY REFERENCES dbo.CURSOSUSUARIOSTAJAMAR(IDCURSOSUSUARIOS)
);

/* -------------------------------- Eventos -------------------------------- */
IF OBJECT_ID(N'dbo.EVENTOS', N'U') IS NULL
CREATE TABLE dbo.EVENTOS (
    IdEvento                    INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_EVENTOS PRIMARY KEY,
    Titulo                      NVARCHAR(150) NOT NULL,
    Descripcion                 NVARCHAR(MAX) NULL,
    TipoEvento                  NVARCHAR(20) NOT NULL,
    IdEtiqueta                  INT NOT NULL,
    FechaInicio                 DATETIME2 NOT NULL,
    FechaFin                    DATETIME2 NOT NULL,
    Ubicacion                   NVARCHAR(150) NULL,
    Estado                      NVARCHAR(20) NOT NULL CONSTRAINT DF_Eventos_Estado DEFAULT ('PROGRAMADO'),
    CreadoPorIdCursosUsuarios     INT NOT NULL,
    CONSTRAINT FK_Eventos_Etiqueta FOREIGN KEY (IdEtiqueta) REFERENCES dbo.ETIQUETAS_GRUPO (IdEtiqueta),
    CONSTRAINT FK_Eventos_Creador FOREIGN KEY (CreadoPorIdCursosUsuarios) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IDCURSOSUSUARIOS),
    CONSTRAINT CK_Eventos_Tipo CHECK (TipoEvento IN ('CONFERENCIA', 'HACKATHON')),
    CONSTRAINT CK_Eventos_Estado CHECK (Estado IN ('PROGRAMADO','EN_CURSO','FINALIZADO','CANCELADO')),
    CONSTRAINT CK_Eventos_Fechas CHECK (FechaFin > FechaInicio)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Eventos_FechaInicio')
    CREATE INDEX IX_Eventos_FechaInicio ON dbo.EVENTOS (FechaInicio);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Eventos_Tipo')
    CREATE INDEX IX_Eventos_Tipo ON dbo.EVENTOS (TipoEvento);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Eventos_Etiqueta')
    CREATE INDEX IX_Eventos_Etiqueta ON dbo.EVENTOS (IdEtiqueta);

IF OBJECT_ID(N'dbo.ASISTENTES_CONFERENCIA', N'U') IS NULL
CREATE TABLE dbo.ASISTENTES_CONFERENCIA (
    IdAsistencia  INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_ASISTENTES_CONFERENCIA PRIMARY KEY,
    IdEvento                INT NOT NULL,
    IDCURSOSUSUARIOS          INT NOT NULL,
    FechaInscripcion        DATETIME2 NOT NULL CONSTRAINT DF_Asistentes_Fecha DEFAULT (SYSDATETIME()),
    CONSTRAINT FK_Asistentes_Evento FOREIGN KEY (IdEvento) REFERENCES dbo.EVENTOS (IdEvento),
    CONSTRAINT FK_Asistentes_CursoTajamar FOREIGN KEY (IDCURSOSUSUARIOS) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IDCURSOSUSUARIOS),
    CONSTRAINT UX_Asistente_Conferencia UNIQUE (IdEvento, IDCURSOSUSUARIOS)
);

IF OBJECT_ID(N'dbo.GRUPOS_HACKATHON', N'U') IS NULL
CREATE TABLE dbo.GRUPOS_HACKATHON (
    IdGrupo                 INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_GRUPOS_HACKATHON PRIMARY KEY,
    IdEvento                INT NOT NULL,
    NombreGrupo             NVARCHAR(100) NOT NULL,
    CreadorIdCursosUsuarios   INT NOT NULL,
    MaxMiembros             INT NOT NULL CONSTRAINT DF_Grupos_MaxMiembros DEFAULT (4),
    CONSTRAINT FK_Grupos_Evento FOREIGN KEY (IdEvento) REFERENCES dbo.EVENTOS (IdEvento),
    CONSTRAINT FK_Grupos_Creador FOREIGN KEY (CreadorIdCursosUsuarios) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IDCURSOSUSUARIOS),
    CONSTRAINT CK_Grupos_MaxMiembros CHECK (MaxMiembros = 4)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_GruposHackathon_Evento')
    CREATE INDEX IX_GruposHackathon_Evento ON dbo.GRUPOS_HACKATHON (IdEvento);

IF OBJECT_ID(N'dbo.MIEMBROS_GRUPO_HACKATHON', N'U') IS NULL
CREATE TABLE dbo.MIEMBROS_GRUPO_HACKATHON (
    IdMiembroGrupo  INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_MIEMBROS_GRUPO_HACKATHON PRIMARY KEY,
    IdGrupo         INT NOT NULL,
    IDCURSOSUSUARIOS  INT NOT NULL,
    EstadoMiembro   NVARCHAR(20) NOT NULL CONSTRAINT DF_Miembros_Estado DEFAULT ('ACTIVO'),
    FechaUnion      DATETIME2 NOT NULL CONSTRAINT DF_Miembros_FechaUnion DEFAULT (SYSDATETIME()),
    FechaSalida     DATETIME2 NULL,
    CONSTRAINT FK_Miembros_Grupo FOREIGN KEY (IdGrupo) REFERENCES dbo.GRUPOS_HACKATHON (IdGrupo),
    CONSTRAINT FK_Miembros_CursoTajamar FOREIGN KEY (IDCURSOSUSUARIOS) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IDCURSOSUSUARIOS),
    CONSTRAINT CK_Miembros_Estado CHECK (EstadoMiembro IN ('ACTIVO', 'SALIO'))
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_Miembro_Grupo_Activo')
    CREATE UNIQUE INDEX UX_Miembro_Grupo_Activo
        ON dbo.MIEMBROS_GRUPO_HACKATHON (IdGrupo, IDCURSOSUSUARIOS)
        WHERE EstadoMiembro = 'ACTIVO';
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_MiembrosGrupo_Curso')
    CREATE INDEX IX_MiembrosGrupo_Curso ON dbo.MIEMBROS_GRUPO_HACKATHON (IDCURSOSUSUARIOS);

/* ------------------------------- Ubicaciones ----------------------------- */
IF OBJECT_ID(N'dbo.UBICACIONES', N'U') IS NULL
CREATE TABLE dbo.UBICACIONES (
    IdUbicacion     INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_UBICACIONES PRIMARY KEY,
    DireccionTexto  NVARCHAR(200) NOT NULL,
    Latitud         DECIMAL(9,6) NOT NULL,
    Longitud        DECIMAL(9,6) NOT NULL,
    PlaceIdGoogle  NVARCHAR(100) NULL,
    CONSTRAINT CK_Ubicaciones_Latitud CHECK (Latitud BETWEEN -90 AND 90),
    CONSTRAINT CK_Ubicaciones_Longitud CHECK (Longitud BETWEEN -180 AND 180)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Ubicaciones_Coordenadas')
    CREATE INDEX IX_Ubicaciones_Coordenadas ON dbo.UBICACIONES (Latitud, Longitud);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Ubicaciones_PlaceId')
    CREATE INDEX IX_Ubicaciones_PlaceId ON dbo.UBICACIONES (PlaceIdGoogle);

/* -------------------------------- Trayectos ------------------------------ */
IF OBJECT_ID(N'dbo.TRAYECTOS', N'U') IS NULL
CREATE TABLE dbo.TRAYECTOS (
    IdTrayecto                  INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_TRAYECTOS PRIMARY KEY,
    ConductorIdCursosUsuarios     INT NOT NULL,
    TipoTrayecto                NVARCHAR(20) NOT NULL,
    IdEvento                    INT NULL,
    Modalidad                   NVARCHAR(20) NOT NULL,
    IdUbicacionOrigen           INT NOT NULL,
    IdUbicacionDestino          INT NOT NULL,
    FechaHoraSalida             DATETIME2 NULL,
    FechaHoraRegreso            DATETIME2 NULL,
    HoraSalida                  TIME NULL,
    HoraRegreso                 TIME NULL,
    PlazasTotales               INT NOT NULL,
    DivideGastos                BIT NOT NULL CONSTRAINT DF_Trayectos_DivideGastos DEFAULT (0),
    DescripcionReglas           NVARCHAR(MAX) NULL,
    EstadoAdministrativo        NVARCHAR(20) NOT NULL CONSTRAINT DF_Trayectos_Estado DEFAULT ('ACTIVO'),
    FechaCreacion               DATETIME2 NOT NULL CONSTRAINT DF_Trayectos_FechaCreacion DEFAULT (SYSDATETIME()),
    CONSTRAINT FK_Trayectos_Conductor FOREIGN KEY (ConductorIdCursosUsuarios) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IDCURSOSUSUARIOS),
    CONSTRAINT FK_Trayectos_Evento FOREIGN KEY (IdEvento) REFERENCES dbo.EVENTOS (IdEvento),
    CONSTRAINT FK_Trayectos_Origen FOREIGN KEY (IdUbicacionOrigen) REFERENCES dbo.UBICACIONES (IdUbicacion),
    CONSTRAINT FK_Trayectos_Destino FOREIGN KEY (IdUbicacionDestino) REFERENCES dbo.UBICACIONES (IdUbicacion),
    CONSTRAINT CK_Trayectos_Tipo CHECK (TipoTrayecto IN ('RECURRENTE', 'EVENTO', 'OTROS')),
    CONSTRAINT CK_Trayectos_Modalidad CHECK (Modalidad IN ('SOLO_IDA', 'SOLO_VUELTA', 'IDA_Y_VUELTA')),
    CONSTRAINT CK_Trayectos_Estado CHECK (EstadoAdministrativo IN ('ACTIVO', 'CANCELADO', 'FINALIZADO')),
    CONSTRAINT CK_Trayectos_Plazas CHECK (PlazasTotales > 0),
    CONSTRAINT CK_Trayectos_Evento CHECK ((TipoTrayecto='EVENTO' AND IdEvento IS NOT NULL) OR (TipoTrayecto<>'EVENTO' AND IdEvento IS NULL)),
    CONSTRAINT CK_Trayectos_Regreso CHECK (Modalidad <> 'IDA_Y_VUELTA' OR FechaHoraRegreso IS NOT NULL OR HoraRegreso IS NOT NULL),
    CONSTRAINT CK_Trayectos_Fechas CHECK (
        (TipoTrayecto='RECURRENTE' AND HoraSalida IS NOT NULL AND FechaHoraSalida IS NULL
         AND FechaHoraRegreso IS NULL AND (HoraRegreso IS NULL OR HoraRegreso <> HoraSalida))
        OR (TipoTrayecto<>'RECURRENTE' AND HoraSalida IS NULL AND HoraRegreso IS NULL
            AND FechaHoraSalida IS NOT NULL AND (FechaHoraRegreso IS NULL OR FechaHoraRegreso > FechaHoraSalida)))
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Trayectos_Estado')
    CREATE INDEX IX_Trayectos_Estado ON dbo.TRAYECTOS (EstadoAdministrativo);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Trayectos_FechaSalida')
    CREATE INDEX IX_Trayectos_FechaSalida ON dbo.TRAYECTOS (FechaHoraSalida);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Trayectos_Conductor')
    CREATE INDEX IX_Trayectos_Conductor ON dbo.TRAYECTOS (ConductorIdCursosUsuarios);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Trayectos_Evento')
    CREATE INDEX IX_Trayectos_Evento ON dbo.TRAYECTOS (IdEvento);

IF OBJECT_ID(N'dbo.TRAYECTOS_DIAS_RECURRENCIA', N'U') IS NULL
CREATE TABLE dbo.TRAYECTOS_DIAS_RECURRENCIA (
    IdTrayecto  INT NOT NULL,
    DiaSemana   TINYINT NOT NULL,
    CONSTRAINT PK_TRAYECTOS_DIAS_RECURRENCIA PRIMARY KEY (IdTrayecto, DiaSemana),
    CONSTRAINT FK_Dias_Trayecto FOREIGN KEY (IdTrayecto) REFERENCES dbo.TRAYECTOS (IdTrayecto) ON DELETE CASCADE,
    CONSTRAINT CK_Dias_Semana CHECK (DiaSemana BETWEEN 1 AND 7)
);

IF OBJECT_ID(N'dbo.PASAJEROS_TRAYECTO', N'U') IS NULL
CREATE TABLE dbo.PASAJEROS_TRAYECTO (
    IdPasajeroTrayecto          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_PASAJEROS_TRAYECTO PRIMARY KEY,
    IdTrayecto                  INT NOT NULL,
    PasajeroIdCursosUsuarios      INT NOT NULL,
    EstadoParticipacion         NVARCHAR(20) NOT NULL CONSTRAINT DF_Pasajeros_Estado DEFAULT ('UNIDO'),
    FechaUnion                  DATETIME2 NOT NULL CONSTRAINT DF_Pasajeros_FechaUnion DEFAULT (SYSDATETIME()),
    FechaSalida                 DATETIME2 NULL,
    CONSTRAINT FK_Pasajeros_Trayecto FOREIGN KEY (IdTrayecto) REFERENCES dbo.TRAYECTOS (IdTrayecto) ON DELETE CASCADE,
    CONSTRAINT FK_Pasajeros_CursoTajamar FOREIGN KEY (PasajeroIdCursosUsuarios) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IDCURSOSUSUARIOS),
    CONSTRAINT CK_Pasajeros_Estado CHECK (EstadoParticipacion IN ('UNIDO', 'SALIO'))
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_Pasajero_Trayecto_Unido')
    CREATE UNIQUE INDEX UX_Pasajero_Trayecto_Unido
        ON dbo.PASAJEROS_TRAYECTO (PasajeroIdCursosUsuarios, IdTrayecto)
        WHERE EstadoParticipacion = 'UNIDO';
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_PasajerosTrayecto_Trayecto')
    CREATE INDEX IX_PasajerosTrayecto_Trayecto ON dbo.PASAJEROS_TRAYECTO (IdTrayecto);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_PasajerosTrayecto_Trayecto_Estado')
    CREATE INDEX IX_PasajerosTrayecto_Trayecto_Estado ON dbo.PASAJEROS_TRAYECTO (IdTrayecto, EstadoParticipacion);
GO
CREATE OR ALTER VIEW dbo.VW_TRAYECTOS_ESTADO AS
SELECT t.*, p.PlazasOcupadas, t.PlazasTotales-p.PlazasOcupadas AS PlazasDisponibles,
    CASE WHEN p.PlazasOcupadas>=t.PlazasTotales THEN 'COMPLETO' ELSE 'DISPONIBLE' END AS EstadoOcupacion
FROM dbo.TRAYECTOS t CROSS APPLY (
    SELECT COUNT(*) AS PlazasOcupadas FROM dbo.PASAJEROS_TRAYECTO p
    WHERE p.IdTrayecto=t.IdTrayecto AND p.EstadoParticipacion='UNIDO'
) p;
GO
CREATE OR ALTER VIEW dbo.VW_GRUPOS_HACKATHON AS
SELECT g.*, m.MiembrosActivos,
    CASE WHEN m.MiembrosActivos>=g.MaxMiembros THEN 'COMPLETO' ELSE 'ABIERTO' END AS Estado
FROM dbo.GRUPOS_HACKATHON g CROSS APPLY (
    SELECT COUNT(*) AS MiembrosActivos FROM dbo.MIEMBROS_GRUPO_HACKATHON m
    WHERE m.IdGrupo=g.IdGrupo AND m.EstadoMiembro='ACTIVO'
) m;
GO
CREATE OR ALTER TRIGGER dbo.TR_Miembros_Cupo ON dbo.MIEMBROS_GRUPO_HACKATHON
AFTER INSERT, UPDATE AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM dbo.GRUPOS_HACKATHON g WITH (UPDLOCK,HOLDLOCK)
        WHERE g.IdGrupo IN (SELECT IdGrupo FROM inserted)
        AND (SELECT COUNT(*) FROM dbo.MIEMBROS_GRUPO_HACKATHON m WITH (HOLDLOCK)
             WHERE m.IdGrupo=g.IdGrupo AND m.EstadoMiembro='ACTIVO')>g.MaxMiembros)
        THROW 51004, 'Grupo completo', 1;
END;
GO
CREATE OR ALTER TRIGGER dbo.TR_Pasajeros_Cupo ON dbo.PASAJEROS_TRAYECTO
AFTER INSERT, UPDATE AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM inserted i JOIN dbo.TRAYECTOS t WITH (UPDLOCK,HOLDLOCK)
        ON t.IdTrayecto=i.IdTrayecto
        WHERE i.PasajeroIdCursosUsuarios=t.ConductorIdCursosUsuarios
        OR (SELECT COUNT(*) FROM dbo.PASAJEROS_TRAYECTO p WITH (HOLDLOCK)
            WHERE p.IdTrayecto=t.IdTrayecto AND p.EstadoParticipacion='UNIDO')>t.PlazasTotales)
        THROW 51005, 'El conductor no puede ser pasajero o no quedan plazas', 1;
END;
