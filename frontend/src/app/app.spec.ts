import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Login } from './features/login/login';
import { provideRouter, Router } from '@angular/router';
import { routes } from './app.routes';
import { App } from './app';

describe('App', () => {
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
    expect(compiled.querySelector('.login__demo')).toBeNull();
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
