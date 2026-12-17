import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Login } from './features/login/login';
import { AuthService } from './core/auth.service';
import { vi } from 'vitest';
import { provideRouter, Router } from '@angular/router';
import { routes } from './app.routes';
import { App } from './app';

describe('App', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    sessionStorage.removeItem('campusflow.sesion.v1');
  });

  function guardarSesion(pendiente: boolean) {
    const exp = Math.floor(Date.now() / 1000) + 60;
    sessionStorage.setItem('campusflow.sesion.v1', JSON.stringify({
      access_token: `test.${btoa(JSON.stringify({ exp }))}.test`,
      requiere_seleccion_curso: pendiente,
      cursos_disponibles: [1, 2].map(id => ({ id_cursos_tajamar: id, nombre_curso: `Curso ${id}` })),
    }));
  }

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideRouter(routes), provideHttpClient(), provideHttpClientTesting()],
    })
      .compileComponents();
  });

  it('should create the app', () => {
    const fixture = TestBed.createComponent(App);
    const app = fixture.componentInstance;
    expect(app).toBeTruthy();
  });

  it('redirige al login institucional al abrir eventos sin sesión', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const router = TestBed.inject(Router);
    await router.navigateByUrl('/eventos');
    await fixture.whenStable();
    const compiled = fixture.nativeElement as HTMLElement;
    expect(router.url).toBe('/login');
    expect(compiled.querySelector('input[autocomplete=username][inputmode=email]')).toBeTruthy();
    expect(compiled.querySelector('input[autocomplete=current-password]')).toBeTruthy();
  });

  it('vuelve a comprobar la caducidad aunque el token no cambie', () => {
    guardarSesion(false);
    const auth = TestBed.inject(AuthService);
    expect(auth.autenticado()).toBe(true);
    vi.spyOn(Date, 'now').mockReturnValue(Date.now() + 61_000);
    expect(auth.autenticado()).toBe(false);
  });

  it('recupera la selección de curso y el destino al recargar', async () => {
    guardarSesion(true);
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const router = TestBed.inject(Router);
    await router.navigateByUrl('/trayectos/12');
    await fixture.whenStable();
    expect(router.parseUrl(router.url).queryParams['returnUrl']).toBe('/trayectos/12');
    expect(fixture.nativeElement.querySelectorAll('.login__curso')).toHaveLength(2);
  });

  it.each(['alumno', 'alumno@tajamar365.com'])('envía el correo completo para %s', async (usuario) => {
    const login = TestBed.createComponent(Login).componentInstance;
    login.email.set(usuario);
    login.password.set('prueba');
    const envio = login.enviar();
    const req = TestBed.inject(HttpTestingController).expectOne('/api/v1/auth/login');
    expect(req.request.body.userName).toBe('alumno@tajamar365.com');
    req.flush({ detail: 'Acceso denegado' }, { status: 401, statusText: 'Unauthorized' });
    await envio;
    expect(login.error()).toBe('Acceso denegado');
    expect(login.cargando()).toBe(false);
  });
});
