/* ============================================================================
   Tajamar CampusFlow - Catálogos iniciales
   Idempotente: se puede ejecutar varias veces.
   ============================================================================ */

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;

-- Reutilizar etiquetas antiguas solo si el nombre identifica un curso sin ambigüedad.
UPDATE e SET IdCurso = c.IdCurso
FROM dbo.ETIQUETAS_GRUPO e
JOIN dbo.CURSOS c ON c.NombreCurso = e.NombreEtiqueta
WHERE e.IdCurso IS NULL AND e.NombreEtiqueta NOT IN (N'General',N'Extraescolares')
  AND NOT EXISTS (SELECT 1 FROM dbo.ETIQUETAS_GRUPO t WHERE t.IdCurso = c.IdCurso)
  AND NOT EXISTS (SELECT 1 FROM dbo.CURSOS d WHERE d.NombreCurso=c.NombreCurso AND d.IdCurso<>c.IdCurso)
  AND e.IdEtiqueta = (SELECT MIN(t.IdEtiqueta) FROM dbo.ETIQUETAS_GRUPO t WHERE t.NombreEtiqueta=e.NombreEtiqueta);

INSERT INTO dbo.ETIQUETAS_GRUPO (IdCurso, NombreEtiqueta)
SELECT c.IdCurso, c.NombreCurso FROM dbo.CURSOS c
WHERE NOT EXISTS (SELECT 1 FROM dbo.ETIQUETAS_GRUPO e WHERE e.IdCurso=c.IdCurso);
IF NOT EXISTS (SELECT 1 FROM dbo.ETIQUETAS_GRUPO WHERE NombreEtiqueta = N'General')
    INSERT INTO dbo.ETIQUETAS_GRUPO (NombreEtiqueta, Color) VALUES (N'General', N'#ea580c');
IF NOT EXISTS (SELECT 1 FROM dbo.ETIQUETAS_GRUPO WHERE NombreEtiqueta = N'Extraescolares')
    INSERT INTO dbo.ETIQUETAS_GRUPO (NombreEtiqueta, Color) VALUES (N'Extraescolares', N'#db2777');

IF NOT EXISTS (SELECT 1 FROM dbo.UBICACIONES WHERE PlaceIdExterno = N'tajamar-sede')
    INSERT INTO dbo.UBICACIONES (DireccionTexto, Latitud, Longitud, PlaceIdExterno, EsFrecuente)
    VALUES (N'Calle Pío Felipe, 12, 28038 Madrid', 40.398330, -3.648560, N'tajamar-sede', 1);
IF NOT EXISTS (SELECT 1 FROM dbo.UBICACIONES WHERE PlaceIdExterno = N'atocha')
    INSERT INTO dbo.UBICACIONES (DireccionTexto, Latitud, Longitud, PlaceIdExterno, EsFrecuente)
    VALUES (N'Glorieta de Carlos V (Atocha), 28012 Madrid', 40.406700, -3.689200, N'atocha', 1);
IF NOT EXISTS (SELECT 1 FROM dbo.UBICACIONES WHERE PlaceIdExterno = N'mendez-alvaro')
    INSERT INTO dbo.UBICACIONES (DireccionTexto, Latitud, Longitud, PlaceIdExterno, EsFrecuente)
    VALUES (N'Calle Sur (Méndez Álvaro), 28045 Madrid', 40.395300, -3.685400, N'mendez-alvaro', 1);
IF NOT EXISTS (SELECT 1 FROM dbo.UBICACIONES WHERE PlaceIdExterno = N'sol')
    INSERT INTO dbo.UBICACIONES (DireccionTexto, Latitud, Longitud, PlaceIdExterno, EsFrecuente)
    VALUES (N'Puerta del Sol, 28013 Madrid', 40.416800, -3.703800, N'sol', 1);
IF NOT EXISTS (SELECT 1 FROM dbo.UBICACIONES WHERE PlaceIdExterno = N'moncloa')
    INSERT INTO dbo.UBICACIONES (DireccionTexto, Latitud, Longitud, PlaceIdExterno, EsFrecuente)
    VALUES (N'Intercambiador de Moncloa, 28008 Madrid', 40.435300, -3.719500, N'moncloa', 1);
