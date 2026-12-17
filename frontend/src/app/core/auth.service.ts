import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ApiService } from './api.service';
import {
  ClaimsJwt,
  CursoUsuario,
  LoginResponse,
  MeResponse,
  SeleccionarCursoResponse,
  SesionGuardada,
} from './models';

const CLAVE_SESION = 'campusflow.sesion.v1';

function decodificarPayload(token: string): ClaimsJwt | null {
  try {
    const parte = token.split('.')[1];
    if (!parte) return null;
    const base64 = parte.replace(/-/g, '+').replace(/_/g, '/');
    const json = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
        .join(''),
    );
    return JSON.parse(json) as ClaimsJwt;
  } catch {
    return null;
  }
}

function tokenVigente(token: string): boolean {
  const claims = decodificarPayload(token);
  if (!claims) return false;
  return typeof claims.exp === 'number' && claims.exp * 1000 > Date.now();
}

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);

  private recordar = true;
  private readonly _sesion = signal<SesionGuardada | null>(this.cargarSesionInicial());
  private readonly _perfil = signal<MeResponse | null>(this._sesion()?.perfil ?? null);
  private readonly _cargandoPerfil = signal(false);

  readonly sesion = this._sesion.asReadonly();
  readonly perfil = this._perfil.asReadonly();
  readonly cargandoPerfil = this._cargandoPerfil.asReadonly();

  // El paso del tiempo no invalida un computed de Angular.
  autenticado(): boolean {
    const s = this._sesion();
    return !!s?.access_token && tokenVigente(s.access_token);
  }

  seleccionPendiente(): boolean {
    return !!this._sesion()?.requiere_seleccion_curso && this.cursos().length > 1;
  }

  readonly cursos = computed<CursoUsuario[]>(() => this._sesion()?.cursos_disponibles ?? []);

  readonly cursoActivo = computed<CursoUsuario | null>(() => {
    const s = this._sesion();
    if (!s) return null;
    return (
      s.cursos_disponibles.find((c) => c.id_cursos_tajamar === s.id_cursos_tajamar_activo) ??
      this._perfil()?.curso_actual ??
      s.cursos_disponibles[0] ??
      null
    );
  });

  readonly claims = computed<ClaimsJwt | null>(() => {
    const token = this._sesion()?.access_token;
    return token ? decodificarPayload(token) : null;
  });

  readonly idCursoTajamar = computed(() => this._sesion()?.id_cursos_tajamar_activo ?? this.claims()?.id_cursos_tajamar ?? null);

  readonly nombreVisible = computed(() => {
    const p = this._perfil();
    if (p?.alumno) return `${p.alumno.nombre} ${p.alumno.apellidos}`.trim();
    return this.claims()?.sub ?? 'Mi cuenta';
  });

  readonly emailVisible = computed(() => this._perfil()?.alumno.email_institucional ?? this.claims()?.sub ?? '');

  private cargarSesionInicial(): SesionGuardada | null {
    try {
      this.recordar = !sessionStorage.getItem(CLAVE_SESION);
      const storage = this.recordar ? localStorage : sessionStorage;
      const raw = storage.getItem(CLAVE_SESION);
      if (!raw) return null;
      const sesion = JSON.parse(raw) as SesionGuardada;
      if (!sesion?.access_token || !tokenVigente(sesion.access_token) || !Array.isArray(sesion.cursos_disponibles)) {
        storage.removeItem(CLAVE_SESION);
        return null;
      }
      return sesion;
    } catch {
      return null;
    }
  }

  private persistir(sesion: SesionGuardada | null): void {
    this._sesion.set(sesion);
    try {
      if (!sesion || this.recordar) sessionStorage.removeItem(CLAVE_SESION);
      if (!sesion || !this.recordar) localStorage.removeItem(CLAVE_SESION);
      if (sesion) (this.recordar ? localStorage : sessionStorage).setItem(CLAVE_SESION, JSON.stringify(sesion));
    } catch {
      /* almacenamiento no disponible */
    }
  }

  async login(userName: string, password: string, recordar = true): Promise<LoginResponse> {
    const res = await firstValueFrom(this.api.login(userName.trim(), password));
    this.recordar = recordar;
    const sesion: SesionGuardada = {
      access_token: res.access_token,
      role: res.role,
      idrole: res.idrole,
      id_cursos_tajamar_activo: res.id_cursos_tajamar_activo,
      cursos_disponibles: res.cursos_disponibles,
      requiere_seleccion_curso: res.requiere_seleccion_curso,
      perfil: null,
    };
    this._perfil.set(null);
    this.persistir(sesion);
    if (this.seleccionPendiente()) return res;
    try {
      await this.refrescarPerfil();
    } catch {
      /* el perfil se reintentará al navegar */
    }
    return res;
  }

  async seleccionarCurso(idCursosTajamar: number): Promise<SeleccionarCursoResponse> {
    const actual = this._sesion();
    if (!actual) throw new Error('No hay sesión activa.');
    const res = await firstValueFrom(this.api.seleccionarCurso(idCursosTajamar));
    if (actual.access_token !== this._sesion()?.access_token) {
      throw new Error('La sesión ha cambiado.');
    }
    this._perfil.set(null);
    this.persistir({
      ...actual,
      access_token: res.access_token,
      id_cursos_tajamar_activo: res.id_cursos_tajamar_activo,
      cursos_disponibles: res.cursos_disponibles,
      requiere_seleccion_curso: res.requiere_seleccion_curso,
      perfil: null,
    });
    try {
      await this.refrescarPerfil();
    } catch {
      /* ignorar fallo puntual */
    }
    return res;
  }

  async refrescarPerfil(): Promise<MeResponse | null> {
    if (!this.autenticado()) return null;
    const token = this._sesion()?.access_token;
    this._cargandoPerfil.set(true);
    try {
      const perfil = await firstValueFrom(this.api.getMe());
      if (token !== this._sesion()?.access_token) return null;
      this._perfil.set(perfil);
      const actual = this._sesion();
      if (actual) {
        this.persistir({
          ...actual,
          id_cursos_tajamar_activo: perfil.curso_actual.id_cursos_tajamar,
          cursos_disponibles: perfil.cursos_disponibles?.length
            ? perfil.cursos_disponibles
            : actual.cursos_disponibles,
          perfil,
        });
      }
      return perfil;
    } finally {
      this._cargandoPerfil.set(false);
    }
  }

  cerrarSesion(navegar = true): void {
    this._perfil.set(null);
    this.persistir(null);
    if (navegar) {
      void this.router.navigate(['/login']);
    }
  }
}
