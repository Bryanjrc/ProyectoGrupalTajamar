-- Ejecutar una vez en la base de CampusFlow que todavía usa fechas en las rutinas.
SET XACT_ABORT ON;
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
BEGIN TRANSACTION;

IF COL_LENGTH('dbo.TRAYECTOS','HoraSalida') IS NULL
BEGIN
    ALTER TABLE dbo.TRAYECTOS DROP CONSTRAINT CK_Trayectos_Tipo, CK_Trayectos_Evento,
        CK_Trayectos_Regreso, CK_Trayectos_Fechas;
    DROP INDEX IF EXISTS IX_Trayectos_FechaSalida ON dbo.TRAYECTOS;
    ALTER TABLE dbo.TRAYECTOS ALTER COLUMN FechaHoraSalida datetime2 NULL;
    ALTER TABLE dbo.TRAYECTOS ADD HoraSalida time NULL, HoraRegreso time NULL;
    EXEC(N'UPDATE dbo.TRAYECTOS SET HoraSalida=CAST(FechaHoraSalida AS time),
        HoraRegreso=CAST(FechaHoraRegreso AS time), FechaHoraSalida=NULL, FechaHoraRegreso=NULL
        WHERE TipoTrayecto=''RECURRENTE''');
    EXEC(N'ALTER TABLE dbo.TRAYECTOS ADD
        CONSTRAINT CK_Trayectos_Tipo CHECK (TipoTrayecto IN (''RECURRENTE'', ''EVENTO'', ''OTROS'')),
        CONSTRAINT CK_Trayectos_Evento CHECK ((TipoTrayecto=''EVENTO'' AND IdEvento IS NOT NULL) OR (TipoTrayecto<>''EVENTO'' AND IdEvento IS NULL)),
        CONSTRAINT CK_Trayectos_Regreso CHECK (Modalidad <> ''IDA_Y_VUELTA'' OR FechaHoraRegreso IS NOT NULL OR HoraRegreso IS NOT NULL),
        CONSTRAINT CK_Trayectos_Fechas CHECK (
            (TipoTrayecto=''RECURRENTE'' AND HoraSalida IS NOT NULL AND FechaHoraSalida IS NULL
             AND FechaHoraRegreso IS NULL AND (HoraRegreso IS NULL OR HoraRegreso <> HoraSalida))
            OR (TipoTrayecto<>''RECURRENTE'' AND HoraSalida IS NULL AND HoraRegreso IS NULL
                AND FechaHoraSalida IS NOT NULL AND (FechaHoraRegreso IS NULL OR FechaHoraRegreso > FechaHoraSalida)))');
    CREATE INDEX IX_Trayectos_FechaSalida ON dbo.TRAYECTOS(FechaHoraSalida);
    EXEC sys.sp_refreshview 'dbo.VW_TRAYECTOS_ESTADO';
END;

DROP INDEX IF EXISTS UX_Pasajero_Un_Trayecto_Activo ON dbo.PASAJEROS_TRAYECTO;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.PASAJEROS_TRAYECTO')
               AND name='UX_Pasajero_Trayecto_Unido')
    CREATE UNIQUE INDEX UX_Pasajero_Trayecto_Unido
    ON dbo.PASAJEROS_TRAYECTO(PasajeroIdCursosUsuarios, IdTrayecto) WHERE EstadoParticipacion='UNIDO';

DECLARE @areas TABLE (nombre nvarchar(100) PRIMARY KEY);
INSERT @areas VALUES (N'FullStack'), (N'IA & Big Data'), (N'Multi Cloud'), (N'Ciberseguridad');
INSERT dbo.ETIQUETAS_GRUPO (NombreEtiqueta)
SELECT nombre FROM @areas WHERE NOT EXISTS (SELECT 1 FROM dbo.ETIQUETAS_GRUPO WHERE NombreEtiqueta=nombre);

UPDATE e SET IdEtiqueta=(SELECT IdEtiqueta FROM dbo.ETIQUETAS_GRUPO WHERE NombreEtiqueta=N'FullStack')
FROM dbo.EVENTOS e JOIN dbo.ETIQUETAS_GRUPO g ON g.IdEtiqueta=e.IdEtiqueta
WHERE g.NombreEtiqueta IN (N'1º DAM', N'2º DAM', N'General');
-- Si hay nuevas etiquetas con eventos sin clasificar, abortar en vez de perderlos.
IF EXISTS (SELECT 1 FROM dbo.EVENTOS e JOIN dbo.ETIQUETAS_GRUPO g ON g.IdEtiqueta=e.IdEtiqueta
           WHERE g.NombreEtiqueta NOT IN (SELECT nombre FROM @areas))
    THROW 51007, 'Hay eventos pendientes de clasificar.', 1;
UPDATE campusflow.VinculosCurso SET IdEtiqueta=NULL WHERE IdEtiqueta IS NOT NULL;
DELETE FROM dbo.ETIQUETAS_GRUPO WHERE NombreEtiqueta NOT IN (SELECT nombre FROM @areas);
COMMIT;
