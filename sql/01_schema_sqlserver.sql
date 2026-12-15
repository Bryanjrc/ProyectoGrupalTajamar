/* ============================================================================
   Tajamar CampusFlow - Esquema SQL Server 3FN
   Ejecutar sobre una base de datos vacía (TajamarCampusFlow).
   Los nombres coinciden con app/db/models.py (punto único de ajuste).
   ============================================================================ */

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET XACT_ABORT ON;

/* ------------------------------- Catálogos ------------------------------- */
IF OBJECT_ID(N'dbo.ALUMNOS', N'U') IS NULL
CREATE TABLE dbo.ALUMNOS (
    IdAlumno            INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_ALUMNOS PRIMARY KEY,
    Nombre              NVARCHAR(100) NOT NULL,
    Apellidos           NVARCHAR(150) NOT NULL,
    EmailInstitucional  NVARCHAR(150) NOT NULL,
    Activo              BIT NOT NULL CONSTRAINT DF_Alumnos_Activo DEFAULT (1),
    FechaAlta           DATETIME2 NOT NULL CONSTRAINT DF_Alumnos_FechaAlta DEFAULT (SYSDATETIME())
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_Alumnos_Email')
    CREATE UNIQUE INDEX UX_Alumnos_Email ON dbo.ALUMNOS (EmailInstitucional);

IF OBJECT_ID(N'dbo.CURSOS', N'U') IS NULL
CREATE TABLE dbo.CURSOS (
    IdCurso         INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_CURSOS PRIMARY KEY,
    CodigoCurso     NVARCHAR(20) NOT NULL,
    NombreCurso     NVARCHAR(150) NOT NULL,
    AnioAcademico   NVARCHAR(20) NOT NULL
);

IF COL_LENGTH('dbo.CURSOS', 'Activo') IS NULL
    ALTER TABLE dbo.CURSOS ADD Activo BIT NOT NULL CONSTRAINT DF_Cursos_Activo DEFAULT (1);

IF OBJECT_ID(N'dbo.ROLES', N'U') IS NULL
CREATE TABLE dbo.ROLES (
    IdRol       INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_ROLES PRIMARY KEY,
    NombreRol   NVARCHAR(50) NOT NULL
);

IF OBJECT_ID(N'dbo.CURSOSUSUARIOSTAJAMAR', N'U') IS NULL
CREATE TABLE dbo.CURSOSUSUARIOSTAJAMAR (
    IdCursosTajamar INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_CURSOSUSUARIOSTAJAMAR PRIMARY KEY,
    IdAlumno        INT NOT NULL,
    IdCurso         INT NOT NULL,
    IdRol           INT NOT NULL,
    Activo          BIT NOT NULL CONSTRAINT DF_CursosUsuarios_Activo DEFAULT (1),
    CONSTRAINT FK_CursosUsuarios_Alumno FOREIGN KEY (IdAlumno) REFERENCES dbo.ALUMNOS (IdAlumno),
    CONSTRAINT FK_CursosUsuarios_Curso  FOREIGN KEY (IdCurso)  REFERENCES dbo.CURSOS (IdCurso),
    CONSTRAINT FK_CursosUsuarios_Rol    FOREIGN KEY (IdRol)    REFERENCES dbo.ROLES (IdRol)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_CursosUsuariosTajamar_Alumno')
    CREATE INDEX IX_CursosUsuariosTajamar_Alumno ON dbo.CURSOSUSUARIOSTAJAMAR (IdAlumno);

IF OBJECT_ID(N'dbo.ETIQUETAS_GRUPO', N'U') IS NULL
CREATE TABLE dbo.ETIQUETAS_GRUPO (
    IdEtiqueta      INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_ETIQUETAS_GRUPO PRIMARY KEY,
    NombreEtiqueta  NVARCHAR(150) NOT NULL,
    Color           NVARCHAR(20) NULL
);

-- Actualización compatible con catálogos existentes y sus referencias en EVENTOS.
IF COL_LENGTH('dbo.ETIQUETAS_GRUPO', 'NombreEtiqueta') < 300
    ALTER TABLE dbo.ETIQUETAS_GRUPO ALTER COLUMN NombreEtiqueta NVARCHAR(150) NOT NULL;
IF COL_LENGTH('dbo.ETIQUETAS_GRUPO', 'IdCurso') IS NULL
    ALTER TABLE dbo.ETIQUETAS_GRUPO ADD IdCurso INT NULL
        CONSTRAINT FK_Etiquetas_Curso REFERENCES dbo.CURSOS(IdCurso);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_Etiquetas_Curso')
    EXEC(N'CREATE UNIQUE INDEX UX_Etiquetas_Curso ON dbo.ETIQUETAS_GRUPO(IdCurso) WHERE IdCurso IS NOT NULL');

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
    Ubicacion                   NVARCHAR(200) NULL,
    Estado                      NVARCHAR(20) NOT NULL CONSTRAINT DF_Eventos_Estado DEFAULT ('ACTIVO'),
    CreadoPorIdCursoTajamar     INT NOT NULL,
    FechaCreacion               DATETIME2 NOT NULL CONSTRAINT DF_Eventos_FechaCreacion DEFAULT (SYSDATETIME()),
    CONSTRAINT FK_Eventos_Etiqueta FOREIGN KEY (IdEtiqueta) REFERENCES dbo.ETIQUETAS_GRUPO (IdEtiqueta),
    CONSTRAINT FK_Eventos_Creador FOREIGN KEY (CreadoPorIdCursoTajamar) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IdCursosTajamar),
    CONSTRAINT CK_Eventos_Tipo CHECK (TipoEvento IN ('CONFERENCIA', 'HACKATHON')),
    CONSTRAINT CK_Eventos_Estado CHECK (Estado IN ('ACTIVO', 'CANCELADO')),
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
    IdAsistenteConferencia  INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_ASISTENTES_CONFERENCIA PRIMARY KEY,
    IdEvento                INT NOT NULL,
    IdCursoTajamar          INT NOT NULL,
    FechaInscripcion        DATETIME2 NOT NULL CONSTRAINT DF_Asistentes_Fecha DEFAULT (SYSDATETIME()),
    CONSTRAINT FK_Asistentes_Evento FOREIGN KEY (IdEvento) REFERENCES dbo.EVENTOS (IdEvento),
    CONSTRAINT FK_Asistentes_CursoTajamar FOREIGN KEY (IdCursoTajamar) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IdCursosTajamar),
    CONSTRAINT UX_Asistente_Conferencia UNIQUE (IdEvento, IdCursoTajamar)
);

IF OBJECT_ID(N'dbo.GRUPOS_HACKATHON', N'U') IS NULL
CREATE TABLE dbo.GRUPOS_HACKATHON (
    IdGrupo                 INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_GRUPOS_HACKATHON PRIMARY KEY,
    IdEvento                INT NOT NULL,
    NombreGrupo             NVARCHAR(100) NOT NULL,
    CreadorIdCursoTajamar   INT NOT NULL,
    MaxMiembros             INT NOT NULL CONSTRAINT DF_Grupos_MaxMiembros DEFAULT (4),
    Estado                  NVARCHAR(20) NOT NULL CONSTRAINT DF_Grupos_Estado DEFAULT ('ACTIVO'),
    FechaCreacion           DATETIME2 NOT NULL CONSTRAINT DF_Grupos_FechaCreacion DEFAULT (SYSDATETIME()),
    CONSTRAINT FK_Grupos_Evento FOREIGN KEY (IdEvento) REFERENCES dbo.EVENTOS (IdEvento),
    CONSTRAINT FK_Grupos_Creador FOREIGN KEY (CreadorIdCursoTajamar) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IdCursosTajamar),
    CONSTRAINT CK_Grupos_MaxMiembros CHECK (MaxMiembros BETWEEN 1 AND 4),
    CONSTRAINT CK_Grupos_Estado CHECK (Estado IN ('ACTIVO', 'CANCELADO'))
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_GruposHackathon_Evento')
    CREATE INDEX IX_GruposHackathon_Evento ON dbo.GRUPOS_HACKATHON (IdEvento);

IF OBJECT_ID(N'dbo.MIEMBROS_GRUPO_HACKATHON', N'U') IS NULL
CREATE TABLE dbo.MIEMBROS_GRUPO_HACKATHON (
    IdMiembroGrupo  INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_MIEMBROS_GRUPO_HACKATHON PRIMARY KEY,
    IdGrupo         INT NOT NULL,
    IdCursoTajamar  INT NOT NULL,
    EstadoMiembro   NVARCHAR(20) NOT NULL CONSTRAINT DF_Miembros_Estado DEFAULT ('ACTIVO'),
    FechaUnion      DATETIME2 NOT NULL CONSTRAINT DF_Miembros_FechaUnion DEFAULT (SYSDATETIME()),
    FechaSalida     DATETIME2 NULL,
    CONSTRAINT FK_Miembros_Grupo FOREIGN KEY (IdGrupo) REFERENCES dbo.GRUPOS_HACKATHON (IdGrupo),
    CONSTRAINT FK_Miembros_CursoTajamar FOREIGN KEY (IdCursoTajamar) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IdCursosTajamar),
    CONSTRAINT CK_Miembros_Estado CHECK (EstadoMiembro IN ('ACTIVO', 'SALIO'))
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_Miembro_Grupo_Activo')
    CREATE UNIQUE INDEX UX_Miembro_Grupo_Activo
        ON dbo.MIEMBROS_GRUPO_HACKATHON (IdGrupo, IdCursoTajamar)
        WHERE EstadoMiembro = 'ACTIVO';
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_MiembrosGrupo_Curso')
    CREATE INDEX IX_MiembrosGrupo_Curso ON dbo.MIEMBROS_GRUPO_HACKATHON (IdCursoTajamar);

/* ------------------------------- Ubicaciones ----------------------------- */
IF OBJECT_ID(N'dbo.UBICACIONES', N'U') IS NULL
CREATE TABLE dbo.UBICACIONES (
    IdUbicacion     INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_UBICACIONES PRIMARY KEY,
    DireccionTexto  NVARCHAR(200) NOT NULL,
    Latitud         DECIMAL(9,6) NOT NULL,
    Longitud        DECIMAL(9,6) NOT NULL,
    PlaceIdExterno  NVARCHAR(100) NULL,
    EsFrecuente     BIT NOT NULL CONSTRAINT DF_Ubicaciones_EsFrecuente DEFAULT (0),
    FechaCreacion   DATETIME2 NOT NULL CONSTRAINT DF_Ubicaciones_FechaCreacion DEFAULT (SYSDATETIME()),
    CONSTRAINT CK_Ubicaciones_Latitud CHECK (Latitud BETWEEN -90 AND 90),
    CONSTRAINT CK_Ubicaciones_Longitud CHECK (Longitud BETWEEN -180 AND 180)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Ubicaciones_Coordenadas')
    CREATE INDEX IX_Ubicaciones_Coordenadas ON dbo.UBICACIONES (Latitud, Longitud);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Ubicaciones_PlaceId')
    CREATE INDEX IX_Ubicaciones_PlaceId ON dbo.UBICACIONES (PlaceIdExterno);

/* -------------------------------- Trayectos ------------------------------ */
IF OBJECT_ID(N'dbo.TRAYECTOS', N'U') IS NULL
CREATE TABLE dbo.TRAYECTOS (
    IdTrayecto                  INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_TRAYECTOS PRIMARY KEY,
    ConductorIdCursoTajamar     INT NOT NULL,
    TipoTrayecto                NVARCHAR(20) NOT NULL,
    IdEvento                    INT NULL,
    Modalidad                   NVARCHAR(20) NOT NULL,
    IdUbicacionOrigen           INT NOT NULL,
    IdUbicacionDestino          INT NOT NULL,
    FechaHoraSalida             DATETIME2 NOT NULL,
    FechaHoraRegreso            DATETIME2 NULL,
    PlazasTotales               INT NOT NULL,
    DivideGastos                BIT NOT NULL CONSTRAINT DF_Trayectos_DivideGastos DEFAULT (0),
    DescripcionReglas           NVARCHAR(MAX) NULL,
    EstadoAdministrativo        NVARCHAR(20) NOT NULL CONSTRAINT DF_Trayectos_Estado DEFAULT ('ACTIVO'),
    FechaCreacion               DATETIME2 NOT NULL CONSTRAINT DF_Trayectos_FechaCreacion DEFAULT (SYSDATETIME()),
    CONSTRAINT FK_Trayectos_Conductor FOREIGN KEY (ConductorIdCursoTajamar) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IdCursosTajamar),
    CONSTRAINT FK_Trayectos_Evento FOREIGN KEY (IdEvento) REFERENCES dbo.EVENTOS (IdEvento),
    CONSTRAINT FK_Trayectos_Origen FOREIGN KEY (IdUbicacionOrigen) REFERENCES dbo.UBICACIONES (IdUbicacion),
    CONSTRAINT FK_Trayectos_Destino FOREIGN KEY (IdUbicacionDestino) REFERENCES dbo.UBICACIONES (IdUbicacion),
    CONSTRAINT CK_Trayectos_Tipo CHECK (TipoTrayecto IN ('RECURRENTE', 'EVENTO')),
    CONSTRAINT CK_Trayectos_Modalidad CHECK (Modalidad IN ('SOLO_IDA', 'SOLO_VUELTA', 'IDA_Y_VUELTA')),
    CONSTRAINT CK_Trayectos_Estado CHECK (EstadoAdministrativo IN ('ACTIVO', 'CANCELADO', 'FINALIZADO')),
    CONSTRAINT CK_Trayectos_Plazas CHECK (PlazasTotales BETWEEN 1 AND 8),
    CONSTRAINT CK_Trayectos_Evento CHECK (TipoTrayecto <> 'EVENTO' OR IdEvento IS NOT NULL),
    CONSTRAINT CK_Trayectos_Regreso CHECK (Modalidad <> 'IDA_Y_VUELTA' OR FechaHoraRegreso IS NOT NULL),
    CONSTRAINT CK_Trayectos_Fechas CHECK (FechaHoraRegreso IS NULL OR FechaHoraRegreso > FechaHoraSalida)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Trayectos_Estado')
    CREATE INDEX IX_Trayectos_Estado ON dbo.TRAYECTOS (EstadoAdministrativo);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Trayectos_FechaSalida')
    CREATE INDEX IX_Trayectos_FechaSalida ON dbo.TRAYECTOS (FechaHoraSalida);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Trayectos_Conductor')
    CREATE INDEX IX_Trayectos_Conductor ON dbo.TRAYECTOS (ConductorIdCursoTajamar);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Trayectos_Evento')
    CREATE INDEX IX_Trayectos_Evento ON dbo.TRAYECTOS (IdEvento);

IF OBJECT_ID(N'dbo.TRAYECTOS_DIAS_RECURRENCIA', N'U') IS NULL
CREATE TABLE dbo.TRAYECTOS_DIAS_RECURRENCIA (
    IdTrayecto  INT NOT NULL,
    DiaSemana   INT NOT NULL,
    CONSTRAINT PK_TRAYECTOS_DIAS_RECURRENCIA PRIMARY KEY (IdTrayecto, DiaSemana),
    CONSTRAINT FK_Dias_Trayecto FOREIGN KEY (IdTrayecto) REFERENCES dbo.TRAYECTOS (IdTrayecto) ON DELETE CASCADE,
    CONSTRAINT CK_Dias_Semana CHECK (DiaSemana BETWEEN 1 AND 7)
);

IF OBJECT_ID(N'dbo.PASAJEROS_TRAYECTO', N'U') IS NULL
CREATE TABLE dbo.PASAJEROS_TRAYECTO (
    IdPasajeroTrayecto          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_PASAJEROS_TRAYECTO PRIMARY KEY,
    IdTrayecto                  INT NOT NULL,
    IdCursoTajamarPasajero      INT NOT NULL,
    EstadoParticipacion         NVARCHAR(30) NOT NULL CONSTRAINT DF_Pasajeros_Estado DEFAULT ('UNIDO'),
    FechaUnion                  DATETIME2 NOT NULL CONSTRAINT DF_Pasajeros_FechaUnion DEFAULT (SYSDATETIME()),
    FechaSalida                 DATETIME2 NULL,
    CONSTRAINT FK_Pasajeros_Trayecto FOREIGN KEY (IdTrayecto) REFERENCES dbo.TRAYECTOS (IdTrayecto) ON DELETE CASCADE,
    CONSTRAINT FK_Pasajeros_CursoTajamar FOREIGN KEY (IdCursoTajamarPasajero) REFERENCES dbo.CURSOSUSUARIOSTAJAMAR (IdCursosTajamar),
    CONSTRAINT CK_Pasajeros_Estado CHECK (EstadoParticipacion IN ('UNIDO', 'SALIO', 'CANCELADO_CONDUCTOR'))
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_Pasajero_Un_Trayecto_Activo')
    CREATE UNIQUE INDEX UX_Pasajero_Un_Trayecto_Activo
        ON dbo.PASAJEROS_TRAYECTO (IdCursoTajamarPasajero)
        WHERE EstadoParticipacion = 'UNIDO';
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_PasajerosTrayecto_Trayecto')
    CREATE INDEX IX_PasajerosTrayecto_Trayecto ON dbo.PASAJEROS_TRAYECTO (IdTrayecto);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_PasajerosTrayecto_Trayecto_Estado')
    CREATE INDEX IX_PasajerosTrayecto_Trayecto_Estado ON dbo.PASAJEROS_TRAYECTO (IdTrayecto, EstadoParticipacion);
