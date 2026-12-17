import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import {
  Etiqueta,
  Evento,
  EventoCreate,
  FiltrosEventos,
  FiltrosTrayectos,
  GrupoHackathon,
  LoginResponse,
  MeResponse,
  SeleccionarCursoResponse,
  TrayectoCreate,
  TrayectoDetalleMiembro,
  TrayectoPublico,
  TrayectoRespuesta,
  Ubicacion,
} from './models';

function aParams(valores: Record<string, unknown>): HttpParams {
  let params = new HttpParams();
  for (const [clave, valor] of Object.entries(valores)) {
    if (valor === null || valor === undefined || valor === '') continue;
    params = params.set(clave, String(valor));
  }
  return params;
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiUrl;

  // ------------------------------ Auth ------------------------------
  login(userName: string, password: string): Observable<LoginResponse> {
    return this.http.post<LoginResponse>(`${this.base}/auth/login`, { userName, password });
  }

  seleccionarCurso(idCursosTajamar: number): Observable<SeleccionarCursoResponse> {
    return this.http.post<SeleccionarCursoResponse>(`${this.base}/auth/seleccionar-curso`, {
      id_cursos_tajamar: idCursosTajamar,
    });
  }

  getMe(): Observable<MeResponse> {
    return this.http.get<MeResponse>(`${this.base}/auth/me`);
  }

  // ----------------------------- Eventos ----------------------------
  getEtiquetas(): Observable<Etiqueta[]> {
    return this.http.get<Etiqueta[]>(`${this.base}/eventos/etiquetas`);
  }

  getEventos(filtros: FiltrosEventos = {}): Observable<Evento[]> {
    return this.http.get<Evento[]>(`${this.base}/eventos`, {
      params: aParams({ ...filtros }),
    });
  }

  getEvento(idEvento: number): Observable<Evento> {
    return this.http.get<Evento>(`${this.base}/eventos/${idEvento}`);
  }

  crearEvento(payload: EventoCreate): Observable<Evento> {
    return this.http.post<Evento>(`${this.base}/eventos`, payload);
  }

  editarEvento(id: number, datos: EventoCreate): Observable<Evento> {
    return this.http.put<Evento>(`${this.base}/eventos/${id}`, datos);
  }

  eliminarEvento(id: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/eventos/${id}`);
  }

  inscribirseConferencia(idEvento: number): Observable<Evento> {
    return this.http.post<Evento>(`${this.base}/eventos/${idEvento}/inscribirse`, {});
  }

  cancelarInscripcion(idEvento: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/eventos/${idEvento}/inscribirse`);
  }

  crearGrupo(idEvento: number, nombreGrupo: string): Observable<GrupoHackathon> {
    return this.http.post<GrupoHackathon>(`${this.base}/eventos/${idEvento}/grupos`, {
      nombre_grupo: nombreGrupo,
    });
  }

  unirseGrupo(idGrupo: number): Observable<GrupoHackathon> {
    return this.http.post<GrupoHackathon>(`${this.base}/eventos/grupos/${idGrupo}/unirse`, {});
  }

  salirGrupo(idGrupo: number): Observable<GrupoHackathon> {
    return this.http.post<GrupoHackathon>(`${this.base}/eventos/grupos/${idGrupo}/salir`, {});
  }

  // ---------------------------- Trayectos ----------------------------
  getTrayectos(filtros: FiltrosTrayectos = {}): Observable<TrayectoPublico[]> {
    return this.http.get<TrayectoPublico[]>(`${this.base}/trayectos`, {
      params: aParams({ ...filtros }),
    });
  }

  getMisTrayectos(): Observable<TrayectoDetalleMiembro[]> {
    return this.http.get<TrayectoDetalleMiembro[]>(`${this.base}/trayectos/mis-trayectos`);
  }

  getTrayecto(idTrayecto: number): Observable<TrayectoRespuesta> {
    return this.http.get<TrayectoRespuesta>(`${this.base}/trayectos/${idTrayecto}`);
  }

  crearTrayecto(payload: TrayectoCreate): Observable<TrayectoDetalleMiembro> {
    return this.http.post<TrayectoDetalleMiembro>(`${this.base}/trayectos`, payload);
  }

  unirseTrayecto(idTrayecto: number): Observable<TrayectoDetalleMiembro> {
    return this.http.post<TrayectoDetalleMiembro>(`${this.base}/trayectos/${idTrayecto}/unirse`, {});
  }

  salirTrayecto(idTrayecto: number): Observable<TrayectoPublico> {
    return this.http.post<TrayectoPublico>(`${this.base}/trayectos/${idTrayecto}/salir`, {});
  }

  cancelarTrayecto(idTrayecto: number): Observable<TrayectoDetalleMiembro> {
    return this.http.patch<TrayectoDetalleMiembro>(`${this.base}/trayectos/${idTrayecto}/cancelar`, {});
  }

  // --------------------------- Ubicaciones ---------------------------
  getUbicacionesFrecuentes(): Observable<Ubicacion[]> {
    return this.http.get<Ubicacion[]>(`${this.base}/ubicaciones/frecuentes`);
  }
}
