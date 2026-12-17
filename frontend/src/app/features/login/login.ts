import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { environment } from '../../../environments/environment';
import { AuthService } from '../../core/auth.service';
import { extraerMensajeError } from '../../core/format';
import { CursoUsuario } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [FormsModule, Icon],
  templateUrl: './login.html',
  styleUrl: './login.css',
})
export class Login {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly toast = inject(ToastService);

  readonly mostrarDemo = environment.mostrarAyudaDemo;
  private readonly hoy = new Date();
  private readonly anio = this.hoy.getFullYear() - Number(this.hoy.getMonth() < 8);
  readonly periodo = `${this.anio}/${String(this.anio + 1).slice(-2)}`;
  readonly ayuda = signal(false);
  recordar = true;

  readonly email = signal('');
  readonly password = signal('');
  readonly verPassword = signal(false);
  readonly cargando = signal(false);
  readonly error = signal<string | null>(null);
  readonly paso = signal<'login' | 'curso'>('login');
  readonly cursos = signal<CursoUsuario[]>([]);
  readonly seleccionando = signal<number | null>(null);

  readonly demos = [
    { email: 'alumno.demo@tajamar365.com', nombre: 'Ana · 1º DAM' },
    { email: 'conductor.demo@tajamar365.com', nombre: 'Carlos · 2º DAM' },
    { email: 'pasajero.demo@tajamar365.com', nombre: 'Paula · 2º DAM' },
    { email: 'multi.demo@tajamar365.com', nombre: 'Marta · 2 cursos' },
  ];

  usarDemo(email: string): void {
    this.email.set(email);
    this.password.set('12345');
    this.error.set(null);
  }

  async enviar(): Promise<void> {
    if (this.cargando()) return;
    this.error.set(null);
    const usuario = this.email().trim();
    const password = this.password();
    if (!usuario || !password) {
      this.error.set('Introduce tu correo institucional y tu contraseña.');
      return;
    }
    const email = usuario.includes('@') ? usuario : `${usuario}@tajamar365.com`;
    this.cargando.set(true);
    try {
      const res = await this.auth.login(email, password, this.recordar);
      if (res.requiere_seleccion_curso && res.cursos_disponibles.length > 1) {
        this.cursos.set(res.cursos_disponibles);
        this.paso.set('curso');
      } else {
        this.entrar();
      }
    } catch (err) {
      this.error.set(extraerMensajeError(err));
    } finally {
      this.cargando.set(false);
    }
  }

  async elegirCurso(curso: CursoUsuario): Promise<void> {
    if (this.seleccionando() !== null) return;
    this.error.set(null);
    this.seleccionando.set(curso.id_cursos_tajamar);
    try {
      await this.auth.seleccionarCurso(curso.id_cursos_tajamar);
      this.entrar();
    } catch (err) {
      this.error.set(extraerMensajeError(err));
    } finally {
      this.seleccionando.set(null);
    }
  }

  cancelarSeleccion(): void {
    this.auth.cerrarSesion(false);
    this.paso.set('login');
    this.password.set('');
    this.cursos.set([]);
    this.error.set(null);
  }

  private entrar(): void {
    this.toast.ok(`Bienvenido/a, ${this.auth.nombreVisible().split(' ')[0] || 'alumno/a'}`);
    const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl');
    const destino = returnUrl && returnUrl.startsWith('/') && !returnUrl.startsWith('/login') ? returnUrl : '/eventos';
    void this.router.navigateByUrl(destino);
  }
}
