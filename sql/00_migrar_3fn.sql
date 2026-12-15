-- Solo para el esquema anterior de CampusFlow. Ejecutar mediante scripts/migrar_3fn.py
-- que incluye 01_schema_sqlserver.sql y las verificaciones en la misma transacción.
IF @@TRANCOUNT = 0 THROW 51000, 'Se requiere una transacción externa', 1;
IF EXISTS (SELECT IdAlumno FROM dbo.CURSOSUSUARIOSTAJAMAR WHERE Activo=1
           GROUP BY IdAlumno HAVING COUNT(DISTINCT IdRol)>1)
    THROW 51001, 'Hay roles activos incompatibles para un mismo usuario', 1;
IF EXISTS (SELECT 1 FROM dbo.GRUPOS_HACKATHON WHERE Estado<>'ACTIVO')
    THROW 51002, 'Revisar grupos cancelados antes de migrar', 1;
IF EXISTS (SELECT 1 FROM dbo.CURSOS WHERE TRY_CONVERT(int,LEFT(AnioAcademico,4)) IS NULL
           OR TRY_CONVERT(int,RIGHT(AnioAcademico,4)) IS NULL)
    THROW 51003, 'El curso necesita fechas explícitas', 1;

-- Solo se consolidan duplicados inactivos sin dependencias (las FK impiden borrarlos si las hay).
DELETE antigua FROM dbo.CURSOSUSUARIOSTAJAMAR antigua
JOIN dbo.CURSOSUSUARIOSTAJAMAR vigente ON vigente.IdAlumno=antigua.IdAlumno
    AND vigente.IdCurso=antigua.IdCurso AND vigente.Activo=1
WHERE antigua.Activo=0;

SELECT IdCursosTajamar INTO #bajas FROM dbo.CURSOSUSUARIOSTAJAMAR WHERE Activo=0;
SELECT c.IdCurso,c.CodigoCurso,e.IdEtiqueta INTO #codigos
FROM dbo.CURSOS c LEFT JOIN dbo.ETIQUETAS_GRUPO e ON e.IdCurso=c.IdCurso;

ALTER TABLE dbo.ALUMNOS ADD IMAGEN nvarchar(500) NULL, [PASSWORD] nvarchar(255) NULL, IDROLE int NULL;
ALTER TABLE dbo.CURSOS ADD FECHAINICIO datetime2 NULL, FECHAFIN datetime2 NULL;
GO
-- No se almacenan contraseñas de Tajamar: hash aleatorio independiente e inutilizable.
UPDATE a SET [PASSWORD]=CONVERT(varchar(64), HASHBYTES('SHA2_256',CRYPT_GEN_RANDOM(32)),2),
    IDROLE=(SELECT TOP(1) m.IdRol FROM dbo.CURSOSUSUARIOSTAJAMAR m
            WHERE m.IdAlumno=a.IdAlumno ORDER BY m.Activo DESC,m.IdCursosTajamar DESC)
FROM dbo.ALUMNOS a;
ALTER TABLE dbo.ALUMNOS ALTER COLUMN [PASSWORD] nvarchar(255) NOT NULL;
ALTER TABLE dbo.ALUMNOS ALTER COLUMN IDROLE int NOT NULL;
ALTER TABLE dbo.ALUMNOS ADD CONSTRAINT FK_Usuario_Rol FOREIGN KEY(IDROLE) REFERENCES dbo.ROLES(IdRol);
ALTER TABLE dbo.ALUMNOS DROP CONSTRAINT DF_Alumnos_FechaAlta;
ALTER TABLE dbo.ALUMNOS DROP COLUMN FechaAlta;
UPDATE dbo.CURSOS SET FECHAINICIO=DATEFROMPARTS(LEFT(AnioAcademico,4),1,1),
                      FECHAFIN=DATEFROMPARTS(RIGHT(AnioAcademico,4),12,31);
ALTER TABLE dbo.CURSOS ALTER COLUMN FECHAINICIO datetime2 NOT NULL;
ALTER TABLE dbo.CURSOS ALTER COLUMN FECHAFIN datetime2 NOT NULL;
ALTER TABLE dbo.CURSOS DROP COLUMN AnioAcademico,CodigoCurso;
ALTER TABLE dbo.CURSOSUSUARIOSTAJAMAR DROP CONSTRAINT FK_CursosUsuarios_Rol, DF_CursosUsuarios_Activo;
ALTER TABLE dbo.CURSOSUSUARIOSTAJAMAR DROP COLUMN IdRol, Activo;
ALTER TABLE dbo.CURSOSUSUARIOSTAJAMAR ADD CONSTRAINT UQ_Matricula UNIQUE(IdCurso,IdAlumno);
ALTER TABLE dbo.ROLES ADD CONSTRAINT UQ_Role UNIQUE(NombreRol);
DROP INDEX UX_Etiquetas_Curso ON dbo.ETIQUETAS_GRUPO;
ALTER TABLE dbo.ETIQUETAS_GRUPO DROP CONSTRAINT FK_Etiquetas_Curso;
ALTER TABLE dbo.ETIQUETAS_GRUPO DROP COLUMN IdCurso,Color;
ALTER TABLE dbo.ETIQUETAS_GRUPO ALTER COLUMN NombreEtiqueta nvarchar(100) NOT NULL;
ALTER TABLE dbo.ETIQUETAS_GRUPO ADD CONSTRAINT UQ_Etiqueta UNIQUE(NombreEtiqueta);
ALTER TABLE dbo.EVENTOS DROP CONSTRAINT DF_Eventos_FechaCreacion,DF_Eventos_Estado,CK_Eventos_Estado;
ALTER TABLE dbo.EVENTOS DROP COLUMN FechaCreacion;
ALTER TABLE dbo.EVENTOS ALTER COLUMN Ubicacion nvarchar(150) NULL;
UPDATE dbo.EVENTOS SET Estado='PROGRAMADO' WHERE Estado='ACTIVO';
ALTER TABLE dbo.EVENTOS ADD CONSTRAINT DF_Eventos_Estado DEFAULT 'PROGRAMADO' FOR Estado,
    CONSTRAINT CK_Eventos_Estado CHECK (Estado IN ('PROGRAMADO','EN_CURSO','FINALIZADO','CANCELADO'));
ALTER TABLE dbo.GRUPOS_HACKATHON DROP CONSTRAINT DF_Grupos_Estado,DF_Grupos_FechaCreacion,CK_Grupos_Estado,CK_Grupos_MaxMiembros;
ALTER TABLE dbo.GRUPOS_HACKATHON DROP COLUMN Estado,FechaCreacion;
ALTER TABLE dbo.GRUPOS_HACKATHON ADD CONSTRAINT CK_Grupos_MaxMiembros CHECK(MaxMiembros=4);
ALTER TABLE dbo.UBICACIONES DROP CONSTRAINT DF_Ubicaciones_EsFrecuente,DF_Ubicaciones_FechaCreacion;
ALTER TABLE dbo.UBICACIONES DROP COLUMN EsFrecuente,FechaCreacion;
ALTER TABLE dbo.TRAYECTOS DROP CONSTRAINT CK_Trayectos_Evento,CK_Trayectos_Plazas;
ALTER TABLE dbo.TRAYECTOS ADD CONSTRAINT CK_Trayectos_Plazas CHECK(PlazasTotales>0),
    CONSTRAINT CK_Trayectos_Evento CHECK((TipoTrayecto='EVENTO' AND IdEvento IS NOT NULL)
        OR (TipoTrayecto='RECURRENTE' AND IdEvento IS NULL));
ALTER TABLE dbo.TRAYECTOS_DIAS_RECURRENCIA DROP CONSTRAINT PK_TRAYECTOS_DIAS_RECURRENCIA,CK_Dias_Semana;
ALTER TABLE dbo.TRAYECTOS_DIAS_RECURRENCIA ALTER COLUMN DiaSemana tinyint NOT NULL;
ALTER TABLE dbo.TRAYECTOS_DIAS_RECURRENCIA ADD CONSTRAINT PK_TRAYECTOS_DIAS_RECURRENCIA PRIMARY KEY(IdTrayecto,DiaSemana),
    CONSTRAINT CK_Dias_Semana CHECK(DiaSemana BETWEEN 1 AND 7);
DROP INDEX UX_Pasajero_Un_Trayecto_Activo ON dbo.PASAJEROS_TRAYECTO;
DROP INDEX IX_PasajerosTrayecto_Trayecto_Estado ON dbo.PASAJEROS_TRAYECTO;
ALTER TABLE dbo.PASAJEROS_TRAYECTO DROP CONSTRAINT CK_Pasajeros_Estado,DF_Pasajeros_Estado;
UPDATE dbo.PASAJEROS_TRAYECTO SET EstadoParticipacion='SALIO' WHERE EstadoParticipacion='CANCELADO_CONDUCTOR';
ALTER TABLE dbo.PASAJEROS_TRAYECTO ALTER COLUMN EstadoParticipacion nvarchar(20) NOT NULL;
ALTER TABLE dbo.PASAJEROS_TRAYECTO ADD CONSTRAINT DF_Pasajeros_Estado DEFAULT 'UNIDO' FOR EstadoParticipacion,
    CONSTRAINT CK_Pasajeros_Estado CHECK(EstadoParticipacion IN ('UNIDO','SALIO'));
GO
EXEC sp_rename 'dbo.ROLES.IdRol','IDROLE','COLUMN';
EXEC sp_rename 'dbo.ROLES.NombreRol','ROLE','COLUMN';
EXEC sp_rename 'dbo.ROLES','ROLESCHARLASTAJAMAR';
EXEC sp_rename 'dbo.ALUMNOS.IdAlumno','IDUSUARIO','COLUMN';
EXEC sp_rename 'dbo.ALUMNOS.Nombre','NOMBRE','COLUMN';
EXEC sp_rename 'dbo.ALUMNOS.Apellidos','APELLIDOS','COLUMN';
EXEC sp_rename 'dbo.ALUMNOS.EmailInstitucional','EMAIL','COLUMN';
EXEC sp_rename 'dbo.ALUMNOS.Activo','ESTADO','COLUMN';
EXEC sp_rename 'dbo.ALUMNOS','USUARIOSTAJAMAR';
EXEC sp_rename 'dbo.CURSOS.IdCurso','IDCURSO','COLUMN';
EXEC sp_rename 'dbo.CURSOS.NombreCurso','NOMBRE','COLUMN';
EXEC sp_rename 'dbo.CURSOS.Activo','ACTIVO','COLUMN';
EXEC sp_rename 'dbo.CURSOS','CURSOSTAJAMAR';
EXEC sp_rename 'dbo.CURSOSUSUARIOSTAJAMAR.IdCursosTajamar','IDCURSOSUSUARIOS','COLUMN';
EXEC sp_rename 'dbo.CURSOSUSUARIOSTAJAMAR.IdCurso','IDCURSO','COLUMN';
EXEC sp_rename 'dbo.CURSOSUSUARIOSTAJAMAR.IdAlumno','IDUSUARIO','COLUMN';
EXEC sp_rename 'dbo.EVENTOS.CreadoPorIdCursoTajamar','CreadoPorIdCursosUsuarios','COLUMN';
EXEC sp_rename 'dbo.ASISTENTES_CONFERENCIA.IdAsistenteConferencia','IdAsistencia','COLUMN';
EXEC sp_rename 'dbo.ASISTENTES_CONFERENCIA.IdCursoTajamar','IDCURSOSUSUARIOS','COLUMN';
EXEC sp_rename 'dbo.GRUPOS_HACKATHON.CreadorIdCursoTajamar','CreadorIdCursosUsuarios','COLUMN';
EXEC sp_rename 'dbo.MIEMBROS_GRUPO_HACKATHON.IdCursoTajamar','IDCURSOSUSUARIOS','COLUMN';
EXEC sp_rename 'dbo.UBICACIONES.PlaceIdExterno','PlaceIdGoogle','COLUMN';
EXEC sp_rename 'dbo.TRAYECTOS.ConductorIdCursoTajamar','ConductorIdCursosUsuarios','COLUMN';
EXEC sp_rename 'dbo.PASAJEROS_TRAYECTO.IdCursoTajamarPasajero','PasajeroIdCursosUsuarios','COLUMN';
