/* ============================================================================
   Tajamar CampusFlow - Catálogos iniciales
   Idempotente: se puede ejecutar varias veces.
   ============================================================================ */

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;

IF NOT EXISTS (SELECT 1 FROM dbo.ETIQUETAS_GRUPO WHERE NombreEtiqueta = N'General')
    INSERT INTO dbo.ETIQUETAS_GRUPO (NombreEtiqueta) VALUES (N'General');
IF NOT EXISTS (SELECT 1 FROM dbo.ETIQUETAS_GRUPO WHERE NombreEtiqueta = N'Extraescolares')
    INSERT INTO dbo.ETIQUETAS_GRUPO (NombreEtiqueta) VALUES (N'Extraescolares');

IF NOT EXISTS (SELECT 1 FROM dbo.UBICACIONES WHERE PlaceIdGoogle = N'tajamar-sede')
    INSERT INTO dbo.UBICACIONES (DireccionTexto, Latitud, Longitud, PlaceIdGoogle)
    VALUES (N'Calle Pío Felipe, 12, 28038 Madrid', 40.398330, -3.648560, N'tajamar-sede');
IF NOT EXISTS (SELECT 1 FROM dbo.UBICACIONES WHERE PlaceIdGoogle = N'atocha')
    INSERT INTO dbo.UBICACIONES (DireccionTexto, Latitud, Longitud, PlaceIdGoogle)
    VALUES (N'Glorieta de Carlos V (Atocha), 28012 Madrid', 40.406700, -3.689200, N'atocha');
IF NOT EXISTS (SELECT 1 FROM dbo.UBICACIONES WHERE PlaceIdGoogle = N'mendez-alvaro')
    INSERT INTO dbo.UBICACIONES (DireccionTexto, Latitud, Longitud, PlaceIdGoogle)
    VALUES (N'Calle Sur (Méndez Álvaro), 28045 Madrid', 40.395300, -3.685400, N'mendez-alvaro');
IF NOT EXISTS (SELECT 1 FROM dbo.UBICACIONES WHERE PlaceIdGoogle = N'sol')
    INSERT INTO dbo.UBICACIONES (DireccionTexto, Latitud, Longitud, PlaceIdGoogle)
    VALUES (N'Puerta del Sol, 28013 Madrid', 40.416800, -3.703800, N'sol');
IF NOT EXISTS (SELECT 1 FROM dbo.UBICACIONES WHERE PlaceIdGoogle = N'moncloa')
    INSERT INTO dbo.UBICACIONES (DireccionTexto, Latitud, Longitud, PlaceIdGoogle)
    VALUES (N'Intercambiador de Moncloa, 28008 Madrid', 40.435300, -3.719500, N'moncloa');
