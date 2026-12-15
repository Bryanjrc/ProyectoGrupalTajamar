export const environment = {
  production: true,
  /** En producción el SPA se sirve desde el mismo origen que FastAPI. */
  apiUrl: '/api/v1',
  /** Cambiar a false si se despliega contra la API real de Tajamar. */
  mostrarAyudaDemo: false,
};
