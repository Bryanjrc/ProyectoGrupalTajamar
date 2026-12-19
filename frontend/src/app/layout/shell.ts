import { Component, computed, inject, signal } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthService } from '../core/auth.service';
import { FotoPerfilService } from '../core/foto-perfil.service';
import { iniciales } from '../core/format';
import { ToastService } from '../core/toast.service';
import { TemaNavidenoService } from '../core/tema-navideno.service';
import { Icon } from '../shared/icon';
import { Guirnalda } from '../shared/navidad/guirnalda';

@Component({
  selector: 'app-shell',
  standalone: true,
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Icon, Guirnalda],
  templateUrl: './shell.html',
  styleUrl: './shell.css',
})
export class Shell {
  readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  readonly toast = inject(ToastService);
  readonly tema = inject(TemaNavidenoService);

  readonly menu = signal<'curso' | 'usuario' | null>(null);

  readonly perfil = this.auth.perfil;
  readonly foto = inject(FotoPerfilService);
  readonly nombreVisible = this.auth.nombreVisible;
  readonly emailVisible = this.auth.emailVisible;
  readonly cursoActivo = this.auth.cursoActivo;
  readonly cursos = this.auth.cursos;

  readonly inicialesUsuario = computed(() => {
    const p = this.perfil();
    if (p?.alumno) return iniciales(p.alumno.nombre, p.alumno.apellidos);
    return 'A';
  });

  constructor() {
    if (!this.perfil()) {
      void this.auth.refrescarPerfil().catch(() => undefined);
    }
  }

  alternar(tipo: 'curso' | 'usuario'): void {
    this.menu.update(actual => actual === tipo ? null : tipo);
  }

  async cambiarCurso(idCursoTajamar: number): Promise<void> {
    this.menu.set(null);
    if (this.auth.idCursoTajamar() === idCursoTajamar) return;
    try {
      await this.auth.seleccionarCurso(idCursoTajamar);
      this.toast.ok('Curso activo actualizado');
      await this.router.navigate(['/eventos']);
    } catch {
      this.toast.error('No se pudo cambiar de curso');
    }
  }

  cerrarSesion(): void {
    this.menu.set(null);
    this.auth.cerrarSesion(true);
  }

}
