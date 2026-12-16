import { HttpErrorResponse } from '@angular/common/http';
import { Modalidad, TipoEvento, TipoTrayecto } from './models';

export const DIAS_SEMANA = [
  { id: 1, corto: 'L', nombre: 'Lunes' },
  { id: 2, corto: 'M', nombre: 'Martes' },
  { id: 3, corto: 'X', nombre: 'Miércoles' },
  { id: 4, corto: 'J', nombre: 'Jueves' },
  { id: 5, corto: 'V', nombre: 'Viernes' },
  { id: 6, corto: 'S', nombre: 'Sábado' },
  { id: 7, corto: 'D', nombre: 'Domingo' },
];

export const MESES = [
  'enero',
  'febrero',
  'marzo',
  'abril',
  'mayo',
  'junio',
  'julio',
  'agosto',
  'septiembre',
  'octubre',
  'noviembre',
  'diciembre',
];

export const TIPO_EVENTO_LABEL: Record<TipoEvento, string> = {
  CONFERENCIA: 'Conferencia',
  HACKATHON: 'Hackathon',
};

export const TIPO_TRAYECTO_LABEL: Record<TipoTrayecto, string> = {
  RECURRENTE: 'Recurrente',
  OTROS: 'Otros',
  EVENTO: 'Evento',
};

export const MODALIDAD_LABEL: Record<Modalidad, string> = {
  SOLO_IDA: 'Solo ida',
  SOLO_VUELTA: 'Solo vuelta',
  IDA_Y_VUELTA: 'Ida y vuelta',
};

/** Convierte una fecha ISO del backend (naive) en Date local. */
export function parseFecha(iso: string | null | undefined): Date | null {
  if (!iso) return null;
  const d = new Date(iso);
  return isNaN(d.getTime()) ? null : d;
}

export function formatFecha(iso: string | null | undefined): string {
  const d = parseFecha(iso);
  if (!d) return '';
  return `${d.getDate()} ${MESES[d.getMonth()]} ${d.getFullYear()}`;
}

export function formatFechaCorta(iso: string | null | undefined): string {
  const d = parseFecha(iso);
  if (!d) return '';
  const dd = String(d.getDate()).padStart(2, '0');
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  return `${dd}/${mm}/${d.getFullYear()}`;
}

export function formatHora(iso: string | null | undefined): string {
  if (iso && /^\d{2}:\d{2}/.test(iso)) return iso.slice(0, 5);
  const d = parseFecha(iso);
  if (!d) return '';
  const hh = String(d.getHours()).padStart(2, '0');
  const min = String(d.getMinutes()).padStart(2, '0');
  return `${hh}:${min}`;
}

export function formatFechaHora(iso: string | null | undefined): string {
  if (iso && /^\d{2}:\d{2}/.test(iso)) return iso.slice(0, 5);
  const d = parseFecha(iso);
  if (!d) return '';
  return `${formatFecha(iso)}, ${formatHora(iso)}`;
}

export function formatRango(inicio: string, fin: string): string {
  const a = parseFecha(inicio);
  const b = parseFecha(fin);
  if (!a || !b) return '';
  const mismoDia =
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate();
  if (mismoDia) {
    return `${formatFecha(inicio)} · ${formatHora(inicio)} – ${formatHora(fin)}`;
  }
  const mismoAnio = a.getFullYear() === b.getFullYear();
  if (mismoAnio) {
    return `${a.getDate()} ${MESES[a.getMonth()]} ${formatHora(inicio)} – ${b.getDate()} ${MESES[b.getMonth()]} ${formatHora(fin)} ${b.getFullYear()}`;
  }
  return `${formatFecha(inicio)} ${formatHora(inicio)} – ${formatFecha(fin)} ${formatHora(fin)}`;
}

/** Fecha local en formato YYYY-MM-DD. */
export function isoDiaLocal(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

/** YYYY-MM-DDTHH:mm para inputs datetime-local. */
export function aInputDatetimeLocal(d: Date): string {
  const hh = String(d.getHours()).padStart(2, '0');
  const mm = String(d.getMinutes()).padStart(2, '0');
  return `${isoDiaLocal(d)}T${hh}:${mm}`;
}

/** Convierte el valor de un input datetime-local a ISO naive con segundos. */
export function desdeInputDatetimeLocal(valor: string): string {
  if (!valor) return '';
  return valor.length === 16 ? `${valor}:00` : valor;
}

export function claveMes(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

export function nombreMes(clave: string): string {
  const [anio, mes] = clave.split('-').map(Number);
  if (!anio || !mes) return clave;
  const nombre = MESES[mes - 1] ?? '';
  return `${nombre.charAt(0).toUpperCase()}${nombre.slice(1)} ${anio}`;
}

export function sumarMeses(clave: string, delta: number): string {
  const [anio, mes] = clave.split('-').map(Number);
  const d = new Date(anio, mes - 1 + delta, 1);
  return claveMes(d);
}

export function iniciales(nombre: string, apellidos?: string): string {
  const a = (nombre || '').trim().charAt(0);
  const b = (apellidos || '').trim().charAt(0) || (nombre || '').trim().charAt(1) || '';
  return (a + b).toUpperCase();
}

const PALETA_AVATAR = ['#0e6b74', '#2563eb', '#6d4fd8', '#b45309', '#0f766e', '#9d174d', '#1d4ed8', '#7c3aed'];

export function colorAvatar(id: number | string | undefined | null): string {
  const n = typeof id === 'number' ? id : String(id ?? '').split('').reduce((acc, c) => acc + c.charCodeAt(0), 0);
  return PALETA_AVATAR[Math.abs(n) % PALETA_AVATAR.length];
}

export function nombreCompleto(usuario: { nombre: string; apellidos: string }): string {
  return `${usuario.nombre} ${usuario.apellidos}`.trim();
}

const COLORES_ETIQUETA: Record<string, string> = {
  FullStack: '#2563eb',
  'IA & Big Data': '#7c3aed',
  'Multi Cloud': '#059669',
  Ciberseguridad: '#ea580c',
};

export function colorEtiqueta(nombre: string): string {
  if (COLORES_ETIQUETA[nombre]) return COLORES_ETIQUETA[nombre];
  const paleta = ['#0e6b74', '#2563eb', '#7c3aed', '#c2413a', '#b45309', '#0f766e'];
  const suma = (nombre || '').split('').reduce((acc, c) => acc + c.charCodeAt(0), 0);
  return paleta[suma % paleta.length];
}

export function diasResumen(dias: number[]): string {
  if (!dias || dias.length === 0) return '';
  const orden = [...dias].sort((a, b) => a - b);
  if (orden.join(',') === '1,2,3,4,5') return 'Lunes a viernes';
  if (orden.join(',') === '1,2,3,4,5,6,7') return 'Todos los días';
  if (orden.join(',') === '6,7') return 'Fin de semana';
  return orden.map((d) => DIAS_SEMANA.find((x) => x.id === d)?.corto ?? '?').join(' · ');
}

export function longitudDia(dia: number): string {
  return DIAS_SEMANA.find((x) => x.id === dia)?.nombre ?? '';
}

/** Extrae un mensaje legible de un HttpErrorResponse. */
export function extraerMensajeError(err: unknown): string {
  if (err instanceof HttpErrorResponse) {
    if (err.status === 0) {
      return 'No se pudo conectar con el servidor. Comprueba tu conexión e inténtalo de nuevo.';
    }
    const body = err.error;
    if (body && typeof body === 'object') {
      const detail = (body as { detail?: unknown }).detail;
      if (typeof detail === 'string') return detail;
      if (Array.isArray(detail)) {
        const mensajes = detail
          .map((item) => {
            if (item && typeof item === 'object' && 'msg' in item) {
              const m = String((item as { msg: unknown }).msg);
              return m.replace(/^Value error,\s*/i, '');
            }
            return null;
          })
          .filter((x): x is string => !!x);
        if (mensajes.length) return mensajes.join('. ');
      }
    }
    if (typeof body === 'string' && body.trim()) return body;
    if (err.status === 502) {
      return 'El servicio de autenticación de Tajamar no está disponible temporalmente.';
    }
    return `Error ${err.status}: no se pudo completar la operación.`;
  }
  if (err instanceof Error && err.message) return err.message;
  return 'Ha ocurrido un error inesperado.';
}

export function cortarDireccion(direccion: string, max = 56): string {
  if (direccion.length <= max) return direccion;
  return `${direccion.slice(0, max - 1).trimEnd()}…`;
}

export function etiquetaCorta(direccion: string): string {
  const primera = direccion.split(',')[0].trim();
  return primera || direccion;
}
