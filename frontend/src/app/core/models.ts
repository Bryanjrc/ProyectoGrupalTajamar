export type TipoEvento = 'CONFERENCIA' | 'HACKATHON';
export type TipoTrayecto = 'RECURRENTE' | 'EVENTO' | 'OTROS';
export type Modalidad = 'SOLO_IDA' | 'SOLO_VUELTA' | 'IDA_Y_VUELTA';

export interface CursoUsuario {
  id_cursos_tajamar: number;
  id_curso: number;
  codigo_curso: string;
  nombre_curso: string;
  anio_academico: string;
  rol: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  external_token: string;
  role: string;
  idrole: number;
  id_cursos_tajamar_activo: number;
  cursos_disponibles: CursoUsuario[];
  requiere_seleccion_curso: boolean;
}

export interface SeleccionarCursoResponse {
  access_token: string;
  token_type: string;
  id_cursos_tajamar_activo: number;
  curso_activo: CursoUsuario;
  cursos_disponibles: CursoUsuario[];
  requiere_seleccion_curso: boolean;
}

export interface AlumnoPerfil {
  imagen?: string | null;
  id_alumno: number;
  nombre: string;
  apellidos: string;
  email_institucional: string;
}

export interface TrayectoActivoResumen {
  id_trayecto: number;
  rol: 'CONDUCTOR' | 'PASAJERO';
  tipo_trayecto: TipoTrayecto;
  modalidad: Modalidad;
  origen: string;
  destino: string;
  fecha_hora_salida: string;
  fecha_hora_regreso?: string | null;
  estado_administrativo: string;
}

export interface GrupoActivoResumen {
  id_grupo: number;
  id_evento: number;
  nombre_grupo: string;
  nombre_evento: string;
  plazas_ocupadas: number;
  max_miembros: number;
  grupo_completo: boolean;
}

export interface MeResponse {
  alumno: AlumnoPerfil;
  curso_actual: CursoUsuario;
  cursos_disponibles: CursoUsuario[];
  trayecto_activo?: TrayectoActivoResumen | null;
  grupos_hackathon_activos: GrupoActivoResumen[];
}

export interface UsuarioBasico {
  id_cursos_tajamar: number;
  nombre: string;
  apellidos: string;
  codigo_curso: string;
  rol: string;
}

export interface Etiqueta {
  id_etiqueta: number;
  id_curso: number | null;
  nombre_etiqueta: string;
  color?: string | null;
}

export interface GrupoHackathon {
  id_grupo: number;
  id_evento: number;
  nombre_grupo: string;
  creador_id_cursos_tajamar: number;
  max_miembros: number;
  plazas_ocupadas: number;
  grupo_completo: boolean;
  es_miembro: boolean;
  miembros: UsuarioBasico[];
}

export interface Evento {
  puede_gestionar: boolean;
  id_evento: number;
  titulo: string;
  descripcion?: string | null;
  tipo_evento: TipoEvento;
  id_etiqueta: number;
  nombre_etiqueta: string;
  fecha_inicio: string;
  fecha_fin: string;
  ubicacion?: string | null;
  estado: string;
  total_asistentes?: number | null;
  usuario_inscrito: boolean;
  asistentes: UsuarioBasico[];
  grupos: GrupoHackathon[];
}

export interface EventoCreate {
  titulo: string;
  descripcion?: string | null;
  tipo_evento: TipoEvento;
  id_etiqueta: number;
  fecha_inicio: string;
  fecha_fin: string;
  ubicacion?: string | null;
}

export interface UbicacionCreate {
  direccion_texto: string;
  latitud: number;
  longitud: number;
  place_id_externo?: string | null;
}

export interface Ubicacion extends UbicacionCreate {
  id_ubicacion: number;
}

export interface TrayectoPublico {
  id_trayecto: number;
  conductor: UsuarioBasico;
  tipo_trayecto: TipoTrayecto;
  id_evento?: number | null;
  titulo_evento?: string | null;
  modalidad: Modalidad;
  origen: Ubicacion;
  destino: Ubicacion;
  fecha_hora_salida: string;
  fecha_hora_regreso?: string | null;
  dias_recurrencia: number[];
  plazas_totales: number;
  plazas_disponibles: number;
  divide_gastos: boolean;
  descripcion_reglas?: string | null;
  estado_administrativo: string;
}

export interface TrayectoDetalleMiembro extends TrayectoPublico {
  es_conductor: boolean;
  usuario_unido: boolean;
  pasajeros_unidos: UsuarioBasico[];
}

export type TrayectoRespuesta = TrayectoPublico | TrayectoDetalleMiembro;

export function esDetalleMiembro(t: TrayectoRespuesta | null | undefined): t is TrayectoDetalleMiembro {
  return !!t && 'pasajeros_unidos' in t;
}

export interface TrayectoCreate {
  tipo_trayecto: TipoTrayecto;
  id_evento?: number | null;
  modalidad: Modalidad;
  origen: UbicacionCreate;
  destino: UbicacionCreate;
  fecha_hora_salida: string;
  fecha_hora_regreso?: string | null;
  dias_recurrencia: number[];
  plazas_totales: number;
  divide_gastos: boolean;
  descripcion_reglas?: string | null;
}

export interface FiltrosEventos {
  q?: string;
  tipo_evento?: TipoEvento | '';
  id_etiqueta?: number | null;
  fecha_desde?: string;
  fecha_hasta?: string;
  mes?: string;
}

export interface FiltrosTrayectos {
  origen?: string;
  destino?: string;
  q?: string;
  fecha?: string;
  fecha_desde?: string;
  fecha_hasta?: string;
  tipo_trayecto?: TipoTrayecto | '';
  id_evento?: number | null;
  divide_gastos?: boolean | null;
}

/** Sesión persistida en localStorage. */
export interface SesionGuardada {
  access_token: string;
  external_token?: string;
  role?: string;
  idrole?: number;
  id_cursos_tajamar_activo: number;
  cursos_disponibles: CursoUsuario[];
  requiere_seleccion_curso: boolean;
  perfil?: MeResponse | null;
}

export interface ClaimsJwt {
  sub?: string;
  id_alumno?: number;
  id_cursos_tajamar?: number;
  id_curso?: number;
  codigo_curso?: string;
  rol?: string;
  id_rol_externo?: number;
  exp?: number;
}
