import { Component, computed, inject, signal } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthService } from '../core/auth.service';
import {
  colorAvatar,
  iniciales,
  nombreCompleto,
} from '../core/format';
import { ToastService } from '../core/toast.service';
import { Icon } from '../shared/icon';

@Component({
  selector: 'app-shell',
  standalone: true,
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Icon],
  templateUrl: './shell.html',
  styleUrl: './shell.css',
})
export class Shell {
  readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  readonly toast = inject(ToastService);

  readonly menuAbierto = signal(false);
  readonly menuUsuario = signal(false);
  readonly menuCurso = signal(false);

  readonly perfil = this.auth.perfil;
  readonly nombreVisible = this.auth.nombreVisible;
  readonly emailVisible = this.auth.emailVisible;
  readonly cursoActivo = this.auth.cursoActivo;
  readonly cursos = this.auth.cursos;

  readonly inicialesUsuario = computed(() => {
    const p = this.perfil();
    if (p?.alumno) return iniciales(p.alumno.nombre, p.alumno.apellidos);
    return 'CF';
  });

  readonly colorUsuario = computed(() => colorAvatar(this.auth.idCursoTajamar()));
  readonly inicialesCurso = computed(() => {
    const c = this.cursoActivo();
    return c ? c.codigo_curso.replace(/[^A-Z0-9]/gi, '').slice(0, 4).toUpperCase() : 'CF';
  });

  constructor() {
    if (!this.perfil()) {
      void this.auth.refrescarPerfil().catch(() => undefined);
    }
  }

  cerrarMenu(): void {
    this.menuAbierto.set(false);
  }

  async cambiarCurso(idCursoTajamar: number): Promise<void> {
    if (this.auth.idCursoTajamar() === idCursoTajamar) {
      this.menuCurso.set(false);
      return;
    }
    try {
      await this.auth.seleccionarCurso(idCursoTajamar);
      this.menuCurso.set(false);
      this.toast.ok('Curso activo actualizado');
      await this.router.navigate(['/eventos']);
    } catch {
      this.toast.error('No se pudo cambiar de curso');
    }
  }

  cerrarSesion(): void {
    this.menuUsuario.set(false);
    this.auth.cerrarSesion(true);
  }

  readonly nombreCompleto = nombreCompleto;
}
